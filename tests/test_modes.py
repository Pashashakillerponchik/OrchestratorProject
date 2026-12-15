"""
Режимы запуска валидации (параметр mode):
  tables — только проверки отдельных таблиц, без сравнения между таблицами;
  cross  — сквозные проверки (run_cross_checks) и сверка операций между таблицами;
  full   — всё вместе.

Запуск:  python -m pytest tests/test_modes.py -v
"""
import os
import sys
import warnings

import pandas as pd
import pytest

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.orchestrator.orchestrator import Orchestrator  # noqa: E402


def orprr_tables():
    """Позиция и справочник выпусков с расхождением по валюте (RUB ≠ USD) — сверка должна сработать."""
    return {
        "positions": pd.DataFrame({
            "product_code_isin": ["X1"], "trade_currency": ["RUB"],
            "maturity_date": ["2024-01-01"], "issuer_attr_inn": ["1234567890"],
        }),
        "emissions": pd.DataFrame({
            "isin_code": ["X1"], "currency_name": ["USD"],
            "maturity_date": ["2024-01-01"], "emitent_inn": ["1234567890"],
        }),
    }


def run(mode):
    orch = Orchestrator()
    result = orch.process_orchestration_flow(
        krs_tables={}, orprr_tables=orprr_tables(),
        report_date="2024-10-01", batch_ref="BATCH_MODES", mode=mode)
    status = orch.get_process_status(result["process_id"])
    orprr_checks = [i["check"] for i in status["orprr_validation"]["issues"]]
    cross_checks = [i["check"] for i in status.get("cross_service_issues", [])]
    return orprr_checks, cross_checks


def test_tables_mode_has_no_cross_table_consistency():
    orprr_checks, cross_checks = run("tables")
    assert "chk_cross_table_consistency" not in orprr_checks
    assert cross_checks == [], "в режиме tables сквозные проверки выполняться не должны"


def test_cross_mode_runs_cross_table_consistency():
    orprr_checks, cross_checks = run("cross")
    assert "chk_cross_table_consistency" in orprr_checks
    assert "chk_report_dates" in cross_checks, "в режиме cross должны выполняться сквозные проверки"


def test_full_mode_runs_both():
    orprr_checks, cross_checks = run("full")
    assert "chk_cross_table_consistency" in orprr_checks
    assert "chk_report_dates" in cross_checks


def test_unknown_mode_is_rejected():
    orch = Orchestrator()
    with pytest.raises(ValueError):
        orch.process_orchestration_flow(krs_tables={}, orprr_tables={}, mode="bogus")
