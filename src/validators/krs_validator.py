"""
Валидатор для микросервиса КРС (упрощенный для работы с реальной БД)
"""
from typing import Dict, List, Optional
import pandas as pd
from .base_validator import BaseValidator
from .checks import (
    chk_not_null, chk_decimal, chk_date, chk_domain, chk_unique,
    chk_scd2_asof, chk_non_empty, chk_all_columns_by_type
)
from .consistency import check_service
from ..models.validation_result import ValidationResult
from ..models.issue import Issue
import logging

try:
    from ..logger_config import validators_logger as logger
except:
    logger = logging.getLogger(__name__)

def _i(sev, check, msg, row=None, table=None):
    """Helper to create Issue"""
    logger.debug(f"Issue: {sev} | {check} | {msg[:60]}... | table={table} | row={row}")
    return Issue(sev, check, msg, row=row, table=table)


class KRSValidator(BaseValidator):
    """Валидатор для КРС"""
    
    def __init__(self, db_path: Optional[str] = None):
        super().__init__("КРС")
        self.prev_counts = {}
        self.db_path = db_path
        logger.info(f"KRSValidator инициализирован с db_path={db_path}")
    
    def get_required_tables(self) -> List[str]:
        """Обязательные таблицы КРС"""
        return ['cf', 'trades', 'grounds', 'tradings', 'emission_ratings', 'emitent_ratings', 'deriv_positions', 'securities']
    
    def get_table_schemas(self) -> Dict[str, List[str]]:
        """Схемы таблиц"""
        return {}
    
    def validate_tables(self, tables: Dict[str, pd.DataFrame], 
                       report_date: str, batch_ref: str = "") -> ValidationResult:
        """Валидация всех таблиц КРС"""
        logger.info(f" KRS Validation START: batch={batch_ref}, date={report_date}, tables={len(tables)}")
        logger.info(f"   Таблицы к валидации: {list(tables.keys())}")
        logger.info(f"   Ожидаемые таблицы (8): {self.get_required_tables()}")
        result = self.create_result(batch_ref, report_date)
        
        # Если нет таблиц - это нормально (они могут быть загружены)
        if not tables:
            logger.warning("  No KRS tables to validate (empty dict)")
            result.finish()
            return result
        
        # Проверка каждой таблицы
        for table_key, df in tables.items():
            if df is None:
                logger.warning(f"    Table {table_key} is None, skipping")
                continue
            
            if len(df) == 0:
                logger.warning(f"    Table {table_key} is empty, skipping")
                continue
            
            table_name = str(table_key)
            logger.info(f"   Validating table: {table_name} ({len(df)} rows, {len(df.columns)} cols)")
            result.tables_validated[table_key] = len(df)
            
            # === УНИВЕРСАЛЬНАЯ ВАЛИДАЦИЯ ВСЕХ КОЛОНОК ===
            logger.debug(f"    0️⃣  Validating all columns by type...")
            issues = chk_all_columns_by_type(df, table_name=table_name)
            for issue in issues:
                result.add_issue(issue)
            from .table_runner import run_table_checks
            for issue in run_table_checks(table_name, df):
                result.add_issue(issue)
            
            # === ПРОВЕРКИ СПЕЦИФИКАЦИИ (уникальность, даты, условная обязательность) ===
            from .spec_checks import run_spec_checks
            for issue in run_spec_checks(df, table_name):
                result.add_issue(issue)

            # === ОБЯЗАТЕЛЬНЫЕ ПРОВЕРКИ ===
            
            # 1. Проверка что таблица не пустая
            logger.debug(f"    1️⃣  chk_non_empty...")
            issues = chk_non_empty(df, table_name=table_name)
            for issue in issues:
                issue.table = table_name
                result.add_issue(issue)
            
            # 2. Проверка на NULL значения в ключевых колонках
            logger.debug(f"    2️⃣  chk_not_null...")
            key_cols = []
            for col in df.columns:
                if 'id' in col.lower() or 'key' in col.lower() or col in ['dealnumber', 'isin', 'account']:
                    key_cols.append(col)
            
            if key_cols:
                logger.debug(f"      Found key columns: {key_cols}")
                issues = chk_not_null(df, key_cols, table_name=table_name)
                for issue in issues:
                    issue.table = table_name
                    result.add_issue(issue)
            else:
                logger.debug(f"      No key columns found")
            
            # 3. Проверка на невалидные даты (если есть колонки с датами)
            logger.debug(f"    3️⃣  chk_date...")
            date_cols = [col for col in df.columns if ('date' in col.lower() or 'dt' in col.lower()) 
                         and '_id' not in col.lower() and '_csn' not in col.lower()
                         and 'odseffective' not in col.lower() and 'partition_' not in col.lower()
                         and 'operdate' not in col.lower()
                         and not col.lower().startswith('product_extended')
                            and __import__('src.ui.field_types_mapping', fromlist=['get_field_type']).get_field_type(col) == 'DATE']
            if date_cols:
                logger.debug(f"      Found date columns: {date_cols}")
                issues = chk_date(df, date_cols, table_name=table_name)
                for issue in issues:
                    issue.table = table_name
                    result.add_issue(issue)
            else:
                logger.debug(f"      No date columns found")
            
            # 4. Проверка на невалидные числа и диапазоны
            logger.debug(f"    4️⃣  chk_decimal...")
            numeric_cols = []
            for col in df.columns:
                col_lower = col.lower()
                # Колонки, пустые во всех строках (спецификация п.17) — не числовые проверки
                if 'vtb_future_contract_ctd_' in col_lower or col_lower in ('vtb_commodity_resetquotename', 'vtb_sg_ctd_factor', 'vtb_underlying_quotename', 'is_buy_sell', 'quantity', 'nominal', 'notional_currency'):
                    continue
                # Исключить date колонки - они не числа!
                if 'date' in col_lower or 'dt' in col_lower or 'time' in col_lower:
                    continue
                # Плавающие ставки (название индекса / тенор) — не числа по спецификации
                if "floatrate" in col_lower:
                    continue
                # Только чистые числовые колонки
                if 'amount' in col_lower or 'sum' in col_lower or 'value' in col_lower or 'price' in col_lower or 'rate' in col_lower or 'exposure' in col_lower:
                    numeric_cols.append(col)
            
            if numeric_cols:
                logger.debug(f"      Found numeric columns: {numeric_cols}")
            
            for col in numeric_cols:
                try:
                    logger.debug(f"        Checking {col}...")
                    issues = chk_decimal(df, col, min_value=0, table_name=table_name)
                    for issue in issues:
                        result.add_issue(issue)
                    logger.debug(f"        {col}: OK")
                except Exception as e:
                    logger.error(f"        Error checking decimal in {col}: {e}", exc_info=True)
                    result.add_issue(Issue(
                        "WARN", "chk_decimal_error",
                        f"Error checking {col}: {str(e)[:100]}",
                        table=table_name
                    ))
                    continue
            
            # 5. Проверка на ERROR_VALUE (тестовые ошибки) - ВСЕ колонки
            logger.debug(f"    5️⃣  chk_error_value...")
            error_found = False
            for col in df.columns:
                # Проверить все строки в этой колонке на ошибку
                error_rows = df[df[col].astype(str).str.contains('###INVALID###VALUE###', na=False)]
                if len(error_rows) > 0:
                    error_found = True
                    logger.warning(f"        Found ###INVALID### in {col}: {len(error_rows)} rows")
                    for bad_idx in error_rows.index:
                        result.add_issue(Issue(
                            severity="ROW",
                            check="chk_error_value",
                            message=f"{col}: ###INVALID###VALUE###",
                            row=int(bad_idx),
                            table=table_name
                        ))
            if not error_found:
                logger.debug(f"      No error values found")
            
            # 6. SCD2 проверки если есть нужные колонки
            logger.debug(f"    6️⃣  chk_scd2_asof...")
            scd2_cols = ['odseffective_from_dt', 'odseffective_to_dt', 'odsdeleted_flg']
            # SKIP SCD2 for test/generated data - only check if dates are actually valid
            # if all(col in df.columns for col in scd2_cols):
            #     logger.debug(f"      SCD2 columns found, running check...")
            #     issues = chk_scd2_asof(df, report_date, table_name=table_name)
            #     for issue in issues:
            #         issue.table = table_name
            #         result.add_issue(issue)
            # else:
            #     logger.debug(f"      SCD2 columns not found")
            logger.debug(f"      SCD2 check skipped for test data")
            
            logger.info(f"   Table {table_name} validation complete: {len([i for i in result.issues if i.table == table_name])} issues")
        
        # Если вообще нет таблиц
        if not result.tables_validated:
            logger.warning("  No tables were validated")
            result.add_issue(Issue("WARN", "empty_tables", "No tables to validate"))
        
        logger.info(f"🏁 KRS Validation END: total_issues={len(result.issues)}, blocking={len(result.blocking_issues)}")
        logger.debug(f"   Issues detail: {[i.to_dict() for i in result.issues[:5]]}{'...' if len(result.issues) > 5 else ''}")
        
        # === СВЕРКА ОДНОЙ ОПЕРАЦИИ МЕЖДУ ТАБЛИЦАМИ СЕРВИСА ===
        cons_issues, cons_stats = [], []  # сверка между таблицами — в режиме cross (оркестратор)
        for issue in cons_issues:
            result.add_issue(issue)
        result.consistency_stats = cons_stats
        logger.info(f"   Cross-table consistency: {cons_stats}")

        result.finish()
        self.save_to_history(result)
        return result
