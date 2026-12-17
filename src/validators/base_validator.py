"""
Базовый класс валидатора + единый прогон проверок таблиц (общий для КРС и ОРПРР).
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import logging
import pandas as pd
from ..models.validation_result import ValidationResult
from ..models.issue import Issue

try:
    from ..logger_config import validators_logger as logger
except Exception:
    logger = logging.getLogger(__name__)

ERROR_MARKERS = ("###INVALID###VALUE###", "ERROR_VALUE")


def _error_value_issues(df: pd.DataFrame, table_name: str) -> List[Issue]:
    """Тестовые маркеры ошибок: по одной ROW-ошибке на каждую строку (раньше ОРПРР давал одну на колонку с row=0)."""
    issues = []
    for col in df.columns:
        s = df[col].astype("string")
        for marker in ERROR_MARKERS:
            mask = s.str.contains(marker, regex=False, na=False).to_numpy(dtype=bool)
            for idx in df.index[mask]:
                issues.append(Issue(severity="ROW", check="chk_error_value",
                                    message=f"{col}: {marker}", row=int(idx), table=table_name))
    return issues


def _dedupe(issues: List[Issue]) -> List[Issue]:
    """Одна и та же проблема (таблица+проверка+строка+колонка) попадала в отчёт 2–3 раза:
    из table_runner, из chk_all_columns_by_type и из spec_checks."""
    seen, out = set(), []
    for i in issues:
        key = (i.table, i.check, getattr(i, "row", None), (i.message or "").split(":")[0])
        if key not in seen:
            seen.add(key)
            out.append(i)
    return out


class BaseValidator(ABC):
    """Базовый класс для валидаторов"""

    def __init__(self, service_name: str):
        self.service_name = service_name
        self.validation_history = []
        self.prev_counts: Dict[str, int] = {}

    @abstractmethod
    def get_required_tables(self) -> List[str]:
        """Получить список обязательных таблиц"""
        pass

    @abstractmethod
    def get_table_schemas(self) -> Dict[str, List[str]]:
        """Получить схемы таблиц"""
        pass

    @abstractmethod
    def validate_tables(self, tables: Dict[str, pd.DataFrame],
                        report_date: str, batch_ref: str = "") -> ValidationResult:
        """Валидировать таблицы"""
        pass

    def create_result(self, batch_ref: str, report_date: str) -> ValidationResult:
        """Создать объект результата"""
        return ValidationResult(batch_ref=batch_ref, report_date=report_date)

    def save_to_history(self, result: ValidationResult):
        """Сохранить результат в историю"""
        self.validation_history.append(result)

    def run_common_checks(self, tables: Dict[str, pd.DataFrame],
                          report_date: str, batch_ref: str = "") -> ValidationResult:
        """Все проверки таблиц сервиса.

        Ключи tables — короткие (cf, positions…); проверки конфигурируются ПОЛНЫМИ именами таблиц,
        поэтому везде ниже передаётся full_name (раньше spec_checks получал короткий ключ и
        не срабатывал: уникальность, порядок дат и условная обязательность молча не работали).
        """
        from .checks import chk_all_columns_by_type, chk_row_count_delta
        from .table_runner import run_table_checks, _full_name
        from .spec_checks import run_spec_checks

        result = self.create_result(batch_ref, report_date)
        result.consistency_stats = []   # сверка между таблицами выполняется в cross_checks (оркестратор)

        if not tables:
            logger.warning(f"  No {self.service_name} tables to validate (empty dict)")
            result.finish()
            return result

        for table_key, df in tables.items():
            if df is None or len(df) == 0:
                logger.warning(f"    Table {table_key} is None/empty, skipping")
                continue

            full_name = _full_name(str(table_key))
            logger.info(f"   Validating table: {table_key} -> {full_name} ({len(df)} rows, {len(df.columns)} cols)")
            result.tables_validated[table_key] = len(df)

            issues = []
            issues += chk_all_columns_by_type(df, table_name=full_name)       # типы всех колонок
            issues += run_table_checks(table_key, df, report_date)            # A2–A34 по конфигу таблицы
            issues += run_spec_checks(df, full_name, report_date)                          # уникальность, порядок дат, условная обяз-ть
            issues += chk_row_count_delta(df, self.prev_counts.get(table_key), table_name=full_name)   # A4
            issues += _error_value_issues(df, full_name)
            self.prev_counts[table_key] = len(df)

            for issue in issues:
                if not issue.table:
                    issue.table = full_name
            for issue in _dedupe(issues):
                result.add_issue(issue)

        if not result.tables_validated:
            result.add_issue(Issue("WARN", "empty_tables", "No tables to validate"))

        logger.info(f"🏁 {self.service_name} Validation END: total_issues={len(result.issues)}, "
                    f"blocking={len(result.blocking_issues)}")
        result.finish()
        return result
