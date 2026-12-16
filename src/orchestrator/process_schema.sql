-- Схема хранилища процессов (BD/process.db). Создаётся при запуске ProcessStore.

CREATE TABLE IF NOT EXISTS process_run (
    process_id   TEXT PRIMARY KEY,          -- сквозной идентификатор процесса (uuid4)
    batch_ref    TEXT,
    report_date  TEXT,
    mode         TEXT,                      -- full | tables | cross
    status       TEXT NOT NULL,             -- STARTED | COMPLETED | FAILED
    started_at   TEXT,
    finished_at  TEXT,
    result_json  TEXT                       -- итог процесса: проверки КРС/ОРПРР, сквозные, сверка
);

CREATE TABLE IF NOT EXISTS process_step (
    step_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id  TEXT NOT NULL,
    step_no     INTEGER NOT NULL,           -- порядковый номер шага внутри процесса
    step_name   TEXT NOT NULL,
    status      TEXT NOT NULL,
    details     TEXT,
    ts          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_process_step ON process_step (process_id, step_no);

-- Data Lineage процесса: откуда взята таблица, где проверена, какие таблицы сверены между собой
CREATE TABLE IF NOT EXISTS process_lineage (
    lineage_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id    TEXT NOT NULL,
    edge_type     TEXT NOT NULL,            -- LOAD (БД -> валидация таблицы) | CROSS_REF (таблица -> таблица)
    source        TEXT NOT NULL,
    target        TEXT NOT NULL,
    check_name    TEXT,                     -- имя правила сверки (для CROSS_REF)
    rows_in       INTEGER,                  -- строк на входе (LOAD)
    rows_matched  INTEGER,                  -- найдено совпадений пар (CROSS_REF)
    mismatches    INTEGER,                  -- расхождений (CROSS_REF)
    ts            TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_process_lineage ON process_lineage (process_id);

-- Автоматическое обновление статуса: шаг с ошибкой переводит процесс в FAILED
CREATE TRIGGER IF NOT EXISTS trg_step_failed
AFTER INSERT ON process_step
WHEN NEW.status IN ('FAILED', 'ERROR')
BEGIN
    UPDATE process_run
       SET status = 'FAILED'
     WHERE process_id = NEW.process_id
       AND status <> 'COMPLETED';
END;

-- Сводка по процессам: количество шагов, ошибки, длительность
CREATE VIEW IF NOT EXISTS v_process_status AS
SELECT r.process_id,
       r.batch_ref,
       r.report_date,
       r.mode,
       r.status,
       COUNT(s.step_id)                                             AS steps_total,
       SUM(CASE WHEN s.status IN ('FAILED', 'ERROR') THEN 1 ELSE 0 END) AS steps_failed,
       MIN(s.ts)                                                    AS first_step_at,
       MAX(s.ts)                                                    AS last_step_at,
       ROUND((julianday(MAX(s.ts)) - julianday(MIN(s.ts))) * 86400.0, 3) AS duration_sec
  FROM process_run r
  LEFT JOIN process_step s ON s.process_id = r.process_id
 GROUP BY r.process_id;
