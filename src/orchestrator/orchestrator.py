"""
Основной оркестратор микросервисов с поддержкой БД
"""
import os
import uuid
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd
import json
import logging
from pathlib import Path

from ..validators.krs_validator import KRSValidator
from ..validators.orprr_validator import ORPRRValidator
from ..models.validation_result import ValidationResult
from ..models.issue import Issue
from ..db.db_loader import KRSDataLoader, ORPRRDataLoader, ServiceRunLogger
from .process_store import ProcessStore
from config import PROCESS_DB


def krs_url():
    return os.environ.get("KRS_SERVICE_URL", "")


def orprr_url():
    return os.environ.get("ORPRR_SERVICE_URL", "")

try:
    from ...logger_config import orchestrator_logger as logger
except:
    logger = logging.getLogger(__name__)

logger.info("Orchestrator module loaded")


class ServiceUnavailableError(RuntimeError):
    """Сервис КРС/ОРПРР недоступен: процесс завершается ошибкой, без подмены локальными данными."""

    def __init__(self, service, detail):
        super().__init__(f"сервис {service} недоступен: {detail}")
        self.service = service


class Orchestrator:
    """Оркестратор для управления микросервисами КРС и ОРПРР"""
    
    def __init__(self, krs_db: Optional[str] = None, orprr_db: Optional[str] = None):
        logger.info(f"  Orchestrator initializing: krs_db={krs_db is not None}, orprr_db={orprr_db is not None}")
        
        # Инициализация валидаторов с подключениями к БД
        self.krs_validator = KRSValidator(db_path=krs_db)
        self.orprr_validator = ORPRRValidator(db_path=orprr_db)
        
        # Логирование сервисных запусков
        self.krs_logger = ServiceRunLogger(krs_db) if krs_db else None
        self.orprr_logger = ServiceRunLogger(orprr_db) if orprr_db else None
        
        # Загрузчики данных
        self.krs_loader = KRSDataLoader(krs_db) if krs_db else None
        self.orprr_loader = ORPRRDataLoader(orprr_db) if orprr_db else None

        # Хранилище процессов и шагов (переживает перезапуск сервера)
        self.store = ProcessStore(PROCESS_DB)
        
        self.process_registry = {}  # {process_id: process_info}
        logger.info(" Orchestrator initialized")
    
    def start_process(self, batch_ref: str, report_date: str) -> str:
        """Начать новый процесс"""
        process_id = str(uuid.uuid4())
        process_info = {
            'process_id': process_id,
            'batch_ref': batch_ref,
            'report_date': report_date,
            'start_time': datetime.now().isoformat(),
            'status': 'STARTED',
            'steps': []
        }
        self.process_registry[process_id] = process_info
        self.store.create_run(process_id, batch_ref, report_date, 'STARTED', process_info['start_time'])
        logger.info(f"[{process_id}] Начат процесс обработки пакета {batch_ref} на дату {report_date}")
        return process_id
    
    def log_step(self, process_id: str, step_name: str, status: str, details: str = ""):
        """Логировать шаг процесса"""
        if process_id in self.process_registry:
            self.process_registry[process_id]['steps'].append({
                'step': step_name,
                'status': status,
                'timestamp': datetime.now().isoformat(),
                'details': details
            })
            logger.info(f"[{process_id}] {step_name}: {status} - {details}")
        self.store.add_step(process_id, step_name, status, details, datetime.now().isoformat())
    
    def _fetch_service_tables(self, service, url, local_loader, report_date, process_id):
        """Колонки профиля у сервиса (по HTTP); без URL — локальный загрузчик (старый режим)."""
        if not url:
            return local_loader(report_date)
        from ..services.service_app import ServiceClient
        try:
            raw = ServiceClient(url).tables(report_date)
        except Exception as e:
            self.log_step(process_id, f"FETCH_{service}_TABLES", "ERROR", f"{url}/tables: {e}")
            logger.error(f"[{process_id}] не удалось получить таблицы у сервиса {service}: {e}")
            raise ServiceUnavailableError(service, f"{url}/tables: {e}") from e
        self.log_step(process_id, f"FETCH_{service}_TABLES", "SUCCESS", f"{url}/tables: {len(raw)} таблиц")
        return {name: pd.DataFrame.from_records(rows) for name, rows in raw.items()}

    def load_krs_from_db(self, report_date: str) -> Dict[str, pd.DataFrame]:
        """Загрузить КРС данные из БД"""
        if not self.krs_loader:
            logger.warning("  КРС БД загрузчик не инициализирован")
            return {}
        
        logger.info(f" Загрузка КРС таблиц на дату {report_date}")
        return self.krs_loader.load_all_tables(report_date)
    
    def load_orprr_from_db(self, report_date: str) -> Dict[str, pd.DataFrame]:
        """Загрузить ОРПРР данные из БД"""
        if not self.orprr_loader:
            logger.warning("  ОРПРР БД загрузчик не инициализирован")
            return {}
        
        logger.info(f" Загрузка ОРПРР таблиц на дату {report_date}")
        tables = self.orprr_loader.load_all_tables(report_date)
        logger.info(f" Загружено ОРПРР таблиц: {len(tables)} - {list(tables.keys())}")
        return tables
    
    def _validate_service(self, service, url, local_validator, tables, report_date, batch_ref, process_id):
        """Валидация через HTTP-сервис (если задан URL) с сквозным process_id; иначе — локально."""
        if not url:
            return local_validator.validate_tables(tables, report_date, batch_ref)
        from ..services.service_app import ServiceClient
        try:
            result = ServiceClient(url).validate(service, report_date, batch_ref, process_id)
        except Exception as e:
            self.log_step(process_id, f"CALL_{service}_SERVICE", "ERROR", f"{url}/validate: {e}")
            logger.error(f"[{process_id}] сервис {service} недоступен: {e}")
            raise ServiceUnavailableError(service, f"{url}/validate: {e}") from e
        self.log_step(process_id, f"CALL_{service}_SERVICE", "SUCCESS", f"{url}/validate")
        return result

    def validate_krs(self, tables: Dict[str, pd.DataFrame], 
                     report_date: str, batch_ref: str = "",
                     process_id: str = "") -> ValidationResult:
        """Валидация КРС"""
        self.log_step(process_id, "VALIDATE_KRS", "RUNNING", "")
        
        result = self._validate_service("КРС", krs_url(), self.krs_validator,
                                        tables, report_date, batch_ref, process_id)
        result.process_id = process_id
        
        status = "SUCCESS" if result.is_valid else "FAILED"
        self.log_step(process_id, "VALIDATE_KRS", status, 
            f"{len(result.issues)} проблем найдено, таблиц валидировано: {len(result.tables_validated)}")
        
        return result
    
    def validate_orprr(self, tables: Dict[str, pd.DataFrame], 
                       report_date: str, batch_ref: str = "",
                       process_id: str = "") -> ValidationResult:
        """Валидация ОРПРР"""
        self.log_step(process_id, "VALIDATE_ORPRR", "RUNNING", "")
        
        result = self._validate_service("ОРПРР", orprr_url(), self.orprr_validator,
                                        tables, report_date, batch_ref, process_id)
        result.process_id = process_id
        
        status = "SUCCESS" if result.is_valid else "FAILED"
        self.log_step(process_id, "VALIDATE_ORPRR", status, 
            f"{len(result.issues)} проблем найдено, таблиц валидировано: {len(result.tables_validated)}")
        
        return result
    
    def cross_service_validation(self, krs_tables: Dict[str, pd.DataFrame],
                                 orprr_tables: Dict[str, pd.DataFrame],
                                 report_date: str,
                                 process_id: str = "") -> List[Issue]:
        """Сквозные проверки между КРС и ОРПРР"""
        self.log_step(process_id, "CROSS_SERVICE_VALIDATION", "RUNNING", "")
        
        issues = []
        
        # Проверка дат
        krs_date_cols = {
            'cf': 'reportdate',
            'trades': 'reportdate'
        }
        orprr_date_cols = {
            'market_data': 'value_date',
            'positions': 'value_date'
        }
        
        
        # Сквозные проверки по спецификации (п.1–11)
        from ..validators.cross_checks import run_cross_checks
        issues.extend(run_cross_checks(krs_tables or {}, orprr_tables or {}, report_date))


        status = "SUCCESS" if not issues else ("FAILED" if any(i.is_blocking() for i in issues) else "SUCCESS")
        self.log_step(process_id, "CROSS_SERVICE_VALIDATION", status, 
            f"{len(issues)} проблем найдено")
        
        return issues
    
    def process_orchestration_flow(self,
                                   krs_tables: Optional[Dict[str, pd.DataFrame]] = None,
                                   orprr_tables: Optional[Dict[str, pd.DataFrame]] = None,
                                   report_date: str = "2024-07-01",
                                   batch_ref: str = "BATCH_001",
                                   mode: str = "full",
                                   process_id: Optional[str] = None,
                                   on_start=None) -> Dict:
        """
        Основной оркестрационный процесс. on_start(process_id) — сразу после старта (асинхронный запуск).
        Любое исключение закрывает процесс статусом FAILED: статус не остаётся STARTED/RUNNING.
        """
        started = {}

        def _remember(pid):
            started['pid'] = pid
            if on_start:
                on_start(pid)

        try:
            return self._run_flow(krs_tables, orprr_tables, report_date, batch_ref, mode,
                                  on_start=_remember, started=started)
        except Exception as e:
            pid = started.get('pid')
            logger.error(f"[{pid}] процесс прерван исключением: {e}", exc_info=True)
            if pid:
                self.mark_failed(pid, str(e))
            raise

    def _run_flow(self, krs_tables, orprr_tables, report_date, batch_ref, mode, on_start=None, started=None):
        """Тело процесса (см. process_orchestration_flow)."""
        
        # 1. Начать процесс
        process_id = self.start_process(batch_ref, report_date)
        if started is not None:
            started['pid'] = process_id
        if on_start:
            on_start(process_id)
        # режимы: full — всё; tables — только проверки таблиц; cross — сквозные и сверка между таблицами
        if mode not in ("full", "tables", "cross"):
            raise ValueError(f"mode должен быть full, tables или cross, передано: {mode}")
        run_tables = mode in ("full", "tables")
        run_cross = mode in ("full", "cross")
        self.store.update_run(process_id, mode=mode, status='RUNNING')
        self.process_registry[process_id]["mode"] = mode
        
        # 2. Загрузить данные (из БД если не предоставлены параметры)
        # Недоступность сервиса — процесс завершается FAILED, без подмены данных.
        try:
            self.log_step(process_id, "LOAD_KRS_DATA", "RUNNING", "")
            if krs_tables is None:
                krs_tables = self._fetch_service_tables("КРС", krs_url(),
                                                        self.load_krs_from_db, report_date, process_id)
            self.log_step(process_id, "LOAD_KRS_DATA", "SUCCESS", f"Загружено таблиц: {len(krs_tables)}")

            self.log_step(process_id, "LOAD_ORPRR_DATA", "RUNNING", "")
            if orprr_tables is None:
                orprr_tables = self._fetch_service_tables("ОРПРР", orprr_url(),
                                                          self.load_orprr_from_db, report_date, process_id)
            self.log_step(process_id, "LOAD_ORPRR_DATA", "SUCCESS", f"Загружено таблиц: {len(orprr_tables)}")
        except ServiceUnavailableError as e:
            return self._finish_failed(process_id, batch_ref, report_date, str(e))
        
        # 3–4. Валидация КРС и ОРПРР (недоступность сервиса — процесс FAILED)
        try:
            krs_result = self.validate_krs(krs_tables if krs_tables else {}, report_date, batch_ref, process_id) if run_tables else ValidationResult()
            orprr_result = self.validate_orprr(orprr_tables if orprr_tables else {}, report_date, batch_ref, process_id) if run_tables else ValidationResult()
        except ServiceUnavailableError as e:
            return self._finish_failed(process_id, batch_ref, report_date, str(e))
        
        # 5. Сквозные проверки
        try:
            cross_issues = self.cross_service_validation(krs_tables if krs_tables else {}, orprr_tables if orprr_tables else {}, report_date, process_id) if run_cross else []
        except Exception as e:
            logger.error(f"Ошибка сквозных проверок: {str(e)}")
            cross_issues = []
        
        # 5b. Перекрёстные проверки: сверка одной операции между таблицами (режимы full и cross)
        if run_cross:
            from ..validators.consistency import check_service
            for svc_name, svc_tables, svc_result in (("КРС", krs_tables, krs_result), ("ОРПРР", orprr_tables, orprr_result)):
                if svc_tables:
                    try:
                        cons_issues, cons_stats = check_service(svc_name, svc_tables)
                        for issue in cons_issues:
                            svc_result.add_issue(issue)
                        svc_result.consistency_stats = cons_stats
                    except Exception as e:
                        logger.error(f"Ошибка сверки {svc_name}: {e}")

        # 5d. Расчётные шаги сервисов (КРС — экспозиция, ОРПРР — рыночный риск), только в режиме full
        calc_results = {}
        if mode == "full":
            calc_results["КРС"] = self._run_calc("КРС", krs_url(), report_date, process_id)
            calc_results["ОРПРР"] = self._run_calc("ОРПРР", orprr_url(), report_date, process_id)
        self.process_registry[process_id]["calc"] = calc_results

        # 5c. Data Lineage процесса (откуда загружены таблицы и что с чем сверено)
        self._record_lineage(process_id, krs_tables, orprr_tables, krs_result, orprr_result)

        # 6. Определить статус
        blocking_issues = (
            krs_result.blocking_issues + 
            orprr_result.blocking_issues + 
            [i for i in cross_issues if i.is_blocking()]
        )
        
        # Статус процесса: FAILED только если есть БЛОКИРУЮЩИЕ ошибки
        # WARNING ошибки не блокируют процесс
        # ИСПРАВЛЕНИЕ: Правильная логика определения статуса
        final_status = "COMPLETED" if not blocking_issues else "FAILED"
        
        self.log_step(process_id, "ORCHESTRATION", final_status, 
            f"Статус: {'SUCCESS' if not blocking_issues else 'FAILED'} (Блокирующих ошибок: {len(blocking_issues)}, Предупреждений: {len(cross_issues) - len([i for i in cross_issues if i.is_blocking()])})")
        
        # 7. Собрать результат
        orchestration_result = {
            'process_id': process_id,
            'batch_ref': batch_ref,
            'report_date': report_date,
            'status': final_status,
            'krs_validation': krs_result.to_dict(),
            'orprr_validation': orprr_result.to_dict(),
            'cross_service_issues': [issue.to_dict() for issue in cross_issues],
            'execution_steps': self.process_registry[process_id]['steps'],
            'summary': {
                'total_issues': (
                    len(krs_result.issues) + 
                    len(orprr_result.issues) + 
                    len(cross_issues)
                ),
                'blocking_issues': len(blocking_issues),
                'krs_tables_validated': len(krs_result.tables_validated),
                'orprr_tables_validated': len(orprr_result.tables_validated),
                'krs_rows_total': sum(krs_result.tables_validated.values()),
                'orprr_rows_total': sum(orprr_result.tables_validated.values()),
            }
        }
        
        self.process_registry[process_id]['status'] = final_status
        self.process_registry[process_id]['end_time'] = datetime.now().isoformat()
        self.process_registry[process_id]['krs_validation'] = krs_result.to_dict()
        self.process_registry[process_id]['orprr_validation'] = orprr_result.to_dict()
        self.process_registry[process_id]['cross_service_issues'] = [issue.to_dict() for issue in cross_issues]
        self.store.finish_run(process_id, self.process_registry[process_id]['status'],
                              datetime.now().isoformat(), self.process_registry[process_id])
        
        return orchestration_result
    
    def _finish_failed(self, process_id: str, batch_ref: str, report_date: str, reason: str) -> Dict:
        """Завершить процесс ошибкой: шаг ORCHESTRATION=FAILED, итог записывается в process_run."""
        self.log_step(process_id, "ORCHESTRATION", "FAILED", f"Статус: FAILED ({reason})")
        result = {
            'process_id': process_id, 'batch_ref': batch_ref, 'report_date': report_date,
            'status': 'FAILED', 'error': reason,
            'krs_validation': {}, 'orprr_validation': {}, 'cross_service_issues': [],
            'execution_steps': self.process_registry[process_id]['steps'],
            'summary': {'total_issues': 0, 'blocking_issues': 1, 'krs_tables_validated': 0,
                        'orprr_tables_validated': 0, 'krs_rows_total': 0, 'orprr_rows_total': 0},
        }
        self.process_registry[process_id]['status'] = 'FAILED'
        self.process_registry[process_id]['end_time'] = datetime.now().isoformat()
        self.process_registry[process_id]['error'] = reason
        self.store.finish_run(process_id, 'FAILED', datetime.now().isoformat(),
                              self.process_registry[process_id])
        return result

    def get_process_status(self, process_id: str) -> Dict:
        """Статус процесса: из памяти, а если сервер перезапускался — из БД"""
        if process_id in self.process_registry:
            return self.process_registry[process_id]
        run = self.store.get_run(process_id)
        if run:
            return run
        return {'not_found': True, 'error': f'Процесс {process_id} не найден'}

    def get_execution_history(self):
        """История процессов: из БД (по времени старта), текущие данные из памяти поверх"""
        history = {}
        for r in self.store.list_runs():
            history[r['process_id']] = {
                'process_id': r['process_id'], 'batch_ref': r['batch_ref'], 'report_date': r['report_date'],
                'mode': r['mode'] or 'full', 'status': r['status'], 'start_time': r['started_at'], 'steps': [],
            }
        history.update(self.process_registry)
        return history

    def _run_calc(self, service, url, report_date, process_id):
        """Расчёт сервиса по HTTP; ошибка фиксируется шагом CALC_<сервис>, процесс не прерывается."""
        if not url:
            self.log_step(process_id, f"CALC_{service}", "ERROR", "адрес сервиса не задан")
            return {"error": "адрес сервиса не задан"}
        from ..services.service_app import ServiceClient
        try:
            result = ServiceClient(url).calc(report_date, process_id)
            self.log_step(process_id, f"CALC_{service}", "SUCCESS", f"{url}/calc")
            return result
        except Exception as e:
            self.log_step(process_id, f"CALC_{service}", "ERROR", f"{url}/calc: {e}")
            return {"error": str(e)}

    def _record_lineage(self, process_id, krs_tables, orprr_tables, krs_result, orprr_result):
        from .lineage_tracker import build_edges
        edges = build_edges(
            {'КРС': krs_tables or {}, 'ОРПРР': orprr_tables or {}},
            {'КРС': getattr(krs_result, 'consistency_stats', []) or [],
             'ОРПРР': getattr(orprr_result, 'consistency_stats', []) or []})
        self.store.add_lineage(process_id, edges, datetime.now().isoformat())

    def get_lineage(self, process_id: str):
        """Data Lineage процесса: рёбра LOAD и CROSS_REF"""
        return self.store.get_lineage(process_id)

    def get_dashboard(self):
        """Агрегаты по процессам и шагам для дашборда"""
        return self.store.dashboard()

    def mark_failed(self, process_id: str, error: str):
        """Закрыть процесс с ошибкой, если фоновый запуск упал до итогового статуса."""
        self.log_step(process_id, "ORCHESTRATION", "FAILED", f"Исключение: {error}")
        if process_id in self.process_registry:
            self.process_registry[process_id]["status"] = "FAILED"
        self.store.finish_run(process_id, "FAILED", datetime.now().isoformat(),
                              self.process_registry.get(process_id, {"error": error}))

    def get_steps(self, process_id: str):
        """Шаги процесса с временем между шагами (из БД)"""
        return self.store.get_steps(process_id)
