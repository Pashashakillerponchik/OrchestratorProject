# Описание файлов проекта

Документ описывает каждый файл репозитория: назначение, основные сущности и связи с другими модулями. Общая архитектура и запуск — в `README.md`.

Файлы сборки фронтенда (`src/ui/static/`) и служебные (`node_modules/`, `__pycache__/`, `.vs/`, `logs/`) не описываются: они генерируются автоматически.

---

## Корень проекта

| Файл | Назначение |
|---|---|
| `run_web.py` | **Точка входа.** Загружает листы `data/КРС.xlsx` и `data/ОРПРР.xlsx` в `BD/krs.db` и `BD/orprr.db` (функция `load_excel_to_db`), создаёт `Orchestrator` и `OrchestratorAPI` и запускает веб-сервер на порту 5000. Содержит вспомогательные `_load_excel_file` и `_to_text` (читают значения ячеек, счета и CSN сохраняются текстом). |
| `config.py` | Пути проекта: `KRS_DB`, `ORPRR_DB`, `EXCEL_KRS`, `EXCEL_ORPRR`, списки таблиц `KRS_TABLES` и `ORPRR_TABLES`, параметры API (`API_HOST`, `API_PORT`). Создаёт каталоги `BD/`, `data/`, `docs/`. |
| `logger_config.py` | Функция `setup_logging(name, level)` — единая настройка логирования; пишет в консоль и в файлы `logs/`. Используется оркестратором, API и валидаторами. |
| `demo_consistency.py` | Демонстрация сверки одной операции между таблицами на синтетических данных (`python demo_consistency.py`). Использует `check_service` из `validators/consistency.py`. Не входит в рабочий поток. |
| `cleanup_db.py` | Разовый скрипт: открывает `BD/orprr.db` и очищает его (вручную, по необходимости). Не импортируется другими модулями. |
| `.gitignore` | Правила игнорирования: `node_modules/`, `__pycache__/`, `.vs/`, `BD/*.db`, `logs/`, `src/ui/static/`, резервные копии. |
| `docs/README.md` | Основная документация: архитектура, запуск, валидация, API, интерфейс. |
| `docs/FILES.md` | Этот файл. |
| `data/КРС.xlsx`, `data/ОРПРР.xlsx` | Исходные выгрузки: каждый лист — таблица БД. Из них `run_web.py` формирует `BD/*.db`. |
| `data/Валидация_входных_данных_КРС_ОРПРР_xlsx.xlsx` | Спецификация правил: по листу на таблицу, колонки «Что проверять» и «Как проверять» (имена проверок `chk_*`), лист «Сквозные проверки», лист «Проверка на Python» с кодом проверок. |
| `BD/krs.db`, `BD/orprr.db` | SQLite-базы: данные КРС и ОРПРР, создаются из Excel и генератором. |

---

## `src/` — пакеты верхнего уровня

| Файл | Назначение |
|---|---|
| `src/__init__.py` | Инициализация пакета; реэкспортирует основные классы (`Orchestrator`, валидаторы, `Issue`, `ValidationResult`, `DataLineageRepository`). |
| `src/analytics/__init__.py` | Пакет аналитики (пустой маркер). |
| `src/analytics/analytics.py` | Классы аналитики: `DataQualityAnalytics` (полнота, ссылочная целостность, оценка качества), `PerformanceAnalytics` (узкие места и успешность процессов), `ArchitectureRecommendations`. **Не подключён** к веб-сервису и валидации — используется только при явном вызове. |
| `src/db/__init__.py` | Маркер пакета. |
| `src/db/db_loader.py` | Загрузчики из SQLite: `DBConnection` (подключение), `KRSDataLoader` и `ORPRRDataLoader` (`load_all_tables` — все таблицы по коротким ключам `TABLE_NAMES`, например `cf`, `market_data`). Используются оркестратором и аналитикой. |
| `src/generators/__init__.py` | Маркер пакета. |
| `src/generators/data_generator.py` | Старый генератор `TestDataGenerator`. **Не используется** веб-сервером (генерация идёт через `ui/smart_data_generator.py`). Оставлен как альтернативная реализация. |
| `src/models/__init__.py` | Маркер пакета. |
| `src/models/issue.py` | Класс `Issue` — одна найденная проблема: `severity` (`BLOCK`, `ROW`, `WARN`), `check` (имя проверки), `message`, `row`, `table`. `to_dict` отдаёт поле `type` (тип проверки) и `column` (извлекается из сообщения). |
| `src/models/validation_result.py` | Класс `ValidationResult` — итог проверки набора таблиц: список `issues`, `blocking_issues`, `tables_validated`, методы `add_issue`, `finish`, `to_dict`. |
| `src/orchestrator/__init__.py` | Маркер пакета. |
| `src/orchestrator/orchestrator.py` | Класс `Orchestrator` — оркестрация процесса: загрузка таблиц из БД, валидация КРС и ОРПРР, сквозные проверки (`cross_service_validation`), вычисление статуса (`COMPLETED`/`FAILED` по блокирующим ошибкам), реестр процессов `process_registry` (в памяти). Главный метод — `process_orchestration_flow`. |
| `src/orchestrator/lineage_tracker.py` | Класс `DataLineageRepository` — граф происхождения данных между таблицами (upstream/downstream). Используется `api.py` и `run_web.py`. |
| `src/validators/__init__.py` | Маркер пакета. |

---

## `src/validators/` — правила валидации

| Файл | Назначение |
|---|---|
| `base_validator.py` | Абстрактный класс `BaseValidator`: общая логика создания `ValidationResult` и сохранения истории. Родитель `KRSValidator` и `ORPRRValidator`. |
| `krs_validator.py` | `KRSValidator` — валидация таблиц КРС: вызывает `chk_all_columns_by_type`, `run_table_checks`, `run_spec_checks`, проверки NULL, дат, чисел, ERROR_VALUE/`###INVALID###`, сверку операций. Список таблиц — `get_required_tables`. |
| `orprr_validator.py` | `ORPRRValidator` — то же для ОРПРР (с SCD2-проверкой `chk_scd2_asof`). |
| `checks.py` | **Библиотека всех функций проверок** `chk_*` (A2–A34 из спецификации): `chk_not_null`, `chk_date`, `chk_decimal`, `chk_isin` (с контрольной суммой ISO 6166), `chk_currency`, `chk_account20`, `chk_inn`, `chk_lei`, `chk_mic`, `chk_url`, `chk_scd2_asof`, `chk_compare_cols` и др. Также `chk_all_columns_by_type` — проверка по типу колонки (ISIN, валюты, Unix-даты, id Cbonds). |
| `table_runner.py`* | *Раннер `run_table_checks(table_name, df)` и словарь `CONFIG` (какие проверки применять к каким колонкам каждой таблицы). В текущей рабочей копии **отсутствует**: файл создан в другом репозитории (`MyResult`) и в `OrchestratorProject` не перенесён.* |
| `spec_checks.py` | Проверки из спецификации поверх `checks.py`: `chk_unique_keys` (A6, `UNIQUE_KEYS`), `chk_date_order_spec` (A11, `DATE_ORDER`), `chk_bid_ask_spec` (A18), `chk_stub_none` (заглушка `(None)`), `chk_conditional_required` (A23). Точка входа — `run_spec_checks`. |
| `cross_checks.py` | Сквозные проверки между КРС и ОРПРР: `chk_report_dates` (A28, одна дата отчёта), `chk_batch_completeness` (A27, комплектность), `chk_batch_ref` (A24), ссылочная целостность (`_ref_check`, A15). Точка входа — `run_cross_checks`; нормализует короткие ключи загрузчика в полные имена таблиц. |
| `consistency.py` | Сверка одной операции между таблицами: правила `KRS_RULES` и `ORPRR_RULES` (например, валюта, дата погашения и ИНН позиции должны совпасть со справочником). Точка входа — `check_service`. Используется в валидаторах и в API `/api/consistency`. |
| `currency_map.py` | Справочник валют Cbonds: `CBONDS_CURRENCY_TO_ISO` (69 соответствий из данных), `BY_COUNTRY` (42 соответствия по стране — требуют проверки), `ALL_CURRENCY_MAP` (объединение). Используется `checks.py` и генератором. |
| `table_specs.py` | Таблично-специфичные описания правил. **Не используется** ни одним модулем (импортов нет). |

---

## `src/ui/` — API, генерация данных и фронтенд

| Файл | Назначение |
|---|---|
| `__init__.py` | Маркер пакета. |
| `api.py` | **REST API на Flask** (`OrchestratorAPI`): маршруты `/api/validate/orchestrate`, `/api/processes`, `/api/data/incorrect`, `/api/consistency`, `/api/data/tables`, `/api/data/table-data`, `/api/data/generate`, `/api/data/reset`, `/api/dashboard/summary`, `/api/health`. Отдаёт React-сборку (`/`, `/dashboard`, `/assets/<file>`) из `static/`. Swagger подключён через `swagger.py`. |
| `field_types_mapping.py` | `get_field_type(column)` — определяет тип колонки по имени: `DATE`, `ISIN`, `INN`, `HEX32`, `DECIMAL`, `CURRENCY`, `ACCOUNT20`, `FLAG`, `STRING`. Есть явные исключения (`cost_in_bookdate`, `number_of_trades_on_issue_date`). Используется валидаторами и генератором. |
| `smart_data_generator.py` | **Генератор тестовых данных** `SmartDataGenerator`, `SharedPool` и `RealisticDataGenerator`. Общий пул на запрос: одна дата отчёта, один `batch_ref`, уникальные сделки, ISIN с корректной контрольной цифрой, согласованные атрибуты выпуска и эмитента. Ошибки ставятся как `###INVALID###VALUE###` в заданное число строк. |
| `spec_parser.py` | `SpecificationParser` — читает спецификацию из `data/Валидация_…xlsx` (типы полей и правила по таблицам). Создаётся в `api.py`. |
| `swagger.py` | Конфигурация Swagger UI (`SWAGGER_SPEC`) для `/apidocs`. |
| `static/` | *Сборка фронтенда (`npm run build`), генерируется автоматически и в git не хранится.* |
| `frontend/` | React-приложение (Vite). Подробности ниже. |

### Фронтенд: `src/ui/frontend/`

| Файл | Назначение |
|---|---|
| `package.json`, `package-lock.json` | Зависимости: `react`, `react-dom`, `axios`; сборка — `vite`, `@vitejs/plugin-react`. Команды: `npm run dev`, `npm run build`. |
| `vite.config.js` | Настройка Vite: сборка в `../static`, прокси `/api` на `localhost:5000` для режима разработки. |
| `index.html` | HTML-оболочка с `<div id="root">`, подключает `src/main.jsx`. |
| `src/main.jsx` | Точка входа React: монтирует `App` и подключает стили. |
| `src/App.jsx` | Корневой компонент: шапка, вкладки Process / Generate Data / View Data / Help, открытие модального окна деталей процесса. |
| `src/api.js` | Общие данные фронтенда: `api` (axios с базой `/api`), списки `KRS_TABLES` и `ORPRR_TABLES`, функция `escHtml`. |
| `src/styles.css` | Стили интерфейса (перенесены из прежнего `dashboard.html` без изменений). |
| `src/components/Process.jsx` | Запуск валидации (`RunProcess`: три кнопки — полная / только обычные / только перекрестные) и список **Recent Processes** (`RecentProcesses`). |
| `src/components/ProcessDetails.jsx` | Модальное окно деталей процесса: блоки KRS и ORPRR (статистика, таблица ошибок, «Load more» по 15), сквозные проверки, сверка. |
| `src/components/MultiSelect.jsx` | Выпадающий список с чекбоксами (фильтры Table и Type в деталях процесса). |
| `src/components/Consistency.jsx` | Блок «Сверка данных между таблицами» (запрос `/api/consistency`). |
| `src/components/DataGeneration.jsx` | Вкладка генерации: ручной режим (таблицы, строки, ошибки), Generate All, Reset. |
| `src/components/ViewData.jsx` | Вкладка просмотра таблиц БД (до 1000 строк). |
| `src/components/Help.jsx` | Вкладка справки. |
| `index.html` (корень фронтенда) | См. выше. |

---

## Файлы, которые не используются

| Файл | Статус |
|---|---|
| `src/generators/data_generator.py` | Старый генератор; веб-сервер использует `ui/smart_data_generator.py`. |
| `src/validators/table_specs.py` | Нигде не импортируется. |
| `src/analytics/analytics.py` | Не подключён к API и валидации (вызывается только вручную). |
| `cleanup_db.py`, `demo_consistency.py` | Служебные/демонстрационные скрипты, запускаются вручную. |

Файлы, помеченные как неиспользуемые, можно удалить, если они не нужны для демонстрации или ручных операций.
