"""
Чистый REST API с Swagger UI и поддержкой БД
"""
from flask import Flask, jsonify, request, send_file
from flasgger import Swagger
import logging
import os
import sys
import sqlite3
import openpyxl
import random
from pathlib import Path

# Добавить родительскую директорию в path для импортов
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config import KRS_DB, ORPRR_DB
from .spec_parser import SpecificationParser
from .smart_data_generator import SmartDataGenerator

try:
    from logger_config import api_logger as logger
except:
    logger = logging.getLogger(__name__)

logger.info("API module loaded")


class OrchestratorAPI:
    def __init__(self, orchestrator, lineage_repo):
        logger.info(" OrchestratorAPI initializing...")
        self.orchestrator = orchestrator
        self.lineage_repo = lineage_repo
        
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
        
        # Дополнительный маршрут для некорректных записей
        @self.app.route('/api/data/incorrect-records', methods=['GET'])
        def get_incorrect_records_alt():
            """Получить ошибки - альтернативный маршрут"""
            logger.debug("GET /api/data/incorrect-records (alt)")
            try:
                process_id = request.args.get('process_id')
                service_filter = request.args.get('service', 'ALL')
                limit = request.args.get('limit', 100, type=int)
                
                if not process_id:
                    history = self.orchestrator.get_execution_history()
                    if history:
                        process_id = list(history.keys())[-1]
                    else:
                        return jsonify({'error': 'Нет процессов'}), 404
                
                process = self.orchestrator.get_process_status(process_id)
                if 'error' in process:
                    return jsonify({'error': 'Процесс не найден'}), 404
                
                incorrect_data = []
                
                if service_filter in ['KRS', 'ALL']:
                    krs_issues = process.get('krs_validation', {}).get('issues', [])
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
                
                if service_filter in ['ORPRR', 'ALL']:
                    orprr_issues = process.get('orprr_validation', {}).get('issues', [])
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
                
                return jsonify({
                    'process_id': process_id,
                    'total_issues': len(incorrect_data),
                    'krs_count': len([i for i in incorrect_data if i['service'] == 'KRS']),
                    'orprr_count': len([i for i in incorrect_data if i['service'] == 'ORPRR']),
                    'issues': incorrect_data
                })
            except Exception as e:
                logger.error(f"Incorrect records error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500
        
        logger.info(" OrchestratorAPI initialized with all routes")
    
    def _load_excel_to_db(self, excel_file, db_file):
        """Загрузить Excel файл в БД"""
        try:
            # Маппинг обрезанных названий листов на правильные имена таблиц
            sheet_name_mapping = {
                # ОРПРР таблицы
                'calypso_vtb_securities_position': 'calypso_vtb_securities_positions_202610271244',
                'calypso_mrm_qrm_pao_check_livet': 'calypso_mrm_qrm_pao_check_livetrades_202610271058',
                'calypso_pao_mortage_amortizatio': 'calypso_pao_mortage_amortization',
                # КРС и другие имеют полные имена в Excel
            }
            
            # Таблицы которые нужно удалить (обрезанные дубликаты)
            truncated_tables = set(sheet_name_mapping.keys())
            
            wb = openpyxl.load_workbook(excel_file, data_only=True)
            conn = sqlite3.connect(db_file)
            cursor = conn.cursor()
            
            # Сначала удалить все обрезанные таблицы
            for table_name in truncated_tables:
                cursor.execute(f"DROP TABLE IF EXISTS [{table_name}]")
                logger.debug(f"    Dropped truncated table: {table_name}")
            
            tables_loaded = 0
            seen_tables = set()  # Отслеживать уже загруженные таблицы
            
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                
                # Получить правильное имя таблицы (если обрезано)
                table_name = sheet_name_mapping.get(sheet_name, sheet_name)
                
                # Пропустить дубликаты
                if table_name in seen_tables:
                    logger.debug(f"    Skipping duplicate {sheet_name} -> {table_name}")
                    continue
                seen_tables.add(table_name)
                
                # Получить заголовки
                headers = []
                for cell in ws[1]:
                    if cell.value:
                        headers.append(str(cell.value).strip())
                
                if not headers:
                    continue
                
                # Собрать данные
                rows_data = []
                for row in ws.iter_rows(min_row=2, values_only=True):
                    if any(cell is not None for cell in row):
                        rows_data.append(row)
                
                if not rows_data:
                    continue
                
                # Пересоздать таблицу
                cursor.execute(f"DROP TABLE IF EXISTS [{table_name}]")
                col_defs = ', '.join([f'[{h}] TEXT' for h in headers])
                cursor.execute(f"CREATE TABLE [{table_name}] ({col_defs})")
                
                # Вставить данные
                placeholders = ', '.join(['?' for _ in headers])
                insert_sql = f"INSERT INTO [{table_name}] ({', '.join([f'[{h}]' for h in headers])}) VALUES ({placeholders})"
                
                for row in rows_data:
                    padded_row = list(row) + [None] * (len(headers) - len(row))
                    padded_row = [str(v) if v is not None else None for v in padded_row[:len(headers)]]
                    cursor.execute(insert_sql, padded_row)
                
                logger.debug(f"    {table_name}: {len(rows_data)} rows")
                tables_loaded += 1
            
            conn.commit()
            conn.close()
            
            return tables_loaded
            
        except Exception as e:
            logger.error(f"  Error loading {excel_file}: {e}")
            raise
    
    def setup_routes(self):
        """Маршруты API"""
        
        @self.app.route('/', methods=['GET'])
        def home():
            """Главная страница с дашбордом"""
            logger.debug("GET / - Loading home page")
            dashboard_path = os.path.join(os.path.dirname(__file__), 'dashboard.html')
            if os.path.exists(dashboard_path):
                try:
                    with open(dashboard_path, 'r', encoding='utf-8') as f:
                        logger.debug(" dashboard.html loaded successfully")
                        return f.read()
                except Exception as e:
                    logger.error(f" Error reading dashboard.html: {e}")
            
            # Fallback HTML
            logger.warning("  dashboard.html not found, using fallback HTML")
            return """
                <!DOCTYPE html>
                <html>
                <head>
                    <title>Orchestrator Dashboard</title>
                    <style>
                        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0; 
                               background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; 
                               display: flex; justify-content: center; align-items: center; }
                        .container { background: white; padding: 50px; border-radius: 10px; text-align: center; 
                                   box-shadow: 0 10px 40px rgba(0,0,0,0.2); }
                        h1 { color: #667eea; margin: 0; }
                        p { color: #666; margin: 10px 0; }
                        a { display: inline-block; margin-top: 20px; padding: 15px 30px; 
                           background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                           color: white; text-decoration: none; border-radius: 5px; font-weight: bold; }
                        a:hover { transform: translateY(-2px); }
                    </style>
                </head>
                <body>
                    <div class="container">
                        <h1> Orchestrator API</h1>
                        <p>REST API для оркестрации микросервисов КРС и ОРПРР</p>
                        <a href="/apidocs">📖 API Documentation →</a>
                    </div>
                </body>
                </html>
                """
        
        @self.app.route('/dashboard', methods=['GET'])
        def dashboard_page():
            """Дашборд с визуализацией"""
            logger.debug("GET /dashboard - Loading dashboard")
            dashboard_path = os.path.join(os.path.dirname(__file__), 'dashboard.html')
            if os.path.exists(dashboard_path):
                try:
                    with open(dashboard_path, 'r', encoding='utf-8') as f:
                        logger.info(" Dashboard loaded successfully")
                        return f.read()
                except Exception as e:
                    logger.error(f" Error reading dashboard.html: {e}", exc_info=True)
                    return jsonify({'error': f'Ошибка загрузки дашборда: {str(e)}'}), 500
            else:
                logger.error(f" dashboard.html not found at: {dashboard_path}")
                return jsonify({'error': f'dashboard.html не найден по пути: {dashboard_path}'}), 404
        
        @self.app.route('/api/health', methods=['GET'])
        def db_status():
            """Статус подключения к БД"""
            logger.debug("GET /api/db/status")
            krs_exists = KRS_DB.exists()
            orprr_exists = ORPRR_DB.exists()
            
            logger.info(f"DB Status: KRS={krs_exists}, ORPRR={orprr_exists}")
            
            return jsonify({
                'krs_db': {'path': str(KRS_DB), 'available': krs_exists},
                'orprr_db': {'path': str(ORPRR_DB), 'available': orprr_exists},
                'mode': 'DATABASE' if (krs_exists and orprr_exists) else 'SAMPLE_DATA'
            })
        
        @self.app.route('/api/validate/orchestrate', methods=['POST'])
        def orchestrate():
            """Запустить оркестрацию валидации"""
            logger.info("POST /api/validate/orchestrate - Starting orchestration")
            try:
                data = request.json or {}
                batch_ref = data.get('batch_ref', 'BATCH_001')
                report_date = data.get('report_date', '2024-07-01')
                
                logger.debug(f"  Orchestration request: batch={batch_ref}, date={report_date}")
                
                # Если переданы таблицы - используем их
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
                        krs_tables, orprr_tables, report_date, batch_ref
                    )
                else:
                    # Загружаем из БД
                    logger.info("  Loading tables from database")
                    result = self.orchestrator.process_orchestration_flow(
                        krs_tables=None,
                        orprr_tables=None,
                        report_date=report_date,
                        batch_ref=batch_ref
                    )
                
                logger.info(f" Orchestration completed: status={result['status']}, total_issues={result['summary']['total_issues']}")
                return jsonify(result), 200
            except Exception as e:
                logger.error(f" Orchestration error: {str(e)}", exc_info=True)
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/data/reset', methods=['POST'])
        def reset_data():
            """Сбросить данные на исходные из Excel"""
            logger.info("POST /api/data/reset - Resetting data to original")
            try:
                # Excel file paths
                excel_krs = Path('data/КРС.xlsx')
                excel_orprr = Path('data/ОРПРР.xlsx')
                
                results = {}
                
                # Reset KRS
                if excel_krs.exists():
                    logger.info("  Loading KRS data from Excel...")
                    krs_count = self._load_excel_to_db(str(excel_krs), str(KRS_DB))
                    results['krs'] = {'success': True, 'tables_loaded': krs_count}
                    logger.info(f"   KRS reset: {krs_count} tables")
                else:
                    logger.warning(f"  KRS Excel not found: {excel_krs}")
                    results['krs'] = {'success': False, 'error': 'Excel file not found'}
                
                # Reset ORPRR
                if excel_orprr.exists():
                    logger.info("  Loading ORPRR data from Excel...")
                    orprr_count = self._load_excel_to_db(str(excel_orprr), str(ORPRR_DB))
                    results['orprr'] = {'success': True, 'tables_loaded': orprr_count}
                    logger.info(f"   ORPRR reset: {orprr_count} tables")
                else:
                    logger.warning(f"  ORPRR Excel not found: {excel_orprr}")
                    results['orprr'] = {'success': False, 'error': 'Excel file not found'}
                
                logger.info(" Data reset completed")
                
                return jsonify({
                    'success': True,
                    'message': 'Data reset to original from Excel files',
                    'results': results
                })
                
            except Exception as e:
                logger.error(f" Reset data error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/data/generate', methods=['POST'])
        @self.app.route('/api/data/generate-with-errors', methods=['POST'])
        def generate_data():
            """Генерировать тестовые данные для конкретных таблиц"""
            logger.debug("POST /api/data/generate")
            try:
                data = request.json or {}
                service = data.get('service', 'KRS')
                tables_config = data.get('tables', [])
                auto_errors = data.get('auto_errors', False)  # Автоматически добавить ошибки
                
                if not tables_config:
                    return jsonify({'error': 'tables configuration required'}), 400
                
                logger.info(f"Generating test data for {service}: {len(tables_config)} tables")
                
                if service == 'KRS':
                    db_path = str(KRS_DB)
                    default_error_rate = 80 if auto_errors else 0  # 80% ошибок для КРС
                elif service == 'ORPRR':
                    db_path = str(ORPRR_DB)
                    default_error_rate = 70 if auto_errors else 0  # 70% ошибок для ОРПРР
                else:
                    db_path = str(KRS_DB)
                    default_error_rate = 0
                
                # Один общий пул значений на весь запрос: одинаковые по смыслу колонки разных таблиц совпадают
                self.data_generator.reset_pool()
                generated_tables = []
                total_rows = 0
                total_errors = 0
                
                try:
                    conn = sqlite3.connect(db_path)
                    conn.row_factory = sqlite3.Row
                    cursor = conn.cursor()
                    
                    for table_cfg in tables_config:
                        table_key = table_cfg.get('name')
                        
                        # Маппинг ключей на полные имена таблиц для ОРПРР
                        if service == 'ORPRR':
                            orprr_key_mapping = {
                                'market_data': 'calypso_marketdataexportreport_',
                                'stocks': 'cbonds_stocks_202610271422',
                                'limits': 'v_0409634_v1',
                                'emissions': 'cbonds_emissions_202610271414',
                                'mortage': 'calypso_pao_mortage_amortization',
                                'livetrades': 'calypso_mrm_qrm_pao_check_livetrades_202610271058',
                                'positions': 'calypso_vtb_securities_positions_202610271244',
                            }
                            table_name = orprr_key_mapping.get(table_key, table_key)
                        else:
                            table_name = table_key
                        num_rows = table_cfg.get('rows', 100)
                        # Получить количество ошибок (может быть 'error_rate' или 'errors' или 'num_errors')
                        num_errors = table_cfg.get('errors') or table_cfg.get('num_errors') or table_cfg.get('error_rate') or default_error_rate
                        
                        logger.info(f"  Table: {table_name}, rows={num_rows}, error_rate from config={table_cfg.get('error_rate')}, errors={table_cfg.get('errors')}, num_errors={table_cfg.get('num_errors')}, final_num_errors={num_errors}")
                        
                        if not table_name:
                            continue
                        
                        error_rate = (num_errors / num_rows) if num_rows > 0 else 0
                        
                        cursor.execute(f"PRAGMA table_info([{table_name}])")
                        columns_info = cursor.fetchall()
                        columns = [col[1] for col in columns_info]
                        col_types = {col[1]: col[2] for col in columns_info}
                        
                        if not columns:
                            continue
                        
                        cursor.execute(f"DELETE FROM [{table_name}]")
                        
                        rows_data = []
                        error_rows_indices = set(random.sample(range(num_rows), min(num_errors, num_rows))) if num_errors > 0 else set()
                        
                        # Использовать SmartDataGenerator для реалистичных данных
                        rows_data = self.data_generator.generate_rows(
                            table_name=table_name,
                            columns=columns,
                            num_rows=num_rows,
                            error_rows=list(error_rows_indices)
                        )
                        
                        if rows_data:
                            placeholders = ', '.join(['?' for _ in columns])
                            insert_sql = f"INSERT INTO [{table_name}] ({', '.join([f'[{col}]' for col in columns])}) VALUES ({placeholders})"
                            
                            # Подсчитаем реально инъектированные ошибки
                            actual_error_count = 0
                            for row_dict in rows_data:
                                # Проверить есть ли ###INVALID###VALUE### в этой строке
                                has_error = any(v == '###INVALID###VALUE###' for v in row_dict.values())
                                if has_error:
                                    actual_error_count += 1
                                col_values = [row_dict.get(col) for col in columns]
                                cursor.execute(insert_sql, col_values)
                            
                            conn.commit()
                            logger.info(f"    Inserted {len(rows_data)} rows with {actual_error_count} errors")
                        
                        # Подсчитаем реально созданные ошибки
                        actual_errors = len(error_rows_indices)
                        
                        generated_tables.append({
                            'name': table_name,
                            'rows_generated': num_rows,
                            'rows_with_errors': actual_errors,
                            'error_rate': (actual_errors / num_rows * 100) if num_rows > 0 else 0
                        })
                        
                        total_rows += num_rows
                        total_errors += actual_errors
                    
                    conn.close()
                    
                    return jsonify({
                        'success': True,
                        'service': service,
                        'tables_generated': len(generated_tables),
                        'total_rows': total_rows,
                        'total_rows_with_errors': total_errors,
                        'generated_tables': generated_tables
                    })
                    
                except Exception as db_error:
                    logger.error(f"Database error: {db_error}")
                    return jsonify({'error': f'Database error: {str(db_error)}'}), 500
                    
            except Exception as e:
                logger.error(f"Generate data error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/data/table-data', methods=['GET'])
        def get_table_data():
            """Получить данные из таблицы"""
            logger.debug("GET /api/data/table-data")
            try:
                service = request.args.get('service', 'KRS')
                table_name = request.args.get('table_name')
                limit = request.args.get('limit', 1000, type=int)
                
                if not table_name:
                    return jsonify({'error': 'table_name required'}), 400
                
                if service == 'KRS':
                    db_path = str(KRS_DB)
                elif service == 'ORPRR':
                    db_path = str(ORPRR_DB)
                else:
                    db_path = str(KRS_DB)
                
                try:
                    conn = sqlite3.connect(db_path)
                    conn.row_factory = sqlite3.Row
                    cursor = conn.cursor()
                    
                    # Получить структуру таблицы
                    cursor.execute(f"PRAGMA table_info([{table_name}])")
                    columns = [row[1] for row in cursor.fetchall()]
                    
                    # Получить данные
                    cursor.execute(f"SELECT * FROM [{table_name}] LIMIT ?", (limit,))
                    rows = cursor.fetchall()
                    
                    # Преобразовать в список словарей
                    data = [dict(row) for row in rows]
                    
                    conn.close()
                    
                    logger.info(f"  Loaded {len(data)} rows from {table_name}")
                    
                    return jsonify({
                        'success': True,
                        'service': service,
                        'table_name': table_name,
                        'columns': columns,
                        'data': data,
                        'count': len(data)
                    })
                except Exception as db_error:
                    logger.error(f"  Database error: {db_error}")
                    return jsonify({'error': f'Database error: {str(db_error)}'}), 500
                    
            except Exception as e:
                logger.error(f" Get table data error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500

        @self.app.route('/api/data/tables', methods=['GET'])
        def get_tables():
            """Получить таблицы сервиса из БД (фильтрованэ дубликаты)"""
            logger.debug("GET /api/data/tables")
            try:
                service = request.args.get('service', 'KRS')
                
                if service == 'KRS':
                    db_path = str(KRS_DB)
                elif service == 'ORPRR':
                    db_path = str(ORPRR_DB)
                else:
                    db_path = str(KRS_DB)
                
                # Обрезанные таблицы для фильтрации
                truncated_names = {
                    'calypso_pao_mortage_amortizatio',  # обрезанный вариант
                    'calypso_mrm_qrm_pao_check_livet',  # обрезанный вариант
                    'calypso_vtb_securities_position',   # обрезанный вариант
                }
                
                try:
                    conn = sqlite3.connect(db_path)
                    cursor = conn.cursor()
                    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                    tables = [row[0] for row in cursor.fetchall()]
                    conn.close()
                    
                    # Фильтровать обрезанные таблицы
                    tables = [t for t in tables if t not in truncated_names]
                    
                    logger.debug(f"  Found {len(tables)} tables in {service} database (filtered)")
                except Exception as db_error:
                    logger.warning(f"  Could not read database {service}: {db_error}")
                    tables = []
                
                return jsonify({
                    'service': service,
                    'tables': tables,
                    'count': len(tables)
                })
            except Exception as e:
                logger.error(f" Get tables error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500
        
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
                if 'error' in process:
                    logger.warning(f"  Process not found: {process_id}")
                    return jsonify({'error': 'Процесс не найден'}), 404
                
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
                
                return jsonify({
                    'process_id': process_id,
                    'total_issues': len(incorrect_data),
                    'krs_count': len([i for i in incorrect_data if i['service'] == 'KRS']),
                    'orprr_count': len([i for i in incorrect_data if i['service'] == 'ORPRR']),
                    'issues': incorrect_data
                })
            except Exception as e:
                logger.error(f" Get incorrect data error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500
        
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
                if 'error' in process:
                    return jsonify({'error': 'Процесс не найден'}), 404
                services = []
                for name, key in (('КРС', 'krs_validation'), ('ОРПРР', 'orprr_validation')):
                    v = process.get(key) or {}
                    issues = [i for i in v.get('issues', []) if i.get('check') == 'chk_cross_table_consistency']
                    services.append({'service': name, 'stats': v.get('consistency_stats', []), 'issues': issues})
                return jsonify({
                    'process_id': process_id,
                    'batch_ref': process.get('batch_ref'),
                    'report_date': process.get('report_date'),
                    'status': process.get('status'),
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
                
                return jsonify({
                    'total_processes': total,
                    'successful': success,
                    'failed': total - success,
                    'success_rate': (success / total * 100) if total > 0 else 0
                })
            except Exception as e:
                logger.error(f" Dashboard summary error: {e}", exc_info=True)
                return jsonify({'error': str(e)}), 500

    def run(self, host='0.0.0.0', port=5000, debug=False):
        logger.info(f" Starting Flask server on {host}:{port}, debug={debug}")
        self.app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    from src.orchestrator.orchestrator import Orchestrator
    from src.orchestrator.lineage_tracker import DataLineageRepository
    
    if KRS_DB.exists() and ORPRR_DB.exists():
        orchestrator = Orchestrator(krs_db=str(KRS_DB), orprr_db=str(ORPRR_DB))
    else:
        orchestrator = Orchestrator()
    
    lineage_repo = DataLineageRepository()
    api = OrchestratorAPI(orchestrator, lineage_repo)
    api.run(debug=True)
