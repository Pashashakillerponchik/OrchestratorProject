"""
Единый запуск всех проверок A2–A34 (chk_* из checks.py) по каждой таблице.
Конфигурация колонок — по спецификации (лист каждой таблицы).
Каждая проверка возвращает Issue с именем своей функции (check = chk_*).
"""
import pandas as pd
from . import checks as C
from ..models.issue import Issue


def _run(fn, *args, **kwargs):
    """Запуск одной проверки: ошибка выполнения не прерывает остальные проверки таблицы."""
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        return [Issue("WARN", fn.__name__, f"ошибка выполнения проверки: {e}")]

# конфигурация по таблицам (ключ = имя таблицы в БД)
CONFIG = {
    'ukvoodm_fxir_trades_cf': dict(
        not_null=['id', 'dealnumber', 'cashflowaccount'],
        unique=[['dealnumber', 'swapleg', 'cashflowtype', 'startdate', 'enddate', 'paymentdate']],
        date_cols=['startdate', 'enddate', 'paymentdate', 'reportdate'],
        date_order=[('startdate', '<=', 'enddate')],
        decimal_cols=['cashflowamount'], account20=['cashflowaccount'], currency=['paymentcurrency'],
        single_value=['reportdate'], expected_scd2=True),
    'ukvoodm_fxir_trades_std': dict(
        not_null=['id', 'dealnumber'], unique=[['id'], ['dealnumber']],
        date_cols=['valuedate', 'maturitydate'], date_order=[('valuedate', '<=', 'maturitydate')],
        decimal_cols=['nominalrub', 'sellamount'], account20=['acc52601', 'acc52602'],
        currency=['buycurrency', 'sellcurrency'], single_value=['reportdate']),
    'cbonds_trading_grounds_20261022': dict(
        not_null=['id'], unique=[['id', 'operdate']], date_cols=['operdate'],
        url=['web_site_url'], mic=['mic']),
    'cbonds_tradings_202610221706': dict(
        not_null=['id', 'isin_code'], unique=[['id']], isin=['isin_code'],
        date_cols=['date', 'operdate'], bid_ask=('buying_quote', 'selling_quote'),
        decimal_cols=['indicative_price', 'volume']),
    'cbonds_emission_ratings_2026102': dict(
        not_null=['id'], unique=[['id']], date_cols=['date', 'operdate'], isin=['emission_isin_code']),
    'cbonds_emitent_ratings_20261022': dict(
        not_null=['id'], unique=[['id']], date_cols=['date', 'operdate'],
        inn=['emitent_inn'], lei=['emitent_lei']),
    'ads_tis_deriv_secur_positions_d': dict(
        not_null=['rec_num', 'isin'], unique=[['rec_num', 'ticket', 'deal_id_kondor']], isin_format=['isin'],
        date_cols=['dealdate', 'maturitydate'], date_order=[('dealdate', '<=', 'maturitydate')],
        decimal_cols=['marketvalue'], account20=['acc_claim', 'acc_liability']),
    'ads_tis_securities_portfolio_se': dict(
        not_null=['isin', 'account'], unique=[['isin', 'account', 'rec_num']], isin_format=['isin'],
        inn=['inn'], account20=['account'], date_cols=['report_date'], decimal_cols=['amount', 'volume']),
    'calypso_marketdataexportreport_': dict(
        not_null=['name'], unique=[['name']], isin=['isin'], date_cols=['value_date', 'date'],
        decimal_cols=['bid', 'ask', 'mid'], bid_ask=('bid', 'ask')),
    'cbonds_stocks_202610271422': dict(
        not_null=['id', 'isin'], unique=[['id', 'updating_date']], isin=['isin'], isin_strip_new=True,
        date_cols=['created_at', 'updating_date', 'operdate'],
        inn=['emitent_inn'], lei=['emitent_lei'], decimal_cols=['free_float']),
    'cbonds_emissions_202610271414': dict(
        not_null=['id', 'isin_code'], unique=[['id', 'updating_date']], isin=['isin_code'],
        date_cols=['maturity_date'], decimal_cols=['nominal_price']),
    'calypso_vtb_securities_positions_202610271244': dict(
        not_null=['position_id'], unique=[['position_id']], isin=['product_code_isin'],
        date_cols=['value_date', 'maturity_date'], decimal_cols=['position_quantity', 'trade_price'],
        bid_ask=('pricer_price_bid_vd', 'pricer_price_ask_vd'), inn=['issuer_attr_inn'],
        allowed_empty=['vtb_future_contract_ctd_current_rate']),  # спецификация п.17: колонка может быть пустой
    'calypso_pao_mortage_amortization': dict(
        not_null=['calypso_id'], unique=[['batch_ref', 'rep_part_num', 'calypso_id', 'amortization_date']],
        date_cols=['position_date', 'value_date', 'amortization_date'],
        decimal_cols=['amortization_contractual', 'amortization_modelled'],
        compare=[('amortization_contractual', '<=', 'amortization_modelled')]),
    'calypso_mrm_qrm_pao_check_livetrades_202610271058': dict(
        not_null=['trade_id', 'product_id'], unique=[['trade_id']],
        date_cols=['trade_date', 'value_date', 'maturity_date'],
        date_order=[('trade_date', '<=', 'value_date')], decimal_cols=['quantity', 'npv'],
        currency=['trade_currency'], batch_ref=['batch_ref']),
    'v_0409634_v1': dict(
        not_null=['cur_name'], unique=[['cur_name', 'pos_date']], currency=['cur_name'],
        decimal_cols=['capital', 'cb_rate'], date_cols=['pos_date']),
}


# Колонки, где отрицательные значения штатны (выплаты, переоценка, короткие позиции, ставки)
SIGNED_COLS = {'cashflowamount', 'marketvalue', 'npv', 'quantity', 'position_quantity',
               'bid', 'ask', 'mid', 'cb_rate'}


def _full_name(table_name: str) -> str:
    """Короткий ключ загрузчика (cf, positions…) -> полное имя таблицы, по которому написан CONFIG."""
    try:
        from ..db.db_loader import KRSDataLoader, ORPRRDataLoader
    except Exception:           # нет загрузчика — работаем с тем именем, что пришло
        return table_name
    names = {**KRSDataLoader.TABLE_NAMES, **ORPRRDataLoader.TABLE_NAMES}
    return names.get(table_name, table_name)


def run_table_checks(table_name: str, df: pd.DataFrame, report_date: str = "2024-10-01"):
    """Все применимые проверки A2–A34 для одной таблицы. Возвращает список Issue."""
    table_name = _full_name(table_name)
    cfg = CONFIG.get(table_name, {})
    issues = []

    issues += _run(C.chk_non_empty, df, table_name=table_name)                                   # A3
    if cfg.get('not_null'):
        issues += _run(C.chk_not_null, df, cfg['not_null'], table_name=table_name)               # A5
    for key in cfg.get('unique', []):
        issues += _run(C.chk_unique, C.scd2_current(df, report_date), key, table_name=table_name)   # среди актуальных версий SCD2                             # A6
    for col in cfg.get('batch_ref', []):
        issues += _run(C.chk_batch_ref, df, col=col, table_name=table_name)                      # A24
    for col in cfg.get('decimal_cols', []):
        # NULL — ошибка только для обязательных полей (их ловит A5); знак — только где он не бывает отрицательным
        issues += _run(C.chk_decimal, df, col, min_value=None if col in SIGNED_COLS else 0,
                       allow_null=col not in cfg.get('not_null', []), table_name=table_name)    # A9
    for col in cfg.get('date_cols', []):
        issues += _run(C.chk_date, df, [col], table_name=table_name)                             # A10
    for left, op, right in cfg.get('date_order', []):
        issues += _run(C.chk_date_order, df, [(left, op, right)], table_name=table_name)         # A11
    if all(c in df.columns for c in ['odseffective_from_dt', 'odseffective_to_dt', 'odsdeleted_flg']):
        issues += _run(C.chk_scd2_asof, df, report_date, table_name=table_name)   # A12
        if 'odsis_active_flg' in df.columns:                                       # без флага A13 давал ложный BLOCK
            issues += _run(C.chk_scd2_open, df, report_date=report_date, table_name=table_name)   # A13
    for col in cfg.get('single_value', []):
        issues += _run(C.chk_single_value, df, col, table_name=table_name)                       # A14
    for col in cfg.get('account20', []):
        issues += _run(C.chk_account20, df, col, table_name=table_name)                          # A21
    for col in cfg.get('currency', []):
        issues += _run(C.chk_currency, df, col, table_name=table_name)                           # A20
    for col in cfg.get('isin', []):
        issues += _run(C.chk_isin, df, col, strip_new=cfg.get('isin_strip_new', False),
                       table_name=table_name)                                                    # A19
    if cfg.get('bid_ask'):
        b, a = cfg['bid_ask']
        issues += _run(C.chk_bid_ask, df, b, a, table_name=table_name)                           # A18
    for col in cfg.get('inn', []):
        issues += _run(C.chk_inn, df, col, table_name=table_name)                                # A29
    for col in cfg.get('lei', []):
        issues += _run(C.chk_lei, df, col, table_name=table_name)                                # A30
    for col in cfg.get('mic', []):
        issues += _run(C.chk_mic, df, col, table_name=table_name)                                # A31
    for col in cfg.get('isin_format', []):
        issues += _run(C.chk_isin_format, df, col, table_name=table_name)  # A19: формат без контрольной суммы
    for col in cfg.get('url', []):
        issues += _run(C.chk_url, df, col, table_name=table_name)                                # A32
    for left, op, right in cfg.get('compare', []):
        issues += _run(C.chk_compare_cols, df, left, op, right, table_name=table_name)           # A33
    for col in cfg.get('text', []):
        issues += _run(C.chk_text_trim, df, col, table_name=table_name)                          # A25
    for col in cfg.get('numeric_text', []):
        issues += _run(C.chk_numeric_text, df, col, table_name=table_name)                       # A26
    if cfg.get('empty'):
        issues += _run(C.chk_no_empty_columns, df, cfg['empty'], table_name=table_name)          # A22
    for col, cond, req in cfg.get('conditional', []):
        mask = df[col].notna() if cond == 'notna' else df[col].astype('string') == cond
        issues += _run(C.chk_condition_required, df, mask, req, table_name=table_name)           # A23
    for col in cfg.get('domain', []):
        allowed = cfg.get('domain_values', {}).get(col)
        if allowed:
            issues += _run(C.chk_domain, df, col, allowed, table_name=table_name)                # A8
    for col in cfg.get('regex', []):
        pattern = cfg.get('regex_pattern', {}).get(col)
        if pattern:
            issues += _run(C.chk_regex, df, col, pattern, allow_null=True, table_name=table_name)  # A7
    for col in cfg.get('coverage', []):
        ref = cfg.get('coverage_ref', {}).get(col)
        if ref is not None:
            issues += _run(C.chk_coverage, df, col, ref[0], ref[1], table_name=table_name)      # A16
    if cfg.get('cross_equal'):
        a_df, a_col, b_df, b_col = cfg['cross_equal']
        issues += _run(C.chk_cross_equal, a_df, a_col, b_df, b_col, table_name=table_name)       # A17
    return issues
