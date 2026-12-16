-- ============================================================================
-- Пересчёт статусов бизнес-процессов по шагам (ELT-скрипт над BD/process.db).
-- Запуск: sqlite3 BD/process.db < src/orchestrator/process_status_refresh.sql
-- Идемпотентен: можно запускать сколько угодно раз, например по расписанию.
--
-- Правила статуса:
--   FAILED     — есть шаг со статусом FAILED или ERROR (блокирующая ошибка или сбой вызова сервиса);
--   COMPLETED  — процесс дошёл до шага ORCHESTRATION со статусом COMPLETED;
--   RUNNING    — есть шаги, но итогового ORCHESTRATION ещё нет (процесс не завершён);
--   STARTED    — шагов нет.
-- ============================================================================

BEGIN TRANSACTION;

-- 1. Процессы с ошибкой шага -> FAILED (дублирует триггер trg_step_failed для уже накопленных данных)
UPDATE process_run
   SET status = 'FAILED',
       finished_at = COALESCE(finished_at, (SELECT MAX(ts) FROM process_step s WHERE s.process_id = process_run.process_id))
 WHERE process_id IN (
        SELECT DISTINCT process_id FROM process_step WHERE status IN ('FAILED', 'ERROR'))
   AND status <> 'FAILED';

-- 2. Процессы с итоговым шагом ORCHESTRATION=COMPLETED и без ошибок -> COMPLETED
UPDATE process_run
   SET status = 'COMPLETED',
       finished_at = COALESCE(finished_at, (SELECT MAX(ts) FROM process_step s WHERE s.process_id = process_run.process_id))
 WHERE process_id IN (
        SELECT process_id FROM process_step
         WHERE step_name = 'ORCHESTRATION' AND status = 'COMPLETED')
   AND process_id NOT IN (
        SELECT process_id FROM process_step WHERE status IN ('FAILED', 'ERROR'))
   AND status <> 'COMPLETED';

-- 3. Процессы с шагами, но без итога ORCHESTRATION, которые не падали -> RUNNING
UPDATE process_run
   SET status = 'RUNNING'
 WHERE process_id IN (SELECT process_id FROM process_step)
   AND process_id NOT IN (SELECT process_id FROM process_step WHERE step_name = 'ORCHESTRATION')
   AND process_id NOT IN (SELECT process_id FROM process_step WHERE status IN ('FAILED', 'ERROR'))
   AND status NOT IN ('RUNNING', 'FAILED', 'COMPLETED');

COMMIT;

-- Сводка после пересчёта
SELECT status, COUNT(*) AS processes
  FROM process_run
 GROUP BY status
 ORDER BY processes DESC;
