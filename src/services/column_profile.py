"""
Профиль колонок, которые сервис отдаёт оркестратору для сверки и сквозных проверок.

Сверка (consistency.RULES) и сквозные проверки (cross_checks) работают с колонками,
а не со всеми строками и колонками таблиц. Поэтому сервис передаёт только перечисленные здесь колонки.
Профиль — единый источник: и сервис, и оркестратор берут его отсюда.
"""
from typing import Dict, List

from src.validators.consistency import RULES
from src.validators.cross_checks import KRS_KEY_TO_NAME, ORPRR_KEY_TO_NAME

# Колонки дат отчёта и batch_ref (cross_checks.chk_report_date_consistency / chk_batch_ref)
REPORT_DATE_COLUMNS = {
    'ukvoodm_fxir_trades_cf': ['reportdate'],
    'ukvoodm_fxir_trades_std': ['reportdate'],
    'ads_tis_deriv_secur_positions_d': ['rep_date'],
    'ads_tis_securities_portfolio_se': ['report_date'],
    'calypso_marketdataexportreport_': ['value_date'],
    'calypso_vtb_securities_positions_202610271244': ['value_date'],
    'v_0409634_v1': ['pos_date'],
    'calypso_mrm_qrm_pao_check_livetrades_202610271058': ['value_date'],
    'calypso_pao_mortage_amortization': ['value_date'],
}

# Колонки сквозных ссылочных проверок (cross_checks: _ref_check, полные имена таблиц)
REFERENCE_COLUMNS = {
    'calypso_vtb_securities_positions_202610271244': ['product_code_isin', 'quote_name', 'trade_currency'],
    'cbonds_emissions_202610271414': ['isin_code'],
    'cbonds_stocks_202610271422': ['isin'],
    'calypso_marketdataexportreport_': ['name'],
    'v_0409634_v1': ['cur_name'],
    'cbonds_tradings_202610221706': ['trading_ground_id', 'emission_id', 'isin_code'],
    'cbonds_trading_grounds_20261022': ['id'],
    'cbonds_emission_ratings_2026102': ['emission_id'],
    'ads_tis_securities_portfolio_se': ['isin'],
    'ukvoodm_fxir_trades_std': ['dealnumber'],
    'ukvoodm_fxir_trades_cf': ['dealnumber'],
}

# Ключ короткой таблицы (как в загрузчике) -> полное имя
SHORT_TO_FULL = {'КРС': KRS_KEY_TO_NAME, 'ОРПРР': ORPRR_KEY_TO_NAME}


def service_profile(service: str) -> Dict[str, List[str]]:
    """{полное имя таблицы: [колонки]} для сервиса: ключи и поля сверки + даты отчёта + ссылочные колонки."""
    profile: Dict[str, List[str]] = {}

    def add(table, cols):
        bucket = profile.setdefault(table, [])
        for c in cols:
            if c not in bucket:
                bucket.append(c)

    for rule in RULES.get(service, []):
        for table in (rule.left, rule.right):
            name = SHORT_TO_FULL[service].get(table, table)
            add(name, rule.key[0].split(',') if table == rule.left else rule.key[1].split(','))
            add(name, [c[0] if table == rule.left else c[1] for c in rule.compare])
    for table, cols in REPORT_DATE_COLUMNS.items():
        add(table, cols)
    for table, cols in REFERENCE_COLUMNS.items():
        add(table, cols)
    return profile
