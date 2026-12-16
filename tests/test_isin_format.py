import os, sys, warnings
warnings.filterwarnings("ignore")
ROOT = r'C:\Users\Marat\source\repos\OrchestratorProject'
sys.path.insert(0, ROOT)
import pandas as pd
from src.validators import checks as C
from src.validators.table_runner import CONFIG, run_table_checks

def test_format_accepts_checksum_invalid_isin():
    df = pd.DataFrame({'isin': ['UU000A10ANA1', 'BY000A0JP7K5', 'UBN070592100']})
    assert not C.chk_isin_format(df, 'isin', table_name='t')

def test_format_rejects_bad_shape():
    df = pd.DataFrame({'isin': ['BADISIN', 'US03783310']})
    assert len(C.chk_isin_format(df, 'isin', table_name='t')) == 2

def test_checksum_still_checked_elsewhere():
    df = pd.DataFrame({'isin_code': ['UU000A10ANA1']})
    assert C.chk_isin(df, 'isin_code', table_name='t')

def test_ads_tables_use_format_only():
    for t in ['ads_tis_deriv_secur_positions_d', 'ads_tis_securities_portfolio_se']:
        assert 'isin_format' in CONFIG[t] and 'isin' not in CONFIG[t]
