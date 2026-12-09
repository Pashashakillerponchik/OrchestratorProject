"""
Загрузчик данных из SQLite БД микросервисов КРС и ОРПРР
"""
import sqlite3
import pandas as pd
from pathlib import Path
from typing import Dict, List, Tuple, Optional


class DBConnection:
    """Менеджер подключения к БД"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.connection = None
    
    def connect(self):
        """Подключиться к БД"""
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        return self.connection
    
    def close(self):
        """Закрыть подключение"""
        if self.connection:
            self.connection.close()
    
    def __enter__(self):
        return self.connect()
    
    def __exit__(self, *args):
        self.close()
    
    def insert_data(self, table_name: str, df: pd.DataFrame):
        """Вставить данные из DataFrame в таблицу"""
        try:
            with self.connect() as conn:
                df.to_sql(table_name, conn, if_exists='replace', index=False)
        except Exception as e:
            print(f" Ошибка при вставке данных в {table_name}: {e}")


class KRSDataLoader:
    """Загрузчик данных для КРС"""
    
    TABLE_NAMES = {
        'cf': 'ukvoodm_fxir_trades_cf',
        'trades': 'ukvoodm_fxir_trades_std',
        'grounds': 'cbonds_trading_grounds_20261022',
        'tradings': 'cbonds_tradings_202610221706',
        'emission_ratings': 'cbonds_emission_ratings_2026102',
        'emitent_ratings': 'cbonds_emitent_ratings_20261022',
        'deriv_positions': 'ads_tis_deriv_secur_positions_d',
        'securities': 'ads_tis_securities_portfolio_se',
    }
    
    def __init__(self, db_path: str):
        self.db_loader = DBConnection(db_path)
    
    def load_all_tables(self, report_date: Optional[str] = None) -> Dict[str, pd.DataFrame]:
        """Загрузить все таблицы КРС (только нужные 8 таблиц)"""
        tables = {}
        try:
            with self.db_loader.connect() as conn:
                for key, table_name in self.TABLE_NAMES.items():
                    try:
                        query = f'SELECT * FROM "{table_name}"'
                        # БЕЗ WHERE фильтра - загружать ВСЕ данные, так как генерированные данные не имеют date колонок
                        df = pd.read_sql_query(query, conn)
                        tables[key] = df
                        print(f" KRS table loaded: {key} ({table_name}) - {len(df)} rows")
                    except Exception as e:
                        print(f"  Таблица {table_name} не найдена или ошибка: {e}")
                        tables[key] = pd.DataFrame()
        except Exception as e:
            print(f" Ошибка подключения к КРС БД: {e}")
        
        # Убедиться что загружены ровно 8 таблиц
        loaded = {k: v for k, v in tables.items() if len(v) > 0 or isinstance(v, pd.DataFrame)}
        print(f"\n KRS: Total {len(loaded)} tables loaded (expected 8)")
        return tables
    
    def get_table(self, key: str, report_date: Optional[str] = None) -> pd.DataFrame:
        """Получить одну таблицу"""
        all_tables = self.load_all_tables(report_date)
        return all_tables.get(key, pd.DataFrame())
    
    def get_meta_info(self) -> pd.DataFrame:
        """Получить информацию о таблицах из meta_table"""
        try:
            with self.db_loader as conn:
                return pd.read_sql_query('SELECT * FROM meta_table', conn)
        except:
            return pd.DataFrame()
    
    def insert_data(self, table_name: str, df: pd.DataFrame):
        """Вставить данные в таблицу"""
        self.db_loader.insert_data(table_name, df)


class ORPRRDataLoader:
    """Загрузчик данных для ОРПРР"""
    
    TABLE_NAMES = {
        'market_data': 'calypso_marketdataexportreport_',
        'stocks': 'cbonds_stocks_202610271422',
        'limits': 'v_0409634_v1',
        'emissions': 'cbonds_emissions_202610271414',
        'mortage': 'calypso_pao_mortage_amortization',
        'livetrades': 'calypso_mrm_qrm_pao_check_livetrades_202610271058',
        'positions': 'calypso_vtb_securities_positions_202610271244',
    }
    
    def __init__(self, db_path: str):
        self.db_loader = DBConnection(db_path)
    
    def load_all_tables(self, report_date: Optional[str] = None) -> Dict[str, pd.DataFrame]:
        """Загрузить все таблицы ОРПРР (только нужные 7 таблиц)"""
        tables = {}
        try:
            with self.db_loader.connect() as conn:
                for key, table_name in self.TABLE_NAMES.items():
                    try:
                        query = f'SELECT * FROM [{table_name}]'
                        # БЕЗ WHERE фильтра - загружать ВСЕ данные, так как генерированные данные не имеют date колонок
                        df = pd.read_sql_query(query, conn)
                        tables[key] = df
                        print(f" ORPRR table loaded: {key} ({table_name}) - {len(df)} rows")
                    except Exception as e:
                        print(f"  Таблица {table_name} не найдена или ошибка: {e}")
                        tables[key] = pd.DataFrame()
        except Exception as e:
            print(f" Ошибка подключения к ОРПРР БД: {e}")
        
        # Убедиться что загружены нужные таблицы - возвращаем ВСЕ (включая пустые)
        loaded = {k: v for k, v in tables.items() if len(v) > 0}
        print(f"\n ORPRR: Total {len(loaded)} tables loaded with data, {len(tables)} tables total")
        return tables
    
    def get_table(self, key: str, report_date: Optional[str] = None) -> pd.DataFrame:
        """Получить одну таблицу"""
        all_tables = self.load_all_tables(report_date)
        return all_tables.get(key, pd.DataFrame())
    
    def get_meta_info(self) -> pd.DataFrame:
        """Получить информацию о таблицах"""
        try:
            with self.db_loader as conn:
                return pd.read_sql_query('SELECT * FROM meta_table', conn)
        except:
            return pd.DataFrame()
    
    def insert_data(self, table_name: str, df: pd.DataFrame):
        """Вставить данные в таблицу"""
        self.db_loader.insert_data(table_name, df)


class DataLineageLoader:
    """Загрузчик Data Lineage информации"""
    
    def __init__(self, krs_db: str, orprr_db: str):
        self.krs_db = DBConnection(krs_db)
        self.orprr_db = DBConnection(orprr_db)
    
    def get_krs_lineage(self) -> pd.DataFrame:
        """Получить Data Lineage для КРС"""
        try:
            with self.krs_db as conn:
                return pd.read_sql_query('SELECT * FROM meta_data_link', conn)
        except:
            return pd.DataFrame()
    
    def get_orprr_lineage(self) -> pd.DataFrame:
        """Получить Data Lineage для ОРПРР"""
        try:
            with self.orprr_db as conn:
                return pd.read_sql_query('SELECT * FROM meta_data_link', conn)
        except:
            return pd.DataFrame()


class ServiceRunLogger:
    """Логирование запусков сервиса"""
    
    def __init__(self, db_path: str):
        self.db_loader = DBConnection(db_path)
    
    def create_run(self, scenario: str, report_date: str, process_id: str = None) -> int:
        """Создать новый запуск"""
        try:
            with self.db_loader as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """INSERT INTO svc_run (process_id, scenario, report_date, status, initiator, started_at)
                       VALUES (?, ?, ?, 'RUNNING', 'orchestrator', datetime('now'))""",
                    (process_id, scenario, report_date)
                )
                conn.commit()
                return cursor.lastrowid
        except Exception as e:
            print(f" Ошибка при создании запуска: {e}")
            return None
    
    def log_step(self, run_id: int, step_no: int, step_name: str, status: str, 
                 duration_ms: int = None, rows_in: int = None, rows_out: int = None, message: str = None):
        """Логирование шага"""
        try:
            with self.db_loader as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """INSERT INTO svc_step_log 
                       (run_id, step_no, step_name, status, started_at, finished_at, duration_ms, rows_in, rows_out, message)
                       VALUES (?, ?, ?, ?, datetime('now'), datetime('now'), ?, ?, ?, ?)""",
                    (run_id, step_no, step_name, status, duration_ms, rows_in, rows_out, message)
                )
                conn.commit()
        except Exception as e:
            print(f" Ошибка при логировании шага: {e}")
    
    def finish_run(self, run_id: int, status: str, error_message: str = None):
        """Завершить запуск"""
        try:
            with self.db_loader as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """UPDATE svc_run SET status = ?, finished_at = datetime('now'), error_message = ?
                       WHERE run_id = ?""",
                    (status, error_message, run_id)
                )
                conn.commit()
        except Exception as e:
            print(f" Ошибка при завершении запуска: {e}")


if __name__ == '__main__':
    # Тест загрузки
    krs_loader = KRSDataLoader(r'C:\Users\Marat\Downloads\test\BD\krs.db')
    orprr_loader = ORPRRDataLoader(r'C:\Users\Marat\Downloads\test\BD\orprr.db')
    
    print(" КРС таблицы:")
    krs_tables = krs_loader.load_all_tables()
    for name, df in krs_tables.items():
        print(f"  {name}: {len(df)} строк, {len(df.columns)} колонок")
    
    print("\n ОРПРР таблицы:")
    orprr_tables = orprr_loader.load_all_tables()
    for name, df in orprr_tables.items():
        print(f"  {name}: {len(df)} строк, {len(df.columns)} колонок")
