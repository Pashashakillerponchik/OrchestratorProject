"""
Режим «все строки и все колонки» (Generate All with errors):
каждая ячейка каждой строки испорчена, и на этих данных выполняются проверки разных типов.

Запуск:  python -m pytest tests/test_all_errors.py -v
"""
import os
import sys
import warnings

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pandas as pd  # noqa: E402
from src.ui.smart_data_generator import SmartDataGenerator  # noqa: E402
from src.validators.table_runner import run_table_checks  # noqa: E402

TABLE = "cbonds_tradings_202610221706"
COLUMNS = ["id", "isin_code", "date", "operdate", "indicative_price", "volume", "name_eng"]
MARK = "###INVALID###VALUE###"


def generate(rows=20):
    g = SmartDataGenerator()
    g.reset_pool("2024-10-01")
    return pd.DataFrame(g.generate_rows(TABLE, COLUMNS, rows, error_rows=[], all_columns=True))


def test_every_cell_is_corrupted():
    from src.ui.smart_data_generator import _violation_map
    vmap = _violation_map(TABLE)
    df = generate()
    assert len(df) == 20
    for col in COLUMNS:
        viol = vmap.get(col)
        def bad(v):
            if v is None or v == MARK:
                return True
            if viol == "ALT":
                return v in ("V1", "V2")
            return viol is not None and v == viol
        ok = all(bad(v) for v in df[col])
        assert ok, f"колонка {col} содержит нормальные значения"


def test_checks_of_several_types_fire():
    df = generate()
    checks = {i.check for i in run_table_checks(TABLE, df)}
    # типизированные колонки с маркером дают ошибки по типу колонки
    assert "chk_isin" in checks
    assert "chk_date" in checks
    assert "chk_decimal" in checks


def test_default_mode_still_corrupts_one_column_per_row():
    g = SmartDataGenerator()
    g.reset_pool("2024-10-01")
    rows = g.generate_rows(TABLE, COLUMNS, 20, error_rows=list(range(20)))
    per_row = [sum(1 for v in r.values() if v == MARK) for r in rows]
    assert max(per_row) == 1, "обычный режим должен портить одну колонку в строке"
