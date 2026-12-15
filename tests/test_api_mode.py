"""
Детали процесса зависят от режима: в ответе /api/data/incorrect-records поле mode,
а сквозные проверки (cross) отдаются только для режимов cross и full.

Запуск:  python -m pytest tests/test_api_mode.py -v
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
from src.models.validation_result import ValidationResult  # noqa: E402
from src.ui.api import OrchestratorAPI  # noqa: E402


def _body(mode):
    return {
        "batch_ref": "BATCH_API", "report_date": "2024-10-01", "mode": mode,
        "krs_tables": {},
        "orprr_tables": {
            "positions": [{"product_code_isin": "X1", "trade_currency": "RUB",
                           "maturity_date": "2024-01-01", "issuer_attr_inn": "1234567890"}],
            "emissions": [{"isin_code": "X1", "currency_name": "USD",
                           "maturity_date": "2024-01-01", "emitent_inn": "1234567890"}],
        },
    }


@pytest.fixture
def client():
    orch = Orchestrator()
    api = OrchestratorAPI(orch, lineage_repo=None)
    return api.app.test_client(), orch


def _details(client, process_id):
    res = client.get(f"/api/data/incorrect-records?process_id={process_id}")
    assert res.status_code == 200, res.get_data(as_text=True)
    return res.get_json()


@pytest.mark.parametrize("mode", ["tables", "cross", "full"])
def test_details_report_mode(client, mode):
    c, orch = client
    res = c.post("/api/validate/orchestrate", json=_body(mode))
    assert res.status_code == 200, res.get_data(as_text=True)
    d = _details(c, res.get_json()["process_id"])
    assert d["mode"] == mode


def test_tables_mode_has_no_cross_block_content(client):
    c, _ = client
    pid = c.post("/api/validate/orchestrate", json=_body("tables")).get_json()["process_id"]
    d = _details(c, pid)
    assert d["cross"] == [] and d["cross_count"] == 0
    assert all(i["type"] != "chk_cross_table_consistency" for i in d["issues"])


def test_cross_mode_has_consistency_in_details(client):
    c, _ = client
    pid = c.post("/api/validate/orchestrate", json=_body("cross")).get_json()["process_id"]
    d = _details(c, pid)
    assert any(i["type"] == "chk_cross_table_consistency" for i in d["issues"])
    assert d["cross_count"] > 0
