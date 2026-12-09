"""Демо для защиты: одна и та же операция в разных таблицах — сначала данные согласованы, потом портим одно поле.
Запуск: python demo_consistency.py"""
import pandas as pd
from src.validators.consistency import check_service

def make():
    krs = {
        "tradings": pd.DataFrame({"emission_id": ["1", "2"], "isin_code": ["US111", "US222"],
                                  "emission_emitent_id": ["10", "20"], "emission_emitent_country_id": ["128", "96"]}),
        "emission_ratings": pd.DataFrame({"emission_id": ["1", "2"], "emission_isin_code": ["US111", "US222"],
                                          "emission_emitent_id": ["10", "20"], "emission_emitent_country_id": ["128", "96"]}),
    }
    orprr = {
        "positions": pd.DataFrame({"position_id": ["500", "501"], "product_code_isin": ["RU0001", "RU0002"],
                                   "trade_currency": ["RUB", "USD"], "maturity_date": ["2029-02-06 00:00:00"] * 2,
                                   "issuer_attr_inn": ["7707083893", "7710140679"], "value_date": ["2024-07-01"] * 2}),
        "emissions": pd.DataFrame({"isin_code": ["RU0001", "RU0002"], "currency_name": ["RUB", "USD"],
                                   "maturity_date": ["2029-02-06"] * 2, "emitent_inn": ["7707083893", "7710140679"]}),
    }
    return krs, orprr

def run(title, krs, orprr):
    print(f"\n=== {title} ===")
    for svc, t in (("КРС", krs), ("ОРПРР", orprr)):
        issues, stats = check_service(svc, t)
        used = [s for s in stats if s["matched"]]
        print(f"{svc}: сопоставлено операций: {sum(s['matched'] for s in used)}, ошибок: {len(issues)}")
        for i in issues:
            print(f"   [{i.severity}] {i.message}")

krs, orprr = make()
run("1. Данные согласованы", krs, orprr)
krs["emission_ratings"].loc[1, "emission_isin_code"] = "US999"        # ISIN выпуска разный в рейтингах и торгах
orprr["emissions"].loc[0, "maturity_date"] = "2031-01-01"             # дата погашения разная в позициях и справочнике
orprr["emissions"].loc[1, "currency_name"] = "EUR"                    # валюта разная
run("2. Испорчены данные одной операции", krs, orprr)
