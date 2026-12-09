"""
Data Lineage Tracker - отслеживание происхождения данных
"""
from typing import Dict, List, Optional, Tuple
import pandas as pd
from datetime import datetime


class DataLineageRepository:
    """Репозиторий для отслеживания lineage данных"""
    
    def __init__(self):
        self.lineage_records: List[Dict] = []
        self.data_flows: Dict[str, List[Tuple[str, str]]] = {}  # {source_table: [(target_table, mapping)]}
    
    def track_data_flow(self, source_table: str, target_table: str, 
                       source_column: str, target_column: str,
                       process_id: str = "", timestamp: Optional[datetime] = None):
        """Отследить поток данных между таблицами"""
        if timestamp is None:
            timestamp = datetime.now()
        
        record = {
            'source_table': source_table,
            'source_column': source_column,
            'target_table': target_table,
            'target_column': target_column,
            'process_id': process_id,
            'timestamp': timestamp.isoformat(),
            'status': 'SUCCESS'
        }
        
        self.lineage_records.append(record)
        
        # Добавить в граф потоков
        if source_table not in self.data_flows:
            self.data_flows[source_table] = []
        
        self.data_flows[source_table].append((target_table, f"{source_column} -> {target_column}"))
    
    def get_lineage_path(self, source_table: str, target_table: str) -> Optional[List[str]]:
        """Получить путь потока данных от source к target"""
        visited = set()
        path = []
        
        def dfs(current, target, path):
            if current == target:
                return path + [current]
            
            if current in visited:
                return None
            
            visited.add(current)
            
            if current not in self.data_flows:
                return None
            
            for next_table, _ in self.data_flows[current]:
                result = dfs(next_table, target, path + [current])
                if result:
                    return result
            
            return None
        
        return dfs(source_table, target_table, [])
    
    def get_upstream_tables(self, table_name: str) -> List[str]:
        """Получить все таблицы источников (upstream)"""
        upstream = set()
        
        for record in self.lineage_records:
            if record['target_table'] == table_name:
                upstream.add(record['source_table'])
        
        return list(upstream)
    
    def get_downstream_tables(self, table_name: str) -> List[str]:
        """Получить все таблицы потребители (downstream)"""
        downstream = set()
        
        for record in self.lineage_records:
            if record['source_table'] == table_name:
                downstream.add(record['target_table'])
        
        return list(downstream)
    
    def get_lineage_report(self, table_name: str) -> Dict:
        """Получить полный отчёт о lineage для таблицы"""
        return {
            'table': table_name,
            'upstream': self.get_upstream_tables(table_name),
            'downstream': self.get_downstream_tables(table_name),
            'related_records': [r for r in self.lineage_records if r['source_table'] == table_name or r['target_table'] == table_name]
        }
    
    def to_dataframe(self) -> pd.DataFrame:
        """Преобразовать в DataFrame для анализа"""
        return pd.DataFrame(self.lineage_records)
