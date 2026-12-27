from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
import pandas as pd
from app.database import get_db
from app.models import Portfolio
from app.state import app_state

router = APIRouter()


class BuyRequest(BaseModel):
    symbol: str
    qty: int | None = None
    quantity: int | None = None
    price: float | None = None


def _dataset_price_map() -> dict[str, float]:
    raw_df = app_state.get("raw_df")
    if raw_df is None or raw_df.empty or "symbol" not in raw_df.columns:
        return {}

    price_col = None
    for c in ["close", "price", "ltp", "last", "adj_close", "open"]:
        if c in raw_df.columns:
            price_col = c
            break
    if not price_col:
        return {}

    mapping: dict[str, float] = {}
    for _, row in raw_df.iterrows():
        sym = str(row["symbol"]).strip().upper()
        base = sym.split(".")[0]
        try:
            val = float(row[price_col])
            if pd.notna(val) and val > 0:
                mapping[sym] = val
                mapping.setdefault(base, val)
        except Exception:
            continue
    return mapping


def _normalize_symbol(raw_symbol: str) -> str:
    return raw_symbol.strip().upper().split(".")[0]


@router.post("/buy")
def buy_stock(payload: BuyRequest, db: Session = Depends(get_db)):
    if not payload.symbol or not payload.symbol.strip():
        raise HTTPException(status_code=400, detail="Symbol is required")

    symbol = _normalize_symbol(payload.symbol)
    qty = int(payload.qty or payload.quantity or 1)
    if qty <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be greater than 0")

    price_map = _dataset_price_map()
    price = price_map.get(symbol) or price_map.get(payload.symbol.strip().upper())

    if price is None and payload.price is not None and payload.price > 0:
        price = float(payload.price)

    if price is None or price <= 0:
        raise HTTPException(
            status_code=400,
            detail=f"Price not available for {symbol}",
        )

    # Merge with existing holding using weighted average buy price
    existing = db.query(Portfolio).filter(Portfolio.symbol == symbol).first()
    if existing:
        total_qty = existing.qty + qty
        weighted_price = (
            (existing.price * existing.qty) + (price * qty)
        ) / total_qty
        existing.qty = total_qty
        existing.price = round(weighted_price, 2)
        db.commit()
        db.refresh(existing)
        record = existing
    else:
        record = Portfolio(
            symbol=symbol,
            qty=qty,
            price=round(price, 2),
            created_at=datetime.now(timezone.utc),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    return {
        "success": True,
        "id": record.id,
        "symbol": record.symbol,
        "qty": record.qty,
        "quantity": record.qty,
        "price": record.price,
        "buy_price": record.price,
    }


@router.post("/sell")
def sell_stock(
    symbol: str = Query(...),
    quantity: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    norm_symbol = _normalize_symbol(symbol)
    holding = db.query(Portfolio).filter(Portfolio.symbol == norm_symbol).first()

    if not holding:
        raise HTTPException(status_code=404, detail=f"{norm_symbol} not found in portfolio")

    if quantity > holding.qty:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot sell {quantity} shares; only {holding.qty} owned",
        )

    price_map = _dataset_price_map()
    sell_price = price_map.get(norm_symbol, holding.price)
    realized_pnl = round((sell_price - holding.price) * quantity, 2)

    holding.qty -= quantity
    remaining = holding.qty
    if remaining <= 0:
        db.delete(holding)

    db.commit()

    return {
        "success": True,
        "symbol": norm_symbol,
        "sold_quantity": quantity,
        "sell_price": round(sell_price, 2),
        "realized_pnl": realized_pnl,
        "remaining_quantity": remaining,
    }


@router.get("/")
@router.get("")
@router.get("/portfolio")
def get_portfolio(db: Session = Depends(get_db)):
    items = db.query(Portfolio).order_by(Portfolio.created_at.desc()).all()
    price_map = _dataset_price_map()

    result = []
    for item in items:
        sym = item.symbol.upper()
        buy_price = round(float(item.price), 2)
        current_price = round(float(price_map.get(sym, buy_price)), 2)
        invested = round(buy_price * item.qty, 2)
        current_val = round(current_price * item.qty, 2)
        pnl = round(current_val - invested, 2)
        pnl_pct = round((pnl / invested) * 100, 2) if invested > 0 else 0.0

        result.append(
            {
                "id": item.id,
                "symbol": sym,
                "qty": item.qty,
                "quantity": item.qty,
                "price": buy_price,
                "buy_price": buy_price,
                "current_price": current_price,
                "invested": invested,
                "current_value": current_val,
                "pnl": pnl,
                "pnl_pct": pnl_pct,
                "created_at": item.created_at,
            }
        )

    return result
