"""
Сквозные проверки между таблицами КРС и ОРПРР (спецификация, лист «Сквозные проверки»).
Имена таблиц — реальные имена из BD/krs.db и BD/orprr.db.
Блокирующих выставляем только то, что спецификация описывает как обязательное (BLOCK по п.3 и п.1, п.2);
связи со справочниками (ссылочная целостность) — WARN, т.к. по спецификации отсутствие рейтинга/котировки штатно.
"""
import pandas as pd
from ..models.issue import Issue


def _iss(sev, check, msg, table=None):
    return Issue(sev, check, msg, table=table)


def _col_values(tables, table, col):
    """Множество непустых строковых значений колонки, или None если таблицы/колонки нет."""
    df = tables.get(table)
    if df is None or col not in df.columns:
        return None
    return set(df[col].dropna().astype('string').str.strip())


def _ref_check(tables, check_id, src_tbl, src_col, dst_tbl, dst_col, sev, msg_prefix):
    """Проверка: все значения src_col есть в dst_col (ссылочная целостность)."""
    src = _col_values(tables, src_tbl, src_col)
    dst = _col_values(tables, dst_tbl, dst_col)
    if src is None or dst is None:
        return []
    missing = src - dst
    if not missing:
        return []
    return [_iss(sev, check_id,
        f"{msg_prefix}: {src_tbl}.{src_col} -> {dst_tbl}.{dst_col}: {len(missing)} значений не найдено")]


def chk_report_date_consistency(tables, report_date):
    """п.1, п.2: одна дата отчёта на все таблицы и равна дате процесса (A28, A14)."""
    date_cols = {
        'ukvoodm_fxir_trades_cf': 'reportdate', 'ukvoodm_fxir_trades_std': 'reportdate',
        'ads_tis_deriv_secur_positions_d': 'rep_date', 'ads_tis_securities_portfolio_se': 'report_date',
        'calypso_marketdataexportreport_': 'value_date', 'calypso_vtb_securities_position': 'value_date',
        'v_0409634_v1': 'pos_date', 'calypso_mrm_qrm_pao_check_livetrades_202610271058': 'value_date',
        'calypso_pao_mortage_amortization': 'value_date',
    }
    found = {}
    for t, c in date_cols.items():
        vals = _col_values(tables, t, c)
        if vals:
            found[t] = vals
    if not found:
        return [_iss("WARN", "chk_report_dates", "Даты отчёта не найдены ни в одной таблице")]
    all_dates = set().union(*found.values())
    issues = []
    if len(all_dates) > 1:
        issues.append(_iss("BLOCK", "chk_report_dates",
            f"Дата отчёта не одна на пакет: {sorted(all_dates)}"))
    if str(report_date) not in all_dates:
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
        elif len(tables[t]) == 0:
            issues.append(_iss("BLOCK", "chk_package_completeness", f"Таблица {t} пустая"))
    return issues


def chk_batch_ref(tables):
    """п.4: batch_ref один на пакет, формат ^[0-9A-F]{32}$ (A24)."""
    issues = []
    vals = set()
    for t, df in tables.items():
        if 'batch_ref' in df.columns:
            vals |= set(df['batch_ref'].dropna().astype('string').str.strip())
    if not vals:
        return issues
    if len(vals) > 1:
        issues.append(_iss("BLOCK", "chk_batch_ref", f"batch_ref не один на пакет: {len(vals)} значений"))
    import re
    bad = [v for v in vals if not re.fullmatch(r"[0-9A-F]{32}", v)]
    if bad:
        issues.append(_iss("WARN", "chk_batch_ref", f"batch_ref не в формате ^[0-9A-F]{{32}}$: {bad[:3]}"))
    return issues


def run_cross_checks(krs_tables, orprr_tables, report_date):
    """Все сквозные проверки по спецификации (п.1–11) на объединённом наборе таблиц."""
    tables = {**krs_tables, **orprr_tables}
    issues = []
    issues += chk_report_date_consistency(tables, report_date)          # п.1, п.2
    issues += chk_batch_completeness(tables)                            # п.3
    issues += chk_batch_ref(tables)                                     # п.4
    # п.5 — позиции -> справочники ISIN (доля, порог на уровне процесса; здесь — факт пропусков)
    issues += _ref_check(tables, "chk_reference",
        'calypso_vtb_securities_position', 'product_code_isin',
        'cbonds_emissions_202610271414', 'isin_code', "WARN", "Позиции без выпуска Cbonds")
    issues += _ref_check(tables, "chk_reference",
        'calypso_vtb_securities_position', 'product_code_isin',
        'cbonds_stocks_202610271422', 'isin', "WARN", "Позиции без акции Cbonds")
    # п.6 — позиции -> котировки
    issues += _ref_check(tables, "chk_reference",
        'calypso_vtb_securities_position', 'quote_name',
        'calypso_marketdataexportreport_', 'name', "BLOCK", "Позиции без котировки")
    # п.7 — валюты позиций -> таблица лимитов
    issues += _ref_check(tables, "chk_reference",
        'calypso_vtb_securities_position', 'trade_currency',
        'v_0409634_v1', 'cur_name', "BLOCK", "Валюта позиции отсутствует в лимитах")
    # п.8 — площадки котировок -> справочник площадок
    issues += _ref_check(tables, "chk_reference",
        'cbonds_tradings_202610221706', 'trading_ground_id',
        'cbonds_trading_grounds_20261022', 'id', "BLOCK", "Площадка котировки не в справочнике")
    # п.9 — выпуски -> рейтинги (отсутствие = NR, штатно: только WARN)
    issues += _ref_check(tables, "chk_reference",
        'cbonds_tradings_202610221706', 'emission_id',
        'cbonds_emission_ratings_2026102', 'emission_id', "WARN", "Выпуск без рейтинга (NR)")
    # п.10 — бумаги портфеля -> котировки КРС
    issues += _ref_check(tables, "chk_reference",
        'ads_tis_securities_portfolio_se', 'isin',
        'cbonds_tradings_202610221706', 'isin_code', "WARN", "Бумага портфеля без котировки")
    # п.11 — сделки (std) -> денежные потоки (cf)
    issues += _ref_check(tables, "chk_reference",
        'ukvoodm_fxir_trades_std', 'dealnumber',
        'ukvoodm_fxir_trades_cf', 'dealnumber', "WARN", "Сделка без денежных потоков")
    return issues
