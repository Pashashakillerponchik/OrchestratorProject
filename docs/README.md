# Business Process Orchestrator — документация проекта

Система валидации входных данных микросервисов **КРС** и **ОРПРР**: загрузка таблиц из Excel/CSV в SQLite, проверка по спецификации, сверка одной операции между таблицами, генерация тестовых данных и веб-интерфейс.

Спецификация правил: `data/Валидация_входных_данных_КРС_ОРПРР_xlsx.xlsx`.

---

## 1. Структура проекта

```
OrchestratorProject/
├── run_web.py              # точка входа: загрузка Excel в БД и запуск веб-сервера
├── config.py               # пути к БД/Excel, списки таблиц КРС и ОРПРР
├── logger_config.py        # логирование
├── cleanup_db.py           # разовый скрипт очистки orprr.db
├── demo_consistency.py     # демонстрация сверки одной операции между таблицами
├── data/                   # исходные Excel-файлы и спецификация
├── BD/                     # SQLite: krs.db, orprr.db
├── docs/                   # документация
└── src/
    ├── models/             # Issue, ValidationResult
    ├── validators/         # правила валидации (см. раздел 3)
    │   ├── checks.py           # функции проверок
    │   ├── table_runner.py     # раннер проверок по таблице (CONFIG по таблицам)
    │   ├── spec_checks.py      # уникальность, порядок дат, заглушки, условная обязательность
    │   ├── cross_checks.py     # сквозные проверки (дата отчёта, комплектность, ссылки)
    │   ├── consistency.py      # сверка одной операции между таблицами
    │   ├── currency_map.py     # справочник валют Cbonds
    │   └── krs_validator.py, orprr_validator.py
    ├── orchestrator/       # оркестрация процесса, загрузка из БД
    ├── generators/         # старый генератор (data_generator.py)
    ├── ui/                 # веб-API и генерация
    │   ├── api.py                  # REST API и отдача React-сборки
    │   ├── smart_data_generator.py # генератор тестовых данных
    │   ├── field_types_mapping.py  # тип колонки по имени
    │   ├── spec_parser.py, swagger.py
    │   ├── static/                 # собранный фронтенд (npm run build)
    │   └── frontend/               # React-приложение (Vite)
    │       ├── index.html, vite.config.js, package.json
    │       └── src/
    │           ├── main.jsx, App.jsx, api.js, styles.css
    │           └── components/
    │               ├── Process.jsx         # запуск валидации и список процессов
    │               ├── ProcessDetails.jsx  # детали процесса (KRS, ORPRR, сквозные, сверка)
    │               ├── MultiSelect.jsx     # мультивыбор фильтров Table / Type
    │               ├── Consistency.jsx     # сверка операций между таблицами
    │               ├── DataGeneration.jsx # генерация тестовых данных
    │               ├── ViewData.jsx        # просмотр таблиц БД
    │               └── Help.jsx            # справка
    ├── db/                 # загрузчики БД
    └── analytics/          # аналитика
```

---

## 2. Запуск

Требования: Python 3.10+ (`pandas`, `openpyxl`, `flask`, `flasgger`), Node.js 18+ (для сборки фронтенда).

Сборка фронтенда (один раз и после каждого изменения интерфейса):

```bat
cd src\ui\frontend
npm install
npm run build
```

Результат попадает в `src\ui\static`, откуда `api.py` отдаёт сайт.

Запуск сервера:

```bat
cd C:\Users\Marat\source\repos\OrchestratorProject
python run_web.py
```

При старте `run_web.py`:
1. Загружает листы `data/КРС.xlsx` в `BD/krs.db` и `data/ОРПРР.xlsx` в `BD/orprr.db` (лист = таблица, имя из `config.py`).
2. Поднимает веб-сервер на `http://localhost:5000/`.

Режим разработки фронтенда (с горячей перезагрузкой): `npm run dev` в `src\ui\frontend` — Vite открывает `http://localhost:5173` и проксирует `/api` на `localhost:5000`. Сервер `run_web.py` при этом должен быть запущен.

Перезагрузить БД из Excel без запуска сервера:

```bat
python -c "import run_web; run_web.load_excel_to_db()"
```

> История процессов хранится в памяти сервера: после перезапуска список процессов очищается.

---

## 3. Валидация

Точка входа — `Orchestrator.process_orchestration_flow()`:
1. `KRSValidator.validate_tables()` и `ORPRRValidator.validate_tables()` — проверки по каждой таблице (через `run_table_checks`, см. 3.1).
2. `run_cross_checks()` (`validators/cross_checks.py`) — сквозные проверки между таблицами (см. 3.3).
3. Результат сохраняется в `process_registry` и отдаётся через API. Статус процесса — `FAILED`, если есть хотя бы одна блокирующая ошибка (`BLOCK`) из трёх источников: таблицы КРС, таблицы ОРПРР, сквозные проверки.

Каждая проверка возвращает `Issue`, у которого поле `check` — имя проверки (например, `chk_date`). Оно передаётся в отчёт как тип ошибки (`type`).

### 3.1 Проверки таблиц — `validators/table_runner.py`

Единый раннер `run_table_checks(table_name, df)` запускает проверки по конфигурации `CONFIG` (колонки по каждой таблице, взяты из спецификации). Вызывается из `krs_validator.py` и `orprr_validator.py`.

Функции проверок — в `validators/checks.py`. Номер A* — из спецификации.

| Проверка | Что проверяет | Спецификация |
|---|---|---|
| `chk_non_empty` | Таблица не пустая | A3 |
| `chk_not_null` | NULL в ключевых колонках | A5 |
| `chk_unique` | Уникальность по ключу | A6 |
| `chk_regex` | Соответствие регулярному выражению (маски) | A7 |
| `chk_domain` | Значение из допустимого набора | A8 |
| `chk_decimal` | Числа, диапазон (`>= 0`) | A9 |
| `chk_date` | Корректность дат (ISO, Unix-время секундами; `None`/пусто — не ошибка) | A10 |
| `chk_date_order` | Порядок дат (`left <= right`) | A11 |
| `chk_scd2_asof` | Версия SCD2 на дату отчёта | A12 |
| `chk_scd2_open` | Открытая версия SCD2 | A13 |
| `chk_single_value` | Колонка содержит одно значение (одна дата отчёта) | A14 |
| `chk_reference` | Ссылочная целостность | A15 |
| `chk_coverage` | Покрытие справочником не ниже порога | A16 |
| `chk_cross_equal` | Совпадение множеств значений двух таблиц | A17 |
| `chk_bid_ask` | Bid не выше Ask | A18 |
| `chk_isin` | ISIN по формату и контрольной сумме (ISO 6166), суффикс `NEW` снимается | A19 |
| `chk_currency` | Код валюты ISO 4217 (буквенный или числовой) | A20 |
| `chk_account20` | Счёт из 20 цифр | A21 |
| `chk_no_empty_columns` | Колонка не полностью пустая | A22 |
| `chk_condition_required` | Условная обязательность | A23 |
| `chk_batch_ref` | `batch_ref` один на пакет, формат `^[0-9A-F]{32}$` | A24 |
| `chk_text_trim` | Пробелы по краям текста | A25 |
| `chk_numeric_text` | Текстовое поле содержит число | A26 |
| `chk_package_completeness` | Все обязательные таблицы получены и не пусты | A27 |
| `chk_report_dates` | Одна дата отчёта на пакет и совпадает с датой процесса | A28 |
| `chk_inn` | ИНН 10 или 12 цифр | A29 |
| `chk_lei` | LEI: 20 символов | A30 |
| `chk_mic` | MIC: 4 буквы (ISO 10383) | A31 |
| `chk_url` | URL начинается с `http://` или `https://` | A32 |
| `chk_compare_cols` | Сравнение двух колонок (`<`, `<=`, `=`…) | A33 |

Не все проверки срабатывают на любых данных: для части нужны данные, которых в системе нет (справочники доменов для A8, покрытие справочников для A16). Такие проверки есть в коде, но без этих данных не выдают ошибок.

Имена проверок в спецификации (лист «Проверка на Python») совпадают с этим списком. Проверки, которых нет в коде, из листа удалены.

### 3.2 Проверки спецификации — `validators/spec_checks.py`

Вызываются из `run_spec_checks(df, table)` (через `table_runner`).

- **Уникальность ключей** (A6) — ключи по каждой таблице (`UNIQUE_KEYS`).
- **Порядок дат** (A11) — `DATE_ORDER`, например `startdate <= enddate`.
- **Заглушка `(None)`** — должна быть NULL.
- **Условная обязательность** (A23) — `CONDITIONAL_REQUIRED`.

### 3.3 Сквозные проверки — `validators/cross_checks.py`

Вызывается `run_cross_checks(krs_tables, orprr_tables, report_date)`. Короткие ключи загрузчика (`cf`, `trades`, `positions`…) приводятся к полным именам таблиц (`KRS_KEY_TO_NAME`, `ORPRR_KEY_TO_NAME`).

- **Дата отчёта** — `chk_report_dates` (A28): одна дата на пакет и совпадает с датой процесса (п.1–2).
- **Комплектность** — `chk_package_completeness` (A27): все 8 таблиц КРС загружены и не пусты (п.3).
- **`batch_ref`** — `chk_batch_ref` (A24): один на пакет, формат `^[0-9A-F]{32}$` (п.4).
- **Ссылочная целостность** — `chk_reference` (A15), п.5–11: позиции ↔ выпуски/акции (WARN), позиции ↔ котировки (BLOCK), валюты ↔ лимиты (BLOCK), площадки ↔ справочник (BLOCK), выпуски ↔ рейтинги (WARN, NR штатно), бумаги портфеля ↔ котировки (WARN), сделки ↔ денежные потоки (WARN).

### 3.4 Сверка одной операции — `validators/consistency.py`

Правила `KRS_RULES` и `ORPRR_RULES`: строки двух таблиц с одинаковым ключом — одна операция, поля должны совпасть (например, валюта, дата погашения, ИНН у позиции и справочника). Расхождение — `chk_cross_table_consistency` (BLOCK). Результат виден в деталях каждого процесса, в блоке «Сверка данных между таблицами».

### 3.5 Выбор типа колонки — `ui/field_types_mapping.py`

`get_field_type(column)` определяет тип по имени колонки: сначала явные исключения (`_id`, `_csn`, `cost_in_bookdate`, `number_of_trades_on_issue_date`), затем списки по подстрокам в порядке приоритета `DATE, ISIN, INN, HEX32, DECIMAL, CURRENCY, ACCOUNT20, FLAG, STRING`. `quotetype` и `*floatrate*` не числа.

---

## 4. Справочник валют Cbonds

`validators/currency_map.py`: соответствие внутреннего id валюты Cbonds → ISO 4217.

- `CBONDS_CURRENCY_TO_ISO` — 69 соответствий из данных `cbonds_stocks`, `cbonds_emissions`, `cbonds_tradings_stocks`.
- `BY_COUNTRY` — 42 соответствия, выведенные **по стране** (не из данных Cbonds). Требуют проверки.
- `ALL_CURRENCY_MAP` — объединение, используется валидатором и генератором.

Для таблиц `grounds`, `stocks`, `emissions`, `tradings_stocks` колонка `currency` (и `currency_id`, `payment_currency_id`) — id из этого справочника; неизвестный id даёт WARN, не BLOCK.

---

## 5. Генерация тестовых данных

Эндпоинт `POST /api/data/generate` (см. раздел 6). Генерация идёт через `SmartDataGenerator` (`ui/smart_data_generator.py`).

### 5.1 Согласованность между таблицами

На один запрос создаётся `SharedPool` (`reset_pool()`):
- одна дата отчёта и один `batch_ref`;
- уникальные номера сделок (`dealnumber`);
- пул ISIN с корректной контрольной цифрой; для каждого ISIN — своя валюта, дата погашения и ИНН эмитента;
- пара котировок `buying_quote <= selling_quote` в одной строке.

Строка `i` в разных таблицах одного запроса описывает одну операцию.

### 5.2 Правила значений по колонке

- Пустые по спецификации колонки (`EMPTY_COLS`, п.17 позиций vtb) — NULL.
- Положительные id (`POSITIVE_INT_COLS`).
- Даты — ISO-формат в окне 365 дней до отчёта; `maturitydate >= valuedate`; `created_at <= updating_date <= operdate`.
- Счета — 20 цифр текстом; ИНН — 10 или 12 цифр.
- Суммы и ставки — положительные с двумя знаками.

### 5.3 Ошибки (инъекции)

`error_rows` — строки, в которые ставится одно значение `###INVALID###VALUE###` в одну колонку. Количество задаётся в интерфейсе (KRS по умолчанию 80, ORPRR 70). Это единственный источник намеренных ошибок.

### 5.4 Старый генератор

`generators/data_generator.py` (`TestDataGenerator`) — альтернативная реализация с тем же пулом, сейчас не используется веб-сервером.

---

## 6. Веб-API (`ui/api.py`)

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/` , `/dashboard` | React-интерфейс (`static/index.html`) |
| GET | `/assets/<file>` | JS/CSS собранного фронтенда |
| GET | `/api/health` | Проверка работоспособности и состояния БД |
| POST | `/api/validate/orchestrate` | Запуск процесса валидации (`batch_ref`, `report_date`) |
| GET | `/api/processes` | Список процессов |
| GET | `/api/data/incorrect` (`/api/data/incorrect-records`) | Ошибки процесса (`process_id`, `service`, `limit`); в ответе также `cross`, `cross_count`, `cross_blocking` |
| GET | `/api/consistency` | Сверка операций (`process_id`) |
| GET | `/api/dashboard/summary` | Сводка |
| GET | `/api/data/tables` | Список таблиц сервиса (`service`) |
| GET | `/api/data/table-data` | Данные таблицы (`service`, `table_name`, `limit`) |
| POST | `/api/data/generate` | Генерация таблиц (`service`, `tables`, `auto_errors`) |
| POST | `/api/data/reset` | Сброс данных |

Фронтенд обращается к API по относительному пути `/api`, поэтому CORS не нужен.

---

## 7. Веб-интерфейс (React)

Исходники — `src/ui/frontend/src`, собранный сайт — `src/ui/static`. Стили (`styles.css`) перенесены из прежнего интерфейса без изменений.

- **Process** (`Process.jsx`) — форма запуска (Batch Reference, Report Date) и список **Recent Processes**. Кнопка на сайте отправляет запрос `POST /api/validate/orchestrate`.
- **Process Details** (`ProcessDetails.jsx`, модальное окно) — по клику на процесс: блоки KRS и ORPRR с статистикой, таблицей ошибок и «Load more» (по 15); фильтры **Table** и **Type** с мультивыбором (`MultiSelect.jsx`); блок **Сквозные проверки процесса** с типом и severity; блок **Сверка данных между таблицами** (`Consistency.jsx`).
- **Generate Data** (`DataGeneration.jsx`) — ручной режим (выбор таблиц, строки и ошибки для каждой) и **Generate All** (все таблицы сервиса). Список таблиц обновляется при смене сервиса. Кнопка Reset сбрасывает данные к исходным.
- **View Data** (`ViewData.jsx`) — список таблиц КРС и ORPRR и просмотр данных (до 1000 строк).
- **Help** (`Help.jsx`) — краткая справка.

> **Режимы запуска** (кнопки на вкладке Process): **полная проверка** (`full`) — проверки таблиц КРС и ОРПРР, перекрёстные проверки и сверка операций; **только обычные проверки** (`tables`) — только проверки отдельных таблиц, без сравнения данных между таблицами; **только перекрестные проверки** (`cross`) — сквозные проверки (`run_cross_checks`) и сверка операций между таблицами (`chk_cross_table_consistency`).

---

## 8. Служебные файлы

- `cleanup_db.py` — разовый скрипт: читает `BD/orprr.db`, используется для ручной чистки.
- `demo_consistency.py` — демонстрация сверки на синтетических данных (`python demo_consistency.py`).
- `src/ui/frontend/package-lock.json` — фиксация версий npm-зависимостей; не редактировать вручную.

---

## 9. Известные ограничения

- **Домены без справочника.** Спецификация ссылается на справочники (`cashflowtype`, `dealtype`, `sectypename`, `product_type` и др.), которых в данных нет. Их допустимость не проверяется, только непустота.
- **`BY_COUNTRY`.** 42 соответствия валют выведены по стране и требуют подтверждения.
- **История процессов в памяти.** Сбрасывается при перезапуске сервера.
- **Сверка по `row_idx`.** Позиции и справочники согласованы, только если генерируются одним запросом.
- **Пакет.** Дата отчёта и `batch_ref` должны быть одними во всех таблицах; смешанные выгрузки дают BLOCK по п.1–4.
- **Проверки без данных.** A8 (справочники доменов) и A16 (покрытие справочников) есть в коде, но без соответствующих данных не выдают ошибок.
