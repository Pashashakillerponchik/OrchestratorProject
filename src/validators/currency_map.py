"""Соответствие внутреннего id валюты Cbonds -> ISO 4217.

Источники:
  - из данных Cbonds (cbonds_stocks, cbonds_emissions, cbonds_tradings_stocks): 69 соответствий
  - ПО СТРАНЕ (не из данных Cbonds, требует проверки): 42 соответствия, помечены BY_COUNTRY
"""

# --- из данных Cbonds ---
CBONDS_CURRENCY_TO_ISO = {
    "1": "RUB",
    "2": "USD",
    "3": "EUR",
    "4": "AZN",
    "5": "BYR",
    "6": "CAD",
    "7": "CHF",
    "12": "GBP",
    "15": "JPY",
    "17": "KZT",
    "21": "UZS",
    "22": "UAH",
    "23": "ARS",
    "24": "SGD",
    "25": "SEK",
    "26": "PLN",
    "29": "HUF",
    "30": "ILS",
    "31": "NOK",
    "32": "BRL",
    "33": "EGP",
    "34": "COP",
    "36": "CLP",
    "37": "AED",
    "38": "ZAR",
    "39": "TRY",
    "40": "AUD",
    "41": "HKD",
    "42": "PHP",
    "43": "RON",
    "44": "MXN",
    "46": "INR",
    "47": "CNY",
    "49": "MYR",
    "51": "IDR",
    "53": "THB",
    "55": "KRW",
    "61": "CZK",
    "63": "TWD",
    "65": "MNT",
    "67": "ISK",
    "69": "DKK",
    "71": "BGN",
    "82": "NZD",
    "83": "LKR",
    "85": "VND",
    "87": "NGN",
    "95": "HRK",
    "97": "BHD",
    "107": "BSD",
    "109": "BDT",
    "117": "BOB",
    "119": "BAM",
    "121": "BWP",
    "149": "IRR",
    "153": "JMD",
    "155": "JOD",
    "159": "KWD",
    "173": "MUR",
    "175": "MAD",
    "185": "OMR",
    "187": "PKR",
    "195": "QAR",
    "199": "SAR",
    "227": "CLF",
    "233": "XOF",
    "241": "BYN",
    "247": "GBX",
    "297": "XAF",
}

# --- ПО СТРАНЕ (не из данных Cbonds; проверить) ---
# страна -> ISO 4217; id взяты из cbonds_trading_grounds (currency -> country)
BY_COUNTRY = {
    "0": "GBP",    # Guernsey
    "13": "GEL",   # Georgia
    "16": "KGS",   # Kyrgyzstan
    "19": "MDL",   # Moldova
    "28": "AMD",   # Armenia
    "35": "UYU",   # Uruguay
    "45": "PEN",   # Peru
    "57": "TND",   # Tunisia
    "73": "RSD",   # Serbia
    "75": "TZS",   # Tanzania
    "77": "ETB",   # Ethiopia
    "89": "GHS",   # Ghana
    "93": "ALL",   # Albania
    "99": "DZD",   # Algeria
    "103": "AOA",  # Angola
    "115": "BMD",  # Bermuda
    "125": "KHR",  # Cambodia
    "129": "KYD",  # Cayman Islands
    "131": "CRC",  # Costa Rica
    "135": "DOP",  # Dominican Republic
    "137": "USD",  # Ecuador
    "139": "SVC",  # El Salvador
    "147": "HNL",  # Honduras
    "151": "IQD",  # Iraq
    "157": "KES",  # Kenya
    "161": "LBP",  # Lebanon
    "167": "MOP",  # Macau
    "171": "MWK",  # Malawi
    "177": "MZN",  # Mozambique
    "179": "NAD",  # Namibia
    "181": "NIO",  # Nicaragua
    "189": "PAB",  # Panama
    "193": "PYG",  # Paraguay
    "197": "RWF",  # Rwanda
    "205": "TJS",  # Tajikistan
    "207": "TTD",  # Trinidad and Tobago
    "211": "UGX",  # Uganda
    "213": "VES",  # Venezuela
    "221": "MKD",  # North Macedonia
    "243": "LAK",  # Laos
    "261": "SZL",  # Eswatini
    "317": "SYP",  # Syria
}

# итоговый словарь для валидатора: сначала данные Cbonds, потом по стране
ALL_CURRENCY_MAP = {**BY_COUNTRY, **CBONDS_CURRENCY_TO_ISO}
