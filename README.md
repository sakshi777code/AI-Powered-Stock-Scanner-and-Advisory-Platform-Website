# StockAI Pro — AI-Powered Stock Scanner

A full-stack stock screening and portfolio analytics platform built with **FastAPI**, **SQLite**, **HTML5/CSS3/Vanilla JavaScript**, and **Google Gemini**.

## Features
- **Dashboard Overview:** Live market KPIs, sentiment breadth bar, **Chart.js** Volume Donut & Top Prices Bar charts, Top Gainers/Losers, and drag-and-drop **CSV / Excel / PDF** upload.
- **Market Scanner:** Search, multi-column sorting, technical signal filtering (`BULLISH` / `BEARISH` / `NEUTRAL`), signal score bars, Watchlist pinning, quick Buy modal, and CSV export.
- **Watchlist:** SQLite-persisted favorites with live trend signals, scores, comparison chart, and one-click trading.
- **Portfolio & Candlestick Charts:** Weighted-average cost basis, live P&L tracking, allocation donut chart, **TradingView Lightweight Charts** OHLC candlesticks with volume histogram, and Sell modal with *Sell All* shortcut.
- **AI Stock Assistant:** Detailed Markdown answers powered by the **Google Gemini REST API** (with automatic model fallback and a local analytical synthesizer if offline) plus PDF context retrieval.
- **Notification Center:** Unread badge, custom price/note alerts, on-demand market scan, mark read, and clear controls.
- **Auth & UX:** JWT + bcrypt authentication with 6-digit OTP verification, dark/light mode, 4 accent color themes, scrolling ticker tape, and `Ctrl+K` command palette.

## Tech Stack
- **Backend:** FastAPI, SQLAlchemy (SQLite), Pandas, NumPy, APScheduler, PyPDF2, bcrypt, python-jose, yfinance, Google Gemini REST API
- **Frontend:** HTML5, CSS3 (glassmorphism & CSS variables), Vanilla JavaScript (ES6+), Chart.js, TradingView Lightweight Charts

## Quick Start

```bash
# 1. Setup virtual environment & install dependencies
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

# 2. Configure environment (.env)
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.8-flash
SECRET_KEY=your_secret_key

# 3. Run the app
uvicorn app.main:app --reload --port 8000
```

Open **http://127.0.0.1:8000/** for the app and **http://127.0.0.1:8000/docs** for interactive API docs.

> **Note (Dev Mode):** During account registration, the 6-digit OTP is printed directly in the backend terminal.

## Project Structure
```text
├── app/                 # FastAPI backend (auth, routes, alerts, RAG/Gemini)
├── frontend_html/       # Active HTML5 / CSS3 / Vanilla JS frontend
├── frontend/            # Legacy React + Vite frontend (optional backup)
├── requirements.txt     # Python dependencies
└── PROJECT_DOCUMENTATION.md
```

*Disclaimer: Built for educational and analytical purposes only — not financial advice.*
