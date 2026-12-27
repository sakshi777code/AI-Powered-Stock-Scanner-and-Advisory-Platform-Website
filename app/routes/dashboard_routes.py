from fastapi import APIRouter
import pandas as pd
import numpy as np
from app.state import app_state

router = APIRouter()


def _safe_float(val, default=0.0):
    try:
        f = float(val)
        return default if (np.isnan(f) or np.isinf(f)) else round(f, 2)
    except Exception:
        return default


def _pick_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for col in candidates:
        if col in df.columns:
            return col
    return None


@router.get("/summary")
def dashboard_summary():
    raw_df = app_state.get("raw_df")
    if raw_df is None or raw_df.empty:
        return {
            "total_stocks": 0,
            "average_price": 0,
            "highest_price": 0,
            "lowest_price": 0,
            "median_price": 0,
            "total_volume": 0,
            "gainers_count": 0,
            "losers_count": 0,
            "market_status": "Neutral",
            "top_10_prices": [],
            "top_gainers": [],
            "top_losers": [],
            "volume_distribution": [],
            "watchlist_prices": [],
            "source": app_state.get("source", "default"),
        }

    df = raw_df.copy()
    df.columns = df.columns.astype(str).str.lower().str.strip()

    symbol_col = _pick_col(df, ["symbol", "name", "ticker"]) or df.columns[0]
    price_col = _pick_col(df, ["close", "price", "ltp", "adj_close", "last", "open"])
    open_col = _pick_col(df, ["open"])
    vol_col = _pick_col(df, ["volume", "qty", "traded_volume"])

    if not price_col:
        num_cols = df.select_dtypes(include="number").columns.tolist()
        if not num_cols:
            return {"error": "No numeric price column found"}
        price_col = num_cols[0]

    df[price_col] = pd.to_numeric(df[price_col], errors="coerce")
    if open_col:
        df[open_col] = pd.to_numeric(df[open_col], errors="coerce")
    if vol_col:
        df[vol_col] = pd.to_numeric(df[vol_col], errors="coerce")

    valid = df.dropna(subset=[price_col]).copy()
    if valid.empty:
        return {"error": "Price column has no valid numeric data"}

    avg_price = float(valid[price_col].mean())
    median_price = float(valid[price_col].median())
    highest_price = float(valid[price_col].max())
    lowest_price = float(valid[price_col].min())
    total_volume = int(valid[vol_col].dropna().sum()) if vol_col else 0

    # Compute intraday change % when open & close are present
    gainers_count = 0
    losers_count = 0
    top_gainers = []
    top_losers = []

    if open_col and open_col != price_col:
        chg_df = valid.dropna(subset=[open_col]).copy()
        chg_df = chg_df[chg_df[open_col] > 0]
        if not chg_df.empty:
            chg_df["change_pct"] = (
                (chg_df[price_col] - chg_df[open_col]) / chg_df[open_col]
            ) * 100
            gainers_count = int((chg_df["change_pct"] > 0).sum())
            losers_count = int((chg_df["change_pct"] < 0).sum())

            top_gainers = [
                {
                    "symbol": str(r[symbol_col]),
                    "price": _safe_float(r[price_col]),
                    "change_pct": _safe_float(r["change_pct"]),
                }
                for _, r in chg_df.sort_values("change_pct", ascending=False).head(5).iterrows()
            ]
            top_losers = [
                {
                    "symbol": str(r[symbol_col]),
                    "price": _safe_float(r[price_col]),
                    "change_pct": _safe_float(r["change_pct"]),
                }
                for _, r in chg_df.sort_values("change_pct", ascending=True).head(5).iterrows()
            ]

    if gainers_count or losers_count:
        market_status = (
            "Bullish" if gainers_count > losers_count
            else "Bearish" if losers_count > gainers_count
            else "Neutral"
        )
    else:
        market_status = (
            "Bullish" if avg_price > median_price
            else "Bearish" if avg_price < median_price
            else "Neutral"
        )

    # Top prices (all sorted up to 25 so "All" filter works cleanly)
    top_prices_df = valid.sort_values(by=price_col, ascending=False).head(25)
    top_10_prices = [
        {
            "symbol": str(r[symbol_col]),
            "price": _safe_float(r[price_col]),
            "volume": int(r[vol_col]) if (vol_col and pd.notna(r[vol_col])) else 0,
        }
        for _, r in top_prices_df.iterrows()
    ]

    volume_distribution = []
    if vol_col:
        vol_df = (
            valid.dropna(subset=[vol_col])
            .sort_values(by=vol_col, ascending=False)
            .head(15)
        )
        volume_distribution = [
            {
                "name": str(r[symbol_col]),
                "symbol": str(r[symbol_col]),
                "volume": int(r[vol_col]),
            }
            for _, r in vol_df.iterrows()
        ]

    wl_symbols = [str(s).upper() for s in app_state.get("watchlist", set())]
    watchlist_prices = []
    if wl_symbols:
        wl_df = valid[
            valid[symbol_col].astype(str).str.upper().apply(
                lambda x: x in wl_symbols or x.split(".")[0] in wl_symbols
            )
        ]
        watchlist_prices = [
            {
                "symbol": str(r[symbol_col]),
                "price": _safe_float(r[price_col]),
            }
            for _, r in wl_df.iterrows()
        ]

    return {
        "total_stocks": int(len(valid)),
        "average_price": _safe_float(avg_price),
        "median_price": _safe_float(median_price),
        "highest_price": _safe_float(highest_price),
        "lowest_price": _safe_float(lowest_price),
        "total_volume": total_volume,
        "gainers_count": gainers_count,
        "losers_count": losers_count,
        "market_status": market_status,
        "top_10_prices": top_10_prices,
        "top_gainers": top_gainers,
        "top_losers": top_losers,
        "volume_distribution": volume_distribution,
        "watchlist_prices": watchlist_prices,
        "source": app_state.get("source", "default"),
    }
