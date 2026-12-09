"""
Централизованная конфигурация логирования для всего приложения
"""
import logging
import logging.handlers
from pathlib import Path
from datetime import datetime

# Создать директорию для логов
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

# Имя файла лога с датой
LOG_FILE = LOG_DIR / f"orchestrator_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

# Формат логов
LOG_FORMAT = '%(asctime)s | %(name)-40s | %(levelname)-8s | %(funcName)-20s | %(message)s'
DATE_FORMAT = '%Y-%m-%d %H:%M:%S'

def setup_logging(name, level=logging.DEBUG):
    """Настроить логирование для модуля"""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Избежать дублирования обработчиков
    if logger.handlers:
        return logger
    
    # Файловый обработчик (DEBUG и выше)
    file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)
    file_handler.setFormatter(file_formatter)
    
    # Консольный обработчик (INFO и выше)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s',
        datefmt=DATE_FORMAT
    )
    console_handler.setFormatter(console_formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


# Корневой логгер
root_logger = setup_logging('orchestrator', logging.DEBUG)
root_logger.info(f"🚀 Логирование инициализировано. Файл: {LOG_FILE}")

# Логгеры для модулей
validators_logger = setup_logging('validators', logging.DEBUG)
checks_logger = setup_logging('checks', logging.DEBUG)
api_logger = setup_logging('api', logging.DEBUG)
orchestrator_logger = setup_logging('orchestrator.core', logging.DEBUG)
db_logger = setup_logging('db', logging.DEBUG)

print(f"\n📝 ВСЕ ЛОГИ БУДУТ СОХРАНЕНЫ В: {LOG_FILE}\n")
