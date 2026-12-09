"""
Модель Issue - одна найденная проблема валидации
"""
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class Issue:
    severity: str            # "BLOCK", "ROW" или "WARN"
    check: str               # тип проверки, например chk_not_null, chk_all_columns
    message: str
    row: Optional[int] = None
    column: Optional[str] = None
    value: Any = None
    table: Optional[str] = None

    def is_blocking(self) -> bool:
        return self.severity == "BLOCK"

    def _column(self) -> Optional[str]:
        """Колонка: явная или из сообщения вида 'колонка: ...' (большинство проверок так пишут)."""
        if self.column:
            return self.column
        head, sep, _ = self.message.partition(":")
        head = head.strip()
        if sep and head and " " not in head and len(head) <= 64:
            return head
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "severity": self.severity,
            "type": self.check,      # тип проверки — то, что показывает колонка Type в интерфейсе
            "check": self.check,
            "message": self.message,
            "row": self.row,
            "column": self._column(),
            "value": None if self.value is None else str(self.value),
            "table": self.table,
        }
