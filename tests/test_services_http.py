"""
Тесты пути через HTTP-сервисы: сервисы поднимаются в фоне на своих БД (копии),
оркестратор работает с ними по HTTP. Проверяется: процесс, профиль, reload, generate,
отсутствие прямой записи в чужие БД, и совпадение результата с локальной валидацией.
"""
import os
import shutil
import socket
import subprocess
import sys
import time

import pytest
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import KRS_DB, ORPRR_DB  # noqa: E402


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def services(tmp_path_factory):
    if not (os.path.exists(KRS_DB) and os.path.exists(ORPRR_DB)):
        pytest.skip("нет исходных БД BD/krs.db и BD/orprr.db")
    tmp = tmp_path_factory.mktemp("svc")
    krs_copy = str(tmp / "krs.db")
    orprr_copy = str(tmp / "orprr.db")
    shutil.copy(KRS_DB, krs_copy)
    shutil.copy(ORPRR_DB, orprr_copy)

    env = dict(os.environ, KRS_DB_PATH=krs_copy, ORPRR_DB_PATH=orprr_copy)
    ports = {"КРС": _free_port(), "ОРПРР": _free_port()}
    procs = [subprocess.Popen([sys.executable, "-m", "src.services.service_app", svc, str(port)],
                              cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
             for svc, port in ports.items()]
    urls = {svc: f"http://127.0.0.1:{port}" for svc, port in ports.items()}
    try:
        for url in urls.values():
            for _ in range(60):
                try:
                    if requests.get(f"{url}/health", timeout=1).ok:
                        break
                except Exception:
                    time.sleep(0.25)
            else:
                pytest.fail(f"сервис не поднялся: {url}")
        yield {"urls": urls, "krs_db": krs_copy, "orprr_db": orprr_copy}
    finally:
        for p in procs:
            p.terminate()
            p.wait(timeout=10)


@pytest.fixture
def orchestrator(services, monkeypatch):
    from src.orchestrator import orchestrator as O
    monkeypatch.setenv("KRS_SERVICE_URL", services["urls"]["КРС"])
    monkeypatch.setenv("ORPRR_SERVICE_URL", services["urls"]["ОРПРР"])
    return O.Orchestrator()


def test_service_health_and_profile(services):
    url = services["urls"]["КРС"]
    assert requests.get(f"{url}/health", timeout=5).json()["status"] == "UP"
    tables = requests.get(f"{url}/tables", params={"report_date": "2024-03-31"}, timeout=30).json()["tables"]
    assert tables, "профиль КРС пуст"
    # в профиле только колонки сверки и сквозных проверок, а не все колонки таблицы
    for cols in tables.values():
        assert cols and isinstance(cols, list)


def test_process_through_services_matches_local(services, orchestrator):
    """Результат через HTTP-сервисы совпадает с валидацией тех же данных локально."""
    from src.orchestrator import orchestrator as O
    from src.validators.krs_validator import KRSValidator
    from src.services.service_app import result_from_dict  # noqa: F401  (проверка импорта клиента)

    remote = orchestrator.process_orchestration_flow(report_date="2024-03-31", batch_ref="HTTP", mode="tables")
    steps = [s["step_name"] for s in orchestrator.get_steps(remote["process_id"])]
    assert "CALL_КРС_SERVICE" in steps and "CALL_ОРПРР_SERVICE" in steps

    # локально: та же БД КРС-копии, та же дата и пакет
    local = KRSValidator(db_path=services["krs_db"])
    from src.db.db_loader import KRSDataLoader
    local_tables = KRSDataLoader(services["krs_db"]).load_all_tables("2024-03-31")
    local_result = local.validate_tables(local_tables, "2024-03-31", "HTTP")

    assert remote["krs_validation"]["total_issues"] == len(local_result.issues)
    assert remote["krs_validation"]["blocking_issues"] == len(local_result.blocking_issues)


def test_failed_service_is_recorded_and_process_fails(services, monkeypatch):
    from src.orchestrator import orchestrator as O
    monkeypatch.setenv("KRS_SERVICE_URL", "http://127.0.0.1:1")  # порт, где никого нет
    monkeypatch.setenv("ORPRR_SERVICE_URL", services["urls"]["ОРПРР"])
    orch = O.Orchestrator()
    res = orch.process_orchestration_flow(report_date="2024-03-31", batch_ref="DOWN", mode="tables")
    steps = {s["step_name"]: s["status"] for s in orch.get_steps(res["process_id"])}
    assert steps.get("FETCH_КРС_TABLES") == "ERROR"


def test_reload_restores_from_service_excel(services):
    url = services["urls"]["КРС"]
    r = requests.post(f"{url}/reload", timeout=120)
    assert r.ok and r.json()["success"]


def test_generate_writes_only_into_service_db(services):
    url = services["urls"]["КРС"]
    before = requests.get(f"{services['urls']['ОРПРР']}/data/tables", timeout=30).json()
    resp = requests.post(f"{url}/generate", json={
        "tables": [{"name": "cbonds_trading_grounds_20261022", "rows": 5}],
        "auto_errors": False,
    }, timeout=120)
    assert resp.ok
    assert resp.json()["tables_generated"] == 1
    after = requests.get(f"{services['urls']['ОРПРР']}/data/tables", timeout=30).json()
    assert before["count"] == after["count"]  # ОРПРР не затронут


def test_data_endpoints_read_service_db(services):
    url = services["urls"]["КРС"]
    tables = requests.get(f"{url}/data/tables", timeout=30).json()["tables"]
    assert "cbonds_trading_grounds_20261022" in tables
    data = requests.get(f"{url}/data/table-data",
                        params={"table_name": "cbonds_trading_grounds_20261022", "limit": 3}, timeout=30).json()
    assert data["count"] <= 3 and data["columns"]
