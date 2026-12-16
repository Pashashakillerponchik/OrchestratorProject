"""
Полный набор 34 проверок для валидации КРС и ОРПРР
ID: A2 - A34 + базовые функции
"""
import re
from datetime import datetime
import pandas as pd
from decimal import Decimal, InvalidOperation
from typing import List, Callable, Dict
from ..models.issue import Issue

def _i(sev, check, msg, row=None, table=None):
    """Вспомогательная функция для создания Issue"""
    return Issue(sev, check, msg, row, table=table)


def _as(issues, name):
    """Вернуть Issue под именем проверки, которую вызвали (а не внутренней, например chk_regex)."""
    for i in issues:
        i.check = name
    return issues


def _int_or_none(v):
    """int(v) или None, если значение не целое (например, маркер ошибки)."""
    try:
        return int(float(str(v)))
    except (TypeError, ValueError):
        return None

_BLANK = {"", "none", "null", "nan", "nat"}
_DATE_STUBS = {"1900-01-01", "1970-01-01", "5999-12-31"}


def _is_blank(v) -> bool:
    """NULL или текстовая заглушка ('', 'None', 'NULL', 'nan') — отсутствие значения."""
    try:
        if pd.isna(v):
            return True
    except (TypeError, ValueError):
        pass
    return str(v).strip().lower() in _BLANK


def _is_unix_ts(v) -> bool:
    """Unix-время в секундах (10 цифр, 2000..2100)."""
    return isinstance(v, str) and v.isdigit() and len(v) == 10 and 946684800 <= int(v) <= 4102444800


def _valid_iso(v) -> bool:
    try:
        datetime.strptime(str(v).strip()[:10], "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _to_ts(s) -> pd.Series:
    """Безопасный парсинг дат. Даты вне диапазона pandas (5999-12-31) НЕ становятся NaT:
    в pandas 2.x они выпадали из pd.to_datetime и все такие строки считались ошибочными."""
    s = pd.Series(s).astype("string")
    out = pd.to_datetime(s, errors="coerce", format="mixed")
    far = (out.isna() & s.str.match(r"^\d{4}-\d{2}-\d{2}").fillna(False)).astype(bool)
    if far.any():
        ok = s[far].map(_valid_iso).astype(bool)
        try:
            out = out.astype("datetime64[ns]")
        except (ValueError, TypeError, OverflowError):
            out = out.astype(object)
        out.loc[ok[ok].index] = pd.Timestamp.max
    return out


# Внутренние коды банка в поле ISIN (VTB000001340): VTB — префикс банка, а не код страны,
# контрольная сумма Luhn не применима. Для них проверяется только формат.
INTERNAL_ISIN_PREFIXES = ("VTB",)


def _isin_ok(isin: str) -> bool:
    """Проверка корректности ISIN (ISO 6166: формат + контрольная цифра Luhn)"""
    if not isinstance(isin, str):
        return False
    isin = isin.strip().upper()
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
        return False
    if isin.startswith(INTERNAL_ISIN_PREFIXES):
        return True
    # буквы -> два числа (A=10 .. Z=35), цифры -> как есть
    expanded = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in isin)
    total = 0
    for i, ch in enumerate(reversed(expanded)):
        d = int(ch)
        if i % 2 == 1:  # каждая вторая цифра справа удваивается
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0

# ============ 34 ПРОВЕРКИ ============

# A2: Проверка структуры
def chk_structure(df, expected_cols, exact_order=True, table_name=""):
    """A2: Проверка структуры таблицы (состав, имена, порядок, типы столбцов)"""
    issues = []
    cols = list(df.columns)
    if len(cols) != len(expected_cols):
        issues.append(_i("BLOCK", "chk_structure", 
            f"Колонок {len(cols)}, ожидалось {len(expected_cols)}", table=table_name))
    if exact_order and cols != expected_cols:
        issues.append(_i("BLOCK", "chk_structure", 
            "Порядок/имена колонок не совпадают с эталоном", table=table_name))
    elif not exact_order and set(cols) != set(expected_cols):
        issues.append(_i("BLOCK", "chk_structure", 
            "Состав колонок не совпадает с эталоном", table=table_name))
    return issues


# A3: Проверка что таблица не пустая
def chk_non_empty(df, table_name=""):
    """A3: Проверка что таблица не пустая"""
    return [] if len(df) > 0 else [_i("BLOCK", "chk_non_empty", "Таблица пустая", table=table_name)]


# A4: Проверка отклонения кол-ва строк от прошлой загрузки
def chk_row_count_delta(df, prev_count, threshold=0.3, table_name=""):
    """A4: Проверка отклонения кол-во строк от предыдущей загрузки"""
    if prev_count is None or prev_count == 0:
        return []
    delta = abs(len(df) - prev_count) / prev_count
    if delta > threshold:
        return [_i("WARN", "chk_row_count_delta", 
            f"Отклонение строк {delta:.1%} > {threshold:.0%} (было {prev_count}, стало {len(df)})", table=table_name)]
    return []


# A5: Проверка обязательности полей
def chk_not_null(df, cols, table_name=""):
    """A5: Проверка обязательности полей (NOT NULL)"""
    issues = []
    for c in cols:
        if c not in df.columns:
            issues.append(_i("BLOCK", "chk_not_null", f"Нет колонки {c}", table=table_name))
            continue
        bad = df[df[c].isna()]
        for bad_idx in bad.index:
            issues.append(_i("ROW", "chk_not_null", 
                f"{c}: NULL", int(bad_idx), table=table_name))
    return issues


# A6: Проверка уникальности
def chk_unique(df, cols, table_name=""):
    """A6: Проверка уникальности (PRIMARY KEY, UNIQUE)"""
    if any(c not in df.columns for c in cols):
        return [_i("BLOCK", "chk_unique", f"Нет колонок {cols}", table=table_name)]
    dup = df[df.duplicated(subset=cols, keep=False)]
    if len(dup):
        return [_i("ROW", "chk_unique", 
            f"Дубли по {cols}: {len(dup)} строк", int(dup.index[0]), table=table_name)]
    return []


# A7: Проверка регулярного выражения
def chk_regex(df, col, pattern, allow_null=False, table_name=""):
    """A7: Проверка что значение соответствует регулярному выражению"""
    if col not in df.columns:
        return [_i("BLOCK", "chk_regex", f"Нет колонки {col}", table=table_name)]
    issues = []
    s = df[col].astype("string")
    if allow_null:
        blank = s.isna() | s.str.strip().str.lower().isin(_BLANK)      # 'NULL'/'None' как текст — тоже пусто
        mask = ~blank & ~s.str.fullmatch(pattern).fillna(False).astype(bool)
    else:
        mask = s.isna() | ~s.str.fullmatch(pattern)
    bad = df[mask]
    for bad_idx in bad.index:
        v = df.loc[bad_idx, col]
        issues.append(_i("ROW", "chk_regex", 
            f"{col}: не соответствует {pattern}: {v}", int(bad_idx), table=table_name))
    return issues


# A8: Проверка домена
def chk_domain(df, col, allowed, allow_null=False, table_name=""):
    """A8: Проверка значения в допустимом диапазоне (домен)"""
    if col not in df.columns:
        return [_i("BLOCK", "chk_domain", f"Нет колонки {col}", table=table_name)]
    s = df[col]
    bad = df[s.notna() & ~s.isin(allowed)] if allow_null else df[~s.isin(allowed)]
    if len(bad):
        return [_i("ROW", "chk_domain", 
            f"{col}: значения вне {allowed}", int(bad.index[0]), table=table_name)]
    return []


# A9: Проверка чисел decimal
def chk_decimal(df, col, min_value=None, max_value=None, allow_null=False, table_name=""):
    """A9: Проверка числовых значений (decimal, диапазоны)"""
    if col not in df.columns:
        return [_i("BLOCK", "chk_decimal", f"Нет колонки {col}", table=table_name)]
    issues = []
    for idx, v in df[col].items():
        if _is_blank(v):
            if not allow_null:
                issues.append(_i("ROW", "chk_decimal", f"{col}: NULL", int(idx), table=table_name))
            continue
        try:
            d = Decimal(str(v).strip().replace(",", "."))
            if not d.is_finite():          # NaN/Infinity: сравнение с Decimal бросало InvalidOperation
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            issues.append(_i("ROW", "chk_decimal", 
                f"{col}: не число: {v}", int(idx), table=table_name))
            continue
        if min_value is not None and d < Decimal(str(min_value)):
            issues.append(_i("ROW", "chk_decimal", 
                f"{col}: {d} < {min_value}", int(idx), table=table_name))
        if max_value is not None and d > Decimal(str(max_value)):
            issues.append(_i("ROW", "chk_decimal", 
                f"{col}: {d} > {max_value}", int(idx), table=table_name))
    return issues


# A10: Проверка дат
def chk_date(df, cols, allow_stub=False, table_name=""):
    """A10: Проверка корректности дат (формат, отсутствие заглушек)"""
    if isinstance(cols, str):
        cols = [cols]
    issues = []
    stubs = {"1900-01-01", "1970-01-01", "5999-12-31"} if allow_stub else set()
    for c in cols:
        if c not in df.columns:
            issues.append(_i("BLOCK", "chk_date", f"Нет колонки {c}", table=table_name))
            continue
        s = df[c].astype("string")
        # Unix-время в секундах (например curr_coupon_date в cbonds_emissions) — корректная дата
        unix_ok = s.map(_is_unix_ts).astype(bool)
        # Заглушки Cbonds (None / пусто) — не дата, а отсутствие значения
        not_null = s.notna() & ~s.str.strip().str.upper().isin(["NONE", "NULL", "NAN", ""])
        bad = df[not_null & ~s.isin(stubs) & ~unix_ok & _to_ts(s).isna()]
        for bad_idx in bad.index:
            issues.append(_i("ROW", "chk_date", 
                f"{c}: некорректная дата", int(bad_idx), table=table_name))
    return issues


# A11: Проверка порядка дат
def chk_date_order(df, pairs, table_name=""):
    """A11: Проверка логического порядка дат (startdate <= enddate и т.д.)"""
    issues = []
    for left, op, right in pairs:
        if left not in df.columns or right not in df.columns:
            issues.append(_i("BLOCK", "chk_date_order", 
                f"Нет колонок {left}/{right}", table=table_name))
            continue
        l = _to_ts(df[left])
        r = _to_ts(df[right])
        mask = {"<=": l <= r, "<": l < r, ">=": l >= r, ">": l > r, "=": l == r}[op]
        bad = df[~(mask | l.isna() | r.isna())]
        if len(bad):
            issues.append(_i("ROW", "chk_date_order", 
                f"Нарушено {left} {op} {right}", int(bad.index[0]), table=table_name))
    return issues


# A12: Проверка версии SCD2 на дату отчёта (as-of)
def _scd2_asof_mask(df, report_date, from_col, to_col):
    f, t = _to_ts(df[from_col]), _to_ts(df[to_col])      # 5999-12-31 -> Timestamp.max, а не NaT
    rd = _to_ts(pd.Series([str(report_date)])).iloc[0]
    if pd.isna(rd):
        return None, None
    # дата отчёта без времени: версия [.., 2024-03-31 23:59:59] действует весь день 2024-03-31
    in_range = (f <= rd + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)) & (rd <= t) & (f < t)
    return in_range.fillna(False).astype(bool), rd


def scd2_current(df, report_date, from_col="odseffective_from_dt", to_col="odseffective_to_dt",
                 deleted_col="odsdeleted_flg"):
    """Срез SCD2: только версии, действующие на дату отчёта и не удалённые. Для таблиц без SCD2-колонок
    возвращает df как есть. Нужен для уникальности: у одного ключа может быть несколько версий-историй."""
    if report_date is None or any(c not in df.columns for c in (from_col, to_col, deleted_col)):
        return df
    in_range, _ = _scd2_asof_mask(df, report_date, from_col, to_col)
    if in_range is None:
        return df
    deleted = pd.to_numeric(df[deleted_col], errors="coerce").fillna(0) != 0
    return df[in_range & ~deleted]


def chk_scd2_asof(df, report_date, from_col="odseffective_from_dt", to_col="odseffective_to_dt",
                  deleted_col="odsdeleted_flg", table_name=""):
    """A12: на дату отчёта должна существовать версия SCD2 (не удалённая).
    Закрытые исторические версии — норма и ошибкой НЕ считаются (раньше помечалась каждая такая строка)."""
    try:
        if any(c not in df.columns for c in [from_col, to_col, deleted_col]):
            return [_i("BLOCK", "chk_scd2_asof", "Нет колонок SCD2", table=table_name)]
        in_range, rd = _scd2_asof_mask(df, report_date, from_col, to_col)
        if in_range is None:
            return [_i("WARN", "chk_scd2_asof", f"Некорректная дата отчёта {report_date}", table=table_name)]
        deleted = pd.to_numeric(df[deleted_col], errors="coerce").fillna(0) != 0

        issues = []
        for idx in df.index[in_range & deleted]:
            issues.append(_i("ROW", "chk_scd2_asof",
                f"Версия на {report_date} помечена удалённой ({deleted_col})", int(idx), table=table_name))
        if not (in_range & ~deleted).any():
            last = _to_ts(df[to_col]).max()
            last = last.strftime("%Y-%m-%d") if pd.notna(last) else "?"       # без времени: UI режет сообщение по ':'
            issues.append(_i("BLOCK", "chk_scd2_asof",
                f"Нет ни одной версии на {report_date} (последняя версия закрыта {last}), "
                f"проверьте, что передана дата отчёта, а не текущая дата", table=table_name))
        return issues
    except Exception as e:
        return [_i("WARN", "chk_scd2_asof", f"Ошибка проверки SCD2: {str(e)}", table=table_name)]


# A13: Проверка открытой версии SCD2
def chk_scd2_open(df, active_col="odsis_active_flg", deleted_col="odsdeleted_flg",
                  to_col="odseffective_to_dt", report_date=None, from_col="odseffective_from_dt", table_name=""):
    """A13: согласованность флагов SCD2 у версии, действующей на дату отчёта:
    не удалена, и is_active=1 <=> to_dt=5999-12-31. Закрытая версия с is_active=0 и реальной to_dt — корректна.
    Без report_date проверяются все строки (старое поведение: только открытые версии)."""
    if any(c not in df.columns for c in [active_col, deleted_col, to_col]):
        return [_i("BLOCK", "chk_scd2_open", "Нет колонок SCD2", table=table_name)]
    rows = df
    if report_date is not None and from_col in df.columns:
        in_range, _ = _scd2_asof_mask(df, report_date, from_col, to_col)
        if in_range is not None:
            rows = df[in_range]
    issues = []
    for idx, row in rows.iterrows():
        active, deleted, to_dt = row[active_col], row[deleted_col], row[to_col]
        active_v = None if pd.isna(active) else _int_or_none(active)
        deleted_ok = True if pd.isna(deleted) else _int_or_none(deleted) == 0
        is_open_dt = (not pd.isna(to_dt)) and str(to_dt).strip()[:10] == "5999-12-31"
        if report_date is None:
            ok = active_v == 1 and deleted_ok and is_open_dt
        else:
            ok = deleted_ok and active_v in (0, 1) and (active_v == 1) == is_open_dt
        if not ok:
            issues.append(_i("ROW", "chk_scd2_open",
                f"Версия SCD2 несогласована: is_active={active}, deleted={deleted}, to_dt={to_dt}",
                int(idx), table=table_name))
    return issues


# A14: Проверка единственного значения
def chk_single_value(df, col, expected=None, table_name=""):
    """A14: Проверка что колонка содержит только одно значение (одна дата отчёта)"""
    if col not in df.columns:
        return [_i("BLOCK", "chk_single_value", f"Нет колонки {col}", table=table_name)]
    
    unique_vals = df[col].dropna().astype("string").unique()
    if len(unique_vals) == 0:
        return []
    
    if len(unique_vals) != 1:
        actual = ", ".join(unique_vals[:5])
        return [_i("BLOCK", "chk_single_value", 
            f"{col}: найдено {len(unique_vals)} значений, ожидалось 1: {actual}", table=table_name)]
    
    if expected is not None and str(unique_vals[0]) != str(expected):
        return [_i("BLOCK", "chk_single_value", 
            f"{col}: найдено {unique_vals[0]}, ожидалось {expected}", table=table_name)]
    
    return []


# A15: Ссылочная целостность
def chk_reference(df, col, ref_df, ref_col, table_name=""):
    """A15: Проверка ссылочной целостности (FOREIGN KEY)"""
    if col not in df.columns or ref_col not in ref_df.columns:
        return [_i("BLOCK", "chk_reference", f"Нет колонок {col}/{ref_col}", table=table_name)]
    bad = df[df[col].notna() & ~df[col].isin(ref_df[ref_col])]
    if len(bad):
        return [_i("ROW", "chk_reference", 
            f"{col}: нет в {ref_col}", int(bad.index[0]), table=table_name)]
    return []


# A16: Покрытие справочником
def chk_coverage(df, col, ref_df, ref_col, threshold=0.95, table_name=""):
    """A16: Проверка покрытия справочником (процент найденных значений >= порог)"""
    if col not in df.columns or ref_col not in ref_df.columns:
        return [_i("BLOCK", "chk_coverage", f"Нет колонок {col}/{ref_col}", table=table_name)]
    total = df[col].notna().sum()
    if total == 0:
        return []
    cov = df[col].isin(ref_df[ref_col]).sum() / total
    if cov < threshold:
        return [_i("WARN", "chk_coverage", 
            f"{col}: покрытие {cov:.1%} < {threshold:.1%}", table=table_name)]
    return []


# A17: Сравнение колонок
def chk_cross_equal(df1, col1, df2, col2, table_name=""):
    """A17: Проверка что множества значений в двух таблицах совпадают"""
    if col1 not in df1.columns or col2 not in df2.columns:
        return [_i("BLOCK", "chk_cross_equal", 
            f"Нет колонок {col1}/{col2}", table=table_name)]
    
    set1 = set(df1[col1].dropna().astype("string").unique())
    set2 = set(df2[col2].dropna().astype("string").unique())
    
    if set1 != set2:
        only_in_first = set1 - set2
        only_in_second = set2 - set1
        msg = f"Множества отличаются"
        if only_in_first:
            msg += f" (только в первой: {len(only_in_first)})"
        if only_in_second:
            msg += f" (только во второй: {len(only_in_second)})"
        return [_i("WARN", "chk_cross_equal", msg, table=table_name)]
    
    return []


# A18: Проверка Bid <= Ask
def chk_bid_ask(df, bid, ask, table_name=""):
    """A18: Проверка что Bid <= Ask (для котировок)"""
    if bid not in df.columns or ask not in df.columns:
        return [_i("BLOCK", "chk_bid_ask", "Нет bid/ask", table=table_name)]
    b = pd.to_numeric(df[bid], errors="coerce")
    a = pd.to_numeric(df[ask], errors="coerce")
    bad = df[(b.notna() & a.notna()) & (b > a)]
    if len(bad):
        return [_i("ROW", "chk_bid_ask", f"{bid} > {ask}", int(bad.index[0]), table=table_name)]
    return []


# A19: Проверка ISIN
def chk_isin_format(df, col, table_name=""):
    """A19 (формат): ISIN — два буквенных символа, девять буквенно-цифровых и цифра. Контрольная сумма не проверяется."""
    if col not in df.columns:
        return [_i("BLOCK", "chk_isin", f"Нет колонки {col}", table=table_name)]
    issues = []
    for idx, v in df[col].items():
        if _is_blank(v):
            continue
        if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", str(v).strip().upper()):
            issues.append(_i("ROW", "chk_isin", f"{col}: неверный формат ISIN {v}", int(idx), table=table_name))
    return issues


def chk_isin(df, col, strip_new=False, allow_null=True, table_name=""):
    """A19: Проверка корректности ISIN (контрольная сумма Luhn).
    strip_new — снять технический суффикс NEW/_old (cbonds_stocks), только с конца значения.
    allow_null — NULL не ошибка (обязательность проверяет chk_not_null)."""
    if col not in df.columns:
        return [_i("BLOCK", "chk_isin", f"Нет колонки {col}", table=table_name)]
    issues = []
    for idx, v in df[col].items():
        if _is_blank(v):
            if not allow_null:
                issues.append(_i("ROW", "chk_isin", f"{col}: NULL", int(idx), table=table_name))
            continue
        s_ = str(v).strip().upper()
        if s_.endswith("_OLD"):
            continue                        # служебная метка устаревшего ISIN — формат не проверяем
        if strip_new:
            s_ = re.sub(r"(NEW|_OLD)$", "", s_)     # раньше replace("NEW","") портил ISIN с 'NEW' внутри
        if not _isin_ok(s_):
            issues.append(_i("ROW", "chk_isin",
                f"{col}: неверный ISIN {v}", int(idx), table=table_name))
    return issues


# A20: Проверка кода валюты
def chk_currency(df, col, allowed=None, allow_null=True, table_name=""):
    """A20: Код валюты: ISO 4217 (3 буквы), код ЦБ РФ (буква + 2 цифры: A98, C44…) или значение из CCY_EXTRA_VALUES."""
    if col not in df.columns:
        return [_i("BLOCK", "chk_currency", f"Нет колонки {col}", table=table_name)]
    issues = []
    for idx, v in df[col].items():
        if _is_blank(v):
            if not allow_null:
                issues.append(_i("ROW", "chk_currency", f"{col}: NULL", int(idx), table=table_name))
            continue
        c = str(v).strip()
        if c in CCY_EXTRA_VALUES:
            continue
        if not re.fullmatch(CCY_RE, c):
            issues.append(_i("ROW", "chk_currency",
                f"{col}: не соответствует ISO 4217/коду ЦБ: {v}", int(idx), table=table_name))
    if allowed is not None:
        issues.extend(_as(chk_domain(df, col, allowed, allow_null=allow_null, table_name=table_name), "chk_currency"))
    return issues


# A21: Проверка счёта из 19 или 20 цифр
def chk_account20(df, col, table_name=""):
    """A21: Проверка что счёт состоит из 19 или 20 цифр"""
    if col not in df.columns:
        return [_i("BLOCK", "chk_account20", f"Нет колонки {col}", table=table_name)]
    issues = []
    for idx, v in df[col].astype("string").items():
        if pd.isna(v):
            continue
        if not re.fullmatch(r"^\d{19,20}$", str(v).strip()):
            issues.append(_i("ROW", "chk_account20", 
                f"{col}: счёт не 19 и не 20 цифр: {v}", int(idx), table=table_name))
    return issues


# A22: Проверка пустых колонок
def chk_no_empty_columns(df, cols, table_name=""):
    """A22: Проверка что колонки не полностью пусты (не использовать как входные признаки)"""
    issues = []
    for col in cols:
        if col not in df.columns:
            issues.append(_i("BLOCK", "chk_no_empty_columns", f"Нет колонки {col}", table=table_name))
            continue
        if df[col].notna().sum() == 0:
            issues.append(_i("WARN", "chk_no_empty_columns", 
                f"{col}: колонка полностью пустая", table=table_name))
    return issues


# A23: Условная обязательность
def chk_condition_required(df, mask, required_cols, table_name=""):
    """A23: Условная обязательность полей (если mask=True, то cols не должны быть NULL)"""
    if not isinstance(mask, pd.Series):
        return [_i("WARN", "chk_condition_required", "mask не является Series", table=table_name)]
    
    issues = []
    for col in required_cols:
        if col not in df.columns:
            issues.append(_i("BLOCK", "chk_condition_required", f"Нет колонки {col}", table=table_name))
            continue
        
        bad = df[mask & df[col].isna()]
        for bad_idx in bad.index:
            issues.append(_i("ROW", "chk_condition_required", 
                f"{col}: обязательна по условию (NULL)",
                int(bad_idx), table=table_name))
    
    return issues


# A24: Проверка batch_ref
def chk_batch_ref(df, col="batch_ref", pattern=r"^[0-9A-F]{32}$", table_name=""):
    """A24: Проверка batch_ref (должен быть один на весь файл, ^[0-9A-F]{32}$)"""
    if col not in df.columns:
        return [_i("BLOCK", "chk_batch_ref", f"Нет колонки {col}", table=table_name)]
    issues = []
    # Проверить не-NULL
    null_rows = df[df[col].isna()]
    if len(null_rows) > 0:
        issues.append(_i("ROW", "chk_batch_ref", f"{col}: NULL", int(null_rows.index[0]), table=table_name))
    # Проверить формат
    for idx, v in df[col].items():
        if pd.isna(v):
            continue
        if not re.fullmatch(pattern, str(v).strip().upper()):
            issues.append(_i("ROW", "chk_batch_ref", 
                f"{col}: не соответствует формату {pattern}: {v}", int(idx), table=table_name))
    # Проверить что один на файл
    if col in df.columns:
        unique_count = df[col].nunique(dropna=True)
        if unique_count != 1:
            issues.append(_i("BLOCK", "chk_batch_ref", 
                f"{col}: должен быть один на файл, найдено {unique_count}", table=table_name))
    return issues


# A25: Проверка пробелов в тексте
def chk_text_trim(df, col, table_name=""):
    """A25: Проверка что текстовые значения не имеют пробелов по краям"""
    if col not in df.columns:
        return [_i("BLOCK", "chk_text_trim", f"Нет колонки {col}", table=table_name)]
    
    issues = []
    s = df[col].astype("string")
    bad = df[s.notna() & (s != s.str.strip())]
    for bad_idx in bad.index:
        v = df.loc[bad_idx, col]
        issues.append(_i("ROW", "chk_text_trim", 
            f"{col}: пробелы по краям: '{v}'",
            int(bad_idx), table=table_name))
    
    return issues


# A26: Проверка числового текста
def chk_numeric_text(df, col, table_name=""):
    """A26: Проверка что текстовое поле содержит только числа"""
    return _as(chk_decimal(df, col, allow_null=False, table_name=table_name), "chk_numeric_text")


# A27: Проверка полноты пакета
def chk_package_completeness(tables: Dict[str, pd.DataFrame], required: list) -> List[Issue]:
    """A27: Проверка что получены все обязательные таблицы в пакете"""
    issues = []
    for table_name in required:
        if table_name not in tables:
            issues.append(_i("BLOCK", "chk_package_completeness", 
                f"Таблица {table_name} не найдена в пакете"))
        elif len(tables[table_name]) == 0:
            issues.append(_i("BLOCK", "chk_package_completeness", 
                f"Таблица {table_name} пустая"))
    return issues


# A28: Проверка дат отчёта
def chk_report_dates(tables: Dict[str, pd.DataFrame], cols: Dict[str, str], 
                     expected_date, table_name=""):
    """A28: Проверка что дата отчёта одна на весь пакет таблиц"""
    issues = []
    dates_found = set()
    
    # cols: {table_name: col_name, ...}
    for tname, cname in cols.items():
        if tname not in tables or cname not in tables[tname].columns:
            continue
        tbl_dates = tables[tname][cname].dropna().astype("string").unique()
        dates_found.update(tbl_dates)
    
    if len(dates_found) == 0:
        return [_i("WARN", "chk_report_dates", "Даты не найдены", table=table_name)]
    
    if len(dates_found) > 1:
        issues.append(_i("BLOCK", "chk_report_dates", 
            f"Множество дат отчёта: {dates_found}", table=table_name))
    
    expected_str = str(expected_date)
    if expected_str not in dates_found:
        actual = next(iter(dates_found)) if dates_found else "?"
        issues.append(_i("BLOCK", "chk_report_dates", 
            f"Дата {actual}, ожидалась {expected_str}", table=table_name))
    
    return issues


# A29: Проверка ИНН
def chk_inn(df, col, table_name=""):
    """A29: Проверка ИНН (10 или 12 цифр)"""
    if col not in df.columns:
        return [_i("BLOCK", "chk_inn", f"Нет колонки {col}", table=table_name)]
    
    issues = []
    for idx, v in df[col].astype("string").items():
        if _is_blank(v):
            continue
        if re.search(r"[A-Za-zА-Яа-я]", str(v)):
            continue  # иностранный идентификатор нерезидента — иной формат допустим (спецификация, п. 6)
        digits = re.sub(r"\D", "", re.sub(r"\.0+$", "", str(v).strip()))   # '7707083893.0' из float -> 10 цифр
        if len(digits) not in (10, 12):
            issues.append(_i("ROW", "chk_inn", 
                f"{col}: ИНН должен быть 10 или 12 цифр, найдено {len(digits)}: {v}",
                int(idx), table=table_name))
    
    return issues


# A30: Проверка LEI
def chk_lei(df, col, table_name=""):
    """A30: Проверка LEI (20 символов: 18 буквенно-цифровых + 2 цифры)"""
    return _as(chk_regex(df, col, r"^[A-Z0-9]{18}[0-9]{2}$", allow_null=True, table_name=table_name), "chk_lei")


# A31: Проверка MIC кода
def chk_mic(df, col, table_name=""):
    """A31: Проверка MIC кода биржи (4 буквы, ISO 10383)"""
    return _as(chk_regex(df, col, r"^[A-Z]{4}$", allow_null=True, table_name=table_name), "chk_mic")


# A32: Проверка URL
def chk_url(df, col, table_name=""):
    """A32: Проверка URL. Схема необязательна: в справочниках Cbonds встречается www.site.it без http(s)://"""
    return _as(chk_regex(df, col, r"^(https?://)?[^\s/]+\.[^\s/]+(/\S*)?$", allow_null=True, table_name=table_name), "chk_url")


# A33: Сравнение двух колонок
def chk_compare_cols(df, left, op, right, table_name=""):
    """A33: Сравнение двух числовых колонок (например left > right)"""
    if left not in df.columns or right not in df.columns:
        return [_i("BLOCK", "chk_compare_cols", f"Нет колонок {left}/{right}", table=table_name)]
    
    issues = []
    l = pd.to_numeric(df[left], errors="coerce")
    r = pd.to_numeric(df[right], errors="coerce")
    
    ops = {
        "<": lambda a, b: a < b,
        "<=": lambda a, b: a <= b,
        ">": lambda a, b: a > b,
        ">=": lambda a, b: a >= b,
        "=": lambda a, b: a == b,
        "!=": lambda a, b: a != b,
    }
    
    if op not in ops:
        return [_i("BLOCK", "chk_compare_cols", f"Неизвестный оператор {op}", table=table_name)]
    
    mask = l.notna() & r.notna()
    cond = ops[op](l, r)
    
    bad = df[mask & ~cond]
    for bad_idx in bad.index:
        lv = df.loc[bad_idx, left]
        rv = df.loc[bad_idx, right]
        issues.append(_i("ROW", "chk_compare_cols", 
            f"{left} {op} {right} не выполнено: {lv} {op} {rv}",
            int(bad_idx), table=table_name))
    
    return issues


# A34: Пользовательская проверка
def chk_custom(df, func: Callable, severity="ROW", table_name=""):
    """A34: Пользовательская функция проверки (custom business logic)"""
    try:
        result = func(df)
        if result is None or result is True:
            return []
        if result is False:
            return [_i(severity, "chk_custom", "Пользовательское условие не выполнено", table=table_name)]
        if isinstance(result, list):
            return result
        return [_i(severity, "chk_custom", str(result), table=table_name)]
    except Exception as e:
        return [_i("BLOCK", "chk_custom", f"Ошибка проверки: {str(e)}", table=table_name)]


# ============ СКВОЗНЫЕ ПРОВЕРКИ ДЛЯ ОБСЛУЖИВАНИЯ ============

def chk_cross_service_dates(tables: Dict[str, pd.DataFrame], 
                             krs_date_cols: Dict[str, str], 
                             orprr_date_cols: Dict[str, str],
                             expected_date: str) -> List[Issue]:
    """Проверка согласованности дат отчётов между КРС и ОРПРР"""
    issues = []
    
    # КРС даты
    krs_dates = set()
    for table_name, col_name in krs_date_cols.items():
        if table_name in tables and col_name in tables[table_name].columns:
            krs_dates.update(tables[table_name][col_name].dropna().astype("string").unique())
    
    # ОРПРР даты
    orprr_dates = set()
    for table_name, col_name in orprr_date_cols.items():
        if table_name in tables and col_name in tables[table_name].columns:
            orprr_dates.update(tables[table_name][col_name].dropna().astype("string").unique())
    
    # Если даты не найдены - это WARNING, не BLOCK (для тестовых данных)
    if len(krs_dates) == 0:
        issues.append(_i("WARN", "chk_cross_service_dates", 
            f"КРС: даты не найдены (тестовые данные?)"))
    elif len(krs_dates) > 1:
        issues.append(_i("WARN", "chk_cross_service_dates", 
            f"КРС: неоднозначные даты {krs_dates}"))
    
    if len(orprr_dates) == 0:
        issues.append(_i("WARN", "chk_cross_service_dates", 
            f"ОРПРР: даты не найдены (тестовые данные?)"))
    elif len(orprr_dates) > 1:
        issues.append(_i("WARN", "chk_cross_service_dates", 
            f"ОРПРР: неоднозначные даты {orprr_dates}"))
    
    # Проверить совпадение дат если они найдены
    if krs_dates and orprr_dates and krs_dates != orprr_dates:
        issues.append(_i("WARN", "chk_cross_service_dates", 
            f"Даты КРС и ОРПРР не совпадают: {krs_dates} vs {orprr_dates}"))
    
    # Проверить совпадение с ожидаемой датой
    all_dates = krs_dates | orprr_dates
    if all_dates and str(expected_date) not in all_dates:
        issues.append(_i("WARN", "chk_cross_service_dates", 
            f"Даты {all_dates}, ожидалось {expected_date}"))
    
    return issues


def chk_data_lineage_completeness(tables: Dict[str, pd.DataFrame], 
                                   key_mappings: Dict[str, tuple]) -> List[Issue]:
    """Проверка полноты отслеживания данных (Data Lineage)"""
    issues = []
    # key_mappings: {source_table: (source_col, target_table, target_col), ...}
    
    for source_table, (source_col, target_table, target_col) in key_mappings.items():
        if source_table not in tables or target_table not in tables:
            continue
        
        source_keys = set(tables[source_table][source_col].dropna().astype("string").unique())
        target_keys = set(tables[target_table][target_col].dropna().astype("string").unique())
        
        missing = source_keys - target_keys
        if missing:
            issues.append(_i("WARN", "chk_data_lineage_completeness", 
                f"{source_table}.{source_col}: {len(missing)} ключей не найдены в {target_table}.{target_col}"))
    
    return issues





# ============ ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ============

def _is_cbonds_id_table(table_name) -> bool:
    """Таблицы Cbonds, где currency — внутренний id (не ISO 4217)."""
    t = str(table_name).lower()
    return t in ("grounds", "stocks", "emissions", "tradings_stocks") or "trading_grounds" in t or ("cbonds" in t and ("stocks" in t or "emission" in t or "tradings" in t))


# Колонки, чей тип нельзя вывести из имени (get_field_type ловит слова price/maturity в названии)
COLUMN_TYPE_OVERRIDES = {
    "indicative_price_type": "TEXT",      # Mid / Close / Avg — не число
    "years_to_maturity": "DECIMAL",       # число лет до погашения — не дата
    "coupon_frequency": "TEXT",           # тенор купона: 91D, 182D
    "national_regnumber": "TEXT",         # госрегномер выпуска (1-01-12345-A), не ISIN
}
_TEXT_ENDINGS = ("name", "type")             # vtb_pricername, vtb_quotename, producttype — слитные имена
_TEXT_MARKERS = ("_name", "_type", "frequency", "tenor")        # coupon_type_name_eng, issuer_name_rus, indicative_price_type
_NUMERIC_PREFIXES = ("years_", "days_", "months_")


CCY_RE = r"[A-Z]{3}|[A-Z]\d{2}"          # ISO 4217 или код ЦБ РФ (A98 золото, C44, E70, P62 ...)
CCY_RE_ALL = CCY_RE + r"|\d{3}"          # + числовой ISO (643, 840)
# Нестандартные значения в колонках-валютах (по данным таблицы лимитов 0409634). ПОДТВЕРДИТЬ по спецификации.
CCY_EXTRA_VALUES = {"GROSS"}


def _field_type(col, get_field_type):
    c = col.lower()
    if c in COLUMN_TYPE_OVERRIDES:
        return COLUMN_TYPE_OVERRIDES[c]
    ft = get_field_type(col)
    if c.startswith("partition_"):
        return "TEXT"                      # partition_val = YYYYMM — метка партиции, не дата
    if c.endswith("_ccy"):
        return "CURRENCY"                  # amount_claim_cur_ovp_ccy — код валюты, а не сумма
    if ft in ("DECIMAL", "INTEGER", "DATE") and (any(m in c for m in _TEXT_MARKERS) or c.endswith(_TEXT_ENDINGS)):
        return "TEXT"                      # *_type, *_name — справочные текстовые поля
    if ft == "DATE" and c.startswith(_NUMERIC_PREFIXES):
        return "DECIMAL"                   # years_to_maturity, days_to_... — длительности
    return ft


def chk_all_columns_by_type(df, table_name=""):
    """Универсальная валидация - проверить ВСЕ колонки по типам"""
    from ..ui.field_types_mapping import get_field_type
    issues = []
    
    for col in df.columns:
        # cbonds_trading_grounds.currency — внутренний id валюты Cbonds, не ISO 4217: не проверяем как код
        if col in ("currency", "currency_id", "payment_currency_id") and _is_cbonds_id_table(table_name):
            # внутренний id Cbonds -> ISO 4217 через справочник; неизвестный id -> WARN (не BLOCK)
            from .currency_map import ALL_CURRENCY_MAP as CBONDS_CURRENCY_TO_ISO
            for idx, v in df[col].items():
                if pd.isna(v):
                    continue
                key = str(v).strip()
                if not key:
                    continue
                iso = CBONDS_CURRENCY_TO_ISO.get(key)
                if iso is None:
                    issues.append(_i("WARN", "chk_currency",
                        f"{col}: id валюты {key} нет в справочнике Cbonds", int(idx), table=table_name))
            continue
        field_type = _field_type(col, get_field_type)
        
        if field_type == "INTEGER":
            for idx, v in df[col].items():
                if _is_blank(v):
                    continue
                # Целое: "42", "42.0", "3.63e+17" (если дробная часть нулевая)
                try:
                    d = Decimal(str(v).strip().replace(",", "."))
                    if not d.is_finite() or d != d.to_integral_value():
                        raise ValueError
                except (InvalidOperation, ValueError, TypeError):
                    issues.append(_i("ROW", "chk_decimal", 
                        f"{col}: не целое число: {v}", int(idx), table=table_name))
        
        elif field_type == "DECIMAL":
            for idx, v in df[col].items():
                if _is_blank(v):
                    continue
                # Плавающая ставка: название индекса (CBR_KeyRate - RUR) и тенор (1W, 3M) — не число
                if "floatrate" in col.lower() and re.fullmatch(r"[A-Za-z][A-Za-z0-9 _\-]*|\d+[DWMY]", str(v).strip()):
                    continue
                try:
                    if not Decimal(str(v).strip().replace(",", ".")).is_finite():
                        raise InvalidOperation
                except (InvalidOperation, ValueError, TypeError):
                    issues.append(_i("ROW", "chk_decimal", 
                        f"{col}: не число: {v}", int(idx), table=table_name))
        
        elif field_type == "DATE":
            s = df[col].astype("string")
            st = s.str.strip()
            skip = (s.isna() | st.str.lower().isin(_BLANK) | st.isin(_DATE_STUBS)
                    | s.map(_is_unix_ts).astype(bool)).fillna(False).astype(bool)
            bad = df[~skip & _to_ts(s).isna()]
            for idx in bad.index:
                issues.append(_i("ROW", "chk_date", 
                    f"{col}: некорректная дата: {df.loc[idx, col]}", int(idx), table=table_name))
        
        elif field_type == "ISIN":
            for idx, v in df[col].items():
                if _is_blank(v):
                    continue
                # По спецификации (ОРПРР cbonds_stocks п.4): перед проверкой снять суффикс NEW
                isin = str(v).strip().upper()
                if isin.endswith("_OLD"):
                    continue                # служебная метка устаревшего ISIN — формат не проверяем
                if isin.endswith("NEW"):
                    isin = isin[:-3]
                if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
                    issues.append(_i("ROW", "chk_isin", 
                        f"{col}: неверный ISIN: {v}", int(idx), table=table_name))
        
        elif field_type == "CURRENCY":
            for idx, v in df[col].items():
                if _is_blank(v):
                    continue
                curr = str(v).strip().upper()
                # ISO 4217: буквенный код (RUB, USD) или числовой (643, 810, 156)
                if curr in CCY_EXTRA_VALUES:
                    continue
                if not re.fullmatch(CCY_RE_ALL, curr):
                    issues.append(_i("ROW", "chk_currency", 
                        f"{col}: неверный код валюты: {v}", int(idx), table=table_name))
        
        elif field_type == "ACCOUNT20":
            for idx, v in df[col].items():
                if _is_blank(v):
                    continue
                acc = str(v).strip()
                if not re.fullmatch(r"\d{19,20}", acc):
                    issues.append(_i("ROW", "chk_account20", 
                        f"{col}: счёт должен быть 19 или 20 цифр: {v}", int(idx), table=table_name))
    
    return issues
