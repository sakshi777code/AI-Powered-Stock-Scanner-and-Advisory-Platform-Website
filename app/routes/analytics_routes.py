import io
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
import pandas as pd
import numpy as np
from app.state import app_state

router = APIRouter()


def _safe_num(val):
    if val is None:
        return None
    try:
        f = float(val)
        if np.isnan(f) or np.isinf(f):
            return None
        return round(f, 2)
    except Exception:
        return None


def _build_rows():
    df = app_state.get("raw_df")
    if df is None or df.empty:
        return []

    work = df.copy()
    work.columns = work.columns.astype(str).str.lower().str.strip()
    if "symbol" not in work.columns:
        return []

    volume_col = next(
        (c for c in ["volume", "qty", "traded_volume"] if c in work.columns),
        None,
    )
    price_col = next(
        (c for c in ["close", "price", "ltp", "last", "adj_close"] if c in work.columns),
        None,
    )

    result = []
    for _, row in work.iterrows():
        sym = str(row["symbol"]).strip().upper()
        op = _safe_num(row.get("open"))
        hi = _safe_num(row.get("high"))
        lo = _safe_num(row.get("low"))
        cl = _safe_num(row.get(price_col)) if price_col else op
        if cl is None:
            cl = op
        vol_raw = row.get(volume_col) if volume_col else None
        try:
            vol = int(float(vol_raw)) if (vol_raw is not None and pd.notna(vol_raw)) else None
        except Exception:
            vol = None

        change = None
        change_pct = None
        signal = "NEUTRAL"
        score = 50

        if op and op > 0 and cl is not None:
            change = round(cl - op, 2)
            change_pct = round(((cl - op) / op) * 100, 2)
            if change_pct > 0.5:
                signal = "BULLISH"
                score = min(95, int(55 + change_pct * 6))
            elif change_pct < -0.5:
                signal = "BEARISH"
                score = max(10, int(45 + change_pct * 6))

        result.append(
            {
                "symbol": sym,
                "open": op,
                "high": hi,
                "low": lo,
                "close": cl,
                "price": cl,
                "volume": vol,
                "change": change,
                "change_pct": change_pct,
                "signal": signal,
                "score": score,
            }
        )

    return result


@router.get("/stocks/table")
def stocks_table():
    return _build_rows()


@router.get("/top-gainers")
def top_gainers(limit: int = 10):
    rows = [r for r in _build_rows() if r["change_pct"] is not None]
    rows.sort(key=lambda r: r["change_pct"], reverse=True)
    return rows[:limit]


@router.get("/top-losers")
def top_losers(limit: int = 10):
    rows = [r for r in _build_rows() if r["change_pct"] is not None]
    rows.sort(key=lambda r: r["change_pct"])
    return rows[:limit]


@router.get("/export/csv")
def export_csv():
    rows = _build_rows()
    df = pd.DataFrame(rows)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=stock_scanner_export.csv"},
    )
