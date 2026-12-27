from sqlalchemy.orm import Session
from app.database import Alert, SessionLocal
from app.state import app_state

PRICE_DROP_PERCENT = 5.0


def _detect_price_column(df):
    for col in ["close", "price", "ltp", "last", "adj_close", "open"]:
        if col in df.columns:
            return col
    # Fall back to first numeric column
    num_cols = df.select_dtypes(include="number").columns.tolist()
    return num_cols[0] if num_cols else None


def alert_exists(db: Session, message: str) -> bool:
    return db.query(Alert).filter(Alert.message == message).first() is not None


def create_alert(
    db: Session,
    message: str,
    alert_type: str = "system",
    symbol: str | None = None,
):
    if alert_exists(db, message):
        return None

    alert = Alert(
        symbol=symbol,
        alert_type=alert_type,
        message=message,
        is_read=False,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def check_new_stocks(db: Session):
    raw_df = app_state.get("raw_df")
    if raw_df is None or raw_df.empty or "symbol" not in raw_df.columns:
        return

    known = set(app_state.get("known_symbols", set()))
    current = set(raw_df["symbol"].astype(str).str.upper())

    new_symbols = current - known
    for symbol in sorted(new_symbols):
        create_alert(
            db,
            message=f"New stock added to scanner: {symbol}",
            alert_type="new_stock",
            symbol=symbol,
        )

    app_state["known_symbols"] = current


def check_price_drop(db: Session):
    df = app_state.get("numeric_df")
    raw_df = app_state.get("raw_df")
    if df is None or raw_df is None or df.empty or raw_df.empty:
        return

    price_col = _detect_price_column(df)
    if not price_col or "symbol" not in raw_df.columns:
        return

    prev_prices = dict(app_state.get("prev_prices", {}))

    for idx, row in df.iterrows():
        try:
            current_price = float(row[price_col])
        except Exception:
            continue

        if current_price <= 0:
            continue

        try:
            symbol = str(raw_df.loc[idx, "symbol"]).upper()
        except Exception:
            continue

        prev_price = prev_prices.get(symbol)
        if prev_price and prev_price > 0:
            drop_pct = ((prev_price - current_price) / prev_price) * 100
            if drop_pct >= PRICE_DROP_PERCENT:
                create_alert(
                    db,
                    message=(
                        f"{symbol} dropped {drop_pct:.2f}% "
                        f"(₹{prev_price:.2f} → ₹{current_price:.2f})"
                    ),
                    alert_type="price_drop",
                    symbol=symbol,
                )

        prev_prices[symbol] = current_price

    app_state["prev_prices"] = prev_prices


def job():
    db = SessionLocal()
    try:
        check_new_stocks(db)
        check_price_drop(db)
    except Exception as exc:
        print(f"Alert engine error: {exc}")
    finally:
        db.close()
