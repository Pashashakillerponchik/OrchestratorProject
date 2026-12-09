"""
Парсер спецификации валидации из Excel файла
Извлекает типы данных и правила для каждой таблицы
"""
import pandas as pd
from pathlib import Path
from typing import Dict, List, Any

SPEC_FILE = Path('data/Валидация_входных_данных_КРС_ОРПРР_xlsx.xlsx')

# Маппинг названий таблиц в Excel на имена в БД
TABLE_MAPPINGS = {
    'КРС_trades_cf': 'ukvoodm_fxir_trades_cf',
    'КРС_trades_std': 'ukvoodm_fxir_trades_std',
    'КРС_trading_grounds': 'cbonds_trading_grounds_20261022',
    'КРС_tradings': 'cbonds_tradings_202610221706',
    'КРС_emission_ratings': 'cbonds_emission_ratings_2026102',
    'КРС_emitent_ratings': 'cbonds_emitent_ratings_20261022',
    'КРС_deriv_positions': 'ads_tis_deriv_secur_positions_d',
    'КРС_securities_portfolio': 'ads_tis_securities_portfolio_se',
    'РР_marketdata': 'calypso_marketdataexportreport_',
    'РР_cbonds_stocks': 'cbonds_stocks_202610271422',
    'v_0409634_v1': 'v_0409634_v1',
    'РР_vtb_securities_position': 'calypso_vtb_securities_position',
    'РР_cbonds_emissions': 'cbonds_emissions_202610271414',
    'РР_calypso_mrm_qrm_pao_check_li': 'calypso_mrm_qrm_pao_check_livet',
}

# Правила для типов данных по именам колонок
DATA_TYPE_RULES = {
    # Числовые поля
    'amount|sum|value|price|rate|count|quantity|volume|quota|balance|total|accrued|base|face': 'numeric',
    
    # ID и ключи
    'id|key|number|code|ticker|isin|account|position|contract|deal': 'identifier',
    
    # Даты
    'date|dt|time|dttm|from|to': 'date',
    
    # Валюты
    'currency|ccy': 'currency',
    
    # Флаги
    'flg|flag|is_|active|deleted': 'flag',
    
    # Строки по умолчанию
    '.*': 'string',
}

class SpecificationParser:
    """Парсер спецификации валидации"""
    
    def __init__(self, spec_file: Path = SPEC_FILE):
        self.spec_file = spec_file
        self.tables_spec = {}
        self._parse_all_tables()
    
    def _parse_all_tables(self):
        """Парсить спецификацию для всех таблиц"""
        for excel_sheet, db_table in TABLE_MAPPINGS.items():
            try:
                df = pd.read_excel(self.spec_file, sheet_name=excel_sheet)
                
                # Получить информацию о колонках из спецификации
                # Строка 3 (индекс 3) содержит заголовки: №, Тип проверки, Поле(я), Что проверять, Как проверять
                checks = []
                for idx in range(3, len(df)):
                    row = df.iloc[idx]
                    if pd.isna(row[0]):
                        break
                    
                    check_type = str(row[1]).strip() if pd.notna(row[1]) else ''
                    fields = str(row[2]).strip() if pd.notna(row[2]) else ''
                    
                    checks.append({
                        'type': check_type,
                        'fields': fields,
                        'description': str(row[3]).strip() if pd.notna(row[3]) else '',
                    })
                
                self.tables_spec[db_table] = {
                    'excel_sheet': excel_sheet,
                    'checks': checks,
                }
                print(f" Parsed: {excel_sheet} -> {db_table} ({len(checks)} checks)")
            except Exception as e:
                print(f"  Could not parse {excel_sheet}: {e}")
    
    def get_field_type(self, field_name: str) -> str:
        """Определить тип данных по имени поля"""
        field_lower = field_name.lower()
        
        # ISIN - специальный формат
        if 'isin' in field_lower:
            return 'isin'
        
        # CURRENCY - ISO 4217
        if 'currency' in field_lower or 'ccy' in field_lower:
            return 'currency'
        
        # ACCOUNT - 20 цифр
        if 'account' in field_lower or 'счет' in field_lower.lower():
            return 'account20'
        
        # ДАТА
        if any(x in field_lower for x in ['date', 'dt', 'time', 'дата']):
            return 'date'
        
        # ФЛАГ
        if any(x in field_lower for x in ['flg', 'flag', 'is_', 'active', 'deleted']):
            return 'flag'
        
        # ЧИСЛА
        if any(x in field_lower for x in [
            'amount', 'sum', 'value', 'price', 'rate', 'count', 'quantity',
            'volume', 'quota', 'balance', 'total', 'accrued', 'base', 'face',
            'сумма', 'количество', 'объем'
        ]):
            return 'numeric'
        
        # ID и ключи
        if any(x in field_lower for x in ['id', 'key', 'number', 'code', 'ticker']):
            return 'identifier'
        
        # Строка по умолчанию
        return 'string'
    
    def get_checks_for_table(self, table_name: str) -> List[Dict[str, Any]]:
        """Получить проверки для таблицы"""
        return self.tables_spec.get(table_name, {}).get('checks', [])


if __name__ == '__main__':
    parser = SpecificationParser()
    
    print('\n ТАБЛИЦЫ И ИХ ПРОВЕРКИ:')
    print('=' * 100)
    for db_table, spec in parser.tables_spec.items():
        print(f'\n{db_table}:')
        for check in spec['checks'][:5]:  # Первые 5 проверок
            print(f'  - {check["type"]}: {check["fields"][:50]}')
    
    print('\n ОПРЕДЕЛЕНИЕ ТИПОВ ДАННЫХ:')
    print('=' * 100)
    test_fields = ['amount', 'price', 'name', 'isin', 'currency', 'account', 'date', 'is_active']
    for field in test_fields:
        field_type = parser.get_field_type(field)
        print(f'  {field}: {field_type}')
