"""
Таблице-специфичные спецификации валидации для КРС и ОРПРР
Соответствуют txt файлам с требованиями
"""

# ============ КРС ТАБЛИЦЫ ============

KRS_TABLES_SPECS = {
    
    "ukvoodm_fxir_trades_std": {
        "description": "Параметры сделок по ПФИ: контрагент, номиналы, ставки, счета, репозитарий",
        "checks": [
            {
                "type": "chk_structure",
                "expected_cols": [
                    "id", "dealnumber", "dealtype", "isderivative", "clientcode", "clientname",
                    "buycurrency", "sellcurrency", "demandcurrcode", "obligcurrcode",
                    "nominalrub", "marketvaluerub", "buyamount", "sellamount",
                    "demanddepositsumrub", "obligdepositsumrub",
                    "balancestartdate", "valuedate", "maturitydate", "repositaryregdate", "masteragrdate",
                    "rcvlegrateisfixed", "rcvlegfixrate", "rcvlegfloatrate",
                    "paylegrateisfixed", "paylegfloatrate", "paylegfloatratetenor", "paynearrateresetdate",
                    "acc52601", "acc52602",
                    "masteragreement", "masteragrtype", "masteragrdate", "terminatednetting", "termnettingcurr1",
                    "repositaryregnumber", "repositaryregdate",
                    "kondorid", "calypsoid", "code_mdm",
                    "delta", "deltarub", "rrdeltarub", "rrdeltapct", "krsdeltarub", "krsdeltapct",
                    "odsis_active_flg", "odsdeleted_flg", "odseffective_to_dt", "reportdate"
                ],
                "exact_order": False
            },
            {
                "type": "chk_not_null",
                "cols": ["id", "dealnumber", "reportdate", "clientcode", "clientname"]
            },
            {
                "type": "chk_unique",
                "cols": ["id"]
            },
            {
                "type": "chk_unique",
                "cols": ["dealnumber", "reportdate"],
                "msg": "Бизнес-ключ: деалу - по отчёту одна строка"
            },
            {
                "type": "chk_regex",
                "col": "dealnumber",
                "pattern": r"^[A-Z0-9]{1,20}$",
                "msg": "Формат номера сделки"
            },
            {
                "type": "chk_scd2_open",
                "msg": "Версия открыта и не удалена"
            },
            {
                "type": "chk_single_value",
                "col": "reportdate",
                "msg": "Одна дата отчёта"
            },
            {
                "type": "chk_domain",
                "col": "dealtype",
                "allowed": ["CCS", "IRS", "FXF", "CCBS"],
                "msg": "Тип сделки из справочника"
            },
            {
                "type": "chk_domain",
                "col": "isderivative",
                "allowed": [0, 1, "0", "1"],
                "msg": "Признак ПФИ = 0 или 1"
            },
            {
                "type": "chk_text_trim",
                "col": "clientcode",
                "msg": "Нет мусора в коде контрагента"
            },
            {
                "type": "chk_text_trim",
                "col": "clientname",
                "msg": "Нет мусора в имени контрагента"
            },
            {
                "type": "chk_currency",
                "col": "buycurrency",
                "msg": "Валюта покупки ISO 4217"
            },
            {
                "type": "chk_currency",
                "col": "sellcurrency",
                "msg": "Валюта продажи ISO 4217"
            },
            {
                "type": "chk_currency",
                "col": "demandcurrcode",
                "allow_null": True,
                "msg": "Валюта требования ISO 4217"
            },
            {
                "type": "chk_currency",
                "col": "obligcurrcode",
                "allow_null": True,
                "msg": "Валюта обязательства ISO 4217"
            },
            {
                "type": "chk_decimal",
                "col": "nominalrub",
                "min_value": 0,
                "msg": "Номинал > 0"
            },
            {
                "type": "chk_decimal",
                "col": "marketvaluerub",
                "min_value": 0,
                "msg": "Маркет-валюе > 0"
            },
            {
                "type": "chk_decimal",
                "col": "buyamount",
                "min_value": 0,
                "msg": "Сумма покупки > 0"
            },
            {
                "type": "chk_decimal",
                "col": "sellamount",
                "min_value": 0,
                "msg": "Сумма продажи > 0"
            },
            {
                "type": "chk_date_order",
                "pairs": [
                    ("balancestartdate", "<=", "valuedate"),
                    ("valuedate", "<=", "maturitydate"),
                    ("masteragrdate", "<=", "maturitydate")
                ],
                "msg": "Логический порядок дат"
            },
            {
                "type": "chk_condition_required",
                "condition": "paylegrateisfixed == 1",
                "required_cols": ["paylegfixrate"],
                "msg": "Если фиксированная ставка - заполнена"
            },
            {
                "type": "chk_condition_required",
                "condition": "paylegrateisfixed == 0",
                "required_cols": ["paylegfloatrate", "paylegfloatratetenor"],
                "msg": "Если плавающая ставка - заполнены параметры"
            },
            {
                "type": "chk_account20",
                "col": "acc52601",
                "msg": "Счет 20 цифр"
            },
            {
                "type": "chk_account20",
                "col": "acc52602",
                "msg": "Счет 20 цифр"
            },
            {
                "type": "chk_condition_required",
                "condition": "terminatednetting == 1",
                "required_cols": ["masteragreement", "masteragrtype", "masteragrdate", "termnettingcurr1"],
                "msg": "Если неттинг - заполнены его параметры"
            },
            {
                "type": "chk_regex",
                "col": "repositaryregnumber",
                "pattern": r"^[A-Z0-9]{1,30}$",
                "allow_null": True,
                "msg": "Номер регистрации по маске"
            },
            {
                "type": "chk_regex",
                "col": "kondorid",
                "pattern": r"^[0-9]{1,20}$",
                "msg": "ID Kondor по маске"
            },
            {
                "type": "chk_regex",
                "col": "calypsoid",
                "pattern": r"^[0-9]{1,20}$",
                "msg": "ID Calypso по маске"
            },
            {
                "type": "chk_reference",
                "col": "dealnumber",
                "ref_table": "ukvoodm_fxir_trades_cf",
                "ref_col": "dealnumber",
                "msg": "Сделка имеет денежные потоки"
            }
        ]
    },
    
    "ukvoodm_fxir_trades_cf": {
        "description": "Денежные потоки по валютным свопам (по сделке и ноге)",
        "checks": [
            {
                "type": "chk_structure",
                "expected_cols": [
                    "id", "dealnumber", "swapleg", "cashflowtype", "startdate", "enddate",
                    "paymentdate", "paymentcurrency", "cashflowamount", "cashflowaccount",
                    "odsis_active_flg", "odsdeleted_flg", "odseffective_from_dt", "odseffective_to_dt",
                    "reportdate", "odsprocessed_dt"
                ],
                "exact_order": False
            },
            {
                "type": "chk_non_empty",
                "msg": "Таблица не пустая"
            },
            {
                "type": "chk_not_null",
                "cols": ["id", "dealnumber", "swapleg", "paymentdate", "paymentcurrency", "cashflowamount"]
            },
            {
                "type": "chk_unique",
                "cols": ["id"]
            },
            {
                "type": "chk_unique",
                "cols": ["dealnumber", "swapleg", "cashflowtype", "startdate", "enddate", "paymentdate"],
                "msg": "Нет дублей денежного потока"
            },
            {
                "type": "chk_scd2_asof",
                "msg": "Версия SCD2 на дату отчёта"
            },
            {
                "type": "chk_single_value",
                "col": "reportdate",
                "msg": "Одна дата отчёта"
            },
            {
                "type": "chk_domain",
                "col": "swapleg",
                "allowed": ["LEG1", "LEG2", "1", "2", 1, 2],
                "msg": "Нога свопа из справочника"
            },
            {
                "type": "chk_domain",
                "col": "cashflowtype",
                "allowed": ["PRINCIPAL", "INTEREST", "FEES"],
                "msg": "Тип потока из справочника"
            },
            {
                "type": "chk_currency",
                "col": "paymentcurrency",
                "msg": "Валюта платежа ISO 4217"
            },
            {
                "type": "chk_decimal",
                "col": "cashflowamount",
                "min_value": 0,
                "msg": "Сумма потока > 0"
            },
            {
                "type": "chk_account20",
                "col": "cashflowaccount",
                "msg": "Счет 20 цифр"
            },
            {
                "type": "chk_date_order",
                "pairs": [
                    ("startdate", "<=", "enddate"),
                    ("enddate", "<=", "paymentdate")
                ],
                "msg": "Логический порядок дат"
            }
        ]
    },
    
    "cbonds_trading_grounds_20261022": {
        "description": "Справочник торговых площадок Cbonds",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_not_null",
                "cols": ["id"],
                "msg": "ID обязателен"
            },
            {
                "type": "chk_unique",
                "cols": ["id", "operdate"],
                "msg": "Версия уникальна"
            },
            {
                "type": "chk_mic",
                "col": "mic",
                "msg": "MIC код ISO 10383"
            },
            {
                "type": "chk_mic",
                "col": "operating_mic",
                "allow_null": True,
                "msg": "Операционный MIC"
            },
            {
                "type": "chk_url",
                "col": "web_site_url",
                "allow_null": True,
                "msg": "Корректный URL сайта"
            }
        ]
    },
    
    "cbonds_tradings_202610221706": {
        "description": "Торги и котировки облигаций (цены, доходности, дюрация)",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_not_null",
                "cols": ["id", "isin_code", "emission_id", "trading_ground_id", "date"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["id"]
            },
            {
                "type": "chk_unique",
                "cols": ["emission_id", "trading_ground_id", "date"],
                "msg": "Одна котировка за дату"
            },
            {
                "type": "chk_isin",
                "col": "isin_code",
                "msg": "ISIN корректен"
            },
            {
                "type": "chk_bid_ask",
                "bid": "buying_quote",
                "ask": "selling_quote",
                "msg": "Bid <= Ask"
            },
            {
                "type": "chk_decimal",
                "col": "indicative_price",
                "min_value": 0,
                "allow_null": True,
                "msg": "Цена > 0"
            },
            {
                "type": "chk_decimal",
                "col": "ytm_",
                "allow_null": True,
                "msg": "Доходность - число"
            }
        ]
    },
    
    "cbonds_emission_ratings_2026102": {
        "description": "Кредитные рейтинги выпусков облигаций",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_not_null",
                "cols": ["id", "emission_id", "agency_id", "scale_id"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["id"]
            },
            {
                "type": "chk_unique",
                "cols": ["emission_id", "agency_id", "scale_id", "date"],
                "msg": "Нет дублей рейтинга"
            },
            {
                "type": "chk_isin",
                "col": "emission_isin_code",
                "msg": "ISIN корректен"
            },
            {
                "type": "chk_date",
                "cols": ["date", "updating_date"],
                "msg": "Даты корректны"
            }
        ]
    },
    
    "cbonds_emitent_ratings_20261022": {
        "description": "Кредитные и ESG рейтинги эмитентов",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_not_null",
                "cols": ["id", "emitent_id", "agency_id"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["id"]
            },
            {
                "type": "chk_unique",
                "cols": ["emitent_id", "agency_id", "scale_id", "date"],
                "msg": "Нет дублей рейтинга"
            },
            {
                "type": "chk_inn",
                "col": "emitent_inn",
                "msg": "ИНН 10/12 цифр"
            },
            {
                "type": "chk_lei",
                "col": "emitent_lei",
                "allow_null": True,
                "msg": "LEI корректен"
            },
            {
                "type": "chk_date",
                "cols": ["date", "updating_date"],
                "msg": "Даты корректны"
            }
        ]
    },
    
    "ads_tis_deriv_secur_positions_d": {
        "description": "Позиции по производным инструментам",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_not_null",
                "cols": ["rec_num", "ticket", "rep_date"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["rec_num", "ticket", "deal_id_kondor"],
                "msg": "Нет дублей сделки"
            },
            {
                "type": "chk_scd2_asof",
                "msg": "Версия SCD2 на дату расчёта"
            },
            {
                "type": "chk_single_value",
                "col": "rep_date",
                "msg": "Одна дата расчёта"
            },
            {
                "type": "chk_isin",
                "col": "isin",
                "allow_null": True,
                "msg": "ISIN корректен"
            },
            {
                "type": "chk_account20",
                "col": "acc_claim",
                "msg": "Счет требования 20 цифр"
            },
            {
                "type": "chk_account20",
                "col": "acc_liability",
                "msg": "Счет обязательства 20 цифр"
            },
            {
                "type": "chk_currency",
                "col": "dealcurr",
                "msg": "Валюта сделки ISO 4217"
            }
        ]
    },
    
    "ads_tis_securities_portfolio_se": {
        "description": "Портфель ценных бумаг (акции, депозитарные расписки)",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_not_null",
                "cols": ["isin", "account", "report_date"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["isin", "account"],
                "msg": "Уникальность позиции"
            },
            {
                "type": "chk_scd2_open",
                "msg": "Версия открыта и не удалена"
            },
            {
                "type": "chk_single_value",
                "col": "report_date",
                "msg": "Одна дата отчёта"
            },
            {
                "type": "chk_isin",
                "col": "isin",
                "msg": "ISIN корректен и обязателен"
            },
            {
                "type": "chk_inn",
                "col": "inn",
                "allow_null": True,
                "msg": "ИНН 10/12 цифр для РФ"
            },
            {
                "type": "chk_text_trim",
                "col": "issuer",
                "msg": "Нет лишних пробелов в имени эмитента"
            },
            {
                "type": "chk_account20",
                "col": "account",
                "msg": "Счет 20 цифр"
            },
            {
                "type": "chk_currency",
                "col": "currency",
                "msg": "Валюта ISO numeric"
            }
        ]
    }
}


# ============ ОРПРР ТАБЛИЦЫ ============

ORPRR_TABLES_SPECS = {
    
    "calypso_marketdataexportreport_": {
        "description": "Рыночные котировки из Calypso (цены и фьючерсы)",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_batch_ref",
                "col": "batch_ref",
                "msg": "batch_ref один на файл, формат ^[0-9A-F]{32}$"
            },
            {
                "type": "chk_not_null",
                "cols": ["name", "value_date", "date", "oper_date"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["name"],
                "msg": "Имя инструмента уникально в пакете"
            },
            {
                "type": "chk_date_order",
                "pairs": [
                    ("value_date", "<=", "oper_date")
                ],
                "msg": "Даты согласованы"
            },
            {
                "type": "chk_bid_ask",
                "bid": "bid",
                "ask": "ask",
                "msg": "Bid <= Ask"
            },
            {
                "type": "chk_decimal",
                "col": "mid",
                "min_value": 0,
                "allow_null": True,
                "msg": "Мид-цена > 0"
            }
        ]
    },
    
    "v_0409634_v1": {
        "description": "Позиции по валютам и использование лимитов",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_not_null",
                "cols": ["adb_id", "pos_date", "cur_name"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["adb_id", "pos_date", "cur_name"],
                "msg": "Уникальность строки"
            },
            {
                "type": "chk_single_value",
                "col": "pos_date",
                "msg": "Одна дата позиций"
            },
            {
                "type": "chk_currency",
                "col": "cur_name",
                "allow_null": True,
                "msg": "Код валюты ISO или NET/GROSS"
            },
            {
                "type": "chk_decimal",
                "col": "cb_rate",
                "min_value": 0,
                "allow_null": True,
                "msg": "Курс ЦБ > 0"
            },
            {
                "type": "chk_decimal",
                "col": "capital",
                "min_value": 0,
                "allow_null": True,
                "msg": "Капитал > 0"
            }
        ]
    },
    
    "calypso_vtb_securities_positions_202610271244": {
        "description": "Портфель ценных бумаг",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_batch_ref",
                "col": "batch_ref",
                "msg": "batch_ref заполнен и совпадает"
            },
            {
                "type": "chk_not_null",
                "cols": ["position_id", "value_date"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["position_id"],
                "msg": "position_id уникален"
            },
            {
                "type": "chk_single_value",
                "col": "value_date",
                "msg": "Одна дата позиций"
            },
            {
                "type": "chk_isin",
                "col": "product_code_isin",
                "allow_null": True,
                "msg": "ISIN корректен"
            },
            {
                "type": "chk_bid_ask",
                "bid": "pricer_price_bid_vd",
                "ask": "pricer_price_ask_vd",
                "msg": "Bid <= Ask для цен"
            },
            {
                "type": "chk_currency",
                "col": "trade_currency",
                "msg": "Валюта сделки ISO"
            },
            {
                "type": "chk_inn",
                "col": "issuer_attr_inn",
                "allow_null": True,
                "msg": "ИНН эмитента 10/12 цифр"
            }
        ]
    },
    
    "cbonds_emissions_202610271414": {
        "description": "Справочник выпусков облигаций",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав и порядок столбцов"
            },
            {
                "type": "chk_not_null",
                "cols": ["id", "isin_code"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["id"]
            },
            {
                "type": "chk_unique",
                "cols": ["isin_code"],
                "msg": "ISIN уникален"
            },
            {
                "type": "chk_isin",
                "col": "isin_code",
                "msg": "ISIN корректен"
            },
            {
                "type": "chk_date",
                "cols": ["date_of_start_placing", "date_of_end_placing", "maturity_date"],
                "msg": "Даты корректны"
            },
            {
                "type": "chk_date_order",
                "pairs": [
                    ("date_of_start_placing", "<=", "date_of_end_placing"),
                    ("date_of_end_placing", "<=", "maturity_date")
                ],
                "msg": "Логический порядок дат"
            },
            {
                "type": "chk_currency",
                "col": "currency_name",
                "msg": "Валюта ISO"
            },
            {
                "type": "chk_decimal",
                "col": "nominal_price",
                "min_value": 0,
                "allow_null": True,
                "msg": "Номинал >= 0"
            }
        ]
    },
    
    "calypso_mrm_qrm_pao_check_livetrades_202610271058": {
        "description": "Живые сделки для RRM/QRM",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав, имена, порядок, типы столбцов"
            },
            {
                "type": "chk_non_empty",
                "msg": "Таблица не пустая"
            },
            {
                "type": "chk_batch_ref",
                "col": "batch_ref",
                "msg": "batch_ref один на файл"
            },
            {
                "type": "chk_not_null",
                "cols": ["trade_id", "product_id", "value_date", "trade_date"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["trade_id"],
                "msg": "trade_id уникален"
            },
            {
                "type": "chk_single_value",
                "col": "value_date",
                "msg": "Одна дата позиций"
            },
            {
                "type": "chk_date",
                "cols": ["trade_date", "value_date", "maturity_date"],
                "msg": "Даты корректны"
            },
            {
                "type": "chk_date_order",
                "pairs": [
                    ("trade_date", "<=", "value_date"),
                    ("value_date", "<=", "maturity_date")
                ],
                "msg": "Логический порядок дат"
            },
            {
                "type": "chk_regex",
                "col": "oper_date",
                "pattern": r"^\d{8}$",
                "msg": "oper_date формат yyyymmdd"
            },
            {
                "type": "chk_currency",
                "col": "trade_currency",
                "msg": "Валюта ISO"
            },
            {
                "type": "chk_decimal",
                "col": "quantity",
                "min_value": None,
                "allow_null": False,
                "msg": "quantity число"
            },
            {
                "type": "chk_decimal",
                "col": "npv",
                "min_value": None,
                "allow_null": True,
                "msg": "NPV число"
            }
        ]
    },
    
    "calypso_pao_mortage_amortization": {
        "description": "Амортизация ипотеки",
        "checks": [
            {
                "type": "chk_structure",
                "exact_order": False,
                "msg": "Состав, имена, порядок, типы столбцов"
            },
            {
                "type": "chk_non_empty",
                "msg": "Таблица не пустая"
            },
            {
                "type": "chk_batch_ref",
                "col": "batch_ref",
                "msg": "batch_ref один на файл"
            },
            {
                "type": "chk_not_null",
                "cols": ["calypso_id", "value_date", "amortization_date"],
                "msg": "Ключевые поля обязательны"
            },
            {
                "type": "chk_unique",
                "cols": ["batch_ref", "rep_part_num", "calypso_id", "amortization_date"],
                "msg": "Уникальность строки графика амортизации"
            },
            {
                "type": "chk_single_value",
                "col": "value_date",
                "msg": "Одна дата позиций"
            },
            {
                "type": "chk_date",
                "cols": ["position_date", "value_date", "amortization_date"],
                "msg": "Даты корректны"
            },
            {
                "type": "chk_date_order",
                "pairs": [
                    ("position_date", "<=", "value_date"),
                    ("value_date", "<", "amortization_date")
                ],
                "msg": "Логический порядок дат"
            },
            {
                "type": "chk_regex",
                "col": "oper_date",
                "pattern": r"^\d{8}$",
                "msg": "oper_date формат yyyymmdd"
            },
            {
                "type": "chk_decimal",
                "col": "amortization_contractual",
                "min_value": 0,
                "max_value": 1,
                "msg": "Амортизация в [0; 1]"
            },
            {
                "type": "chk_decimal",
                "col": "amortization_modelled",
                "min_value": 0,
                "max_value": 1,
                "msg": "Амортизация в [0; 1]"
            },
            {
                "type": "chk_compare_cols",
                "left": "amortization_contractual",
                "op": "<=",
                "right": "amortization_modelled",
                "msg": "contractual <= modelled"
            }
        ]
    }
}


# Маппинг всех таблиц
ALL_SPECS = {
    "КРС": KRS_TABLES_SPECS,
    "ОРПРР": ORPRR_TABLES_SPECS
}
