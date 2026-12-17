"""
Расчётные шаги сервисов (упрощённые, для MVP).

КРС — упрощённая текущая экспозиция контрагента по производным (current exposure, CE):
  по каждому clientcode: CE = max(0, Σ marketvalue − обеспечение),
  где обеспечение — collatsumrub; неттинг применяется только к сделкам под генеральным соглашением
  (masteragreement задан и terminatednetting = 1): их marketvalue берётся как сумма с учётом знака,
  иначе — отдельно по каждой сделке с отрицательной переоценкой обнуляется.
  Упрощение: без add-on (SA-CCR), без коэффициентов и без учёта срока сделок.

ОРПРР — агрегат рыночного риска по позициям:
  стоимость позиции = quantity × price, price = среднее bid/ask (или то, что есть);
  агрегаты по валюте и по типу продукта; ОВП — из v_0409634_v1: balance_position_cur по валюте
  и доля от капитала (capital), с учётом внебалансовой производной позиции (deriv_position_cur).

Расчёт не меняет данные сервиса: работает с таблицами, переданными сервисом (DataFrame).
"""
from typing import Dict, List, Optional

import pandas as pd

DEFAULT_BOND_NOMINAL = 1000.0  # наиболее частый номинал в справочнике выпусков (см. docs)


def _num(v) -> Optional[float]:
    """Текст из БД в число: пробелы, запятые, пустые значения -> None."""
    if v is None:
        return None
    s = str(v).strip().replace(" ", "").replace(",", ".")
    if s in ("", "None", "nan", "NaN", "null", "NULL", "(None)"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


# ---------------- КРС: экспозиция контрагента по производным ----------------

def counterparty_exposure(trades: pd.DataFrame) -> pd.DataFrame:
    """
    Упрощённая текущая экспозиция по контрагенту (clientcode) по таблице ukvoodm_fxir_trades_std.
    Возвращает: clientcode, deals, mtm_gross, mtm_netted, collateral, exposure.
    """
    cols = ["clientcode", "deals", "mtm_gross", "mtm_netted", "collateral", "exposure"]
    if trades is None or trades.empty or "clientcode" not in trades.columns:
        return pd.DataFrame(columns=cols)

    df = trades.copy()
    df["mtm"] = df["marketvaluerub"].map(_num).fillna(0.0)
    df["collat"] = df["collatsumrub"].map(_num).fillna(0.0)
    df["netted"] = (df.get("masteragreement", pd.Series(dtype=object)).fillna("").astype(str).str.strip() != "") & \
                   (df.get("terminatednetting", pd.Series(dtype=object)).map(_num) == 1.0)

    out = []
    for cp, g in df.groupby("clientcode", sort=True):
        netted = g[g["netted"]]
        plain = g[~g["netted"]]
        # сделки под генеральным соглашением: неттинг — сумма с учётом знака
        mtm_netted = float(netted["mtm"].sum())
        # прочие: только положительная переоценка (отрицательная не даёт экспозиции)
        mtm_plain = float(plain["mtm"].clip(lower=0).sum())
        mtm_gross = float(g["mtm"].clip(lower=0).sum())
        collateral = float(g["collat"].sum())
        exposure = max(0.0, mtm_netted + mtm_plain - collateral)
        out.append({"clientcode": cp, "deals": int(len(g)), "mtm_gross": round(mtm_gross, 2),
                    "mtm_netted": round(mtm_netted + mtm_plain, 2), "collateral": round(collateral, 2),
                    "exposure": round(exposure, 2)})
    return pd.DataFrame(out, columns=cols)


# ---------------- ОРПРР: агрегат рыночного риска по позициям ----------------

def position_market_risk(positions: pd.DataFrame, fx: pd.DataFrame,
                         emissions: Optional[pd.DataFrame] = None) -> Dict:
    """
    Стоимость позиций и ОВП.
    positions: calypso_vtb_securities_positions (quantity, bid/ask, product_type, trade_currency, product_code_isin)
    fx: v_0409634_v1 (cur_name, balance_position_cur, deriv_position_cur, capital)
    emissions: cbonds_emissions (isin_code, nominal_price) — номинал облигаций по ISIN.
    Облигации котируются в % от номинала: стоимость = quantity * price / 100 * номинал.
    Если номинала по ISIN нет, берётся DEFAULT_BOND_NOMINAL и позиция помечается в bond_nominal_defaulted.
    """
    result = {"positions_total": 0, "bond_nominal_defaulted": 0, "value_by_currency": [],
              "value_by_product": [], "fx_open_position": []}
    if positions is not None and not positions.empty:
        p = positions.copy()
        qty = p["position_quantity"].map(_num)
        bid = p["pricer_price_bid_vd"].map(_num) if "pricer_price_bid_vd" in p else pd.Series(None, index=p.index)
        ask = p["pricer_price_ask_vd"].map(_num) if "pricer_price_ask_vd" in p else pd.Series(None, index=p.index)
        price = pd.concat([bid, ask], axis=1).mean(axis=1, skipna=True)
        p["cur"] = p.get("trade_currency", pd.Series("", index=p.index)).fillna("").astype(str)
        p["ptype"] = p.get("product_type", pd.Series("", index=p.index)).fillna("").astype(str)
        is_bond = p["ptype"].str.startswith("Bond")
        nominal = pd.Series(1.0, index=p.index)
        p["nominal_defaulted"] = False
        if emissions is not None and not emissions.empty and "isin_code" in emissions.columns:
            nom_map = {str(i).strip(): _num(v) for i, v in zip(emissions["isin_code"], emissions["nominal_price"])}
            isins = p.get("product_code_isin", pd.Series("", index=p.index)).fillna("").astype(str).str.strip()
            found = isins.map(nom_map)
            nominal = pd.Series(
                [float(v) if (b and pd.notna(v) and v) else (DEFAULT_BOND_NOMINAL if b else 1.0)
                 for v, b in zip(found, is_bond)], index=p.index)
            p["nominal_defaulted"] = is_bond & (found.isna() | (found == 0))
        else:
            nominal = is_bond.map({True: DEFAULT_BOND_NOMINAL, False: 1.0})
            p["nominal_defaulted"] = is_bond
        # облигации: цена в % от номинала; прочие: цена в абсолютных единицах
        unit = is_bond.map({True: 0.01, False: 1.0}) * nominal
        p["value"] = (qty * price * unit).fillna(0.0)
        result["positions_total"] = int(len(p))
        result["bond_nominal_defaulted"] = int(p["nominal_defaulted"].sum())
        result["value_by_currency"] = [
            {"currency": cur, "value": round(float(g["value"].sum()), 2), "positions": int(len(g))}
            for cur, g in p.groupby("cur")]
        result["value_by_product"] = [
            {"product_type": pt, "value": round(float(g["value"].sum()), 2), "positions": int(len(g))}
            for pt, g in p.groupby("ptype")]

    if fx is not None and not fx.empty:
        f = fx.copy()
        bal = f["balance_position_cur"].map(_num).fillna(0.0)
        der = f["deriv_position_cur"].map(_num).fillna(0.0)
        cap = f["capital"].map(_num)
        f["open_position"] = bal + der
        total_cap = cap.dropna().max() if cap.notna().any() else None
        result["fx_open_position"] = [
            {"currency": str(c).strip(), "open_position": round(float(op), 4),
             "share_of_capital_pct": round(float(op) / float(total_cap) * 100, 4) if total_cap else None}
            for c, op in zip(f["cur_name"], f["open_position"])]
    return result
