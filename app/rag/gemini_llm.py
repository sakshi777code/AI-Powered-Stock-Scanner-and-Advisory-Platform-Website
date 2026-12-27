# app/rag/gemini_llm.py
"""Detailed LLM-grade response engine with Gemini Flash + Smart Analytical Synthesizer."""
import os
import re
import pandas as pd
from app.state import app_state
from app.database import SessionLocal
from app.models import Portfolio

_model = None


def _get_model():
    global _model
    if _model is not None:
        return _model

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        model_name = os.getenv("GEMINI_MODEL", "models/gemini-flash-latest")
        _model = genai.GenerativeModel(model_name)
        return _model
    except Exception as exc:
        print(f"Gemini initialization failed: {exc}")
        return None


def _load_portfolio_summary() -> str:
    db = SessionLocal()
    try:
        items = db.query(Portfolio).all()
        if not items:
            return "No stocks currently held in portfolio."
        lines = [f"- {i.symbol}: {i.qty} share(s) @ avg ₹{i.price:,.2f}" for i in items]
        return "\n".join(lines)
    except Exception:
        return "Portfolio unavailable."
    finally:
        db.close()


def _prep_df() -> pd.DataFrame | None:
    df = app_state.get("raw_df")
    if df is None or df.empty or "symbol" not in df.columns:
        return None
    w = df.copy()
    w.columns = w.columns.astype(str).str.lower().str.strip()
    for c in ["open", "high", "low", "close", "price", "volume"]:
        if c in w.columns:
            w[c] = pd.to_numeric(w[c], errors="coerce")
    if "close" not in w.columns and "price" in w.columns:
        w["close"] = w["price"]
    if "open" in w.columns and "close" in w.columns:
        w["chg_pct"] = ((w["close"] - w["open"]) / w["open"].replace(0, pd.NA)) * 100
    else:
        w["chg_pct"] = 0.0
    if "high" in w.columns and "low" in w.columns and "close" in w.columns:
        w["range_pct"] = ((w["high"] - w["low"]) / w["close"].replace(0, pd.NA)) * 100
    else:
        w["range_pct"] = 0.0
    return w


def _analyze_stock_row(row, df: pd.DataFrame) -> str:
    sym = str(row["symbol"]).upper()
    cl = float(row.get("close") or 0)
    op = float(row.get("open") or cl)
    hi = float(row.get("high") or max(op, cl))
    lo = float(row.get("low") or min(op, cl))
    vol = int(row["volume"]) if pd.notna(row.get("volume")) else 0
    chg = float(row["chg_pct"]) if pd.notna(row.get("chg_pct")) else 0.0
    rng = float(row["range_pct"]) if pd.notna(row.get("range_pct")) else 0.0
    avg_vol = float(df["volume"].mean()) if "volume" in df.columns and pd.notna(df["volume"].mean()) else vol
    vol_ratio = (vol / avg_vol) if avg_vol > 0 else 1.0

    signal = "BULLISH" if chg > 0.5 else "BEARISH" if chg < -0.5 else "NEUTRAL"
    strength = "Strong" if abs(chg) >= 2.0 else "Moderate" if abs(chg) >= 0.8 else "Mild"
    pos_in_range = ((cl - lo) / (hi - lo) * 100) if (hi - lo) > 0 else 50.0
    rel_note = (
        "Closing near the **session high**, signaling strong buyer conviction."
        if pos_in_range >= 70
        else "Closing near the **session low**, indicating persistent selling pressure."
        if pos_in_range <= 30
        else "Closing **mid-range**, reflecting balanced two-way trading."
    )
    vol_note = (
        f"Volume is **{vol_ratio:.2f}x** the dataset average (elevated institutional/trader interest)."
        if vol_ratio >= 1.25
        else f"Volume is **{vol_ratio:.2f}x** the dataset average (normal participation)."
    )

    return (
        f"### {sym} — Deep Technical Brief\n"
        f"- **Signal:** {strength} **{signal}** (`{chg:+.2f}%` vs Open)\n"
        f"- **Price Action:** Open `₹{op:,.2f}` · High `₹{hi:,.2f}` · Low `₹{lo:,.2f}` · Close `₹{cl:,.2f}`\n"
        f"- **Intraday Range & Volatility:** `₹{hi - lo:,.2f}` (`{rng:.2f}%` of close)\n"
        f"- **Volume Profile:** `{vol:,}` shares — {vol_note}\n\n"
        f"**Momentum Read:** {rel_note}\n\n"
        f"**Actionable Levels to Watch:**\n"
        f"- **Immediate Support:** `₹{lo:,.2f}`\n"
        f"- **Immediate Resistance:** `₹{hi:,.2f}`\n\n"
        f"*Note: Educational scanner analysis based on the loaded dataset, not financial advice.*"
    )


def _smart_synthesize(question: str, context: str) -> str:
    """Rich, detailed analytical response engine when GEMINI_API_KEY is not configured."""
    q = question.lower().strip()
    df = _prep_df()

    if df is None or df.empty:
        return (
            "### No Dataset Loaded\n"
            "Upload a `.csv` or `.xlsx` file from the **Dashboard** so I can analyze real stock metrics for you."
        )

    # 1. Detect all mentioned symbols (supports single analysis or comparison!)
    matched_rows = []
    for _, row in df.iterrows():
        sym = str(row["symbol"]).upper()
        base = sym.split(".")[0]
        if re.search(rf"\b{re.escape(sym.lower())}\b", q) or (
            len(base) >= 3 and re.search(rf"\b{re.escape(base.lower())}\b", q)
        ):
            matched_rows.append(row)

    if len(matched_rows) >= 2:
        lines = ["### Side-by-Side Stock Comparison"]
        for r in matched_rows[:4]:
            sym = str(r["symbol"]).upper()
            chg = float(r["chg_pct"]) if pd.notna(r.get("chg_pct")) else 0.0
            vol = int(r["volume"]) if pd.notna(r.get("volume")) else 0
            sig = "BULLISH" if chg > 0.5 else "BEARISH" if chg < -0.5 else "NEUTRAL"
            lines.append(
                f"- **{sym}**: Close `₹{float(r['close']):,.2f}` | Change `{chg:+.2f}%` | "
                f"Vol `{vol:,}` | Range `{float(r['range_pct']):.2f}%` | **{sig}**"
            )
        winner = max(matched_rows, key=lambda r: float(r["chg_pct"]) if pd.notna(r.get("chg_pct")) else -999)
        liquid = max(matched_rows, key=lambda r: float(r["volume"]) if pd.notna(r.get("volume")) else 0)
        lines.append(
            f"\n**Summary Insight:**\n"
            f"- **Momentum Leader:** **{winner['symbol']}** (`{float(winner['chg_pct']):+.2f}%`)\n"
            f"- **Liquidity Leader:** **{liquid['symbol']}** (`{int(liquid['volume']):,}` shares)\n"
            f"- Consider favoring the momentum leader for trend setups and the higher-volume name for tighter execution spreads."
        )
        return "\n".join(lines)

    if len(matched_rows) == 1:
        return _analyze_stock_row(matched_rows[0], df)

    # 2. Portfolio analysis
    if any(k in q for k in ["portfolio", "holding", "my stock", "my risk", "pnl"]):
        pf_text = _load_portfolio_summary()
        return (
            f"### Portfolio Health & Risk Overview\n"
            f"Here are your currently tracked holdings:\n{pf_text}\n\n"
            f"**Tips to Optimize:**\n"
            f"- Check the **Allocation Breakdown** chart in the Portfolio tab to avoid over-concentration in a single ticker.\n"
            f"- Use the **14-Day Candlestick Chart** to spot support/resistance before adding or trimming shares.\n"
            f"- Set custom **System Alerts** from the Notification bell to catch ±5% swings early."
        )

    # 3. Gainers / Losers / Volume / Market Overview
    valid = df.dropna(subset=["close"]).copy()
    gainers = int((valid["chg_pct"] > 0).sum())
    losers = int((valid["chg_pct"] < 0).sum())
    avg_p = float(valid["close"].mean())
    med_p = float(valid["close"].median())
    tot_vol = int(valid["volume"].dropna().sum()) if "volume" in valid.columns else 0
    mood = "Bullish" if gainers > losers else "Bearish" if losers > gainers else "Neutral"

    top_g = valid.sort_values("chg_pct", ascending=False).head(3)
    top_l = valid.sort_values("chg_pct", ascending=True).head(3)
    top_v = valid.sort_values("volume", ascending=False).head(3) if "volume" in valid.columns else valid.head(3)

    if any(k in q for k in ["gainer", "best", "buy", "bullish", "recommend", "pick", "watch"]):
        g_lines = [
            f"- **{r['symbol']}**: `₹{float(r['close']):,.2f}` (`{float(r['chg_pct']):+.2f}%`) — Vol `{int(r.get('volume') or 0):,}`"
            for _, r in top_g.iterrows()
        ]
        return (
            "### Top Bullish Momentum Candidates\n"
            + "\n".join(g_lines)
            + f"\n\n**Why They Stand Out:**\n"
            f"- Market breadth is currently **{mood}** (`{gainers}` advancing vs `{losers}` declining).\n"
            f"- These leaders are outperforming the scanner average price (`₹{avg_p:,.2f}`) with positive intraday follow-through.\n"
            f"- **Risk Check:** Wait for a pullback near intraday open/support before chasing extended breakouts.\n\n"
            f"*Ask me to compare any two (e.g. `Compare INFY and TCS`) for a deeper side-by-side breakdown.*"
        )

    if any(k in q for k in ["loser", "worst", "drop", "bearish", "fall", "avoid", "sell"]):
        l_lines = [
            f"- **{r['symbol']}**: `₹{float(r['close']):,.2f}` (`{float(r['chg_pct']):+.2f}%`) — Vol `{int(r.get('volume') or 0):,}`"
            for _, r in top_l.iterrows()
        ]
        return (
            "### Weakest Performers (Bearish Watch)\n"
            + "\n".join(l_lines)
            + "\n\n**Interpretation:**\n"
            "- Sustained red candles suggest distribution or short-term profit taking.\n"
            "- Check whether declining names are holding above their session low — a reclaim can signal mean-reversion, while a breakdown raises downside risk.\n"
            "- Set a price alert in the **Notification Bell** to monitor stabilization."
        )

    if any(k in q for k in ["volume", "liquid", "active", "heavy"]):
        v_lines = [
            f"- **{r['symbol']}**: `{int(r.get('volume') or 0):,}` shares (`{float(r['chg_pct']):+.2f}%`)"
            for _, r in top_v.iterrows()
        ]
        return (
            "### Highest Volume & Liquidity Leaders\n"
            + "\n".join(v_lines)
            + f"\n\n**Total Scanner Volume:** `{tot_vol:,}` shares across `{len(valid)}` stocks.\n"
            "- High-volume stocks typically offer tighter bid-ask spreads and stronger institutional participation, making price breakouts more reliable."
        )

    # 4. General / PDF / Market Outlook comprehensive brief
    g_str = ", ".join(f"**{r['symbol']}** (`{float(r['chg_pct']):+.2f}%`)" for _, r in top_g.iterrows())
    l_str = ", ".join(f"**{r['symbol']}** (`{float(r['chg_pct']):+.2f}%`)" for _, r in top_l.iterrows())
    pdf_hint = ""
    if app_state.get("pdf_chunks"):
        pdf_hint = f"\n\n**Indexed PDF Context:**\n{context[:450].strip()}..."

    return (
        f"### Comprehensive Market Brief\n"
        f"- **Market Mood:** **{mood}** (`{gainers}` gainers / `{losers}` losers across `{len(valid)}` stocks)\n"
        f"- **Price Snapshot:** Avg `₹{avg_p:,.2f}` · Median `₹{med_p:,.2f}` · Total Vol `{tot_vol:,}`\n"
        f"- **Top Gainers:** {g_str}\n"
        f"- **Top Losers:** {l_str}\n\n"
        f"**Deep Dive Suggestions:**\n"
        f"- Ask about any ticker: *\"Analyze RELIANCE\"* or *\"Tell me about INFY\"*\n"
        f"- Compare stocks: *\"Compare TCS and WIPRO\"*\n"
        f"- Check your holdings: *\"Review my portfolio risk\"*\n"
        f"- *(Tip: Add `GEMINI_API_KEY` to `.env` to unlock live Google Gemini generative reasoning on top of these real-time metrics.)*"
        + pdf_hint
    )


def _call_gemini_rest(prompt: str) -> str | None:
    """Call Google Gemini REST API directly via HTTPS (avoids Windows cygrpc DLL blocks)."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    import requests

    configured = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
    if configured.startswith("models/"):
        configured = configured[len("models/"):]

    # Try configured model first, then resilient fallbacks on 404/429/503
    candidates_models = []
    for m in [configured, "gemini-flash-latest", "gemini-3.5-flash", "gemini-2.5-flash"]:
        if m and m not in candidates_models:
            candidates_models.append(m)

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.45, "maxOutputTokens": 900},
    }
    last_err = None
    for model_name in candidates_models:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent?key={api_key}"
        )
        try:
            resp = requests.post(url, json=payload, timeout=10)
        except Exception as exc:
            last_err = f"Gemini ({model_name}) connection error: {exc}"
            continue
        if resp.ok:
            data = resp.json()
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
                if text:
                    return text
        last_err = f"Gemini ({model_name}) HTTP {resp.status_code}: {resp.text[:160]}"
        if resp.status_code not in (404, 429, 503):
            break

    raise RuntimeError(last_err or "Gemini returned no usable response")


def generate_answer(context: str, question: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return _smart_synthesize(question, context)

    pf_text = _load_portfolio_summary()
    prompt = f"""
You are StockAI Pro, an expert equity research and technical analysis assistant.
Give a **detailed, well-structured, insightful answer** using Markdown headings, bullet points, and bold metrics.
Reference exact numbers from the dataset/context whenever possible. Include momentum, volume, risks, and levels to watch.

Active Market & Document Context:
{context}

User Portfolio:
{pf_text}

User Question:
{question}

Write a thorough, professional, LLM-quality response (concise disclaimer at end: not financial advice).
"""
    try:
        answer = _call_gemini_rest(prompt)
        if answer:
            return answer
        return _smart_synthesize(question, context)
    except Exception as exc:
        print(f"Gemini REST call failed, using analytical synthesizer: {exc}")
        return _smart_synthesize(question, context)
