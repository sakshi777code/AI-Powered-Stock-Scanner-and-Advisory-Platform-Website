# AI-Powered Stock Scanner Website — Engineering Audit, Upgrade & Architecture Documentation

## 1. Executive Summary

This document summarizes the full audit, bug fixes, backend/frontend architectural upgrades, and UI/UX modernization completed on the **AI-Powered Stock Scanner Website** (v2.0.0).

The platform combines a **FastAPI** backend with a **React + Vite** frontend to provide:
- Automated stock screening with **BULLISH / BEARISH / NEUTRAL** technical signals and confidence scores.
- Custom **CSV / Excel** dataset uploads and **PDF** document ingestion for AI Q&A.
- **SQLite-persisted** authentication (JWT + OTP verification), watchlist, portfolio (with weighted-average cost basis and realized P&L), and system alerts.
- Hybrid **AI Stock Assistant** (deterministic numeric engine + RAG context retrieval + Google Gemini LLM with graceful fallback).

---

## 2. What We Did (Bugs Found & Fixed)

### Backend Fixes (`app/`)

| # | File | Bug Found | Fix Applied |
|---|---|---|---|
| 1 | `app/main.py` | Duplicate `CORSMiddleware` registrations and invalid `allow_origins=["*"]` with `allow_credentials=True`. | Single env-configurable `CORSMiddleware` (`ALLOWED_ORIGINS`) defaulting to localhost:5173 & 127.0.0.1:5173. |
| 2 | `app/main.py` | Routers (`auth`, `portfolio`, `dashboard`) registered multiple times; conflicting `alert_router` shadow. | Cleaned router table — each router registered exactly once under its canonical prefix. |
| 3 | `app/main.py` | `job()` recursively called `scheduler.add_job()` and `scheduler.start()` inside itself and referenced undefined `test_alert`. | Moved APScheduler startup/shutdown cleanly into FastAPI's `lifespan` context manager calling `app.alerts.alert_engine.job`. |
| 4 | `app/main.py` | Module-level `create_alert(db, "Test alert from shell")` ran on every import. | Removed side-effect DB writes on module import. |
| 5 | `app/main.py` | Broken `/watchlist/remove/{symbol}` (undefined `watchlist_data`) and `/portfolio/sell` (empty list + undefined `user_balance`). | Replaced with real SQLite-backed endpoints in `user_market_routes.py` and `portfolio_routes.py`. |
| 6 | `app/main.py` | App failed to load data when `uploaded_files/default_stocks.csv` was missing. | Auto-creates and loads a 20-stock NSE sample CSV (`uploaded_files/default_stocks.csv`) on startup. |
| 7 | `app/state.py` | Second `app_state = {...}` declaration overwrote the first and dropped `"watchlist"`. | Unified `app_state` dictionary with `raw_df`, `numeric_df`, `columns`, `source`, `watchlist`, `known_symbols`, `prev_prices`, `pdf_chunks`. |
| 8 | `app/models/alerts.py` | Folder `app/models/` collided with module `app/models.py` (Python package shadowing). | Removed dead `app/models/` folder; consolidated all ORM models (`User`, `Portfolio`, `WatchlistItem`) in `app/models.py`. |
| 9 | `app/auth.py` | Hardcoded `SECRET_KEY`, insecure `random.randint` OTP, and `passlib` + `bcrypt 5.x` incompatibility. | Env-backed `SECRET_KEY`, cryptographically secure `secrets.randbelow` OTP, and direct `bcrypt` hashing/verification. |
| 10 | `app/routes/portfolio_routes.py` | Double prefix created `/portfolio/portfolio/buy`; buys never merged duplicates or tracked weighted average cost; no real sell endpoint. | Clean `/portfolio/buy` (merges holdings with weighted average price), `/portfolio/sell` (computes realized P&L, deletes row at 0 qty), and `/portfolio` enriched with live dataset prices. |
| 11 | `app/routes/dashboard_routes.py` | Deprecated `pd.to_numeric(..., errors="ignore")` (removed in pandas 2.2+) and ran alert engine synchronously on every dashboard poll. | Safe numeric coercion, richer KPIs (median, lowest, total volume, gainers/losers count, top gainers & top losers), alert engine decoupled to scheduler. |
| 12 | `app/routes/analytics_routes.py` | Duplicate file header/router overwrite inside the same module. | Clean single router with computed `change`, `change_pct`, `signal`, `score`, plus `/top-gainers`, `/top-losers`, and `/export/csv`. |
| 13 | `app/routes/user_market_routes.py` | In-memory-only watchlist and missing `DELETE /market/watchlist/remove/{symbol}`. | Persisted watchlist in SQLite (`WatchlistItem`), added `DELETE /remove/{symbol}` and `GET /watchlist/enriched`, upgraded `/candles/{symbol}`. |
| 14 | `app/routes/ai_routes.py` | Second `router = APIRouter()` on line 42 wiped out the `/chat` routes. | Unified router preserving both `/ai/chat` (protected) and `/ai/chat/simple`. |
| 15 | `app/rag/numeric_handler.py` | Called nonexistent `load_stock_dataframe()` inside `except: return None`, silently failing 100% of queries. | Rebuilt on `app_state["raw_df"]` supporting stock lookups, volume leaders, gainers/losers, average/median/min/max price, and count queries. |
| 16 | `app/rag/vector_store.py` | Eagerly connected to hardcoded PostgreSQL/PGVector at import time, crashing startup without Postgres. | Lazy-loaded optional PGVector with zero-dependency in-memory keyword/chunk RAG fallback. |
| 17 | `app/rag/gemini_llm.py` | Crashed with 500 when `GEMINI_API_KEY` was unset. | Graceful lazy initialization with contextual fallback response when API key is missing. |
| 18 | `app/routes/upload_routes.py` | Didn't pass filename extension, didn't set `source = "user"`, didn't index PDFs, didn't trigger alerts. | Passes filename, cleans currency symbols, indexes PDF chunks for AI chat, sets `source = "user"`, and triggers alert checks immediately. |
| 19 | `app/alerts/alert_engine.py` | Blindly assumed `df.columns[0]` was price (could be `symbol` or `open`). | Added `_detect_price_column()` and added `/alerts/read-all` and `/alerts/clear` endpoints. |
| 20 | `requirements.txt` | Missing `pandas`, `numpy`, `yfinance`, `APScheduler`, `openpyxl`, `PyPDF2`, `python-multipart`, `google-generativeai`. | Updated with accurate runtime dependencies. |

### Frontend Fixes & UI/UX Enhancements (`frontend/src/`)

| # | File | Issue Fixed / Upgrade Added |
|---|---|---|
| 1 | `App.jsx` | Moved `<Toaster />` inside JSX tree (was floating outside component, never rendered!). Added `/login` to `isAuthPage`, protected `/analytics`, `/watchlist`, `/portfolio` with `<ProtectedRoute>`, and wired working sidebar toggle. |
| 2 | `services/api.js` | Unified fetch wrapper that auto-attaches `Authorization: Bearer <token>`, parses FastAPI `detail` errors, and supports `VITE_API_URL` env override + file uploads. |
| 3 | `context/PortfolioContext.jsx` | Added `addToPortfolio` alias alongside `buyStock` and synced with backend `/portfolio` API. |
| 4 | `index.css` | Built a cohesive dark fintech design system (glassmorphism cards, subtle radial glow canvas, CSS custom properties, consistent emerald/rose/indigo/cyan tokens, responsive sidebar layout). |
| 5 | `Navbar.jsx` & `Sidebar.jsx` | Added real logged-in user display via `/auth/me`, collapsible sidebar toggle, active nav indicators, and upgraded `NotificationBell` with "Clear" and outside-click close. |
| 6 | `Dashboard.jsx` | Fixed missing `motion` import crash and broken "All" filter option. Added interactive **CSV/XLSX/PDF Upload Banner**, **Market Sentiment & Breadth KPI**, **Top Gainers / Top Losers** scanner cards, and Refresh button. |
| 7 | `StockTable.jsx` & `Analytics.jsx` | Removed crashing undefined `row` button from `Analytics.jsx`. Wired working **+ Buy** and **Star/Watchlist** buttons directly inside `StockTable`. Added **Signal Filter Pills**, **Search**, **CSV Export**, and fixed strict weak ordering sort. |
| 8 | `Watchlist.jsx` | Fixed `addToPortfolio` crash and missing delete endpoint. Now loads enriched signals/scores/prices from `/market/watchlist/enriched` with one-click Buy & Remove. |
| 9 | `Portfolio.jsx` | Fixed `buy_price`/`current_price` mapping mismatch (P&L was previously broken). Synced with real DB-backed `/portfolio` and `/portfolio/sell`, added **Sell All** shortcut and toast feedback. |
| 10 | `Chatbot.jsx` | Upgraded UI with quick-ask **prompt chips**, loading state, auto-scroll, and unified `apiRequest`. |
| 11 | `Login.jsx` | Replaced browser `alert()` dialogs with `react-hot-toast`, cached user profile, and added Enter-key form submission. |

---

## 3. What We Used

### Backend Stack
- **FastAPI** — High-performance async REST API framework with automatic OpenAPI docs (`/docs`).
- **SQLAlchemy 2.x + SQLite** — Lightweight, zero-setup relational persistence for users, portfolio holdings, watchlist items, and alerts (easily swappable to PostgreSQL via `DATABASE_URL`).
- **Pandas & NumPy** — Vectorized parsing, currency cleaning, OHLC/signal analytics, and CSV export.
- **bcrypt + python-jose (JWT)** — Secure password hashing and stateless bearer token authentication.
- **APScheduler** — Background periodic alert monitoring (new stocks & ≥5% price drops).
- **PyPDF2** — Text extraction and overlapping chunking for uploaded financial PDFs.
- **Google Gemini API (`google-generativeai`)** — Natural-language RAG responses with graceful offline fallback.
- **yfinance** — Live market price and intraday candle endpoints.

### Frontend Stack
- **React 19 + Vite 7** — Fast component architecture and HMR build tooling.
- **React Router v7** — Client-side navigation with protected routes.
- **Framer Motion** — Smooth page transitions and polished micro-interactions.
- **Chart.js / Recharts / Lightweight Charts** — Volume donut chart, price trend chart, and interactive candlestick chart.
- **react-hot-toast** — Non-blocking, styled toast notifications replacing native `alert()`.
- **react-icons** — Crisp, uniform iconography across navigation, scanner, and chatbot.

---

## 4. How It Works (Architecture & Data Flow)

```mermaid
flowchart LR
    UI["React + Vite UI (localhost:5173)"] -->|REST + JWT| API["FastAPI Backend (127.0.0.1:8000)"]
    API --> AUTH["Auth Router (/auth)"]
    API --> DASH["Dashboard & Analytics (/dashboard, /analytics)"]
    API --> MKT["Watchlist & Candles (/market)"]
    API --> PORT["Portfolio Router (/portfolio)"]
    API --> FILES["File Upload (/files/upload)"]
    API --> AI["AI Assistant (/ai/chat/simple)"]
    API --> ALERTS["Alerts Router (/alerts)"]

    AUTH --> DB["SQLite (stockai.db)"]
    MKT --> DB
    PORT --> DB
    ALERTS --> DB

    FILES --> PARSER["CSV / XLSX / PDF Parser"]
    PARSER --> STATE["app_state (DataFrame + PDF Chunks)"]
    DASH --> STATE
    MKT --> STATE
    AI --> NUM["Numeric Query Engine"]
    AI --> RAG["Retriever (PGVector or In-Memory)"]
    NUM --> STATE
    RAG --> LLM["Gemini Flash (optional key)"]
    SCHED["APScheduler (5m)"] --> ALERTS
```

### Request Lifecycles
1. **Startup**: FastAPI `lifespan` initializes SQLite tables, auto-loads `uploaded_files/default_stocks.csv` into `app_state`, and starts the 5-minute background alert job.
2. **Custom File Upload**: Uploading a `.csv`/`.xlsx` cleans column names and currency symbols, replaces `app_state["raw_df"]`, marks `source="user"`, and runs alert checks immediately. Uploading a `.pdf` extracts and chunks text into `app_state["pdf_chunks"]` for RAG queries.
3. **AI Stock Assistant**: Queries first hit the fast deterministic **Numeric Query Engine** (exact answers for specific stocks, volume leaders, gainers/losers, average/median/min/max prices). General or PDF questions fall through to **RAG Retrieval + Gemini LLM** (or return relevant context directly if no API key is set).
4. **Portfolio Trading**: Buying a stock merges duplicate symbols using weighted-average cost basis inside SQLite. Selling deducts shares, computes realized P&L against the active dataset price, and removes the row when quantity reaches zero.

---

## 5. Why We Chose What We Used

1. **Direct `bcrypt` instead of `passlib`:** `passlib==1.7.4` is unmaintained and breaks under `bcrypt>=4.1` (missing `__about__` attribute). Using `bcrypt` directly eliminates runtime auth crashes while keeping industry-standard security.
2. **SQLite default with `DATABASE_URL` env override:** Anyone can clone and run the project immediately with zero database installation, while production deployments can switch to PostgreSQL solely via `.env`.
3. **Lazy-loaded PGVector with in-memory RAG fallback:** Prevents import-time crashes when PostgreSQL or heavy ML embedding packages aren't installed, yet retains full PGVector support when `PGVECTOR_URL` is configured.
4. **Hybrid Numeric Engine + LLM for AI Chat:** LLMs can hallucinate arithmetic over tabular stock data. Computing exact numbers in Pandas first guarantees 100% accurate prices, volumes, and gainers/losers while keeping Gemini for open-ended reasoning and PDF Q&A.
5. **Weighted-average cost basis in DB:** Real brokerage portfolios merge repeat buys of the same ticker rather than creating duplicate rows with stale hardcoded prices.
6. **Custom CSS Design Tokens (`index.css`):** Gives complete control over dark fintech aesthetics (glassmorphism, contrast, tabular alignment) with zero extra bundle bloat or conflicting stylesheet overrides.
7. **`VITE_API_URL` + unified `apiRequest` wrapper:** Eliminates scattered hardcoded `http://localhost:8000` / `http://127.0.0.1:8000` calls, centralizes JWT headers, and surfaces real backend error messages cleanly.

---

## 6. Key API Endpoints Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Service health check & loaded stock count |
| `POST` | `/auth/register` | Register account & generate 6-digit OTP |
| `POST` | `/auth/verify-otp` | Verify email OTP |
| `POST` | `/auth/login` | Login & receive JWT + user info |
| `GET` | `/auth/me` | Fetch authenticated user profile |
| `GET` | `/dashboard/summary` | KPIs, top prices, volume distribution, top gainers & losers |
| `GET` | `/analytics/stocks/table` | Full scanner table with signals & scores |
| `GET` | `/analytics/top-gainers` | Top intraday gainers |
| `GET` | `/analytics/top-losers` | Top intraday losers |
| `GET` | `/analytics/export/csv` | Download current scanner data as CSV |
| `POST` | `/files/upload` | Upload CSV, XLSX, or PDF (JWT protected) |
| `GET` | `/market/watchlist` | List pinned symbols |
| `GET` | `/market/watchlist/enriched` | Watchlist with price, volume, change %, trend, score |
| `POST` | `/market/watchlist/toggle` | Add/remove symbol from persisted watchlist |
| `DELETE` | `/market/watchlist/remove/{symbol}` | Remove specific symbol from watchlist |
| `GET` | `/market/candles/{symbol}` | OHLC candlestick data |
| `GET` | `/portfolio` | All holdings with live P&L and return % |
| `POST` | `/portfolio/buy` | Buy shares (merges with weighted average price) |
| `POST` | `/portfolio/sell` | Sell shares & compute realized P&L |
| `GET` | `/alerts/` | Latest alerts |
| `POST` | `/alerts/read-all` | Mark all alerts as read |
| `DELETE` | `/alerts/clear` | Clear all alerts |
| `POST` | `/ai/chat/simple` | Hybrid numeric + RAG + Gemini stock assistant |

---

## 7. How to Run Locally

### Backend
```bash
cd AI-Powered-Stock-Scanner-Website-main
python -m venv .venv
.venv\Scripts\activate      # Windows (or source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt

# Optional: set GEMINI_API_KEY in .env for full Gemini responses
uvicorn app.main:app --reload --port 8000
```
API docs available at: `http://127.0.0.1:8000/docs`

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open: `http://localhost:5173`

> **Tip (OTP in Dev Mode):** When registering a new account, the 6-digit OTP is printed directly in the backend terminal so you can verify immediately without configuring SMTP.
