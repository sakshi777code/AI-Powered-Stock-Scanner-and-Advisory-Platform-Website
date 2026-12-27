import yfinance as yf


def get_live_price(symbol: str):
    try:
        stock = yf.Ticker(symbol)
        data = stock.history(period="1d", interval="1m")
        if data is None or data.empty:
            return None
        last = data.iloc[-1]
        return {
            "symbol": symbol,
            "price": round(float(last["Close"]), 2),
            "open": round(float(last["Open"]), 2),
            "high": round(float(last["High"]), 2),
            "low": round(float(last["Low"]), 2),
            "volume": int(last["Volume"]),
        }
    except Exception as exc:
        print(f"Live price fetch failed for {symbol}: {exc}")
        return None


def get_price_history(symbol: str, period: str = "1d", interval: str = "5m"):
    try:
        stock = yf.Ticker(symbol)
        df = stock.history(period=period, interval=interval)
        if df is None or df.empty:
            return []
        return [
            {
                "time": str(idx),
                "price": round(float(row["Close"]), 2),
            }
            for idx, row in df.iterrows()
        ]
    except Exception as exc:
        print(f"History fetch failed for {symbol}: {exc}")
        return []


def get_latest_prices(symbols=None):
    if not symbols:
        return []

    results = []
    for symbol in symbols:
        try:
            data = yf.Ticker(symbol).history(period="2d")
            if data is None or len(data) < 2:
                continue
            prev_close = float(data.iloc[-2]["Close"])
            last_close = float(data.iloc[-1]["Close"])
            if prev_close == 0:
                continue
            change_pct = ((last_close - prev_close) / prev_close) * 100
            results.append({
                "symbol": symbol,
                "price": round(last_close, 2),
                "change_percent": round(change_pct, 2),
            })
        except Exception:
            continue
    return results
