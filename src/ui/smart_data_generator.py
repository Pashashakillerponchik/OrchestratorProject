"""
Улучшенный генератор реалистичных данных - v6 С МАППИНГОМ
Использует field_types_mapping для точного определения типов
"""
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any

try:
    from .field_types_mapping import get_field_type
except ImportError:
    from field_types_mapping import get_field_type


def today_str() -> str:
    """Дата отчёта по умолчанию — сегодня (совпадает с датой процесса в интерфейсе)."""
    return datetime.now().strftime('%Y-%m-%d')


class RealisticDataGenerator:
    """Генератор реалистичных данных по типам"""
    
    def __init__(self, seed: int = None):
        if seed is not None:
            random.seed(seed)
    
    # Справочники доменов
    # Только ISIN с корректной контрольной цифрой (проверены по ISO 6166 / Luhn)
    ISIN_PATTERNS = [
        'RU0007661625', 'US0378331005', 'GB0002634946', 'US5949181045',
        'IE00B4L5Y983', 'ES0465936054',
    ]
    
    # Только ISO 4217 буквенные коды
    CURRENCIES = ['RUB', 'USD', 'EUR', 'GBP', 'CNY', 'JPY', 'CHF', 'CZK', 'HUF', 'KZT']
    
    FLAGS = [0, 1, '0', '1', 'Y', 'N']
    
    @staticmethod
    def generate_integer(row_idx: int, min_val: int = 1, max_val: int = 999) -> str:
        """Целое число (без дробей), в допустимом диапазоне (не 0, если поле — идентификатор)"""
        lo = max(1, min_val)
        return str(random.randint(lo, max(lo, max_val)))
    
    @staticmethod
    def generate_numeric(row_idx: int, min_val: int = 0, max_val: int = 999999) -> str:
        """Положительное число с 2 знаками (сумма/ставка/цена), не отрицательное"""
        lo = max(0.01, float(min_val))
        hi = max(lo, float(max_val))
        return f'{random.uniform(lo, min(hi, 1000000.0)):.2f}'
    
    @staticmethod
    def generate_id(field_name: str, row_idx: int) -> str:
        """Генерировать ID/номер"""
        field_lower = field_name.lower()
        
        # Контрольные номера (19-20 цифр)
        if 'csn' in field_lower:
            return ''.join([str(random.randint(0, 9)) for _ in range(19)])
        # Код сделки
        elif 'deal' in field_lower and ('num' in field_lower or 'number' in field_lower):
            return f'DL{random.randint(100000, 999999)}'
        # Контрагент/код
        elif 'code' in field_lower or 'contragent' in field_lower:
            return f'CODE_{random.randint(1000, 9999)}'
        # Ticket
        elif 'ticket' in field_lower:
            return f'TICK{random.randint(10000, 99999)}'
        # Общее ID - целое число!
        else:
            return str(100000 + row_idx)
    
    @staticmethod
    def generate_isin(row_idx: int) -> str:
        """Генерировать ISIN код"""
        return random.choice(RealisticDataGenerator.ISIN_PATTERNS)
    
    @staticmethod
    def generate_currency() -> str:
        """Генерировать код валюты"""
        return random.choice(RealisticDataGenerator.CURRENCIES)
    
    @staticmethod
    def generate_account20() -> str:
        """Счёт: 20 цифр, первая не ноль (читается как текст)"""
        return str(random.randint(1, 9)) + ''.join(str(random.randint(0, 9)) for _ in range(19))

    @staticmethod
    def generate_inn() -> str:
        """ИНН: 10 или 12 цифр"""
        n = random.choice([10, 12])
        return str(random.randint(1, 9)) + ''.join(str(random.randint(0, 9)) for _ in range(n - 1))

    @staticmethod
    def generate_hex32() -> str:
        """Генерировать HEX32 (batch_ref)"""
        return ''.join([random.choice('0123456789ABCDEF') for _ in range(32)])
    
    @staticmethod
    def generate_date(row_idx: int = 0, as_string: bool = True) -> str:
        """Дата в окне до даты отчёта (ISO YYYY-MM-DD), реалистичная и не из будущего"""
        report = datetime.strptime(today_str(), '%Y-%m-%d')
        date = report - timedelta(days=random.randint(0, 365))
        return date.strftime('%Y-%m-%d')
    
    @staticmethod
    def generate_datetime(row_idx: int = 0) -> str:
        """Дата-время в окне до даты отчёта"""
        report = datetime.strptime(today_str(), '%Y-%m-%d').replace(hour=12)
        date = report - timedelta(days=random.randint(0, 365), seconds=random.randint(0, 86399))
        return date.strftime('%Y-%m-%d %H:%M:%S')
    
    @staticmethod
    def generate_flag() -> str:
        """Генерировать флаг"""
        return str(random.choice([0, 1]))
    
    @staticmethod
    def generate_name(entity_type: str = '') -> str:
        """Генерировать название сущности"""
        entity_types = ['Компания', 'Организация', 'Фонд', 'Банк', 'Фирма']
        idx = random.randint(0, 999)
        return f'{random.choice(entity_types)}_{idx:04d}'
    
    @staticmethod
    def generate_string(field_name: str, row_idx: int) -> str:
        """Генерировать строковое значение"""
        field_lower = field_name.lower()
        
        # Названия энтитетов
        if any(x in field_lower for x in ['name', 'title', 'issue', 'emitent', 'contragent', 'issuer', 'issuer_attr_']):
            return RealisticDataGenerator.generate_name()
        # Типы выбора
        elif any(x in field_lower for x in ['type_name', 'typename', '_eng', '_rus', 'kind', 'agreement', 'typename', 'type_code']):
            types = ['A', 'B', 'C', 'Standard', 'Premium', 'Basic', 'VIP']
            return random.choice(types)
        # Рейтингы
        elif any(x in field_lower for x in ['rating', 'forecast', 'scale', 'point', 'code_eng', 'code_rus', 'scale_name']):
            return random.choice(['A-', 'A+', 'BBB', 'BB', 'B', 'VIP', 'STANDARD', 'NA'])
        # Статусы и домены
        elif any(x in field_lower for x in ['status', 'state', 'kind', 'form', 'purpose', 'agreement']):
            return random.choice(['Active', 'Pending', 'Closed', 'Standard', 'Special'])
        else:
            # Остальное
            return f'STR_{row_idx:04d}'
    
    @classmethod
    def generate_value_by_type(cls, field_type: str, field_name: str, row_idx: int) -> str:
        """Генерировать значение по определённому типу"""
        
        if field_type == 'INTEGER':
            return cls.generate_integer(row_idx, min_val=1, max_val=999999)
        
        elif field_type == 'DECIMAL':
            return cls.generate_numeric(row_idx, min_val=0.01, max_val=1000000)
        
        elif field_type == 'DATE':
            return cls.generate_date(row_idx)
        
        elif field_type == 'DATETIME':
            return cls.generate_datetime(row_idx)
        
        elif field_type == 'FLAG':
            return cls.generate_flag()
        
        elif field_type == 'ISIN':
            return cls.generate_isin(row_idx)
        
        elif field_type == 'CURRENCY':
            return cls.generate_currency()
        
        elif field_type == 'ACCOUNT20':
            return cls.generate_account20()
        
        elif field_type == 'INN':
            return cls.generate_inn()
        
        elif field_type == 'HEX32':
            return cls.generate_hex32()
        
        elif field_type == 'STRING':
            return cls.generate_string(field_name, row_idx)
        
        else:
            # Fallback
            return cls.generate_string(field_name, row_idx)



# ---- Общий пул значений на один запуск генерации (согласованность между таблицами) ----
_SHARED_ISO_CCY = ['RUB', 'USD', 'EUR', 'CNY', 'CHF', 'GBP', 'JPY', 'KZT', 'TRY', 'HKD']
_SHARED_ISO_NUM = ['643', '840', '978', '156', '756', '826', '392', '398', '949', '344']


def _isin_valid(country: str = 'RU') -> str:
    """ISIN с корректной контрольной цифрой (ISO 6166, Luhn)."""
    body = country + ''.join(random.choice('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ') for _ in range(9))
    expanded = ''.join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in body)
    total = 0
    for i, ch in enumerate(reversed(expanded)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return body + str((10 - total % 10) % 10)


# ---- Правила значений по колонке (спецификация): что генерировать, чтобы валидация не ругалась ----
# Колонки, которые спецификация требует оставлять пустыми (п.17 vtb, «не использовать как входные признаки»)
EMPTY_COLS = {
    'vtb_future_contract_ctd_current_rate', 'batch_ref', 'rep_part_num', 'counterparty_short_name',
    'is_buy_sell', 'quantity', 'nominal', 'vtb_underlying_quotename', 'vtb_sg_ctd_factor',
    'vtb_commodity_resetquotename', 'notional_currency', 'product_extendedtype',
}
# Числовые колонки, где допустим только положительный id/число (не отрицательный, не строка)
POSITIVE_INT_COLS = {'trading_sessions_kinds_id', 'trading_grounds_kinds_id', 'coupon_frequency', 'coupon_type',
                     'vtb_bond_coupon_type', 'odscreate_id', 'odsupdate_id'}
# Колонки, которые по смыслу — даты, но генератор не должен давать «будущее» относительно даты отчёта
REPORT_DATE_CAP = today_str()


_EXTRA_CCY = ['AED', 'AMD', 'AUD', 'AZN', 'BRL', 'BYN', 'CAD', 'CZK', 'DKK', 'HUF', 'INR', 'KGS',
              'NOK', 'PLN', 'SEK', 'SGD', 'THB', 'TJS', 'UZS', 'ZAR']


def _table_rules(table_name: str):
    """(полное имя, CONFIG таблицы, пары дат "левая <= правая") — из самого валидатора."""
    from ..validators.table_runner import CONFIG, _full_name
    from ..validators.spec_checks import DATE_ORDER, _cfg
    full = _full_name(str(table_name))
    cfg = CONFIG.get(full, {})
    pairs = [(l, r) for l, _, r in list(cfg.get('date_order', [])) + list(_cfg(DATE_ORDER, full))]
    return full, cfg, list(dict.fromkeys(pairs))


def _configured_cols(cfg: dict) -> set:
    """Колонки, для которых валидатор настроил проверку значения (их нельзя оставлять пустыми)."""
    cols = set()
    for key in ('not_null', 'decimal_cols', 'date_cols', 'batch_ref'):
        cols.update(cfg.get(key, []))
    for key in cfg.get('unique', []):
        cols.update(key)
    return cols - set(cfg.get('empty', []))


def _violation_map(table_name: str) -> dict:
    """Для каждой колонки таблицы — значение, которое нарушает настроенную для неё проверку (CONFIG)."""
    from ..validators.table_runner import CONFIG as _CFG
    cfg = _CFG.get(table_name, {})
    v = {}
    def put(cols, val):
        for c in cols:
            v.setdefault(c, val)
    put(cfg.get('empty', []), None)
    for key in cfg.get('unique', []):
        put(key, 'DUP')                                      # одинаковое значение во всех строках -> дубли
    for left, op, right in cfg.get('date_order', []):
        put([left], '2030-01-01'); put([right], '2020-01-01')  # left > right
    for left, op, right in cfg.get('compare', []):
        put([left], '2'); put([right], '1')                    # left > right
    if cfg.get('bid_ask'):
        b, a = cfg['bid_ask']
        put([b], '2'); put([a], '1')                           # bid > ask
    for c in cfg.get('isin', []):
        put([c], 'BADISIN')
    for c in cfg.get('isin_format', []):
        put([c], 'BADISIN')
    for c in cfg.get('currency', []):
        put([c], 'ZZ1')
    for c in cfg.get('account20', []):
        put([c], '123')
    for c in cfg.get('inn', []):
        put([c], '123')
    for c in cfg.get('lei', []):
        put([c], 'BAD')
    for c in cfg.get('mic', []):
        put([c], 'mic1')
    for c in cfg.get('url', []):
        put([c], 'ftp://x')
    for c in cfg.get('text', []):
        put([c], ' x ')
    for c in cfg.get('numeric_text', []):
        put([c], 'abc')
    for c in cfg.get('batch_ref', []):
        put([c], 'bad')
    for c in cfg.get('single_value', []):
        put([c], 'ALT')                                        # разные значения в строках -> не одно значение
    put(cfg.get('not_null', []), None)   # NULL — только там, где нет более конкретного нарушения
    for c in cfg.get('decimal_cols', []) + cfg.get('date_cols', []):
        put([c], '###INVALID###VALUE###')
    return v

class SharedPool:
    """Значения, одинаковые по смыслу во всех таблицах одного запуска:
    сделка (dealnumber), ISIN, валюта, дата отчёта, batch_ref."""

    def __init__(self, report_date: str = None):
        report_date = report_date or today_str()
        self.report_date = report_date
        self.rd = datetime.strptime(report_date[:10], '%Y-%m-%d')
        self.counts = {}      # полное имя таблицы -> сколько строк сгенерировано (для ссылок)
        self.batch_ref = ''.join(random.choice('0123456789ABCDEF') for _ in range(32))
        # уникальные номера сделок (один на строку, без дублей в пределах пула)
        self.deals = [f'DEAL{n}' for n in random.sample(range(100000, 999999), 100000)]
        self.isins = [_isin_valid(random.choice(['RU', 'US', 'GB', 'IE', 'DE'])) for _ in range(40)]
        # атрибуты операции по ISIN: одинаковы во всех таблицах (позиция ↔ справочник)
        self.isin_attr = {}
        for i, isin in enumerate(self.isins):
            self.isin_attr[isin] = {
                # по номеру, чтобы таблица лимитов из того же числа строк покрывала все валюты позиций
                'ccy': _SHARED_ISO_CCY[i % len(_SHARED_ISO_CCY)],
                'maturity': (self.rd + timedelta(days=random.randint(30, 3650))).strftime('%Y-%m-%d'),
                'inn': str(random.randint(1000000000, 9999999999)),   # ИНН эмитента, 10 цифр
            }

    def pick(self, seq):
        return random.choice(seq)

    def quote_pair(self, row_idx: int):
        """Пара (bid, ask) для строки: ask >= bid, оба положительные, с 2 знаками."""
        rng = random.Random(row_idx * 7919 + 13)  # детерминированно по строке
        bid = round(rng.uniform(50.0, 150.0), 2)
        spread = round(rng.uniform(0.01, 2.0), 2)
        return (bid, round(bid + spread, 2))

    def value_for(self, col: str, row_idx: int = 0):
        """Вернуть общее значение для колонки или None, если колонка не общая."""
        c = col.lower()
        isin = self.isins[row_idx % len(self.isins)]
        attr = self.isin_attr[isin]
        # атрибуты операции (одна операция = один ISIN): валюта, дата погашения, ИНН эмитента
        # котировка: bid (buying_quote) <= ask (selling_quote) в одной строке (КРС_tradings п.7)
        if c in ('buying_quote', 'selling_quote'):
            bid = self.quote_pair(row_idx)[0]
            return bid if c == 'buying_quote' else self.quote_pair(row_idx)[1]
        if c in ('trade_currency', 'currency_name') :
            return attr['ccy']
        if c in ('maturity_date', 'maturitydate') and 'maturity' in c:
            return attr['maturity']
        if c in ('issuer_attr_inn', 'emitent_inn'):
            return attr['inn']
        if c == 'dealnumber':
            return self.deals[row_idx % len(self.deals)]  # уникален в пределах 5000 строк
        if c in ('isin', 'isin_code', 'product_code_isin', 'emission_isin_code', 'underlying_product_code_isin'):
            return self.isins[row_idx % len(self.isins)]
        if c in ('demandcurrcode', 'obligcurrcode', 'bonuscurr', 'termnettingcurr1', 'currency_id'):
            return _SHARED_ISO_NUM[row_idx % len(_SHARED_ISO_NUM)]
        if c in ('currency', 'trade_currency', 'paymentcurrency', 'buycurrency', 'sellcurrency',
                 'cur_name', 'settle_cur', 'tradecurrency'):
            return _SHARED_ISO_CCY[row_idx % len(_SHARED_ISO_CCY)]
        if c in ('reportdate', 'rep_date', 'report_date', 'value_date', 'pos_date', 'kurs_date', 'oper_date'):
            return self.report_date
        if c == 'batch_ref':
            return self.batch_ref
        if c == 'name':
            # имя котировки уникально в пакете (РР_marketdata п.5)
            return f'QUOTE_{row_idx:06d}'
        return None


class SmartDataGenerator:
    """Генератор данных с использованием маппинга типов"""
    
    def __init__(self, spec_parser=None, seed: int = None):
        if seed is not None:
            random.seed(seed)
        self.spec_parser = spec_parser
        self.data_gen = RealisticDataGenerator()
        self.pool = SharedPool()

    def reset_pool(self, report_date: str = None):
        report_date = report_date or today_str()
        """Новый общий пул на весь запрос генерации (вызывать один раз перед всеми таблицами)."""
        self.pool = SharedPool(report_date=report_date)
    
    def _key_value(self, table: str, col: str, row_idx: int):
        """Ключи и ссылки: одна строка с номером i = одна и та же операция во всех таблицах."""
        counts = self.pool.counts
        if col == 'id':
            return str(1 + row_idx if 'trading_grounds' in table else 100000 + row_idx)
        if col == 'trading_ground_id':               # ссылка на grounds.id
            return str(1 + row_idx % counts.get('cbonds_trading_grounds_20261022', 1))
        if col == 'emission_id':
            return str(200000 + row_idx)
        if col in ('emitent_id', 'emission_emitent_id'):
            return str(300000 + row_idx)
        if col == 'emission_emitent_country_id':
            return str(1 + row_idx % 50)
        if col in ('position_id', 'trade_id', 'calypso_id'):
            return str(500000 + row_idx)
        if col in ('rec_num', 'rep_part_num'):
            return str(1 + row_idx)
        if col == 'quote_name':                      # ссылка на market_data.name
            n = counts.get('calypso_marketdataexportreport_')
            return f'QUOTE_{(row_idx % n if n else row_idx):06d}'
        if col == 'book':
            return f'BOOK_{row_idx % 5}'
        if col == 'book_legal_entity':
            return f'LE_{row_idx % 3}'
        if col == 'cur_name':                        # уникальна в лимитах, первые 10 = валюты позиций
            codes = _SHARED_ISO_CCY + _EXTRA_CCY
            if row_idx < len(codes):
                return codes[row_idx]
            k = row_idx - len(codes)
            return f'{chr(ord("B") + k // 100 % 25)}{k % 100:02d}'
        return None

    def _checked_value(self, cfg: dict, col: str, row_idx: int):
        """Значение, проходящее настроенную для колонки проверку (независимо от get_field_type)."""
        rd = self.pool.rd
        low, high = self.pool.quote_pair(row_idx)
        pairs = [cfg.get('bid_ask'), ('buying_quote', 'selling_quote')]
        pairs += [(l, r) for l, _, r in cfg.get('compare', [])]
        for pair in filter(None, pairs):             # левая <= правой
            if col == pair[0]:
                return f'{low:.2f}'
            if col == pair[1]:
                return f'{high:.2f}'
        if col == 'mid':
            return f'{(low + high) / 2:.3f}'
        if col in cfg.get('account20', []):
            return self.data_gen.generate_account20()
        if col in cfg.get('lei', []):
            alnum = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
            return ''.join(random.choice(alnum) for _ in range(18)) + f'{random.randint(0, 99):02d}'
        if col in cfg.get('mic', []):
            return random.choice(['MISX', 'XNYS', 'XLON', 'XETR'])
        if col in cfg.get('url', []):
            return f'https://exchange{row_idx}.example.com'
        if col in cfg.get('decimal_cols', []):
            return self.data_gen.generate_numeric(row_idx, min_val=1)
        shared = self.pool.value_for(col, row_idx)   # ISIN, валюта, дата отчёта, ИНН, сделка
        if shared is not None:
            return shared
        if col in cfg.get('inn', []):
            return self.data_gen.generate_inn()
        if col in cfg.get('isin', []):
            return self.pool.isins[row_idx % len(self.pool.isins)]
        if col in cfg.get('currency', []):
            return _SHARED_ISO_CCY[row_idx % len(_SHARED_ISO_CCY)]
        if col in cfg.get('date_cols', []):
            return (rd - timedelta(days=random.randint(0, 365))).strftime('%Y-%m-%d')
        return None

    def generate_row(self, table_name: str, columns: List[str], row_idx: int) -> Dict[str, Any]:
        """Генерировать одну строку данных"""
        from ..validators.checks import _field_type, _is_cbonds_id_table
        from ..validators.currency_map import ALL_CURRENCY_MAP
        table, cfg, date_pairs = _table_rules(table_name)
        required = _configured_cols(cfg)
        rd = self.pool.rd
        row_dict = {}

        for col in columns:
            c = col.lower()
            # пусто по спецификации — но только если валидатор не требует значения в этой таблице
            if c in EMPTY_COLS and col not in required:
                row_dict[col] = None
                continue
            if c == 'batch_ref':
                row_dict[col] = self.pool.batch_ref
                continue
            # Cbonds: currency / currency_id — внутренний id из справочника, а не ISO-код
            if c in ('currency', 'currency_id', 'payment_currency_id') and _is_cbonds_id_table(table):
                row_dict[col] = random.choice(list(ALL_CURRENCY_MAP.keys()))
                continue
            if c in POSITIVE_INT_COLS:
                row_dict[col] = str(random.randint(1, 20))
                continue
            if c in ('partition_val', 'partition_month'):
                row_dict[col] = rd.strftime('%Y-%m')
                continue
            if c == 'maturitydate':
                row_dict[col] = (rd + timedelta(days=random.randint(1, 3650))).strftime('%Y-%m-%d')
                continue
            if c == 'operdate':
                row_dict[col] = rd.strftime('%Y-%m-%d')
                continue
            if c == 'updating_date':
                row_dict[col] = (rd - timedelta(days=random.randint(0, 365))).strftime('%Y-%m-%d')
                continue
            if c == 'created_at':
                row_dict[col] = (rd - timedelta(days=random.randint(366, 1095))).strftime('%Y-%m-%d')
                continue

            value = self._key_value(table, c, row_idx)
            if value is None:
                value = self._checked_value(cfg, col, row_idx)
            if value is None:
                # тип определяем так же, как валидатор
                field_type = _field_type(col, get_field_type)
                if field_type == 'DATE':
                    value = (rd - timedelta(days=random.randint(0, 365))).strftime('%Y-%m-%d')
                else:
                    value = self.data_gen.generate_value_by_type(field_type, col, row_idx)
            row_dict[col] = value

        # порядок дат: двигаем только левую (раннюю); два прохода — для цепочек a <= b <= c
        for _ in range(2):
            for left, right in reversed(date_pairs):
                if row_dict.get(left) and row_dict.get(right) and row_dict[left][:10] > row_dict[right][:10]:
                    end = datetime.strptime(row_dict[right][:10], '%Y-%m-%d')
                    row_dict[left] = (end - timedelta(days=random.randint(1, 365))).strftime('%Y-%m-%d')

        # SCD2: текущая открытая версия на дату отчёта (as-of), согласованные флаги и даты
        if {'odseffective_from_dt', 'odseffective_to_dt', 'odsdeleted_flg'} <= set(columns):
            row_dict['odseffective_from_dt'] = (rd - timedelta(days=random.randint(1, 365))).strftime('%Y-%m-%d')
            row_dict['odseffective_to_dt'] = '5999-12-31'
            row_dict['odsdeleted_flg'] = '0'
            if 'odsis_active_flg' in columns:
                row_dict['odsis_active_flg'] = '1'
        return row_dict

    @staticmethod
    def _corrupt_value(col: str, violations: dict = None, row_idx: int = 0):
        """Испорченное значение: нарушение настроенной проверки колонки, иначе маркер (типизированные) / NULL."""
        if violations and col in violations:
            if violations[col] == 'ALT':
                return 'V1' if row_idx % 2 == 0 else 'V2'
            return violations[col]
        return None if get_field_type(col) == 'STRING' else '###INVALID###VALUE###'

    def generate_rows(self, table_name: str, columns: List[str], num_rows: int, error_rows: List[int] = None, all_columns: bool = False) -> List[Dict[str, Any]]:
        """Генерировать множество строк с опциональной инъекцией ошибок"""
        rows = []
        error_rows = error_rows or []
        
        full, cfg, _ = _table_rules(table_name)
        self.pool.counts[full] = num_rows
        violations = _violation_map(full) if all_columns else {}
        # Определить валидируемые колонки (DATE, DECIMAL, INTEGER)
        typed = set(cfg.get('decimal_cols', [])) | set(cfg.get('date_cols', [])) | set(cfg.get('isin', []))
        validatable_cols = [col for col in columns
                            if col in typed or get_field_type(col) in ['DATE', 'DECIMAL', 'INTEGER', 'ISIN']]
        
        for row_idx in range(num_rows):
            row_dict = self.generate_row(table_name, columns, row_idx)
            
            # Инъектировать ошибку ТОЛЬКО в валидируемые колонки
            if all_columns:
                for col in columns:
                    row_dict[col] = self._corrupt_value(col, violations, row_idx)
            elif row_idx in error_rows and validatable_cols:
                col_to_corrupt = random.choice(validatable_cols)
                row_dict[col_to_corrupt] = '###INVALID###VALUE###'
            
            rows.append(row_dict)
        
        return rows


if __name__ == '__main__':
    # Тест
    print('🧪 ТЕСТИРОВАНИЕ ГЕНЕРАТОРА v6 С МАППИНГОМ')
    print('=' * 100)
    
    gen = SmartDataGenerator()
    
    # Тестовые колонки - реальные проблемные случаи
    columns = [
        'type_coup_rate',           # INTEGER (type_*)
        'volume_pzt_overvalue',     # DECIMAL (volume, price, overvalue)
        'amount',                    # DECIMAL (amount)
        'auction_type_id',          # INTEGER (*_id)
        'country',                   # INTEGER
        'bid', 'ask',                # DECIMAL (финансовые)
        'booking_date',              # DATE
        'isin',                      # ISIN
        'currency',                  # CURRENCY
        'batch_ref',                 # HEX32
        'processed_ts',              # DATETIME
        'account',                   # ACCOUNT20
        'inn',                       # INN
        'is_active',                 # FLAG
        'contract_name',             # STRING
    ]
    
    print(f'\nГенерация 3 строк (ВСЕ ТИПЫ ПРАВИЛЬНЫЕ):')
    print('=' * 100)
    
    rows = gen.generate_rows('test_table', columns, 3)
    for i, row in enumerate(rows):
        print(f'\nRow {i}:')
        for col, val in row.items():
            # Определить тип для информации
            field_type = get_field_type(col)
            print(f'  {col:30} [{field_type:12}]: {str(val)[:40]}')
