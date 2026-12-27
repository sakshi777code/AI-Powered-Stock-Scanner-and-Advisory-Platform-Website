from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import pandas as pd
import numpy as np
from app.state import app_state
from app.database import get_db
from app.models import WatchlistItem

router = APIRouter()

app_state.setdefault("watchlist", set())


def _sync_watchlist_from_db(db: Session) -> set[str]:
    items = db.query(WatchlistItem).all()
    symbols = {i.symbol.upper() for i in items}
    app_state["watchlist"] = symbols
    return symbols


@router.post("/watchlist/toggle")
def toggle_watchlist(symbol: str, db: Session = Depends(get_db)):
    sym = symbol.strip().upper()
    if not sym:
        raise HTTPException(status_code=400, detail="Symbol required")

    existing = db.query(WatchlistItem).filter(WatchlistItem.symbol == sym).first()
    if existing:
        db.delete(existing)
        db.commit()
        status = "removed"
    else:
        db.add(WatchlistItem(symbol=sym))
        db.commit()
        status = "added"

    symbols = _sync_watchlist_from_db(db)
    return {"status": status, "symbol": sym, "count": len(symbols)}


@router.delete("/watchlist/remove/{symbol}")
def remove_watchlist(symbol: str, db: Session = Depends(get_db)):
    sym = symbol.strip().upper()
    existing = db.query(WatchlistItem).filter(WatchlistItem.symbol == sym).first()
    if not existing:
        raise HTTPException(status_code=404, detail=f"{sym} not found in watchlist")

    db.delete(existing)
    db.commit()
    _sync_watchlist_from_db(db)
    return {"status": "removed", "symbol": sym}


@router.get("/watchlist")
def get_watchlist(db: Session = Depends(get_db)):
    symbols = _sync_watchlist_from_db(db)
    return [{"symbol": s} for s in sorted(symbols)]


@router.get("/watchlist/enriched")
def get_watchlist_enriched(db: Session = Depends(get_db)):
    symbols = _sync_watchlist_from_db(db)
    df = app_state.get("raw_df")

    lookup = {}
    if df is not None and not df.empty and "symbol" in df.columns:
        work = df.copy()
        work.columns = work.columns.astype(str).str.lower().str.strip()
        price_col = next(
            (c for c in ["close", "price", "ltp", "last", "open"] if c in work.columns),
            None,
        )
        vol_col = next(
            (c for c in ["volume", "qty", "traded_volume"] if c in work.columns),
            None,
        )
        for _, row in work.iterrows():
            s = str(row["symbol"]).strip().upper()
            op = pd.to_numeric(row.get("open"), errors="coerce")
            cl = pd.to_numeric(row.get(price_col), errors="coerce") if price_col else op
            vol = pd.to_numeric(row.get(vol_col), errors="coerce") if vol_col else 0
            chg_pct = 0.0
            if pd.notna(op) and pd.notna(cl) and op > 0:
                chg_pct = round(((float(cl) - float(op)) / float(op)) * 100, 2)
            trend = (
                "BULLISH" if chg_pct > 0.5
                else "BEARISH" if chg_pct < -0.5
                else "NEUTRAL"
            )
            score = (
                min(95, int(55 + chg_pct * 6)) if trend == "BULLISH"
                else max(10, int(45 + chg_pct * 6)) if trend == "BEARISH"
                else 50
            )
            data = {
                "price": round(float(cl), 2) if pd.notna(cl) else 0.0,
                "open": round(float(op), 2) if pd.notna(op) else 0.0,
                "volume": int(vol) if pd.notna(vol) else 0,
                "change_pct": chg_pct,
                "trend": trend,
                "score": score,
            }
            lookup[s] = data
            lookup.setdefault(s.split(".")[0], data)

    result = []
    for sym in sorted(symbols):
        info = lookup.get(sym) or lookup.get(sym.split(".")[0]) or {
            "price": 0.0,
            "open": 0.0,
            "volume": 0,
            "change_pct": 0.0,
            "trend": "NEUTRAL",
            "score": 50,
        }
        result.append({"symbol": sym, **info})
    return result


@router.get("/candles/{symbol}")
def get_candles(symbol: str):
    df = app_state.get("raw_df")
    if df is None or df.empty:
        return []

    norm = symbol.strip().upper().split(".")[0]
    work = df.copy()
    work.columns = work.columns.astype(str).str.lower().str.strip()
    if "symbol" not in work.columns:
        return []

    work["symbol_norm"] = (
        work["symbol"].astype(str).str.upper().str.split(".").str[0]
    )
    stock_df = work[work["symbol_norm"] == norm]
    if stock_df.empty:
        return []

    price_col = next(
        (c for c in ["close", "price", "ltp", "last_price", "open"] if c in stock_df.columns),
        None,
    )
    if not price_col:
        return []

    candles = []
    if len(stock_df) == 1:
        # Generate a realistic 14-day synthetic OHLC series anchored to open/high/low/close
        row = stock_df.iloc[0]
        base_close = float(pd.to_numeric(row[price_col], errors="coerce") or 100)
        base_open = float(pd.to_numeric(row.get("open"), errors="coerce") or base_close * 0.99)
        rng = np.random.default_rng(abs(hash(norm)) % (2**32))
        price = base_open
        for day in range(1, 15):
            drift = (base_close - price) / max(1, (15 - day))
            noise = float(rng.normal(0, max(0.5, base_close * 0.008)))
            o = round(price, 2)
            c = round(base_close if day == 14 else max(1.0, o + drift + noise), 2)
            spread = abs(c - o) + max(0.5, base_close * 0.005)
            h = round(max(o, c) + spread * 0.45, 2)
            l = round(max(0.5, min(o, c) - spread * 0.45), 2)
            candles.append(
                {
                    "time": f"2026-12-{day:02d}",
                    "open": o,
                    "high": h,
                    "low": l,
                    "close": c,
                }
            )
            price = c
    else:
        for i, (_, row) in enumerate(stock_df.iterrows(), start=1):
            c = float(pd.to_numeric(row[price_col], errors="coerce") or 0)
            o = float(pd.to_numeric(row.get("open"), errors="coerce") or c)
            h = float(pd.to_numeric(row.get("high"), errors="coerce") or max(o, c))
            l = float(pd.to_numeric(row.get("low"), errors="coerce") or min(o, c))
            candles.append(
                {
                    "time": f"2026-12-{min(i, 28):02d}",
                    "open": round(o, 2),
                    "high": round(h, 2),
                    "low": round(l, 2),
                    "close": round(c, 2),
                }
            )

    return candles
