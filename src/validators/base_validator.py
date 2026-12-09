"""
Базовый класс валидатора
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import pandas as pd
from ..models.validation_result import ValidationResult


class BaseValidator(ABC):
    """Базовый класс для валидаторов"""
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.validation_history = []
    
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
