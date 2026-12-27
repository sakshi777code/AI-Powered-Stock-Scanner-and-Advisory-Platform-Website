from dotenv import load_dotenv

load_dotenv()

import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from apscheduler.schedulers.background import BackgroundScheduler

# ---------------- DATABASE & MODELS ----------------
from app.database import Base, engine
import app.models  # noqa: F401 - register all SQLAlchemy models before create_all

# ---------------- STATE & UTILS ----------------
from app.state import app_state
from app.utils.file_parser import parse_csv_excel_to_df

# ---------------- ALERTS ----------------
from app.alerts.routes import router as alerts_router
from app.alerts.alert_engine import job as alert_job

# ---------------- ROUTERS ----------------
from app.routes.auth_routes import router as auth_router
from app.routes.upload_routes import router as upload_router
from app.routes.ai_routes import router as ai_router
from app.routes.protected import router as protected_router
from app.routes.dashboard_routes import router as dashboard_router
from app.routes.analytics_routes import router as analytics_router
from app.routes.user_market_routes import router as market_router
from app.routes.live_market_routes import router as live_market_router
from app.routes.portfolio_routes import router as portfolio_router

scheduler = BackgroundScheduler()

DEFAULT_SAMPLE_CSV = """symbol,open,high,low,close,volume
RELIANCE.NS,2920.00,2985.50,2908.00,2974.25,6842100
TCS.NS,4125.00,4189.00,4102.50,4176.80,2914500
HDFCBANK.NS,1688.00,1712.40,1675.20,1704.90,14820300
INFY.NS,1842.00,1898.60,1836.00,1889.45,9234100
ICICIBANK.NS,1268.00,1292.10,1261.00,1284.70,11450200
HCLTECH.NS,1765.00,1782.00,1738.50,1744.30,3821900
WIPRO.NS,542.00,551.80,536.20,548.60,8420700
SBIN.NS,832.00,849.50,828.00,846.15,18923400
BHARTIARTL.NS,1595.00,1618.00,1578.00,1582.40,5612800
ITC.NS,488.00,496.50,484.20,494.75,16230900
KOTAKBANK.NS,1785.00,1801.20,1758.00,1762.10,4128300
LT.NS,3620.00,3694.00,3605.00,3678.50,2184900
AXISBANK.NS,1184.00,1198.40,1164.00,1171.25,7945200
MARUTI.NS,12450.00,12680.00,12390.00,12615.00,482600
ASIANPAINT.NS,2895.00,2910.00,2832.00,2841.60,1924300
SUNPHARMA.NS,1812.00,1865.00,1804.00,1858.30,3124500
TITAN.NS,3480.00,3528.00,3462.00,3519.40,1452800
TATAMOTORS.NS,962.00,984.50,956.00,979.20,12840600
BAJFINANCE.NS,7120.00,7210.00,7055.00,7082.40,1184300
DMART.NS,4280.00,4340.00,4250.00,4322.10,642800
"""


def _load_default_dataset():
    base_dir = Path("/tmp/uploaded_files") if os.getenv("VERCEL") else Path("uploaded_files")
    default_path = base_dir / "default_stocks.csv"
    try:
        if not default_path.exists():
            default_path.parent.mkdir(parents=True, exist_ok=True)
            default_path.write_text(DEFAULT_SAMPLE_CSV, encoding="utf-8")
        content = default_path.read_bytes()
    except OSError:
        content = DEFAULT_SAMPLE_CSV.encode("utf-8")

    raw_df, numeric_df, cols = parse_csv_excel_to_df(content, "default_stocks.csv")
    if numeric_df.empty:
        return

    app_state["raw_df"] = raw_df
    app_state["numeric_df"] = numeric_df
    app_state["columns"] = cols
    app_state["source"] = "default"
    app_state["known_symbols"] = set(raw_df["symbol"].astype(str).str.upper())

    price_col = next(
        (c for c in ["close", "price", "ltp", "last", "open"] if c in numeric_df.columns),
        None,
    )
    if price_col:
        app_state["prev_prices"] = {
            str(raw_df.loc[i, "symbol"]).upper(): float(numeric_df.loc[i, price_col])
            for i in numeric_df.index
            if numeric_df.loc[i, price_col] is not None
        }
    print(f"Default dataset loaded: {len(raw_df)} stocks")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _load_default_dataset()

    # Background scheduler runs locally / on Render, not on Vercel serverless
    if not os.getenv("VERCEL") and not scheduler.running:
        scheduler.add_job(alert_job, "interval", minutes=5, id="stock_alert_job", replace_existing=True)
        scheduler.start()
    yield
    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="AI-Powered Stock Scanner API",
    description="FastAPI backend for stock screening, analytics, watchlist, portfolio, alerts, and AI RAG assistant.",
    version="2.0.0",
    lifespan=lifespan,
)

# ---------------- CORS ----------------
raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- STATIC FILES ----------------
static_dir = Path("app/static")
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# ---------------- ROUTES (clean, single registration each) ----------------
app.include_router(auth_router, prefix="/auth", tags=["Auth"])
app.include_router(upload_router, prefix="/files", tags=["Files"])
app.include_router(ai_router, prefix="/ai", tags=["AI"])
app.include_router(dashboard_router, prefix="/dashboard", tags=["Dashboard"])
app.include_router(protected_router, prefix="/protected", tags=["Protected"])
app.include_router(analytics_router, prefix="/analytics", tags=["Analytics"])
app.include_router(market_router, prefix="/market", tags=["Market"])
app.include_router(live_market_router, prefix="/market", tags=["Live Market"])
app.include_router(portfolio_router, prefix="/portfolio", tags=["Portfolio"])
app.include_router(alerts_router, prefix="/alerts", tags=["Alerts"])


@app.get("/health", tags=["Health"])
def health():
    raw_df = app_state.get("raw_df")
    return {
        "status": "ok",
        "version": "2.0.0",
        "stocks_loaded": int(len(raw_df)) if raw_df is not None else 0,
        "source": app_state.get("source", "default"),
    }


@app.get("/cors-test", tags=["Health"])
def cors_test():
    return {"status": "ok"}


# ---------------- SERVE HTML5 / CSS3 / JS FRONTEND ----------------
frontend_html_dir = Path("frontend_html")
if frontend_html_dir.exists():
    css_dir = frontend_html_dir / "css"
    js_dir = frontend_html_dir / "js"
    if css_dir.exists():
        app.mount("/css", StaticFiles(directory=css_dir), name="css")
    if js_dir.exists():
        app.mount("/js", StaticFiles(directory=js_dir), name="js")

    @app.get("/", include_in_schema=False)
    def serve_frontend():
        return FileResponse(frontend_html_dir / "index.html")
