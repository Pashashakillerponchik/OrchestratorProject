"""
Конфигурация проекта - пути и константы
"""
from pathlib import Path
import os

# Получить корневую директорию проекта
PROJECT_ROOT = Path(__file__).parent.absolute()

# Директории
DATA_DIR = PROJECT_ROOT / "data"
BD_DIR = PROJECT_ROOT / "BD"
DOCS_DIR = PROJECT_ROOT / "docs"
SRC_DIR = PROJECT_ROOT / "src"

# БД пути
KRS_DB = Path(os.environ.get("KRS_DB_PATH", BD_DIR / "krs.db"))
ORPRR_DB = Path(os.environ.get("ORPRR_DB_PATH", BD_DIR / "orprr.db"))
PROCESS_DB = Path(os.environ.get("PROCESS_DB_PATH", BD_DIR / "process.db"))
# HTTP-сервисы валидации. Пусто — валидация выполняется внутри оркестратора.
KRS_SERVICE_URL = os.environ.get("KRS_SERVICE_URL", "")    # например http://127.0.0.1:5101
ORPRR_SERVICE_URL = os.environ.get("ORPRR_SERVICE_URL", "")  # например http://127.0.0.1:5102

# Excel файлы (если есть)
EXCEL_KRS = DATA_DIR / "КРС.xlsx"
EXCEL_ORPRR = DATA_DIR / "ОРПРР.xlsx"

# API конфигурация
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "5000"))
API_DEBUG = os.getenv("API_DEBUG", "False").lower() == "true"

# Таблицы КРС
KRS_TABLES = [
    'ukvoodm_fxir_trades_cf',
    'ukvoodm_fxir_trades_std',
    'cbonds_trading_grounds_20261022',
    'cbonds_tradings_202610221706',
    'cbonds_emission_ratings_2026102',
    'cbonds_emitent_ratings_20261022',
    'ads_tis_deriv_secur_positions_d',
    'ads_tis_securities_portfolio_se'
]

# Таблицы ОРПРР
ORPRR_TABLES = [
    'calypso_marketdataexportreport_',
    'cbonds_stocks_202610271422',
    'v_0409634_v1',
    'cbonds_emissions_202610271414',
    'calypso_vtb_securities_positions_202610271244',
    'calypso_mrm_qrm_pao_check_livetrades_202610271058',
    'calypso_pao_mortage_amortization'
]

# Создать директории если их нет
for dir_path in [BD_DIR, DATA_DIR, DOCS_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)
