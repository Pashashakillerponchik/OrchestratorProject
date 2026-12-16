"""
Проверки из спецификации «Валидация входных данных КРС/ОРПРР».
Подключаются из krs_validator.py / orprr_validator.py по имени таблицы.
Ссылки A* — номера проверок в checks.py.
"""
import pandas as pd
from . import checks as C
from ..models.issue import Issue


def _issue(sev, check, msg, row=None, table=None):
    return Issue(sev, check, msg, row=row, table=table)


# ---- Уникальность ключей (A6) — ключи из листов спецификации ----
UNIQUE_KEYS = {
    'ukvoodm_fxir_trades_cf': [['dealnumber', 'swapleg', 'cashflowtype', 'startdate', 'enddate', 'paymentdate']],
    'ukvoodm_fxir_trades_std': [['id'], ['dealnumber']],
    'cbonds_trading_grounds_20261022': [['id', 'operdate']],
    'cbonds_tradings_202610221706': [['id'], ['row_hash']],
    'cbonds_emission_ratings_2026102': [['id'], ['emission_id', 'agency_id', 'scale_id', 'date']],
    'cbonds_emitent_ratings_20261022': [['id'], ['emitent_id', 'agency_id', 'scale_id', 'date']],
    'ads_tis_deriv_secur_positions_d': [['rec_num', 'ticket', 'deal_id_kondor']],
    'ads_tis_securities_portfolio_se': [['isin', 'account', 'rec_num']],
    'calypso_marketdataexportreport_': [['name']],
    'cbonds_stocks_202610271422': [['id', 'updating_date']],
    'cbonds_emissions_202610271414': [['id', 'updating_date']],
    'calypso_vtb_securities_position': [['position_id']],
    'calypso_mrm_qrm_pao_check_livetrades_202610271058': [['trade_id']],
    'calypso_pao_mortage_amortization': [['batch_ref', 'rep_part_num', 'calypso_id', 'amortization_date']],
}


def _cfg(mapping, table_name):
    """Конфиг таблицы: точное имя, иначе по префиксу (в спецификации имя усечено:
    calypso_vtb_securities_position ≠ calypso_vtb_securities_positions_2026...)."""
    name = str(table_name)
    if name in mapping:
        return mapping[name]
    for key, val in mapping.items():
        if name.startswith(key):
            return val
    return []


def chk_unique_keys(df, table_name, report_date=None):
    """A6: уникальность по ключам из спецификации (повторы — ROW на каждую группу)."""
    issues = []
    df = C.scd2_current(df, report_date)      # дубли между версиями SCD2 — не дубли
    for keys in _cfg(UNIQUE_KEYS, table_name):
        if any(k not in df.columns for k in keys):
            continue
        dup = df[df.duplicated(subset=keys, keep=False)]
        if len(dup):
            issues.append(_issue("ROW", "chk_unique",
                f"Дубли по {keys}: {len(dup)} строк", int(dup.index[0]), table=table_name))
    return issues


# ---- Порядок дат (A11) ----
DATE_ORDER = {
    'ukvoodm_fxir_trades_cf': [('startdate', '<=', 'enddate')],
    'ukvoodm_fxir_trades_std': [('balancestartdate', '<=', 'valuedate'), ('valuedate', '<=', 'maturitydate')],
    'ads_tis_deriv_secur_positions_d': [('dealdate', '<=', 'maturitydate')],
    'cbonds_tradings_202610221706': [],
    'cbonds_stocks_202610271422': [('created_at', '<=', 'updating_date'), ('updating_date', '<=', 'operdate')],
    'cbonds_emissions_202610271414': [('date_of_start_placing', '<=', 'date_of_end_placing')],
    'calypso_mrm_qrm_pao_check_livetrades_202610271058': [('trade_date', '<=', 'value_date'), ('trade_date', '<=', 'maturity_date')],
    'calypso_pao_mortage_amortization': [('position_date', '<=', 'value_date')],
}
_OPS = {
    '<=': lambda a, b: a <= b,
    '<': lambda a, b: a < b,
}


def chk_date_order_spec(df, table_name):
    """A11: логический порядок дат из спецификации."""
    issues = []
    for left, op, right in _cfg(DATE_ORDER, table_name):
        if left not in df.columns or right not in df.columns:
            continue
        l = C._to_ts(df[left])      # прежний pd.to_datetime без format='mixed' молча давал NaT на смешанных форматах
        r = C._to_ts(df[right])
        valid = l.notna() & r.notna()
        bad = df[valid & ~_OPS[op](l, r)]
        if len(bad):
            issues.append(_issue("ROW", "chk_date_order",
                f"Нарушено {left} {op} {right} в {len(bad)} строках",
                int(bad.index[0]), table=table_name))
    return issues


# ---- Bid <= Ask (A18) ----
def chk_bid_ask_spec(df, table_name):
    """A18: Bid не выше Ask (котировки)."""
    if 'buying_quote' not in df.columns or 'selling_quote' not in df.columns:
        return []
    b = pd.to_numeric(df['buying_quote'], errors='coerce')
    a = pd.to_numeric(df['selling_quote'], errors='coerce')
    bad = df[(b.notna() & a.notna()) & (b > a)]
    if len(bad):
        return [_issue("ROW", "chk_bid_ask", f"buying_quote > selling_quote в {len(bad)} строках",
                       int(bad.index[0]), table=table_name)]
    return []


# ---- Заглушка '(None)' -> NULL (vtb_strike) ----
def chk_stub_none(df, table_name):
    """Текстовая заглушка '(None)' должна быть NULL (спецификация, позиции vtb)."""
    issues = []
    for col in df.columns:
        if not (pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col])):
            continue
        s = df[col].astype('string')
        bad = df[s.str.strip() == '(None)']
        if len(bad):
            issues.append(_issue("WARN", "chk_stub_none",
                f"{col}: заглушка '(None)' в {len(bad)} строках — должна быть NULL",
                int(bad.index[0]), table=table_name))
    return issues


# ---- Условная обязательность (A23) ----
CONDITIONAL_REQUIRED = {
    # (колонка-условие, значение условия) -> обязательные колонки
    'ukvoodm_fxir_trades_std': [
        ('terminatednetting', '1', ['termnettingcurr1']),
    ],
    'calypso_vtb_securities_position': [
        ('vtb_bond_nearest_offer_date', 'notna', ['vtb_bond_nearest_offer_type']),
        ('vtb_bond_nearest_offer_type', 'notna', ['vtb_bond_nearest_offer_date']),
    ],
}


def chk_conditional_required(df, table_name):
    """A23: поля, обязательные при выполнении условия."""
    issues = []
    for cond_col, cond, required in _cfg(CONDITIONAL_REQUIRED, table_name):
        if cond_col not in df.columns:
            continue
        if cond == 'notna':
            mask = df[cond_col].notna()
        else:
            mask = df[cond_col].astype('string').str.strip().str.replace(r'\.0+$', '', regex=True) == cond   # '1.0' == '1'
        for col in required:
            if col not in df.columns:
                continue
            bad = df[mask & df[col].isna()]
            if len(bad):
                issues.append(_issue("ROW", "chk_condition_required",
                    f"{col}: обязательно при {cond_col}={cond}, NULL в {len(bad)} строках",
                    int(bad.index[0]), table=table_name))
    return issues


def run_spec_checks(df, table_name, report_date=None):
    """Все проверки спецификации для одной таблицы."""
    issues = []
    issues += chk_unique_keys(df, table_name, report_date)
    issues += chk_date_order_spec(df, table_name)
    issues += chk_bid_ask_spec(df, table_name)
    issues += chk_stub_none(df, table_name)
    issues += chk_conditional_required(df, table_name)
    return issues
