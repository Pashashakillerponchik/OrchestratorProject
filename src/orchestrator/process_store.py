"""
Хранилище процессов и шагов (SQLite, BD/process.db).

Статусы процессов и история шагов сохраняются, поэтому переживают перезапуск сервера.
Схема — в process_schema.sql (таблицы, триггер автообновления статуса, представление v_process_status).
"""
import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

SCHEMA_FILE = Path(__file__).with_name('process_schema.sql')


class ProcessStore:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        conn = sqlite3.connect(self.db_path)
        try:
            conn.executescript(SCHEMA_FILE.read_text(encoding='utf-8'))
            conn.commit()
        finally:
            conn.close()

    def _run(self, sql, params=(), fetch=None):
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=10)
            conn.row_factory = sqlite3.Row
            try:
                cur = conn.execute(sql, params)
                if fetch == 'all':
                    result = cur.fetchall()
                elif fetch == 'one':
                    result = cur.fetchone()
                else:
                    result = None
                conn.commit()
                return result
            finally:
                conn.close()

    def create_run(self, process_id, batch_ref, report_date, status, started_at, mode=None):
        self._run('INSERT OR REPLACE INTO process_run '
                  '(process_id, batch_ref, report_date, mode, status, started_at) VALUES (?, ?, ?, ?, ?, ?)',
                  (process_id, batch_ref, report_date, mode, status, started_at))

    def update_run(self, process_id, **fields):
        if not fields:
            return
        cols = ', '.join(f'{k} = ?' for k in fields)
        self._run(f'UPDATE process_run SET {cols} WHERE process_id = ?', (*fields.values(), process_id))

    def finish_run(self, process_id, status, finished_at, result):
        self._run('UPDATE process_run SET status = ?, finished_at = ?, result_json = ? WHERE process_id = ?',
                  (status, finished_at, json.dumps(result, ensure_ascii=False, default=str), process_id))

    def add_step(self, process_id, step_name, status, details, ts):
        self._run('INSERT INTO process_step (process_id, step_no, step_name, status, details, ts) '
                  'SELECT ?, COALESCE(MAX(step_no), 0) + 1, ?, ?, ?, ? FROM process_step WHERE process_id = ?',
                  (process_id, step_name, status, details, ts, process_id))

    def get_run(self, process_id):
        row = self._run('SELECT * FROM process_run WHERE process_id = ?', (process_id,), 'one')
        if row is None:
            return None
        run = {
            'process_id': row['process_id'], 'batch_ref': row['batch_ref'], 'report_date': row['report_date'],
            'mode': row['mode'] or 'full', 'start_time': row['started_at'], 'end_time': row['finished_at'],
            'steps': [],
        }
        if row['result_json']:
            run.update(json.loads(row['result_json']))
        run['status'] = row['status']
        return run

    def list_runs(self):
        rows = self._run('SELECT process_id, batch_ref, report_date, mode, status, started_at '
                         'FROM process_run ORDER BY started_at', fetch='all')
        return [dict(r) for r in rows]

    def get_steps(self, process_id):
        """Шаги процесса; since_prev_ms — время от предыдущего шага (то есть длительность предыдущего)."""
        rows = self._run('SELECT step_no, step_name, status, details, ts FROM process_step '
                         'WHERE process_id = ? ORDER BY step_no', (process_id,), 'all')
        steps, prev = [], None
        for r in rows:
            ts = datetime.fromisoformat(r['ts'])
            since = None if prev is None else int((ts - prev).total_seconds() * 1000)
            prev = ts
            steps.append({'step_no': r['step_no'], 'step_name': r['step_name'], 'status': r['status'],
                          'details': r['details'], 'ts': r['ts'], 'since_prev_ms': since})
        return steps

    def add_lineage(self, process_id, edges, ts):
        if not edges:
            return
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=10)
            try:
                conn.executemany(
                    'INSERT INTO process_lineage (process_id, edge_type, source, target, check_name, '
                    'rows_in, rows_matched, mismatches, ts) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    [(process_id, e['edge_type'], e['source'], e['target'], e.get('check_name', ''),
                      e.get('rows_in'), e.get('rows_matched'), e.get('mismatches'), ts) for e in edges])
                conn.commit()
            finally:
                conn.close()

    def get_lineage(self, process_id):
        rows = self._run('SELECT edge_type, source, target, check_name, rows_in, rows_matched, mismatches '
                         'FROM process_lineage WHERE process_id = ? ORDER BY lineage_id', (process_id,), 'all')
        return [dict(r) for r in rows]

    def dashboard(self):
        """Агрегаты для дашборда: по статусам, по дням, по шагам с ошибками, средняя длительность."""
        by_status = [dict(r) for r in self._run(
            'SELECT status, COUNT(*) AS processes FROM process_run GROUP BY status ORDER BY processes DESC', fetch='all')]
        by_day = [dict(r) for r in self._run(
            "SELECT substr(started_at, 1, 10) AS day, COUNT(*) AS processes, "
            "SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END) AS completed, "
            "SUM(CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END) AS failed "
            "FROM process_run GROUP BY day ORDER BY day", fetch='all')]
        failed_steps = [dict(r) for r in self._run(
            "SELECT step_name, COUNT(*) AS failures FROM process_step "
            "WHERE status IN ('FAILED', 'ERROR') GROUP BY step_name ORDER BY failures DESC", fetch='all')]
        durations = [dict(r) for r in self._run(
            "SELECT step_name, COUNT(*) AS runs, "
            "ROUND(AVG(dur_ms), 1) AS avg_ms, MAX(dur_ms) AS max_ms FROM ("
            "  SELECT s.step_name, "
            "         (julianday(s.ts) - julianday(p.ts)) * 86400000.0 AS dur_ms "
            "    FROM process_step s "
            "    JOIN process_step p ON p.process_id = s.process_id AND p.step_no = s.step_no - 1"
            ") GROUP BY step_name ORDER BY avg_ms DESC", fetch='all')]
        return {'by_status': by_status, 'by_day': by_day,
                'failed_steps': failed_steps, 'step_durations': durations}
