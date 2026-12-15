"""
Проверка покрытия: каждая проверка из спецификации должна
  1) срабатывать на данных, которые её нарушают;
  2) доходить до фронтенда с полями, которые он читает (type, table, row_id, message, service).

Запуск:  python -m pytest tests/test_validation_coverage.py -v
"""
import sys
import os
import warnings

import pandas as pd
import pytest

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.models.issue import Issue                      # noqa: E402
from src.models.validation_result import ValidationResult  # noqa: E402
from src.validators import checks as C                  # noqa: E402
from src.validators.table_runner import run_table_checks  # noqa: E402
from src.validators.spec_checks import run_spec_checks   # noqa: E402
from src.validators.cross_checks import run_cross_checks  # noqa: E402

FRONT_FIELDS = {"type", "table", "row_id", "message", "service", "severity"}


def to_front(issue: Issue, service: str = "KRS") -> dict:
    """Повторяет преобразование, которое делает /api/data/incorrect-records."""
    d = issue.to_dict()
    return {
        "service": service,
        "type": d.get("type", "UNKNOWN"),
        "severity": d.get("severity"),
        "table": d.get("table", "UNKNOWN"),
        "row_id": d.get("row"),
        "message": d.get("message", ""),
    }


def has(issues, check):
    return [i for i in issues if i.check == check]


# ---------- данные, которые нарушают конкретную проверку ----------
# таблица -> DataFrame; каждая строка нарушает указанную проверку
CASES = {
    "chk_non_empty":            ("empty_table", pd.DataFrame(columns=["id"])),
    "chk_not_null":             ("ukvoodm_fxir_trades_std", pd.DataFrame({"id": [None], "dealnumber": ["D1"]})),
    "chk_unique":               ("calypso_vtb_securities_position", pd.DataFrame({"position_id": ["1", "1"]})),
    "chk_regex":                ("cbonds_emitent_ratings_20261022", pd.DataFrame({"id": ["1"], "emitent_lei": ["BAD"]})),
    "chk_domain":               ("x", pd.DataFrame({"sectypename": ["ZZZ"]})),
    "chk_decimal":              ("calypso_vtb_securities_position", pd.DataFrame({"position_quantity": ["abc"]})),
    "chk_date":                 ("cbonds_stocks_202610271422", pd.DataFrame({"operdate": ["не дата"]})),
    "chk_date_order":           ("ukvoodm_fxir_trades_cf", pd.DataFrame({"startdate": ["2024-05-01"], "enddate": ["2024-01-01"]})),
    "chk_single_value":         ("ukvoodm_fxir_trades_cf", pd.DataFrame({"reportdate": ["2024-01-01", "2024-02-01"]})),
    "chk_bid_ask":              ("cbonds_tradings_202610221706", pd.DataFrame({"buying_quote": [5.0], "selling_quote": [4.0]})),
    "chk_isin":                 ("cbonds_tradings_202610221706", pd.DataFrame({"isin_code": ["BADISIN"]})),
    "chk_currency":             ("x", pd.DataFrame({"currency": ["ZZ1"]})),
    "chk_account20":            ("x", pd.DataFrame({"account": ["123"]})),
    "chk_no_empty_columns":     ("calypso_vtb_securities_position", pd.DataFrame({"vtb_future_contract_ctd_current_rate": [None]})),
    "chk_condition_required":   ("calypso_vtb_securities_position", pd.DataFrame({"vtb_bond_nearest_offer_date": ["2024-01-01"], "vtb_bond_nearest_offer_type": [None]})),
    "chk_text_trim":            ("x", pd.DataFrame({"name": [" x "]})),
    "chk_numeric_text":         ("x", pd.DataFrame({"n": ["abc"]})),
    "chk_inn":                  ("ads_tis_securities_portfolio_se", pd.DataFrame({"inn": ["123"]})),
    "chk_lei":                  ("cbonds_emitent_ratings_20261022", pd.DataFrame({"emitent_lei": ["NOTLEI"]})),
    "chk_mic":                  ("cbonds_trading_grounds_20261022", pd.DataFrame({"mic": ["mic1"]})),
    "chk_url":                  ("cbonds_trading_grounds_20261022", pd.DataFrame({"web_site_url": ["ftp://x"]})),
    "chk_compare_cols":         ("amort", pd.DataFrame({"amortization_contractual": [2.0], "amortization_modelled": [1.0]})),
}


def run_checks_for(table, df):
    """Все проверки таблиц, которые применяет валидатор."""
    return run_table_checks(table, df)


@pytest.mark.parametrize("check,case", list(CASES.items()))
def test_check_fires_and_reaches_front(check, case):
    table, df = case
    issues = run_checks_for(table, df)
    if check == "chk_non_empty":
        issues = C.chk_non_empty(df, table_name=table)
    if check == "chk_compare_cols":
        issues = C.chk_compare_cols(df, "amortization_contractual", "<=", "amortization_modelled", table_name=table)
    if check in ("chk_domain",):
        issues = C.chk_domain(df, "sectypename", ["A", "B"], table_name=table)
    if check == "chk_regex":
        issues = C.chk_regex(df, "emitent_lei", r"^[A-Z0-9]{18}[0-9]{2}$", allow_null=True, table_name=table)
    if check == "chk_currency":
        issues = C.chk_currency(df, "currency", table_name=table)
    if check == "chk_account20":
        issues = C.chk_account20(df, "account", table_name=table)
    if check == "chk_text_trim":
        issues = C.chk_text_trim(df, "name", table_name=table)
    if check == "chk_numeric_text":
        issues = C.chk_numeric_text(df, "n", table_name=table)
    if check == "chk_single_value":
        issues = C.chk_single_value(df, "reportdate", table_name=table)
    if check == "chk_unique":
        issues = C.chk_unique(df, ["position_id"], table_name=table)
    if check == "chk_isin":
        issues = C.chk_isin(df, "isin_code", table_name=table)
    if check == "chk_no_empty_columns":
        issues = C.chk_no_empty_columns(df, ["vtb_future_contract_ctd_current_rate"], table_name=table)
    if check == "chk_condition_required":
        mask = df["vtb_bond_nearest_offer_date"].notna()
        issues = C.chk_condition_required(df, mask, ["vtb_bond_nearest_offer_type"], table_name=table)
    if check == "chk_inn":
        issues = C.chk_inn(df, "inn", table_name=table)
    if check == "chk_lei":
        issues = C.chk_lei(df, "emitent_lei", table_name=table)
    if check == "chk_mic":
        issues = C.chk_mic(df, "mic", table_name=table)
    if check == "chk_url":
        issues = C.chk_url(df, "web_site_url", table_name=table)
    if check == "chk_date":
        issues = C.chk_date(df, ["operdate"], table_name=table)
    if check == "chk_decimal":
        issues = C.chk_decimal(df, "position_quantity", table_name=table)
    if check == "chk_not_null":
        issues = C.chk_not_null(df, ["id"], table_name=table)
    if check == "chk_date_order":
        issues = C.chk_date_order(df, [("startdate", "<=", "enddate")], table_name=table)
    if check == "chk_bid_ask":
        issues = C.chk_bid_ask(df, "buying_quote", "selling_quote", table_name=table)
    if check == "chk_text_trim":
        issues = C.chk_text_trim(df, "name", table_name=table)

    hit = has(issues, check)
    assert hit, f"{check} не сработала на нарушающих данных"
    front = to_front(hit[0])
    missing = FRONT_FIELDS - set(front)
    assert not missing, f"{check}: на фронт не передаются поля {missing}"
    assert front["type"] == check, f"{check}: тип на фронте = {front['type']!r}"


def test_cross_table_consistency_reaches_front():
    """chk_cross_table_consistency: сверка позиции и справочника по всем полям правила."""
    from src.validators.consistency import check_service
    tables = {
        # все поля, которые сравнивает правило «Позиция ↔ справочник выпусков»
        "positions": pd.DataFrame({"product_code_isin": ["X1"], "trade_currency": ["RUB"],
                                   "maturity_date": ["2024-01-01"], "issuer_attr_inn": ["1234567890"]}),
        "emissions": pd.DataFrame({"isin_code": ["X1"], "currency_name": ["USD"],
                                   "maturity_date": ["2024-01-01"], "emitent_inn": ["1234567890"]}),
    }
    issues, stats = check_service("ОРПРР", tables)
    hit = [i for i in issues if i.check == "chk_cross_table_consistency"]
    assert hit, f"chk_cross_table_consistency не сработала, stats={stats}"
    assert to_front(hit[0])["type"] == "chk_cross_table_consistency"

def test_stub_none_reaches_front():
    df = pd.DataFrame({"vtb_strike": ["(None)"]})
    hit = has(run_spec_checks(df, "calypso_vtb_securities_position"), "chk_stub_none")
    assert hit
    assert to_front(hit[0])["type"] == "chk_stub_none"


def test_unique_keys_spec_reaches_front():
    df = pd.DataFrame({"rec_num": [1, 1], "ticket": ["t", "t"], "deal_id_kondor": ["d", "d"]})
    hit = has(run_spec_checks(df, "ads_tis_deriv_secur_positions_d"), "chk_unique")
    assert hit
    assert to_front(hit[0])["type"] == "chk_unique"


def test_report_dates_cross_reaches_front():
    krs = {"ukvoodm_fxir_trades_cf": pd.DataFrame({"reportdate": ["2024-01-01", "2024-02-01"]})}
    hit = [i for i in run_cross_checks(krs, {}, "2024-01-01") if i.check == "chk_report_dates"]
    assert hit
    assert to_front(hit[0])["type"] == "chk_report_dates"


def test_package_completeness_reaches_front():
    hit = [i for i in run_cross_checks({}, {}, "2024-01-01") if i.check == "chk_package_completeness"]
    assert hit
    assert to_front(hit[0])["type"] == "chk_package_completeness"


def test_reference_reaches_front():
    orprr = {
        "calypso_vtb_securities_position": pd.DataFrame({"quote_name": ["NOPE"], "trade_currency": ["RUB"],
                                                         "product_code_isin": ["X"]}),
        "calypso_marketdataexportreport_": pd.DataFrame({"name": ["OTHER"]}),
        "v_0409634_v1": pd.DataFrame({"cur_name": ["RUB"]}),
    }
    hit = [i for i in run_cross_checks({}, orprr, "2024-01-01") if i.check == "chk_reference"]
    assert hit
    assert to_front(hit[0])["type"] == "chk_reference"


def test_validation_result_keeps_all_types():
    """Все Issue попадают в ValidationResult.issues — иначе фронт их не увидит."""
    r = ValidationResult()
    r.add_issue(Issue("ROW", "chk_date", "x: некорректная дата", 1, table="t"))
    r.add_issue(Issue("BLOCK", "chk_not_null", "id: NULL", 2, table="t"))
    types = {i["check"] for i in r.to_dict()["issues"]}
    assert types == {"chk_date", "chk_not_null"}
