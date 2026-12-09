"""
Аналитический модуль для отчетов о качестве и узких местах
"""
import pandas as pd
from typing import Dict, List, Tuple
from datetime import datetime


class DataQualityAnalytics:
    """Аналитика качества данных"""
    
    def __init__(self, krs_loader, orprr_loader):
        self.krs_loader = krs_loader
        self.orprr_loader = orprr_loader
    
    def calculate_quality_score(self, tables: Dict) -> float:
        """Рассчитать общую оценку качества"""
        if not tables:
            return 0
        
        total_rows = sum(len(df) for df in tables.values())
        total_issues = sum(
            len(df[df.isnull().any(axis=1)]) 
            for df in tables.values()
        )
        
        return max(0, 100 - (total_issues / total_rows * 100)) if total_rows > 0 else 100
    
    def analyze_data_completeness(self, df: pd.DataFrame, table_name: str) -> Dict:
        """Анализ полноты данных"""
        total_cells = df.shape[0] * df.shape[1]
        null_cells = df.isnull().sum().sum()
        completeness = (1 - null_cells / total_cells) * 100 if total_cells > 0 else 100
        
        return {
            'table': table_name,
            'total_cells': total_cells,
            'null_cells': null_cells,
            'completeness_percent': round(completeness, 2),
            'status': 'OK' if completeness > 95 else 'WARNING' if completeness > 85 else 'ALERT'
        }
    
    def analyze_referential_integrity(self, 
                                     from_table: pd.DataFrame, 
                                     from_col: str,
                                     to_table: pd.DataFrame, 
                                     to_col: str) -> Dict:
        """Анализ ссылочной целостности"""
        from_values = set(from_table[from_col].dropna().unique())
        to_values = set(to_table[to_col].dropna().unique())
        
        matches = len(from_values & to_values)
        total = len(from_values)
        match_rate = (matches / total * 100) if total > 0 else 100
        
        return {
            'from_table': from_col,
            'to_table': to_col,
            'match_rate': round(match_rate, 2),
            'missing_count': total - matches,
            'status': 'OK' if match_rate > 95 else 'WARNING' if match_rate > 80 else 'ALERT'
        }
    
    def generate_quality_report(self, krs_tables: Dict, orprr_tables: Dict) -> Dict:
        """Генерировать полный отчет о качестве"""
        report = {
            'generated_at': datetime.now().isoformat(),
            'krs': {
                'tables_analyzed': len(krs_tables),
                'total_rows': sum(len(df) for df in krs_tables.values()),
                'quality_score': self.calculate_quality_score(krs_tables),
                'completeness': [
                    self.analyze_data_completeness(df, name) 
                    for name, df in krs_tables.items()
                ]
            },
            'orprr': {
                'tables_analyzed': len(orprr_tables),
                'total_rows': sum(len(df) for df in orprr_tables.values()),
                'quality_score': self.calculate_quality_score(orprr_tables),
                'completeness': [
                    self.analyze_data_completeness(df, name) 
                    for name, df in orprr_tables.items()
                ]
            }
        }
        return report


class PerformanceAnalytics:
    """Аналитика производительности и узких мест"""
    
    def __init__(self):
        self.process_history = {}
    
    def analyze_step_performance(self, steps: List[Dict]) -> Dict:
        """Анализ производительности шагов"""
        step_analysis = []
        
        for i, step in enumerate(steps, 1):
            analysis = {
                'step_number': i,
                'step_name': step['step'],
                'status': step['status'],
                'timestamp': step['timestamp'],
                'details': step['details']
            }
            step_analysis.append(analysis)
        
        return {
            'total_steps': len(steps),
            'successful_steps': len([s for s in steps if s['status'] == 'SUCCESS']),
            'failed_steps': len([s for s in steps if s['status'] == 'FAILED']),
            'steps': step_analysis
        }
    
    def identify_bottlenecks(self, process_history: Dict) -> List[Dict]:
        """Идентифицировать узкие места"""
        bottlenecks = []
        
        for process_id, process in process_history.items():
            if process.get('steps'):
                for step in process['steps']:
                    if step['status'] in ['FAILED', 'SKIPPED']:
                        bottlenecks.append({
                            'process_id': process_id,
                            'batch_ref': process.get('batch_ref'),
                            'report_date': process.get('report_date'),
                            'step': step['step'],
                            'status': step['status'],
                            'details': step['details'],
                            'timestamp': step['timestamp']
                        })
        
        return sorted(bottlenecks, key=lambda x: x['timestamp'], reverse=True)
    
    def calculate_success_rate(self, process_history: Dict) -> Tuple[float, int, int]:
        """Рассчитать процент успешных процессов"""
        total = len(process_history)
        if total == 0:
            return 100.0, 0, 0
        
        successful = sum(1 for p in process_history.values() if p.get('status') == 'COMPLETED')
        failed = total - successful
        
        success_rate = (successful / total * 100)
        return success_rate, successful, failed
    
    def get_performance_metrics(self, process_history: Dict) -> Dict:
        """Получить метрики производительности"""
        success_rate, successful, failed = self.calculate_success_rate(process_history)
        bottlenecks = self.identify_bottlenecks(process_history)
        
        return {
            'total_processes': len(process_history),
            'successful': successful,
            'failed': failed,
            'success_rate': round(success_rate, 2),
            'bottleneck_count': len(bottlenecks),
            'recent_bottlenecks': bottlenecks[-5:],
            'health_status': 'HEALTHY' if success_rate > 95 else 'WARNING' if success_rate > 80 else 'CRITICAL'
        }


class ArchitectureRecommendations:
    """Рекомендации по архитектурным улучшениям"""
    
    @staticmethod
    def analyze_data_lineage_gaps(krs_tables: Dict, orprr_tables: Dict) -> List[Dict]:
        """Анализ пропусков в Data Lineage"""
        recommendations = []
        
        # Проверка связи ISIN между КРС и ОРПРР
        if 'securities' in krs_tables and 'positions' in orprr_tables:
            krs_isins = set(krs_tables['securities']['isin'].dropna().unique())
            orprr_isins = set(orprr_tables['positions']['product_code_isin'].dropna().unique())
            
            missing = len(krs_isins - orprr_isins)
            if missing > 0:
                loss_rate = missing / len(krs_isins) * 100 if len(krs_isins) > 0 else 0
                
                if loss_rate > 10:
                    recommendations.append({
                        'type': 'data_lineage_gap',
                        'severity': 'HIGH',
                        'description': f'ISIN потеря данных: {loss_rate:.1f}%',
                        'recommendation': 'Проверить процесс передачи ISIN между КРС и ОРПРР',
                        'impact': 'Неполная информация о позициях'
                    })
        
        return recommendations
    
    @staticmethod
    def analyze_scalability(process_history: Dict, total_data_rows: int) -> List[Dict]:
        """Анализ масштабируемости"""
        recommendations = []
        
        if len(process_history) > 100:
            recommendations.append({
                'type': 'scalability',
                'severity': 'MEDIUM',
                'description': 'Высокий объем процессов (>100)',
                'recommendation': 'Рассмотреть кэширование результатов валидации',
                'impact': 'Может замедлить API'
            })
        
        if total_data_rows > 1000000:
            recommendations.append({
                'type': 'scalability',
                'severity': 'MEDIUM',
                'description': 'Большой объем данных (>1M строк)',
                'recommendation': 'Внедрить параллельную обработку таблиц',
                'impact': 'Оптимизация времени валидации'
            })
        
        return recommendations
    
    @staticmethod
    def generate_full_recommendations(krs_tables: Dict, 
                                     orprr_tables: Dict,
                                     process_history: Dict) -> Dict:
        """Генерировать полный набор рекомендаций"""
        recommendations = {
            'data_lineage': ArchitectureRecommendations.analyze_data_lineage_gaps(
                krs_tables, orprr_tables
            ),
            'scalability': ArchitectureRecommendations.analyze_scalability(
                process_history,
                sum(len(df) for df in {**krs_tables, **orprr_tables}.values())
            ),
            'generated_at': datetime.now().isoformat()
        }
        
        return recommendations


if __name__ == '__main__':
    # Тест аналитики
    from src.db.db_loader import KRSDataLoader, ORPRRDataLoader
    
    krs_loader = KRSDataLoader(r"C:\Users\Marat\Downloads\test\BD\krs.db")
    orprr_loader = ORPRRDataLoader(r"C:\Users\Marat\Downloads\test\BD\orprr.db")
    
    krs_tables = krs_loader.load_all_tables()
    orprr_tables = orprr_loader.load_all_tables()
    
    # Quality Report
    qa = DataQualityAnalytics(krs_loader, orprr_loader)
    quality_report = qa.generate_quality_report(krs_tables, orprr_tables)
    
    print(" QUALITY REPORT:")
    print(f"КРС Quality Score: {quality_report['krs']['quality_score']:.1f}%")
    print(f"ОРПРР Quality Score: {quality_report['orprr']['quality_score']:.1f}%")
