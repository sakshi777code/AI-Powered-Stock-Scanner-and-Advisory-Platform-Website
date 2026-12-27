import pandas as pd
from app.state import app_state


def _pick_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def handle_numeric_query(query: str) -> str | None:
    """Answer deterministic stock scanner queries directly from the active DataFrame."""
    df = app_state.get("raw_df")
    if df is None or df.empty or "symbol" not in df.columns:
        return None

    q = query.lower().strip()
    work = df.copy()

    price_col = _pick_col(work, ["close", "price", "ltp", "last", "adj_close", "open"])
    open_col = _pick_col(work, ["open"])
    vol_col = _pick_col(work, ["volume", "qty", "traded_volume"])

    if price_col:
        work[price_col] = pd.to_numeric(work[price_col], errors="coerce")
    if open_col:
        work[open_col] = pd.to_numeric(work[open_col], errors="coerce")
    if vol_col:
        work[vol_col] = pd.to_numeric(work[vol_col], errors="coerce")

    # 1. Specific stock lookup
    for _, row in work.iterrows():
        sym = str(row["symbol"]).upper()
        base = sym.split(".")[0]
        if sym.lower() in q or (len(base) >= 3 and base.lower() in q):
            price = row[price_col] if price_col else None
            op = row[open_col] if open_col else None
            vol = row[vol_col] if vol_col else None
            details = [f"{sym}:"]
            if pd.notna(price):
                details.append(f"Price ₹{price:,.2f}")
            if open_col and pd.notna(op):
                details.append(f"Open ₹{op:,.2f}")
                if pd.notna(price) and op > 0:
                    chg = ((price - op) / op) * 100
                    direction = "▲" if chg >= 0 else "▼"
                    details.append(f"Change {direction} {chg:+.2f}%")
            if vol_col and pd.notna(vol):
                details.append(f"Volume {int(vol):,}")
            return " | ".join(details)

    # 2. Count / total stocks
    if any(k in q for k in ["how many", "total stock", "count", "number of stock"]):
        return f"There are currently {len(work)} stocks loaded in the scanner."

    # 3. Highest / top volume
    if "volume" in q:
        if not vol_col or work[vol_col].dropna().empty:
            return "Volume data is not available in the current dataset."
        top = work.dropna(subset=[vol_col]).sort_values(by=vol_col, ascending=False).head(3)
        lines = [f"{r['symbol']} ({int(r[vol_col]):,})" for _, r in top.iterrows()]
        return f"Highest volume stocks: {', '.join(lines)}."

    # 4. Top gainers / losers
    if open_col and price_col and any(k in q for k in ["gainer", "best", "bullish", "top performing"]):
        temp = work.dropna(subset=[open_col, price_col]).copy()
        temp = temp[temp[open_col] > 0]
        if not temp.empty:
            temp["chg_pct"] = ((temp[price_col] - temp[open_col]) / temp[open_col]) * 100
            top = temp.sort_values("chg_pct", ascending=False).head(3)
            items = [f"{r['symbol']} ({r['chg_pct']:+.2f}%)" for _, r in top.iterrows()]
            return f"Top gainers today: {', '.join(items)}."

    if open_col and price_col and any(k in q for k in ["loser", "worst", "bearish", "drop"]):
        temp = work.dropna(subset=[open_col, price_col]).copy()
        temp = temp[temp[open_col] > 0]
        if not temp.empty:
            temp["chg_pct"] = ((temp[price_col] - temp[open_col]) / temp[open_col]) * 100
            low = temp.sort_values("chg_pct", ascending=True).head(3)
            items = [f"{r['symbol']} ({r['chg_pct']:+.2f}%)" for _, r in low.iterrows()]
            return f"Top losers today: {', '.join(items)}."

    # 5. Average / median / highest / lowest price
    if price_col and not work[price_col].dropna().empty:
        valid = work.dropna(subset=[price_col])
        if any(k in q for k in ["average", "avg", "mean"]):
            return f"The average stock price in the dataset is ₹{valid[price_col].mean():,.2f} (median: ₹{valid[price_col].median():,.2f})."
        if any(k in q for k in ["lowest", "cheapest", "min"]):
            low = valid.sort_values(by=price_col, ascending=True).iloc[0]
            return f"The lowest priced stock is {low['symbol']} at ₹{low[price_col]:,.2f}."
        if any(k in q for k in ["highest", "most expensive", "max", "price", "top stock"]):
            top = valid.sort_values(by=price_col, ascending=False).head(3)
            items = [f"{r['symbol']} (₹{r[price_col]:,.2f})" for _, r in top.iterrows()]
            return f"Highest priced stocks: {', '.join(items)}."

    return None
