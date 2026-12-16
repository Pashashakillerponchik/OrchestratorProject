"""
Валидатор для микросервиса ОРПРР.
Вся логика проверок — в BaseValidator.run_common_checks (общая для КРС и ОРПРР).
"""
from typing import Dict, List, Optional
import logging
import pandas as pd
from .base_validator import BaseValidator
from ..models.validation_result import ValidationResult

try:
    from ..logger_config import validators_logger as logger
except Exception:
    logger = logging.getLogger(__name__)


class ORPRRValidator(BaseValidator):
    """Валидатор для ОРПРР"""

    def __init__(self, db_path: Optional[str] = None):
        super().__init__("ОРПРР")
        self.db_path = db_path
        logger.info(f"ORPRRValidator инициализирован с db_path={db_path}")

    def get_required_tables(self) -> List[str]:
        """Обязательные таблицы ОРПРР"""
        return ['market_data', 'stocks', 'limits', 'emissions', 'mortage', 'livetrades', 'positions']

    def get_table_schemas(self) -> Dict[str, List[str]]:
        """Схемы таблиц"""
        return {}

    def validate_tables(self, tables: Dict[str, pd.DataFrame],
                        report_date: str, batch_ref: str = "") -> ValidationResult:
        """Валидация всех таблиц ОРПРР"""
        logger.info(f" ОРПРР Validation START: batch={batch_ref}, date={report_date}, tables={len(tables or {})}")
        result = self.run_common_checks(tables, report_date, batch_ref)
        if tables:
            self.save_to_history(result)
        return result
