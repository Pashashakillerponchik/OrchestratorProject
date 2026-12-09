"""
Модель ValidationResult - результат валидации
"""
from typing import Dict, List, Optional
from .issue import Issue


class ValidationResult:
    """Результат валидации"""
    
    def __init__(self, batch_ref: str = "", report_date: str = ""):
        self.batch_ref = batch_ref
        self.report_date = report_date
        self.issues: List[Issue] = []
        self.blocking_issues: List[Issue] = []
        self.warning_issues: List[Issue] = []
        self.tables_validated: Dict[str, int] = {}  # {table_name: row_count}
        self.is_valid = True
        self.process_id = ""
        self.consistency_stats = []  # сверка одной операции между таблицами
    
    def add_issue(self, issue: Issue):
        """Добавить проблему"""
        self.issues.append(issue)
        
        if issue.is_blocking():
            self.blocking_issues.append(issue)
            self.is_valid = False
        else:
            self.warning_issues.append(issue)
    
    def finish(self):
        """Завершить валидацию"""
        self.is_valid = len(self.blocking_issues) == 0
    
    def to_dict(self) -> Dict:
        """Преобразовать в словарь"""
        return {
            'batch_ref': self.batch_ref,
            'report_date': self.report_date,
            'is_valid': self.is_valid,
            'total_issues': len(self.issues),
            'blocking_issues': len(self.blocking_issues),
            'warning_issues': len(self.warning_issues),
            'issues': [issue.to_dict() for issue in self.issues],
            'tables_validated': self.tables_validated,
            'process_id': self.process_id,
            'consistency_stats': self.consistency_stats
        }
