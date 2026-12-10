import axios from 'axios';

// Относительный путь: запросы идут на тот же origin (Flask или прокси Vite), без CORS.
export const API_BASE = '/api';
export const api = axios.create({ baseURL: API_BASE });

export const KRS_TABLES = [
  'ukvoodm_fxir_trades_cf',
  'ukvoodm_fxir_trades_std',
  'cbonds_trading_grounds_20261022',
  'cbonds_tradings_202610221706',
  'cbonds_emission_ratings_2026102',
  'cbonds_emitent_ratings_20261022',
  'ads_tis_deriv_secur_positions_d',
  'ads_tis_securities_portfolio_se',
];

export const ORPRR_TABLES = [
  'calypso_marketdataexportreport_',
  'cbonds_stocks_202610271422',
  'v_0409634_v1',
  'cbonds_emissions_202610271414',
  'calypso_pao_mortage_amortization',
  'calypso_mrm_qrm_pao_check_livetrades_202610271058',
  'calypso_vtb_securities_positions_202610271244',
];

export function escHtml(s) {
  return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
