"""
SCD2 (as-of), сквозные проверки по ключам таблиц и маршрут API.

Запуск:  python -m pytest tests/test_scd2_keys.py -v
"""
import os
import sys
import warnings

import pandas as pd

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.ui.smart_data_generator import SmartDataGenerator  # noqa: E402
from src.validators.table_runner import run_table_checks  # noqa: E402
from src.validators.cross_checks import run_cross_checks  # noqa: E402

REPORT = "2024-10-01"
SCD2_COLS = ["dealnumber", "startdate", "enddate", "reportdate",
             "odseffective_from_dt", "odseffective_to_dt", "odsdeleted_flg", "odsis_active_flg"]
KRS_SHORT = {
    "cf": "ukvoodm_fxir_trades_cf", "trades": "ukvoodm_fxir_trades_std",
    "grounds": "cbonds_trading_grounds_20261022", "tradings": "cbonds_tradings_202610221706",
    "emission_ratings": "cbonds_emission_ratings_2026102", "emitent_ratings": "cbonds_emitent_ratings_20261022",
    "deriv_positions": "ads_tis_deriv_secur_positions_d", "securities": "ads_tis_securities_portfolio_se",
}


def _gen(table, cols, n=20):
    g = SmartDataGenerator()
    g.reset_pool(REPORT)
    return pd.DataFrame(g.generate_rows(table, cols, n, error_rows=[]))


def test_generated_scd2_rows_pass_as_of_and_open():
    df = _gen("ukvoodm_fxir_trades_cf", SCD2_COLS)
    names = {i.check for i in run_table_checks("ukvoodm_fxir_trades_cf", df, REPORT)}
    assert "chk_scd2_asof" not in names
    assert "chk_scd2_open" not in names


def test_deleted_version_is_detected_as_of():
    df = _gen("ukvoodm_fxir_trades_cf", SCD2_COLS, n=5)
    df.loc[0, "odsdeleted_flg"] = "1"
    names = {i.check for i in run_table_checks("ukvoodm_fxir_trades_cf", df, REPORT)}
    assert "chk_scd2_asof" in names


def _krs_tables(skip=None):
    tables = {}
    for key in KRS_SHORT:
        if key == skip:
            continue
        tables[key] = pd.DataFrame({"reportdate": [REPORT], "id": ["1"]})
    return tables


def test_all_krs_tables_recognized_by_short_keys():
    issues = run_cross_checks(_krs_tables(), {}, REPORT)
    assert not [i for i in issues if i.check == "chk_package_completeness"]


def test_missing_krs_table_is_block_with_physical_name():
    issues = run_cross_checks(_krs_tables(skip="tradings"), {}, REPORT)
    hit = [i for i in issues if i.check == "chk_package_completeness"]
    assert hit and hit[0].severity == "BLOCK"
    assert "cbonds_tradings_202610221706" in hit[0].message


def test_reference_check_not_silently_skipped():
    # есть позиции, нет котировок — проверка ссылки должна дать результат, а не молчать
    orprr = {"positions": pd.DataFrame({"quote_name": ["Q1"], "trade_currency": ["RUB"],
                                        "product_code_isin": ["X1"]})}
    issues = run_cross_checks({}, orprr, REPORT)
    assert any(i.check == "chk_reference" for i in issues)


def test_positions_physical_name_matches_db_schema():
    import sqlite3
    con = sqlite3.connect(os.path.join(ROOT, "BD", "orprr.db"))
    names = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
    con.close()
    assert "calypso_vtb_securities_positions_202610271244" in names


def test_single_api_route_for_incorrect_records():
    from src.orchestrator.orchestrator import Orchestrator
    from src.ui.api import OrchestratorAPI
    api = OrchestratorAPI(Orchestrator(), lineage_repo=None)
    rules = [r for r in api.app.url_map.iter_rules() if r.rule == "/api/data/incorrect-records"]
    assert len(rules) == 1
    assert rules[0].endpoint == "get_incorrect_records"
