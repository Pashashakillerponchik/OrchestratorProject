"""
Data Lineage: построение рёбер происхождения данных процесса (LOAD, CROSS_REF).
"""
from typing import Dict


def build_edges(service_tables, consistency_stats):
    """
    Рёбра lineage процесса.
      LOAD:      БД <сервис>.<таблица> -> валидация <сервис>.<таблица>   (rows_in = строк загружено)
      CROSS_REF: таблица слева -> таблица справа по правилу сверки      (rows_matched / mismatches из check_service)
    service_tables: {'КРС': {table: df}, 'ОРПРР': {table: df}}
    consistency_stats: {'КРС': [{rule, matched, mismatches}], ...}
    """
    from ..validators.consistency import RULES
    rule_tables = {r.name: (r.left, r.right) for rules in RULES.values() for r in rules}
    edges = []
    for service, tables in service_tables.items():
        for name, df in (tables or {}).items():
            edges.append({'edge_type': 'LOAD', 'source': f'БД {service}.{name}',
                          'target': f'Валидация {service}.{name}', 'check_name': '',
                          'rows_in': int(len(df)), 'rows_matched': None, 'mismatches': None})
    for service, stats in (consistency_stats or {}).items():
        for st in stats or []:
            left, right = rule_tables.get(st['rule'], ('?', '?'))
            edges.append({'edge_type': 'CROSS_REF', 'source': f'{service}.{left}', 'target': f'{service}.{right}',
                          'check_name': st['rule'], 'rows_in': None,
                          'rows_matched': st['matched'], 'mismatches': st['mismatches']})
    return edges
