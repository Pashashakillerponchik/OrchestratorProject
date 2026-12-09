# Маппинг типов полей из спецификаций КРС и ОРПРР

FIELD_TYPES = {
    'INTEGER': {
        'patterns': [
            '_id', 'id_', 'rec_num', 'position_id', 'ticket', 'trade_id', 'calypso_id',
            'type_', '_type', 'kind_', '_kind', '_code', 'code', 'typeid', 'type_id',
            'codeid', 'code_id', 'code_mdm', 'kondorid', 'calypsoid',
            'count', 'qty', 'number', '_num', 'num_', '_number', 'seq_num',
            'seq', 'sequence', 'rowid', 'row_id', 'rank', 'rating_rank', 'level',
            'level_', 'index', '_index', 'idx', '_idx',
            'status_id', 'status_code', '_status', 'country', 'rep_part_num',
            'odsis_active_flg', 'odsdeleted_flg', 'isderivative', 'flg', 'flag',
            'odseffective_from_csn', 'odseffective_to_csn', 'odscreate_id', 'odsupdate_id',
            'rep_part_num', 'batch_ref', 'counterparty_short_name',
        ],
        'examples': ['auction_type_id', 'type_coup_rate', 'position_id', 'trade_id']
    },
    
    'DECIMAL': {
        'patterns': [
            'amount', 'sum', 'price', 'rate', 'bid', 'ask',
            'volume', 'quota', 'balance', 'total', 'accrued', 'base', 'face',
            'nominal', 'yield', 'spread', 'delta', 'gamma', 'vega', 'volatility',
            'convexity', 'duration', 'dur', 'nkd', 'pvbp', 'cost', 'profit',
            'size', 'fee', 'commission', 'margin', 'deposit', 'interest',
            'coupon', 'payout', 'pzt', 'overvalue', 'value', 'prc',
            'marketvalue', 'bonusamount', 'dealprice', 'coefficient_delta',
            'value_delta_pct', 'value_krs_delta_pct', 'coefficient_gamma',
            'coefficient_vega', 'value_of_volatility', 'quantity',
            'amount_claim_cur', 'amount_liab_cur', 'amount_claim_ccy', 'amount_liab_ccy',
            'amount_liability_cur_ccy', 'amount_claim_cur_ccy', 'amount_claim_cur_ovp_ccy',
            'amount_liab_cur_ovp_ccy',
            'cost_in_bookdate', 'tss_',
            'nominalrub', 'marketvaluerub', 'buyamount', 'sellamount',
            'demanddepositsumrub', 'obligdepositsumrub', 'rcvlegfixrate',
            'rcvlegfloatrate', 'paylegfloatrate', 'rrdeltarub', 'rrdeltapct',
            'krsdeltarub', 'krsdeltapct', 'cashflowamount', 'indicative_price',
            'mid_price', 'last_price', 'open_price', 'min_price', 'max_price',
            'legalcloseprice', 'buying_quote', 'selling_quote', 'indicative_yield',
            'ytm_', 'yto_', 'ytc_', 'dur', 'dur_mod', 'dur_to', 'years_to_maturity',
            'volume', 'volume_money', 'volume_pzt_overvalue', 'volume_ngt_overvalue',
            'volume_prem', 'volume_discont', 'volume_nkd', 'adjustment_',
            'nominal_value', 'nominal_price', 'outstanding_nominal_price',
            'curr_coupon_rate', 'curr_coupon_sum', 'cb_rate', 'balance_position_cur',
            'deriv_position_cur', 'reserve_position_cur', 'bal_total_limit',
            'ovp_total_limit', 'bal_total_cap_prc', 'ovp_total_cap_prc', 'capital',
            'ovp_base_cap_curr', 'ovp_main_cap_curr', 'ovp_own_cap_curr', 'corr_',
            'trade_price', 'vtb_underlying_price', 'pricer_price_bid_vd',
            'pricer_price_ask_vd', 'amortization_contractual', 'amortization_modelled',
            'npv', 'npv_base', 'result', 'result_not_fix', 'contract_size',
            'coupon_frequency', 'current_face_value', 'market_price_straik_ccy',
            'value_delta_rub',
        ],
        'examples': ['volume_pzt_overvalue', 'amount', 'bid', 'ask', 'coupon', 'rate']
    },
    
    'DATE': {
        'patterns': [
            'date', 'operdate', 'valdat', 'dt_', '_dt', '_date', 'from_dt', 'to_dt',
            'effective_from', 'effective_to', 'maturitydate', 'maturity',
            'trade_date', 'settlement_date', 'booking_date', 'value_date',
            'balancestartdate', 'repositaryregdate', 'masteragrdate',
            'odseffective_from_dt', 'odseffective_to_dt', 'position_date',
            'trade_settle_date', 'early_redemption_date', 'date_of_start_placing',
            'date_of_end_placing', 'next_coupon_date', 'vtb_bond_nearest_offer_date',
            'amortization_date', 'partition_val',
        ],
        'examples': ['odseffective_from_dt', 'balancestartdate', 'value_date']
    },
    
    'DATETIME': {
        'patterns': [
            'processed', 'hdp', '_processed', 'timestamp', 'oper_date', '_time',
            'dttm', 'datetime', 'processed_ts', 'adb_update_timestamp',
            'insertdate', 'hdp_processed_dttm', 'odsprocessed_dt',
        ],
        'examples': ['processed_ts', 'hdp_processed_dttm', 'adb_update_timestamp']
    },
    
    'FLAG': {
        'patterns': [
            'flg', 'flag', 'is_', 'active', 'deleted', 'isbuy', 'isexchange',
            'rcvlegrateisfixed', 'paylegrateisfixed', 'floating_rate',
            'perpetual', 'subordinated_debt', 'is_buy_sell',
        ],
        'examples': ['is_active', 'odsis_active_flg', 'odsdeleted_flg']
    },
    
    'ISIN': {
        'patterns': [
            'isin', 'product_code_isin', 'underlying_product_code_isin', 'isin_code',
            'emission_isin_code', 'national_regnumber'
        ],
        'examples': ['isin', 'product_code_isin', 'isin_code']
    },
    
    'CURRENCY': {
        'patterns': [
            'currency', 'ccy', 'currcode', 'buycurrency', 'sellcurrency',
            'demandcurrcode', 'obligcurrcode', 'paymentcurrency', 'trade_currency',
            'settle_cur', 'stock_cur', 'dealcurr', 'tss_ccy', 'bonuscurr', 'cur_name', 'cur_code',
            'currency_id', 'currency_name', 'termnettingcurr',
        ],
        'examples': ['currency', 'trade_currency', 'buycurrency', 'sellcurrency']
    },
    
    'ACCOUNT20': {
        'patterns': [
            'account', 'acc_', 'acc52', 'cashflowaccount', 'account_', '_account',
        ],
        'examples': ['acc52601', 'acc52602', 'account', 'cashflowaccount']
    },
    
    'INN': {
        'patterns': ['inn', '_inn', 'issuer_attr_inn', 'emitent_inn'],
        'examples': ['inn', 'issuer_attr_inn', 'emitent_inn']
    },
    
    'HEX32': {
        'patterns': ['batch_ref'],
        'examples': ['batch_ref']
    },
    
    'STRING': {
        'patterns': [
            'name', 'title', 'issue', 'emitent', 'contragent', 'issuer', 'issuer_attr',
            '_name', 'name_', 'short_name', 'full_name', 'description',
            'typename', 'type_name', '_eng', '_rus', 'kind', 'agreement',
            'type_code', 'code_eng', 'code_rus', 'scale_name', 'forecast',
            'scale', 'point', 'rating', 'status', 'state', 'form', 'purpose',
            'agency_name', 'scale_point_name', 'forecast_name', 'emitent_lei',
            'mic', 'operating_mic', 'acronym', 'country_name', 'region',
            'subregion', 'web_site_url', 'issuer_attr_siebel_code',
            'issuer_attr_ogress_code', 'activeshortname', 'bloomberg_code',
            'processing_org_short_name', 'book_legal_entity', 'product_description',
            'product_type', 'product_subtype', 'tradestatus', 'swapleg',
            'cashflowtype', 'trade_keyword_sourcesystemid',
            'vtb_bond_coupon_type', 'vtb_underlying_quotetype',
            'vtb_bond_nearest_offer_type', 'vtb_strike',
            'sectypename', 'bond_type', 'cupon_period',
            'coupon_type_name_eng', 'emission_kind_id', 'emission_emitent_country_region_id',
            'agency_id', 'scale_id', 'scale_point_id', 'forecast_id',
            'trading_grounds_kinds_id', 'trading_sessions_kinds_id', 'board_id',
            'emission_id', 'amortizing_structure', 'book', 'contract_exchange',
            'contract_expiry', 'contract_name', 'quote_name', 'product_code_bb_unique',
            'underlying_product_code', 'vtb_callable', 'vtb_putable',
            'product_description', 'current_notional',
        ],
        'examples': ['name', 'issuer', 'contract_name', 'product_description']
    }
}

def get_field_type(field_name):
    """Определить тип поля по имени"""
    if not field_name:
        return 'STRING'
    
    field_lower = field_name.lower()
    
    # Суммы, в имени которых есть "date" (спецификация: cost_in_bookdate — сумма, не дата)
    if field_lower in ("cost_in_bookdate", "number_of_trades_on_issue_date"):
        return 'DECIMAL'

    # Явные исключения - проверяем ПЕРВЫМИ
    if ('_id' in field_lower or '_csn' in field_lower or 
        field_lower.startswith('id_') or field_lower.endswith('_id')):
        return 'INTEGER'
    
    if field_lower.startswith('amount_') and '_ccy' in field_lower:
        return 'DECIMAL'
    
    # Приоритет проверки
    type_priorities = [
        'DATE', 'DATETIME', 'ISIN', 'INN', 'HEX32',
        'DECIMAL', 'CURRENCY', 'ACCOUNT20',
        'FLAG', 'STRING'
    ]
    
    for field_type in type_priorities:
        for pattern in FIELD_TYPES.get(field_type, {}).get('patterns', []):
            if pattern in field_lower or field_lower.startswith(pattern) or field_lower.endswith(pattern):
                return field_type
    
    return 'STRING'


if __name__ == '__main__':
    test_fields = [
        'type_coup_rate', 'volume_pzt_overvalue', 'amount', 'auction_type_id',
        'country', 'bid', 'ask', 'booking_date', 'isin', 'currency',
        'account', 'inn', 'batch_ref', 'trade_date', 'processed_ts',
        'odsis_active_flg', 'contract_name', 'unknown_field',
        'amortizing_structure', 'book', 'contract_exchange', 'contract_expiry',
        'product_code_bb_unique', 'quote_name', 'current_notional',
        'product_type', 'product_code_isin', 'position_id', 'product_description',
        'position_quantity', 'indicative_price_type'
    ]
    
    print("Field Type Mapping Test:")
    for field in test_fields:
        print(f"  {field:35} → {get_field_type(field)}")
