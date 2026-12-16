"""
Сверка данных одной и той же операции в разных таблицах ВНУТРИ микросервиса.

Идея: у каждого сервиса есть правила (Rule). Правило говорит: «строки таблицы A и
таблицы B с одинаковым ключом — это одна и та же операция, значит поля X и Y
обязаны совпасть». Если не совпали — Issue(BLOCK, chk_cross_table_consistency).

Правила описаны данными (KRS_RULES / ORPRR_RULES) — новое правило = одна строка.
Пустые значения и заглушки ('', 'None', NaN) не считаются расхождением (их ловят
другие проверки), а число реально сопоставленных операций возвращается в статистике,
чтобы было видно покрытие сверки.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Tuple
import re
from decimal import Decimal, InvalidOperation
import pandas as pd

from ..models.issue import Issue

CHECK = "chk_cross_table_consistency"
EMPTY = {"", "none", "nan", "null", "nat"}
ERROR_MARKERS = {"###INVALID###VALUE###", "ERROR_VALUE"}
CCY = {"RUR": "RUB", "643": "RUB", "810": "RUB", "840": "USD", "978": "EUR", "156": "CNY", "CNH": "CNY",
       "A98": "XAU", "A99": "XAG", "A76": "XPT", "A33": "XPD"}   # металлы: коды ЦБ РФ -> ISO 4217


# ---------- нормализаторы: приводят значение к сравнимому виду ----------
def _clean(v):
    s = "" if v is None else str(v).strip()
    # тестовые маркеры ошибок не сравниваем: их уже ловят проверки самой таблицы
    if s.lower() in EMPTY or s in ERROR_MARKERS:
        return None
    return s


def n_text(v):
    s = _clean(v)
    return None if s is None else re.sub(r"\s+", " ", s).upper()


def n_id(v):                      # '123.0' == '123'
    s = _clean(v)
    if s is None:
        return None
    try:
        d = Decimal(s)                      # не float: большие id (3.63e+17) теряли точность
        if not d.is_finite():
            return s.upper()
        return str(int(d)) if d == d.to_integral_value() else s
    except (InvalidOperation, ValueError):
        return s.upper()


def n_isin(v):                    # суффикс NEW у cbonds_stocks
    s = n_text(v)
    return s[:-3] if s and s.endswith("NEW") and len(s) == 15 else s


def n_date(v):                    # '2026-04-16 00:00:00' == '2026-04-16'
    s = _clean(v)
    return None if s is None else s[:10]


def n_ccy(v):
    s = n_text(v)
    return CCY.get(s, s)


def n_num(v):
    s = _clean(v)
    try:
        return None if s is None else round(float(s), 4)
    except ValueError:
        return s


NORM = {"text": n_text, "id": n_id, "isin": n_isin, "date": n_date, "ccy": n_ccy, "num": n_num}


@dataclass
class Rule:
    name: str
    left: str                         # короткий ключ таблицы (как в загрузчике)
    right: str                        # та же таблица => поиск «двойников» внутри неё
    key: Tuple[str, str]              # (колонка слева, колонка справа)
    compare: List[Tuple]              # (col_left, col_right, norm)
    key_norm: str = "id"


# ---------------- правила КРС ----------------
KRS_RULES = [
    Rule("Рейтинг выпуска ↔ торги", "emission_ratings", "tradings", ("emission_id", "emission_id"), [
        ("emission_isin_code", "isin_code", "isin"),
        ("emission_emitent_id", "emission_emitent_id", "id"),
        ("emission_emitent_country_id", "emission_emitent_country_id", "id")]),
    Rule("Рейтинг эмитента ↔ торги", "emitent_ratings", "tradings", ("emitent_id", "emission_emitent_id"), [
        ("emission_emitent_country_id", "emission_emitent_country_id", "id")]),
    Rule("Сделка ↔ денежные потоки", "trades", "cf", ("dealnumber", "dealnumber"), [
        ("reportdate", "reportdate", "date")], key_norm="text"),
    Rule("Портфель: дубль позиции (isin+счёт)", "securities", "securities", ("isin,account", "isin,account"), [
        ("volume", "volume", "num"), ("amount", "amount", "num"), ("currency", "currency", "ccy")], key_norm="text"),
    Rule("Сделки: дубль dealnumber", "trades", "trades", ("dealnumber", "dealnumber"), [
        ("nominalrub", "nominalrub", "num"), ("maturitydate", "maturitydate", "date"),
        ("clientcode", "clientcode", "id")], key_norm="text"),
]

# ---------------- правила ОРПРР ----------------
ORPRR_RULES = [
    Rule("Позиция ↔ справочник выпусков", "positions", "emissions", ("product_code_isin", "isin_code"), [
        ("trade_currency", "currency_name", "ccy"),
        ("maturity_date", "maturity_date", "date"),
        ("issuer_attr_inn", "emitent_inn", "id")], key_norm="isin"),
    Rule("Позиция ↔ справочник акций", "positions", "stocks", ("product_code_isin", "isin"), [
        ("trade_currency", "currency_name", "ccy"),
        ("issuer_attr_inn", "emitent_inn", "id")], key_norm="isin"),
    Rule("Позиция ↔ живые сделки", "positions", "livetrades", ("position_id", "trade_id"), [
        ("trade_currency", "trade_currency", "ccy"), ("maturity_date", "maturity_date", "date"),
        ("book", "book", "text"), ("book_legal_entity", "book_legal_entity", "text"),
        ("value_date", "value_date", "date")]),
    Rule("Позиция ↔ график амортизации", "positions", "mortage", ("position_id", "calypso_id"), [
        ("value_date", "value_date", "date")]),
    Rule("Позиция ↔ котировка", "positions", "market_data", ("quote_name", "name"), [
        ("value_date", "value_date", "date")], key_norm="text"),
]

RULES = {"КРС": KRS_RULES, "ОРПРР": ORPRR_RULES}


def _has(df, cols):
    return isinstance(df, pd.DataFrame) and len(df) > 0 and all(c in df.columns for c in cols)


def _mk_issue(msg, row, column, value, table):
    try:
        return Issue("BLOCK", CHECK, msg, row=row, column=column, value=value, table=table)
    except TypeError:                       # Issue без column/value
        return Issue("BLOCK", CHECK, msg, row=row, table=table)


def run_rule(rule: Rule, tables: Dict[str, pd.DataFrame], limit: int = 50):
    """Вернуть (issues, matched_pairs, total_mismatches). issues обрезан до limit, total_mismatches — нет."""
    A, B = tables.get(rule.left), tables.get(rule.right)
    ka, kb = rule.key
    kas, kbs = ka.split(","), kb.split(",")          # составной ключ: "isin,account"
    if not (_has(A, kas + [c[0] for c in rule.compare]) and _has(B, kbs + [c[1] for c in rule.compare])):
        return [], 0, 0
    kn = NORM[rule.key_norm]
    mk = lambda d, cols: d[cols].apply(lambda r: None if any(kn(v) is None for v in r) else "|".join(kn(v) for v in r), axis=1)
    self_rule = rule.left == rule.right
    # номер строки берём из индекса напрямую: reset_index()+rename("index") падал, если индекс именованный
    a = A.assign(_ra=A.index.to_numpy()).assign(_k=lambda d: mk(d, kas))
    b = B.assign(_rb=B.index.to_numpy()).assign(_k=lambda d: mk(d, kbs))
    a, b = a[a["_k"].notna()], b[b["_k"].notna()]
    m = a.merge(b, on="_k", suffixes=("_l", "_r"))
    if self_rule:
        m = m[m["_ra"] < m["_rb"]]            # каждая пара один раз, без сравнения строки с собой
    issues, total = [], 0
    for _, r in m.iterrows():
        for cl, cr, nm in rule.compare:
            lcol = cl + "_l" if cl + "_l" in m.columns else cl
            rcol = cr + "_r" if cr + "_r" in m.columns else cr
            x, y = NORM[nm](r[lcol]), NORM[nm](r[rcol])
            if x is not None and y is not None and x != y:
                total += 1
                if len(issues) < limit:
                    issues.append(_mk_issue(
                        f"[{rule.name}] операция {r['_k']}: {rule.left}.{cl}='{r[lcol]}' ≠ {rule.right}.{cr}='{r[rcol]}'",
                        int(r["_ra"]), cl, f"{r[lcol]} ≠ {r[rcol]}", rule.left))
    return issues, len(m), total


def check_service(service: str, tables: Dict[str, pd.DataFrame]):
    """Запустить все правила сервиса. -> (issues, stats[{rule, matched, mismatches}])"""
    all_issues, stats = [], []
    for rule in RULES.get(service, []):
        iss, matched, total = run_rule(rule, tables)
        all_issues += iss
        stats.append({"rule": rule.name, "matched": matched, "mismatches": total})   # раньше было len(iss) <= 50
    return all_issues, stats
