"""
Сквозные проверки между таблицами КРС и ОРПРР (спецификация, лист «Сквозные проверки»).
Имена таблиц — реальные имена из BD/krs.db и BD/orprr.db.
Блокирующих выставляем только то, что спецификация описывает как обязательное (BLOCK по п.3 и п.1, п.2);
связи со справочниками (ссылочная целостность) — WARN, т.к. по спецификации отсутствие рейтинга/котировки штатно.
"""
import re
import pandas as pd
from . import checks as C
from .consistency import NORM, check_service
from ..models.issue import Issue

LAST_CONSISTENCY_STATS = []   # покрытие сверки по правилам — результат последнего run_cross_checks


def _iss(sev, check, msg, table=None):
    return Issue(sev, check, msg, table=table)


def _col_values(tables, table, col, norm=None):
    """Множество непустых значений колонки (нормализованных), или None если таблицы/колонки нет.
    Нормализация (isin/ccy/id/text из consistency) нужна, иначе '123.0' != '123', RUR != RUB,
    ISIN...NEW != ISIN давали ложные «не найдено» (а п.6–8 — ложные BLOCK)."""
    df = tables.get(table)
    if df is None or col not in df.columns:
        return None
    fn = NORM[norm] if norm else (lambda v: None if C._is_blank(v) else str(v).strip())
    vals = (fn(v) for v in df[col].dropna())
    return {v for v in vals if v is not None}


def _ref_check(tables, check_id, src_tbl, src_col, dst_tbl, dst_col, sev, msg_prefix, norm=None):
    """Проверка: все значения src_col есть в dst_col (ссылочная целостность)."""
    src = _col_values(tables, src_tbl, src_col, norm)
    dst = _col_values(tables, dst_tbl, dst_col, norm)
    if src is None or dst is None:
        missing_t = src_tbl if src is None else dst_tbl
        return [_iss("WARN", check_id, f"{msg_prefix}: проверка не выполнена — нет таблицы или колонки {missing_t}")]
    missing = src - dst
    if not missing:
        return []
    return [_iss(sev, check_id,
        f"{msg_prefix}: {src_tbl}.{src_col} -> {dst_tbl}.{dst_col}: {len(missing)} значений не найдено")]


def _report_dates(tables, table, col):
    """Даты колонки в едином виде YYYY-MM-DD ('2026-10-27 00:00:00' и '2026-10-27' — одна дата)."""
    df = tables.get(table)
    if df is None or col not in df.columns:
        return None
    raw = df[col].dropna().astype('string').str.strip()
    raw = raw[~raw.str.lower().isin(C._BLANK)]
    ts = C._to_ts(raw)
    return set(ts.dropna().dt.strftime('%Y-%m-%d')) | set(raw[ts.isna()])


def chk_report_date_consistency(tables, report_date):
    """п.1, п.2: одна дата отчёта на все таблицы и равна дате процесса (A28, A14)."""
    date_cols = {
        'ukvoodm_fxir_trades_cf': 'reportdate', 'ukvoodm_fxir_trades_std': 'reportdate',
        'ads_tis_deriv_secur_positions_d': 'rep_date', 'ads_tis_securities_portfolio_se': 'report_date',
        'calypso_marketdataexportreport_': 'value_date', 'calypso_vtb_securities_positions_202610271244': 'value_date',
        'v_0409634_v1': 'pos_date', 'calypso_mrm_qrm_pao_check_livetrades_202610271058': 'value_date',
        'calypso_pao_mortage_amortization': 'value_date',
    }
    found = {}
    for t, c in date_cols.items():
        vals = _report_dates(tables, t, c)
        if vals:
            found[t] = vals
    if not found:
        return [_iss("WARN", "chk_report_dates", "Даты отчёта не найдены ни в одной таблице")]
    all_dates = set().union(*found.values())
    issues = []
    if len(all_dates) > 1:
        issues.append(_iss("BLOCK", "chk_report_dates",
            f"Дата отчёта не одна на пакет: {sorted(all_dates)}"))
    rd = C._to_ts(pd.Series([str(report_date)])).iloc[0]
    rd = rd.strftime('%Y-%m-%d') if pd.notna(rd) else str(report_date)
    if rd not in all_dates:
        issues.append(_iss("BLOCK", "chk_report_dates",
            f"Дата отчёта {sorted(all_dates)} не совпадает с датой процесса {report_date}"))
    return issues


def chk_batch_completeness(tables):
    """п.3: все обязательные таблицы получены и не пусты (A27, A3)."""
    required = [
        'ukvoodm_fxir_trades_cf', 'ukvoodm_fxir_trades_std', 'cbonds_trading_grounds_20261022',
        'cbonds_tradings_202610221706', 'cbonds_emission_ratings_2026102', 'cbonds_emitent_ratings_20261022',
        'ads_tis_deriv_secur_positions_d', 'ads_tis_securities_portfolio_se',
    ]
    issues = []
    for t in required:
        if t not in tables:
            issues.append(_iss("BLOCK", "chk_package_completeness", f"Таблица {t} не загружена"))
        elif tables[t] is None or len(tables[t]) == 0:
            issues.append(_iss("BLOCK", "chk_package_completeness", f"Таблица {t} пустая"))
    return issues


def chk_batch_ref(tables):
    """п.4: batch_ref один на пакет, формат ^[0-9A-F]{32}$ (A24)."""
    issues = []
    vals = set()
    for t, df in tables.items():
        if df is not None and 'batch_ref' in df.columns:
            vals |= set(df['batch_ref'].dropna().astype('string').str.strip().str.upper())
    if not vals:
        return issues
    if len(vals) > 1:
        issues.append(_iss("BLOCK", "chk_batch_ref", f"batch_ref не один на пакет: {len(vals)} значений"))
    bad = [v for v in vals if not re.fullmatch(r"[0-9A-F]{32}", v)]
    if bad:
        issues.append(_iss("WARN", "chk_batch_ref", f"batch_ref не в формате ^[0-9A-F]{{32}}$: {bad[:3]}"))
    return issues


# короткие ключи загрузчика (db_loader.TABLE_NAMES) -> полные имена таблиц из БД
KRS_KEY_TO_NAME = {
    'cf': 'ukvoodm_fxir_trades_cf',
    'trades': 'ukvoodm_fxir_trades_std',
    'grounds': 'cbonds_trading_grounds_20261022',
    'tradings': 'cbonds_tradings_202610221706',
    'emission_ratings': 'cbonds_emission_ratings_2026102',
    'emitent_ratings': 'cbonds_emitent_ratings_20261022',
    'deriv_positions': 'ads_tis_deriv_secur_positions_d',
    'securities': 'ads_tis_securities_portfolio_se',
}
ORPRR_KEY_TO_NAME = {
    'market_data': 'calypso_marketdataexportreport_',
    'stocks': 'cbonds_stocks_202610271422',
    'limits': 'v_0409634_v1',
    'emissions': 'cbonds_emissions_202610271414',
    'mortage': 'calypso_pao_mortage_amortization',
    'livetrades': 'calypso_mrm_qrm_pao_check_livetrades_202610271058',
    'positions': 'calypso_vtb_securities_positions_202610271244',
}


def _by_name(tables, key_map):
    """Таблицы под полными именами; уже полные имена оставляются как есть."""
    return {key_map.get(k, k): df for k, df in (tables or {}).items()}



_PACKAGE_TABLES = 'все таблицы пакета'


def _table_of(issue, tables):
    """Таблица для сквозной ошибки: из текста сообщения или общее название для пакета."""
    if issue.table:
        return issue.table
    msg = issue.message or ''
    if issue.check == 'chk_package_completeness':
        m = re.match(r'Таблица (\S+)', msg)
        return m.group(1) if m else _PACKAGE_TABLES
    if issue.check == 'chk_reference':
        m = re.search(r'(\S+)\.\S+ ->', msg) or re.search(r'нет таблицы или колонки (\S+)', msg)
        return m.group(1) if m else _PACKAGE_TABLES
    if issue.check == 'chk_batch_ref':
        names = [t for t, df in tables.items() if df is not None and 'batch_ref' in df.columns]
        return ', '.join(names) if names else _PACKAGE_TABLES
    return _PACKAGE_TABLES


def _by_short(tables, key_map):
    """Обратное преобразование: полные имена -> короткие ключи (consistency.py работает с короткими)."""
    inv = {v: k for k, v in key_map.items()}
    return {inv.get(k, k): df for k, df in (tables or {}).items()}


def run_cross_checks(krs_tables, orprr_tables, report_date, with_consistency=True):
    """Все сквозные проверки по спецификации (п.1–11) на объединённом наборе таблиц."""
    krs_short = _by_short(krs_tables, KRS_KEY_TO_NAME)
    orprr_short = _by_short(orprr_tables, ORPRR_KEY_TO_NAME)
    krs_tables = _by_name(krs_tables, KRS_KEY_TO_NAME)
    orprr_tables = _by_name(orprr_tables, ORPRR_KEY_TO_NAME)
    tables = {**krs_tables, **orprr_tables}
    issues = []
    issues += chk_report_date_consistency(tables, report_date)          # п.1, п.2
    issues += chk_batch_completeness(tables)                            # п.3
    issues += chk_batch_ref(tables)                                     # п.4
    # п.5 — позиции -> справочники ISIN (доля, порог на уровне процесса; здесь — факт пропусков)
    issues += _ref_check(tables, "chk_reference",
        'calypso_vtb_securities_positions_202610271244', 'product_code_isin',
        'cbonds_emissions_202610271414', 'isin_code', "WARN", "Позиции без выпуска Cbonds", norm='isin')
    issues += _ref_check(tables, "chk_reference",
        'calypso_vtb_securities_positions_202610271244', 'product_code_isin',
        'cbonds_stocks_202610271422', 'isin', "WARN", "Позиции без акции Cbonds", norm='isin')
    # п.6 — позиции -> котировки
    issues += _ref_check(tables, "chk_reference",
        'calypso_vtb_securities_positions_202610271244', 'quote_name',
        'calypso_marketdataexportreport_', 'name', "BLOCK", "Позиции без котировки", norm='text')
    # п.7 — валюты позиций -> таблица лимитов
    issues += _ref_check(tables, "chk_reference",
        'calypso_vtb_securities_positions_202610271244', 'trade_currency',
        'v_0409634_v1', 'cur_name', "BLOCK", "Валюта позиции отсутствует в лимитах", norm='ccy')
    # п.8 — площадки котировок -> справочник площадок
    issues += _ref_check(tables, "chk_reference",
        'cbonds_tradings_202610221706', 'trading_ground_id',
        'cbonds_trading_grounds_20261022', 'id', "BLOCK", "Площадка котировки не в справочнике", norm='id')
    # п.9 — выпуски -> рейтинги (отсутствие = NR, штатно: только WARN)
    issues += _ref_check(tables, "chk_reference",
        'cbonds_tradings_202610221706', 'emission_id',
        'cbonds_emission_ratings_2026102', 'emission_id', "WARN", "Выпуск без рейтинга (NR)", norm='id')
    # п.10 — бумаги портфеля -> котировки КРС
    issues += _ref_check(tables, "chk_reference",
        'ads_tis_securities_portfolio_se', 'isin',
        'cbonds_tradings_202610221706', 'isin_code', "WARN", "Бумага портфеля без котировки", norm='isin')
    # п.11 — сделки (std) -> денежные потоки (cf)
    issues += _ref_check(tables, "chk_reference",
        'ukvoodm_fxir_trades_std', 'dealnumber',
        'ukvoodm_fxir_trades_cf', 'dealnumber', "WARN", "Сделка без денежных потоков", norm='text')
    for issue in issues:
        issue.table = _table_of(issue, tables)
    # Сверка одной операции между таблицами сервиса. Раньше check_service нигде не вызывался
    # (в валидаторах стояла заглушка cons_issues = []), т.е. chk_cross_table_consistency не работала вообще.
    LAST_CONSISTENCY_STATS.clear()
    if with_consistency:
        for service, short in (("КРС", krs_short), ("ОРПРР", orprr_short)):
            c_issues, c_stats = check_service(service, short)
            issues += c_issues
            LAST_CONSISTENCY_STATS.extend({"service": service, **st} for st in c_stats)
    return issues
