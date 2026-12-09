# Business Process Orchestrator — документация проекта

Система валидации входных данных микросервисов **КРС** и **ОРПРР**: загрузка таблиц из Excel/CSV в SQLite, проверка по спецификации, сверка одной операции между таблицами, генерация тестовых данных и веб-интерфейс.

Спецификация правил: `data/Валидация_входных_данных_КРС_ОРПРР_xlsx.xlsx`.

---

## 1. Структура проекта

```
test/
├── run_web.py              # точка входа: загрузка Excel в БД и запуск веб-сервера
├── config.py               # пути к БД/Excel, списки таблиц КРС и ОРПРР
├── logger_config.py        # логирование
├── cleanup_db.py           # разовый скрипт очистки orprr.db
├── demo_consistency.py     # демонстрация сверки одной операции между таблицами
├── data/                   # исходные Excel-файлы и спецификация
├── BD/                     # SQLite: krs.db, orprr.db
└── src/
    ├── models/             # Issue, ValidationResult
    ├── validators/         # правила валидации (см. раздел 3)
    ├── orchestrator/       # оркестрация процесса, загрузка из БД, lineage
    ├── generators/         # старый генератор (data_generator.py)
    ├── ui/                 # веб-API (api.py), генератор UI (smart_data_generator.py),
    │                       # типы полей (field_types_mapping.py), интерфейс (dashboard.html)
    ├── db/                 # загрузчики БД
    └── analytics/          # аналитика
```

---

## 2. Запуск

Требования: Python 3.10+, пакеты `pandas`, `openpyxl`, `flask`.

```bat
cd C:\Users\Marat\Downloads\test
python run_web.py
```

При старте `run_web.py`:
1. Загружает листы `data/КРС.xlsx` в `BD/krs.db` и `data/ОРПРР.xlsx` в `BD/orprr.db` (таблица на лист, имя листа = имя таблицы из `config.py`).
2. Создаёт оркестратор и поднимает веб-сервер на `http://localhost:5000/dashboard`.

Перезагрузить БД из Excel без запуска сервера:

```bat
python -c "import run_web; run_web.load_excel_to_db()"
```

> Важно: сервер хранит историю процессов в памяти. После перезапуска список процессов очищается.

---

## 3. Валидация

Точка входа — `Orchestrator.process_orchestration_flow()`:
1. `KRSValidator.validate_tables()` и `ORPRRValidator.validate_tables()` — проверки по каждой таблице.
2. `run_cross_checks()` (`validators/cross_checks.py`) — сквозные проверки между таблицами.
3. Результат сохраняется в `process_registry` и отдаётся через API.

### 3.1 Проверки таблиц (`validators/checks.py`)

| Функция | Что проверяет | Спецификация |
|---|---|---|
| `chk_all_columns_by_type` | Тип значения по типу колонки (`get_field_type`): INTEGER, DECIMAL, DATE, ISIN, CURRENCY, ACCOUNT20 | A9, A10, A19, A20, A21 |
| `chk_not_null` | NULL в ключевых колонках (`id`, `isin`, `account`, `code`, …) | A5 |
| `chk_date` | Корректность дат (ISO, Unix-время секундами; `None`/пусто — не ошибка) | A10 |
| `chk_decimal` | Числа, диапазон `>= 0` | A9 |
| `chk_non_empty` | Таблица не пустая | A3 |
| `chk_isin` | ISIN по формату и контрольной сумме (ISO 6166), суффикс `NEW` снимается | A19 |
| `chk_bid_ask` | Bid не выше Ask | A18 |

Имя проверки (`check`) передаётся в отчёт как тип ошибки (`type`).

### 3.2 Проверки спецификации (`validators/spec_checks.py`)

- **Уникальность ключей** (A6) — ключи по каждой таблице (`UNIQUE_KEYS`).
- **Порядок дат** (A11) — `DATE_ORDER`, например `startdate <= enddate`.
- **Заглушка `(None)`** — должна быть NULL.
- **Условная обязательность** (A23) — `CONDITIONAL_REQUIRED`.

### 3.3 Сквозные проверки (`validators/cross_checks.py`)

- **Дата отчёта** одна на пакет и совпадает с датой процесса (п.1–2).
- **Комплектность** — все 8 таблиц КРС загружены и не пусты (п.3).
- **`batch_ref`** один на пакет, формат `^[0-9A-F]{32}$` (п.4).
- **Ссылочная целостность** (п.5–11): позиции ↔ выпуски/акции (WARN), позиции ↔ котировки (BLOCK), валюты ↔ лимиты (BLOCK), площадки ↔ справочник (BLOCK), выпуски ↔ рейтинги (WARN, NR штатно), бумаги портфеля ↔ котировки (WARN), сделки ↔ денежные потоки (WARN).

### 3.4 Сверка одной операции (`validators/consistency.py`)

Правила `KRS_RULES` и `ORPRR_RULES`: строки двух таблиц с одинаковым ключом — одна операция, поля должны совпасть (например, валюта, дата погашения, ИНН у позиции и справочника). Расхождение — `chk_cross_table_consistency` (BLOCK). Результат виден в деталях каждого процесса.

### 3.5 Выбор типа колонки (`ui/field_types_mapping.py`)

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
| GET | `/` , `/dashboard` | Веб-интерфейс |
| GET | `/api/health` | Проверка работоспособности |
| POST | `/api/validate/orchestrate` | Запуск процесса валидации (`batch_ref`, `report_date`) |
| GET | `/api/processes` | Список процессов |
| GET | `/api/data/incorrect` (`/api/data/incorrect-records`) | Ошибки процесса (`process_id`, `service`, `limit`) |
| GET | `/api/consistency` | Сверка операций (`process_id`) |
| GET | `/api/dashboard/summary` | Сводка |
| GET | `/api/data/tables` | Список таблиц сервиса (`service`) |
| GET | `/api/data/table-data` | Данные таблицы (`service`, `table_name`, `limit`) |
| POST | `/api/data/generate` | Генерация таблиц (`service`, `tables`, `auto_errors`) |
| POST | `/api/data/reset` | Сброс данных |

---

## 7. Веб-интерфейс (`ui/dashboard.html`)

- **Process** — запуск процесса, «Recent Processes». По клику на процесс открываются **Process Details**: блоки KRS и ORPRR (статистика, таблица ошибок с фильтрами **Table** и **Type** по нескольким значениям, «Load more») и **Сверка данных между таблицами** процесса.
- **Generate Data** — ручной режим (выбор таблиц и количества ошибок) и «Generate All» (все таблицы сервиса). Список таблиц обновляется при смене сервиса.
- **View Data** — просмотр таблиц БД.
- **Help** — краткая справка.

---

## 8. Служебные файлы

- `cleanup_db.py` — разовый скрипт: читает `BD/orprr.db`, используется для ручной чистки.
- `demo_consistency.py` — демонстрация сверки на синтетических данных (`python demo_consistency.py`).

---

## 9. Известные ограничения

- **Домены без справочника.** Спецификация ссылается на справочники (`cashflowtype`, `dealtype`, `sectypename`, `product_type` и др.), которых в данных нет. Их допустимость не проверяется, только непустота.
- **`BY_COUNTRY`.** 42 соответствия валют выведены по стране и требуют подтверждения.
- **История процессов в памяти.** Сбрасывается при перезапуске сервера.
- **Сверка по `row_idx`.** Позиции и справочники согласованы, только если генерируются одним запросом.
- **Пакет.** Дата отчёта и `batch_ref` должны быть одними во всех таблицах; смешанные выгрузки дают BLOCK по п.1–4.
