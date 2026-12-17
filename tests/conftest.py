"""
Общая настройка тестов: историю процессов пишем во временную БД, а не в боевую BD/process.db.
"""
import os
import tempfile

_tmp_dir = tempfile.mkdtemp(prefix="orch_tests_")
os.environ.setdefault("PROCESS_DB_PATH", os.path.join(_tmp_dir, "process_test.db"))
