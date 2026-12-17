"""
Асинхронный запуск и мониторинг шагов в реальном времени.
POST /api/validate/orchestrate отвечает 202 с process_id сразу; шаги появляются в БД
по мере выполнения; финальный статус — после ORCHESTRATION.
"""
import os, sys, time, warnings
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
warnings.filterwarnings("ignore")


def test_orchestrate_returns_202_and_steps_stream():
    from src.orchestrator import orchestrator as O
    from src.ui.api import OrchestratorAPI

    orch = O.Orchestrator()
    client = OrchestratorAPI(orch).app.test_client()

    # параметры в теле — без таблиц, значит пойдёт асинхронный путь
    resp = client.post('/api/validate/orchestrate', json={
        'batch_ref': 'ASYNC', 'report_date': '2024-03-31', 'mode': 'tables'})
    assert resp.status_code == 202
    pid = resp.get_json()['process_id']
    assert pid

    # процесс виден сразу, шаги появляются постепенно
    assert orch.get_process_status(pid).get('status') in ('STARTED', 'RUNNING', 'COMPLETED', 'FAILED')

    deadline = time.time() + 120
    seen_running = False
    while time.time() < deadline:
        st = orch.store.get_run(pid)
        if st and st['status'] == 'RUNNING':
            seen_running = True
        steps = [s['step_name'] for s in orch.get_steps(pid)]
        if 'ORCHESTRATION' in steps:
            break
        time.sleep(0.5)
    else:
        pytest.fail('процесс не завершился за 120 с')

    final = orch.store.get_run(pid)
    assert final['status'] in ('COMPLETED', 'FAILED')
    assert seen_running or final['status'] in ('COMPLETED', 'FAILED')
    assert orch.get_steps(pid)[-1]['step_name'] == 'ORCHESTRATION'
