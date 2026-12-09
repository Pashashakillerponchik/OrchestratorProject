"""
Генератор тестовых данных - заполняет СУЩЕСТВУЮЩИЕ таблицы с реальными колонками.

Согласованность между таблицами: на один запуск генерации создаётся общий пул
значений (SharedPool). Одинаковые по смыслу колонки разных таблиц берут значения
из пула, поэтому одна и та же операция (сделка, ISIN, валюта, дата отчёта, batch_ref)
совпадает во всех таблицах. Остальные колонки остаются случайными.
"""
import random
import sqlite3
from datetime import datetime, timedelta
import pandas as pd

# Корректные ISO 4217 буквенные коды (для currency-полей)
ISO_CURRENCIES = ['RUB', 'USD', 'EUR', 'CNY', 'CHF', 'GBP', 'JPY', 'KZT', 'TRY', 'HKD']
# Числовой ISO 4217 (для полей demandcurrcode / obligcurrcode / bonuscurr)
ISO_NUMERIC = ['643', '840', '978', '156', '756', '826', '392', '398', '949', '344']


def _isin_check_digit(body11):
    """Контрольная цифра ISIN (ISO 6166): буквы -> числа, затем Luhn."""
    expanded = ''.join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in body11)
    total = 0
    for i, ch in enumerate(reversed(expanded)):
        d = int(ch)
        if i % 2 == 0:  # удваиваем каждую вторую справа, начиная с последней цифры тела
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def make_valid_isin(country='RU', rng=random):
    """Сгенерировать ISIN с корректной контрольной цифрой."""
    body = ''.join(rng.choice('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ') for _ in range(9))
    body11 = country + body
    return body11 + _isin_check_digit(body11)


class SharedPool:
    """Общие значения на один запуск генерации (одинаковые по смыслу колонки разных таблиц)."""

    def __init__(self, report_date=None, rng=None, n_deals=60, n_isins=40):
        self.rng = rng or random.Random()
        # одна дата отчёта на весь пакет
        self.report_date = (report_date or datetime(2024, 10, 1)).strftime('%Y-%m-%d')
        # один batch_ref на пакет
        self.batch_ref = ''.join(self.rng.choice('0123456789ABCDEF') for _ in range(32))
        # пул сделок: одна сделка = один dealnumber во всех КРС-таблицах
        self.deals = [f'DEAL{self.rng.randint(100000, 999999)}' for _ in range(n_deals)]
        # пул ISIN: корректные по контрольной сумме
        self.isins = [make_valid_isin(self.rng.choice(['RU', 'US', 'GB', 'IE', 'DE']), self.rng)
                      for _ in range(n_isins)]

    def pick(self, seq):
        return self.rng.choice(seq)


class TestDataGenerator:
    """Генератор тестовых данных для КРС и ОРПРР"""

    # имена колонок, которые должны совпадать между таблицами
    DEAL_COLS = {'dealnumber'}
    ISIN_COLS = {'isin', 'isin_code', 'product_code_isin', 'emission_isin_code', 'underlying_product_code_isin'}
    CURRENCY_COLS = {'currency', 'trade_currency', 'paymentcurrency', 'buycurrency', 'sellcurrency',
                     'cur_name', 'settle_cur', 'trade_currency'}
    NUMERIC_CCY_COLS = {'demandcurrcode', 'obligcurrcode', 'bonuscurr', 'termnettingcurr1', 'currency_id'}
    DATE_REPORT_COLS = {'reportdate', 'rep_date', 'report_date', 'value_date', 'pos_date', 'kurs_date', 'oper_date'}
    BATCH_COLS = {'batch_ref'}

    def __init__(self, db_path, pool=None):
        self.db_path = db_path
        self.report_date = datetime(2024, 10, 1)  # Дата отчёта (для SCD2-правил)
        self.pool = pool or SharedPool(report_date=self.report_date)

    def get_table_schema(self, table_name):
        """Получить информацию о колонках таблицы"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(f"PRAGMA table_info([{table_name}])")
        columns = cursor.fetchall()
        conn.close()
        return [(col[1], col[2]) for col in columns]  # (name, type)

    def generate_value_for_column(self, col_name, col_type):
        """Генерировать значение для колонки.
        Сначала — общие поля из пула (согласованность между таблицами), затем — по имени."""
        col_lower = col_name.lower()
        p = self.pool

        # --- согласованные поля (одинаковые по смыслу во всех таблицах) ---
        if col_lower in self.DEAL_COLS:
            return p.pick(p.deals)
        if col_lower in self.ISIN_COLS:
            return p.pick(p.isins)
        if col_lower in self.NUMERIC_CCY_COLS:
            return p.pick(ISO_NUMERIC)
        if col_lower in self.CURRENCY_COLS:
            return p.pick(ISO_CURRENCIES)
        if col_lower in self.DATE_REPORT_COLS:
            return p.report_date
        if col_lower in self.BATCH_COLS:
            return p.batch_ref

        # SCD2 колонки - ВАЖНО для as-of проверок
        if 'odseffective_from_dt' in col_lower:
            days_before = random.randint(1, 365)
            return (self.report_date - timedelta(days=days_before)).strftime('%Y-%m-%d')

        elif 'odseffective_to_dt' in col_lower:
            days_after = random.randint(1, 365)
            return (self.report_date + timedelta(days=days_after)).strftime('%Y-%m-%d')

        elif 'odsdeleted_flg' in col_lower:
            return '0'

        # Обычные даты: от даты отчёта назад, чтобы не было «будущих» значений
        elif 'date' in col_lower or 'dt' in col_lower or 'time' in col_lower:
            return (self.report_date - timedelta(days=random.randint(0, 365))).strftime('%Y-%m-%d')

        # Суммы / ставки / объёмы — числа
        elif any(x in col_lower for x in ['amount', 'sum', 'price', 'rate', 'exposure', 'value', 'risk', 'limit', 'curr', 'delta', 'volatility', 'market']):
            return str(round(random.uniform(0, 1000000), 2))

        elif 'id' in col_lower or 'num' in col_lower or 'count' in col_lower or 'row' in col_lower:
            return str(random.randint(1, 10000))

        elif 'flag' in col_lower or 'flg' in col_lower or 'is_' in col_lower:
            return str(random.choice([0, 1]))

        elif 'code' in col_lower or 'name' in col_lower or 'title' in col_lower or 'desc' in col_lower or 'counterparty' in col_lower or 'company' in col_lower or 'country' in col_lower:
            return f'VALUE_{random.randint(1000, 9999)}'

        elif 'status' in col_lower or 'state' in col_lower:
            return random.choice(['ACTIVE', 'INACTIVE', 'PENDING'])

        elif 'rating' in col_lower:
            return random.choice(['AAA', 'AA', 'A', 'BBB', 'BB', 'B'])

        else:
            return f'data_{random.randint(1000, 9999)}'

    def _generate_rows(self, schema, num_rows, error_rate):
        """Общая генерация строк (КРС и ОРПРР используют одну логику)."""
        data = []
        num_errors = int(num_rows * error_rate)
        error_rows = set(random.sample(range(num_rows), num_errors)) if num_errors > 0 else set()

        for i in range(num_rows):
            row = {}
            for col_name, col_type in schema:
                if i in error_rows and random.random() < 0.5:
                    if random.choice(['missing', 'invalid']) == 'missing':
                        row[col_name] = None
                    else:
                        row[col_name] = 'ERROR_VALUE'
                else:
                    row[col_name] = self.generate_value_for_column(col_name, col_type)
            data.append(row)
        return data

    def _run(self, table_name, num_rows, error_rate):
        try:
            schema = self.get_table_schema(table_name)
            if not schema:
                return {'success': False, 'error': f'Table {table_name} not found or has no columns'}

            column_names = [col[0] for col in schema]
            data = self._generate_rows(schema, num_rows, error_rate)
            self._insert_data(table_name, data, column_names)

            rows_with_errors = {
                i for i, row in enumerate(data)
                if any(val is None or val == 'ERROR_VALUE' for val in row.values())
            }
            return {'success': True, 'rows': num_rows, 'errors': len(rows_with_errors), 'table': table_name}

        except Exception as e:
            import traceback
            return {'success': False, 'error': f"{str(e)} | {traceback.format_exc()}", 'table': table_name}

    def generate_krs_data(self, table_name, num_rows=100, error_rate=0.15):
        """Тестовые данные для КРС с ошибками (общий пул — согласованные значения)."""
        return self._run(table_name, num_rows, error_rate)

    def generate_orprr_data(self, table_name, num_rows=100, error_rate=0.15):
        """Тестовые данные для ОРПРР с ошибками (общий пул — согласованные значения)."""
        return self._run(table_name, num_rows, error_rate)

    def _insert_data(self, table_name, data, column_names):
        """Вставить данные в таблицу"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if not data:
            conn.close()
            return

        try:
            cursor.execute(f"DELETE FROM [{table_name}]")

            placeholders = ','.join(['?' for _ in column_names])
            col_names_str = ','.join([f'[{col}]' for col in column_names])
            insert_sql = f"INSERT INTO [{table_name}] ({col_names_str}) VALUES ({placeholders})"

            for row in data:
                values = tuple(row.get(col) for col in column_names)
                cursor.execute(insert_sql, values)

            conn.commit()
        finally:
            conn.close()

    def get_table_list(self, service='KRS'):
        """Получить список таблиц в БД"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()
        return tables

    def get_table_data(self, table_name, limit=1000):
        """Получить данные из таблицы"""
        conn = sqlite3.connect(self.db_path)

        try:
            df = pd.read_sql_query(f"SELECT * FROM [{table_name}] LIMIT {limit}", conn)
            conn.close()

            if df.empty:
                return {'success': True, 'table': table_name, 'columns': list(df.columns), 'data': [], 'row_count': 0}

            df = df.where(pd.notna(df), None)

            return {
                'success': True,
                'table': table_name,
                'columns': list(df.columns),
                'data': df.to_dict('records'),
                'row_count': len(df)
            }
        except Exception as e:
            conn.close()
            return {'success': False, 'table': table_name, 'error': str(e), 'columns': [], 'data': [], 'row_count': 0}
