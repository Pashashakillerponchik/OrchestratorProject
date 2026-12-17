"""
Операции над БД сервиса: генерация тестовых данных, чтение таблиц, список таблиц.
Работают с базой, которую передал сервис (своя БД КРС или ОРПРР). Без Flask.
"""
import logging
import random
import sqlite3

from src.ui.smart_data_generator import SmartDataGenerator

logger = logging.getLogger(__name__)

# Обрезанные имена листов Excel (Excel режет до 31 символа) — не показываем в списке таблиц
TRUNCATED_NAMES = {
    'calypso_pao_mortage_amortizatio',
    'calypso_mrm_qrm_pao_check_livet',
    'calypso_vtb_securities_position',
}


def list_tables(db_path):
    conn = sqlite3.connect(db_path)
    try:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
    finally:
        conn.close()
    return [t for t in names if t not in TRUNCATED_NAMES]


def read_table_data(db_path, table_name, limit=1000):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute(f"PRAGMA table_info([{table_name}])")
        columns = [row[1] for row in cur.fetchall()]
        cur.execute(f"SELECT * FROM [{table_name}] LIMIT ?", (limit,))
        data = [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()
    logger.info(f"  Loaded {len(data)} rows from {table_name}")
    return {'columns': columns, 'data': data, 'count': len(data)}


def generate_into_db(db_path, tables_config, default_error_rate=0, all_errors=False,
                     key_mapping=None, generator=None, report_date=None):
    """
    Сгенерировать данные в таблицы БД сервиса.
    tables_config: [{name, rows, errors|num_errors|error_rate}]
    key_mapping: {короткий ключ: полное имя таблицы} (для ОРПРР), иначе имя берётся как есть.
    """
    generator = generator or SmartDataGenerator()
    generator.reset_pool(report_date=report_date)  # None -> сегодня
    key_mapping = key_mapping or {}
    generated_tables = []
    total_rows = 0
    total_errors = 0

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        for table_cfg in tables_config:
            table_name = key_mapping.get(table_cfg.get('name'), table_cfg.get('name'))
            if not table_name:
                continue
            num_rows = table_cfg.get('rows', 100)
            num_errors = (table_cfg.get('errors') or table_cfg.get('num_errors')
                          or table_cfg.get('error_rate') or default_error_rate)
            if all_errors:
                num_errors = num_rows

            cursor.execute(f"PRAGMA table_info([{table_name}])")
            columns = [col[1] for col in cursor.fetchall()]
            if not columns:
                continue

            cursor.execute(f"DELETE FROM [{table_name}]")
            error_rows = set(random.sample(range(num_rows), min(num_errors, num_rows))) if num_errors > 0 else set()
            rows_data = generator.generate_rows(table_name=table_name, columns=columns, num_rows=num_rows,
                                                error_rows=list(error_rows), all_columns=all_errors)
            if rows_data:
                placeholders = ', '.join(['?' for _ in columns])
                insert_sql = (f"INSERT INTO [{table_name}] ({', '.join(f'[{c}]' for c in columns)}) "
                              f"VALUES ({placeholders})")
                for row_dict in rows_data:
                    cursor.execute(insert_sql, [row_dict.get(c) for c in columns])
                conn.commit()

            actual_errors = len(error_rows)
            generated_tables.append({
                'name': table_name,
                'rows_generated': num_rows,
                'rows_with_errors': actual_errors,
                'error_rate': (actual_errors / num_rows * 100) if num_rows > 0 else 0,
            })
            total_rows += num_rows
            total_errors += actual_errors
    finally:
        conn.close()

    return {
        'success': True,
        'tables_generated': len(generated_tables),
        'total_rows': total_rows,
        'total_rows_with_errors': total_errors,
        'generated_tables': generated_tables,
    }
