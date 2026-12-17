"""
Загрузка Excel в SQLite сервиса (КРС или ОРПРР). Вызывается самим сервисом при старте и по /reload.
Каждый сервис загружает только свой файл в свою базу.
"""
import logging
import sqlite3
from pathlib import Path

import openpyxl

from config import EXCEL_KRS, EXCEL_ORPRR, KRS_DB, ORPRR_DB, KRS_TABLES, ORPRR_TABLES

logger = logging.getLogger(__name__)

SERVICE_EXCEL = {
    "КРС": {"excel": EXCEL_KRS, "db": KRS_DB, "tables": KRS_TABLES},
    "ОРПРР": {"excel": EXCEL_ORPRR, "db": ORPRR_DB, "tables": ORPRR_TABLES},
}


def load_service_excel(service, excel_file=None, db_file=None):
    """Загрузить Excel сервиса в его БД. Файл и БД берутся из конфига сервиса, если не переданы."""
    if service not in SERVICE_EXCEL:
        raise ValueError(f"неизвестный сервис: {service}")
    cfg = SERVICE_EXCEL[service]
    return _load_excel_file(str(excel_file or cfg["excel"]), str(db_file or cfg["db"]),
                            service, cfg["tables"])


def _to_text(v, col):
    """Привести значение ячейки к строке без научной записи (для счетов и CSN)."""
    if col == "cur_code" and v is not None and str(v).strip().replace(".0", "").isdigit():
        # числовой код ISO 4217 всегда трёхзначный: Excel теряет ведущие нули (12 -> 012)
        return str(int(float(v))).zfill(3)
    if v is None:
        return None
    if isinstance(v, float):
        if v.is_integer():
            return str(int(v))
        from decimal import Decimal
        return format(Decimal(repr(v)), "f")
    return str(v)


def _full_table_name(sheet, allowed_tables):
    """Имя листа Excel (≤31 символа) -> полное имя таблицы из конфигурации."""
    if sheet in allowed_tables:
        return sheet
    for t in allowed_tables:
        if t.startswith(sheet):
            return t
    return sheet


def _load_excel_file(excel_file, db_file, service_name, allowed_tables):
    """Загрузить конкретный Excel файл в БД - только нужные таблицы"""
    
    try:
        # Проверить что файл существует и имеет размер
        excel_path = Path(excel_file)
        if not excel_path.exists():
            logger.error(f"❌ Файл не найден: {excel_file}")
            return False
        
        if excel_path.stat().st_size == 0:
            logger.error(f"❌ Файл пуст: {excel_file}")
            return False
        
        wb = openpyxl.load_workbook(excel_file, data_only=True)
        if not wb.sheetnames:
            logger.error(f"❌ Нет листов в файле: {excel_file}")
            return False
        
        conn = sqlite3.connect(db_file)
        cursor = conn.cursor()
        
        tables_loaded = 0
        total_rows = 0
        
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            sheet_name = _full_table_name(sheet_name, allowed_tables)  # Excel обрезает имя листа до 31 символа
            
            # Получить заголовки
            headers = []
            for cell in ws[1]:
                if cell.value:
                    headers.append(str(cell.value).strip())
            
            if not headers:
                logger.warning(f"  ⚠️  {sheet_name}: нет заголовков, пропуск")
                continue
            
            # Собрать данные
            rows_data = []
            for row in ws.iter_rows(min_row=2, values_only=True):
                if any(cell is not None for cell in row):
                    rows_data.append(row)
            
            if not rows_data:
                logger.warning(f"  ⚠️  {sheet_name}: нет данных, пропуск")
                continue
            
            # Создать таблицу
            cursor.execute(f"DROP TABLE IF EXISTS [{sheet_name}]")
            col_defs = ', '.join([f'[{h}] TEXT' for h in headers])
            cursor.execute(f"CREATE TABLE [{sheet_name}] ({col_defs})")
            
            # Вставить данные
            placeholders = ', '.join(['?' for _ in headers])
            insert_sql = f"INSERT INTO [{sheet_name}] ({', '.join([f'[{h}]' for h in headers])}) VALUES ({placeholders})"
            
            for row in rows_data:
                padded_row = list(row) + [None] * (len(headers) - len(row))
                # Счета и CSN читаем как строку без экспоненты (float из Excel терял разряды)
                _TEXT_COLS = {"cashflowaccount", "acc52601", "acc52602", "acc_claim", "acc_liability", "acc_52602", "account", "odseffective_from_csn", "odseffective_to_csn", "cur_code"}
                padded_row = [_to_text(v, headers[j]) if headers[j] in _TEXT_COLS else (str(v) if v is not None else None) for j, v in ((j, None if x == "(None)" else x) for j, x in enumerate(padded_row[:len(headers)]))]
                cursor.execute(insert_sql, padded_row)
            
            logger.info(f"  📊 {sheet_name}: {len(rows_data)} rows")
            tables_loaded += 1
            total_rows += len(rows_data)
        
        conn.commit()
        conn.close()
        
        logger.info(f"  ✅ {tables_loaded} таблиц, {total_rows} строк в {Path(db_file).name}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Ошибка при загрузке {service_name}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False
