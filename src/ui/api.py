"""
Чистый REST API с Swagger UI и поддержкой БД
"""
from flask import Flask, jsonify, request, send_file
from flasgger import Swagger
import logging
import os
import sys

import openpyxl
import random
from pathlib import Path

# Добавить родительскую директорию в path для импортов
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config import PROCESS_DB
from .spec_parser import SpecificationParser
from .smart_data_generator import SmartDataGenerator

try:
    from logger_config import api_logger as logger
except:
    logger = logging.getLogger(__name__)

logger.info("API module loaded")


class OrchestratorAPI:
    def __init__(self, orchestrator):
        logger.info(" OrchestratorAPI initializing...")
        self.orchestrator = orchestrator
        
        # Инициализировать генератор данных
        try:
            self.spec_parser = SpecificationParser()
            self.data_generator = SmartDataGenerator(spec_parser=self.spec_parser)
            logger.info(' Specification parser and data generator initialized')
        except Exception as e:
            logger.warning(f' Could not initialize spec parser: {e}. Using default generator.')
            self.spec_parser = None
            self.data_generator = SmartDataGenerator()
        
        self.app = Flask(__name__)
        self.app.config['JSON_AS_ASCII'] = False
        
        # Swagger config
        swagger_template = {
            "swagger": "2.0",
            "info": {
                "title": "Orchestrator API",
                "description": "REST API для оркестрации микросервисов КРС и ОРПРР. Поддерживает загрузку данных из БД или JSON",
                "version": "1.0.0"
            },
            "host": "localhost:5000",
            "basePath": "/api",
            "schemes": ["http"],
            "definitions": {
                "OrchestrateRequest": {
                    "type": "object",
                    "required": ["batch_ref", "report_date"],
                    "properties": {
                        "batch_ref": {
                            "type": "string",
                            "example": "BATCH_2024_01_30_001",
                            "description": "Идентификатор партии"
                        },
                        "report_date": {
                            "type": "string",
                            "example": "2024-07-01",
                            "description": "Дата отчёта (YYYY-MM-DD)"
                        },
                        "krs_tables": {
                            "type": "object",
                            "description": "Таблицы КРС (опционально - если None, загружаются из БД)",
                            "additionalProperties": {"type": "array"}
                        },
                        "orprr_tables": {
                            "type": "object",
                            "description": "Таблицы ОРПРР (опционально - если None, загружаются из БД)",
                            "additionalProperties": {"type": "array"}
                        }
                    }
                },
                "OrchestrateResponse": {
                    "type": "object",
                    "properties": {
                        "process_id": {"type": "string"},
                        "status": {"type": "string"},
                        "batch_ref": {"type": "string"},
                        "report_date": {"type": "string"},
                        "krs_validation": {"type": "object"},
                        "orprr_validation": {"type": "object"},
                        "summary": {"type": "object"}
                    }
                }
            }
        }
        
        self.swagger = Swagger(self.app, template=swagger_template)
        self.setup_routes()
        
    def setup_routes(self):
        """Маршруты API"""
        
        STATIC_DIR = os.path.join(os.path.dirname(__file__), 'static')

        @self.app.route('/', methods=['GET'])
        def home():
            """Главная страница: React-интерфейс (сборка в src/ui/static)."""
            index_path = os.path.join(STATIC_DIR, 'index.html')
            if os.path.exists(index_path):
                with open(index_path, 'r', encoding='utf-8') as f:
                    return f.read()
            logger.warning("  static/index.html not found — выполните сборку фронтенда (npm run build)")
            return jsonify({'error': 'Фронтенд не собран: выполните npm run build в src/ui/frontend'}), 404

        @self.app.route('/dashboard', methods=['GET'])
        def dashboard_page():
            """Дашборд — тот же React-интерфейс."""
            return home()

        @self.app.route('/assets/<path:filename>', methods=['GET'])
        def frontend_assets(filename):
            """Статика собранного фронтенда (JS/CSS)."""
            from flask import send_from_directory
            return send_from_directory(os.path.join(STATIC_DIR, 'assets'), filename)

        @self.app.route('/api/health', methods=['GET'])
        def db_status():
            """Статус подключения к БД"""
            logger.debug("GET /api/db/status")
            KRS_SERVICE_URL = os.environ.get("KRS_SERVICE_URL", "")
            ORPRR_SERVICE_URL = os.environ.get("ORPRR_SERVICE_URL", "")
            from src.services.service_app import ServiceClient

            def probe(name, url):
                if not url:
                    return {'url': '', 'available': False, 'error': 'URL не задан (переменная окружения)'}
                try:
                    import requests
                    r = requests.get(f"{url.rstrip('/')}/health", timeout=3)
                    r.raise_for_status()
                    return {'url': url, 'available': True, 'status': r.json().get('status', 'UP')}
                except Exception as e:
                    return {'url': url, 'available': False, 'error': str(e)}

            krs = probe('КРС', KRS_SERVICE_URL)
            orprr = probe('ОРПРР', ORPRR_SERVICE_URL)
            logger.info(f"Services: КРС={krs.get('available')}, ОРПРР={orprr.get('available')}")
            return jsonify({
                'krs_service': krs,
                'orprr_service': orprr,
                'process_db': {'path': str(PROCESS_DB), 'available': PROCESS_DB.exists()},
                'mode': 'SERVICES' if (krs['available'] and orprr['available']) else 'DEGRADED',
            })
        
        @self.app.route('/api/validate/orchestrate', methods=['POST'])
        def orchestrate():
            """Запустить оркестрацию валидации"""
            logger.info("POST /api/validate/orchestrate - Starting orchestration")
            try:
                data = request.json or {}
                batch_ref = data.get('batch_ref', 'BATCH_001')
                report_date = data.get('report_date', '2024-07-01')
                
                mode = data.get('mode', 'full')
                if mode not in ('full', 'tables', 'cross'):
                    return jsonify({'error': f"mode должен быть full, tables или cross, передано: {mode}"}), 400
                logger.debug(f"  Orchestration request: batch={batch_ref}, date={report_date}")

                # Процесс выполняется в фоне; шаги появляются в БД по мере выполнения,
                # интерфейс опрашивает /api/processes/<id>/steps и статус процесса.
                if 'krs_tables' not in data or 'orprr_tables' not in data:
                    import threading
                    pid_holder = {}
                    started = threading.Event()

                    def _background():
                        try:
                            res = self.orchestrator.process_orchestration_flow(
                                krs_tables=None, orprr_tables=None, report_date=report_date,
                                batch_ref=batch_ref, mode=mode, process_id=None,
                                on_start=lambda pid: (pid_holder.update(pid=pid), started.set()))
                            logger.info(f" Orchestration completed: status={res['status']}")
                        except Exception as e:
                            logger.error(f" Background orchestration error: {e}", exc_info=True)
                            if 'pid' in pid_holder:
                                self.orchestrator.mark_failed(pid_holder['pid'], str(e))
                            started.set()

                    threading.Thread(target=_background, daemon=True).start()
                    started.wait(timeout=10)
                    pid = pid_holder.get('pid')
                    if not pid:
                        return jsonify({'error': 'process did not start'}), 500
                    return jsonify({'process_id': pid, 'status': 'RUNNING', 'mode': mode}), 202

                # Если переданы таблицы - используем их (синхронно, как раньше)
                if 'krs_tables' in data and 'orprr_tables' in data:
                    logger.info("  Using provided tables from request")
                    from pandas import DataFrame
                    krs_tables = {}
                    orprr_tables = {}
                    
                    for table_name, records in data.get('krs_tables', {}).items():
                        if isinstance(records, list):
                            krs_tables[table_name] = DataFrame(records)
                            logger.debug(f"    KRS table: {table_name} - {len(records)} rows")
                    
                    for table_name, records in data.get('orprr_tables', {}).items():
                        if isinstance(records, list):
                            orprr_tables[table_name] = DataFrame(records)
                            logger.debug(f"    ORPRR table: {table_name} - {len(records)} rows")
                    
                    result = self.orchestrator.process_orchestration_flow(
                        krs_tables, orprr_tables, report_date, batch_ref, mode=mode
                    )
                else:
                    # Загружаем из БД
                    logger.info("  Loading tables from database")
                    result = self.orchestrator.process_orchestration_flow(
                        krs_tables=None,
                        orprr_tables=None,
                        report_date=report_date,
                        batch_ref=batch_ref,
                        mode=mode
                    )
                
                logger.info(f" Orchestration completed: status={result['status']}, total_issues={result['summary']['total_issues']}")
                return jsonify(result), 200
            except Exception as e:
                logger.error(f" Orchestration error: {str(e)}", exc_info=True)
                return jsonify({'error': str(e)}), 500
        
        def _service_client(service):
            """HTTP-клиент сервиса по имени: КРС или ОРПРР (ORPRR/KRS из старого интерфейса тоже принимаются)."""
            from src.services.service_app import ServiceClient
            name = {'KRS': 'КРС', 'ORPRR': 'ОРПРР'}.get(service, service)
            url = os.environ.get('KRS_SERVICE_URL' if name == 'КРС' else 'ORPRR_SERVICE_URL', '') if name in ('КРС', 'ОРПРР') else ''
            if not url:
                raise ValueError(f"адрес сервиса {name} не задан (KRS_SERVICE_URL / ORPRR_SERVICE_URL)")
            return ServiceClient(url), name

        @self.app.route('/api/data/reset', methods=['POST'])
        def reset_data():
            """Сбросить данные сервисов на исходные из их Excel (каждый сервис — свою БД)"""
            logger.info("POST /api/data/reset - сброс сервисов из Excel")
            results = {}
            for service in ('KRS', 'ORPRR'):
                try:
                    client, name = _service_client(service)
                    ok = client.reload()
                    results[service.lower()] = {'success': ok} if ok else {'success': False, 'error': 'reload failed'}
                except Exception as e:
                    results[service.lower()] = {'success': False, 'error': str(e)}
            status = 200 if all(r.get('success') for r in results.values()) else 503
            return jsonify(results), status

        @self.app.route('/api/data/generate', methods=['POST'])
        @self.app.route('/api/data/generate-with-errors', methods=['POST'])
        def generate_data():
            """Генерация тестовых данных — в БД соответствующего сервиса"""
            data = request.json or {}
            service = data.get('service', 'KRS')
            if not data.get('tables'):
                return jsonify({'error': 'tables configuration required'}), 400
            try:
                client, name = _service_client(service)
                return jsonify(client.generate({
                    'report_date': data.get('report_date'),
                    'tables': data.get('tables', []),
                    'auto_errors': data.get('auto_errors', False),
                    'all_errors': bool(data.get('all_errors', False)),
                }))
            except Exception as e:
                logger.error(f"Generate data error: {e}")
                return jsonify({'error': str(e)}), 503

        @self.app.route('/api/data/table-data', methods=['GET'])
        def get_table_data():
            """Данные таблицы — из сервиса-владельца"""
            service = request.args.get('service', 'KRS')
            table_name = request.args.get('table_name')
            limit = request.args.get('limit', 1000, type=int)
            if not table_name:
                return jsonify({'error': 'table_name required'}), 400
            try:
                client, name = _service_client(service)
                return jsonify(client.table_data(table_name, limit))
            except Exception as e:
                return jsonify({'error': str(e)}), 503

        @self.app.route('/api/data/tables', methods=['GET'])
        def get_tables():
            """Таблицы сервиса — из его БД"""
            service = request.args.get('service', 'KRS')
            try:
                client, name = _service_client(service)
                body = client.list_tables()
                return jsonify({'service': service, 'tables': body['tables'], 'count': body['count']})
            except Exception as e:
                return jsonify({'service': service, 'tables': [], 'count': 0,
                                'error': f"сервис {service} недоступен: {e}"}), 503

        @self.app.route('/api/data/incorrect-records', methods=['GET'])
        @self.app.route('/api/data/incorrect', methods=['GET'])
        def get_incorrect_records():
            """Получить ошибки из последнего процесса"""
            logger.debug("GET /api/data/incorrect-records")
            try:
                process_id = request.args.get('process_id')
                service_filter = request.args.get('service', 'ALL')
                limit = request.args.get('limit', 100, type=int)
                
                if not process_id:
                    history = self.orchestrator.get_execution_history()
                    if history:
                        process_id = list(history.keys())[-1]
                        logger.debug(f"  Using latest process: {process_id}")
                    else:
                        logger.warning("  No processes found")
                        return jsonify({'error': 'Нет процессов'}), 404
                
                process = self.orchestrator.get_process_status(process_id)
                if process.get('not_found'):
                    return jsonify({'error': 'Процесс не найден'}), 404
                if 'krs_validation' not in process and 'orprr_validation' not in process:
                    # процесс есть, но не дошёл до валидации (например, сервис недоступен): это состояние, не ошибка
                    steps = self.orchestrator.get_steps(process_id)
                    failed = [s for s in steps if s['status'] in ('ERROR', 'FAILED')]
                    return jsonify({
                        'process_id': process_id,
                        'status': process.get('status'),
                        'incorrect': [],
                        'message': (failed[-1]['details'] if failed else 'процесс ещё не дошёл до проверок'),
                        'steps': steps,
                    }), 200
                
                incorrect_data = []
                
                # КРС некорректные данные
                if service_filter in ['KRS', 'ALL']:
                    krs_issues = process.get('krs_validation', {}).get('issues', [])
                    logger.debug(f"  KRS issues: {len(krs_issues)}")
                    for issue in krs_issues:
                        incorrect_data.append({
                            'service': 'KRS',
                            'type': issue.get('type', 'UNKNOWN'),
                            'severity': issue.get('severity', 'WARNING'),
                            'table': issue.get('table', 'UNKNOWN'),
                            'column': issue.get('column', 'UNKNOWN'),
                            'row_id': issue.get('row'),
                            'message': issue.get('message', ''),
                            'value': issue.get('value')
                        })
                
                # ОРПРР некорректные данные
                if service_filter in ['ORPRR', 'ALL']:
                    orprr_issues = process.get('orprr_validation', {}).get('issues', [])
                    logger.debug(f"  ORPRR issues: {len(orprr_issues)}")
                    for issue in orprr_issues:
                        incorrect_data.append({
                            'service': 'ORPRR',
                            'type': issue.get('type', 'UNKNOWN'),
                            'severity': issue.get('severity', 'WARNING'),
                            'table': issue.get('table', 'UNKNOWN'),
                            'column': issue.get('column', 'UNKNOWN'),
                            'row_id': issue.get('row'),
                            'message': issue.get('message', ''),
                            'value': issue.get('value')
                        })
                
                # Лимит на каждый сервис отдельно, иначе KRS заполняет весь лимит и ORPRR теряется
                krs_part = [i for i in incorrect_data if i['service'] == 'KRS'][:limit]
                orprr_part = [i for i in incorrect_data if i['service'] == 'ORPRR'][:limit]
                incorrect_data = krs_part + orprr_part
                
                logger.info(f"  Returned {len(incorrect_data)} incorrect records")
                
                cross = process.get('cross_service_issues', []) or []
                cross_blocking_n = len([c for c in cross if c.get('severity') == 'BLOCK'])
                return jsonify({
                    'process_id': process_id,
                    'mode': process.get('mode', 'full'),
                    'cross': cross,
                    'cross_count': len(cross),
                    'cross_blocking': cross_blocking_n,
                    'total_issues': len(incorrect_data),
                    'krs_count': len([i for i in incorrect_data if i['service'] == 'KRS']),
                    'orprr_count': len([i for i in incorrect_data if i['service'] == 'ORPRR']),
                    'issues': incorrect_data
                })
            except Exception as e:
                logger.error(f" Get incorrect data error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/processes/<process_id>/steps', methods=['GET'])
        def get_process_steps(process_id):
            """Шаги процесса (по сквозному process_id)"""
            return jsonify({'process_id': process_id, 'steps': self.orchestrator.get_steps(process_id)})

        @self.app.route('/api/processes/<process_id>/lineage', methods=['GET'])
        def get_process_lineage(process_id):
            """Data Lineage процесса (по сквозному process_id)"""
            return jsonify({'process_id': process_id, 'edges': self.orchestrator.get_lineage(process_id)})

        @self.app.route('/api/consistency', methods=['GET'])
        def get_consistency():
            """Сверка одной операции между таблицами внутри сервиса (последний или указанный процесс)"""
            try:
                history = self.orchestrator.get_execution_history()
                process_id = request.args.get('process_id')
                if not process_id:
                    if not history:
                        return jsonify({'error': 'Нет процессов'}), 404
                    process_id = list(history.keys())[-1]
                process = self.orchestrator.get_process_status(process_id)
                if process.get('not_found'):
                    return jsonify({'error': 'Процесс не найден'}), 404
                services = []
                for name, key in (('КРС', 'krs_validation'), ('ОРПРР', 'orprr_validation')):
                    v = process.get(key) or {}
                    issues = [i for i in v.get('issues', []) if i.get('check') == 'chk_cross_table_consistency']
                    services.append({'service': name, 'stats': v.get('consistency_stats', []), 'issues': issues})
                # сверка выполнена, если хотя бы у одного сервиса есть её статистика
                performed = any(s['stats'] for s in services)
                reason = None
                if not performed:
                    failed = [st for st in self.orchestrator.get_steps(process_id)
                              if st['status'] in ('ERROR', 'FAILED')]
                    reason = (failed[-1]['details'] if failed
                              else 'сверка не выполнялась (процесс не дошёл до этого шага)')
                return jsonify({
                    'process_id': process_id,
                    'batch_ref': process.get('batch_ref'),
                    'report_date': process.get('report_date'),
                    'status': process.get('status'),
                    'performed': performed,
                    'reason': reason,
                    'total_errors': sum(len(s['issues']) for s in services),
                    'services': services
                })
            except Exception as e:
                logger.error(f" Consistency error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500

        @self.app.route('/api/data/processes', methods=['GET'])
        @self.app.route('/api/processes', methods=['GET'])
        def list_processes():
            """Список процессов"""
            logger.debug("GET /api/data/processes (or /api/processes)")
            try:
                limit = request.args.get('limit', 50, type=int)
                history = self.orchestrator.get_execution_history()
                processes = list(history.values())[-limit:]
                
                logger.debug(f"  Listed {len(processes)} processes (total: {len(history)})")
                return jsonify({
                    'total': len(history),
                    'count': len(processes),
                    'processes': processes
                })
            except Exception as e:
                logger.error(f" List processes error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500

        @self.app.route('/api/dashboard/summary', methods=['GET'])
        def dashboard_summary():
            """Статистика дашборда"""
            logger.debug("GET /api/dashboard/summary")
            try:
                history = self.orchestrator.get_execution_history()
                total = len(history)
                success = sum(1 for p in history.values() if p.get('status') == 'COMPLETED')
                
                logger.debug(f"  Dashboard summary: total={total}, success={success}")
                
                summary = {
                    'total_processes': total,
                    'successful': success,
                    'failed': total - success,
                    'success_rate': (success / total * 100) if total > 0 else 0
                }
                summary.update(self.orchestrator.get_dashboard())
                return jsonify(summary)
            except Exception as e:
                logger.error(f" Dashboard summary error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500

    def run(self, host='0.0.0.0', port=5000, debug=False):
        logger.info(f" Starting Flask server on {host}:{port}, debug={debug}")
        # баннер Flask содержит предупреждение о dev-сервере — не выводим
        import flask.cli
        flask.cli.show_server_banner = lambda *args, **kwargs: None
        logging.getLogger('werkzeug').setLevel(logging.ERROR)
        # threaded: каждый запрос в своём потоке, иначе долгий запрос блокирует весь интерфейс
        self.app.run(host=host, port=port, debug=debug, threaded=True)


if __name__ == '__main__':
    from src.orchestrator.orchestrator import Orchestrator

    api = OrchestratorAPI(Orchestrator())
    api.run(debug=True)
