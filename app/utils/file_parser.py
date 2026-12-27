import pandas as pd
from io import BytesIO
from PyPDF2 import PdfReader


def parse_csv_excel_to_df(file_bytes: bytes, filename: str = ""):
    """Parse CSV or Excel bytes into (raw_df, numeric_df, columns)."""
    fname = (filename or "").lower()
    if fname.endswith((".xlsx", ".xls")):
        df = pd.read_excel(BytesIO(file_bytes))
    else:
        try:
            df = pd.read_csv(BytesIO(file_bytes))
        except Exception:
            df = pd.read_excel(BytesIO(file_bytes))

    # Normalize column names
    df.columns = (
        df.columns.astype(str)
        .str.lower()
        .str.strip()
        .str.replace(" ", "_", regex=False)
    )

    # Detect symbol column
    symbol_col = None
    for col in ["symbol", "stock", "ticker", "name", "scrip"]:
        if col in df.columns:
            symbol_col = col
            break

    if symbol_col is None:
        raise ValueError("File must contain a symbol / stock / ticker / name column")

    df = df.rename(columns={symbol_col: "symbol"})
    df["symbol"] = df["symbol"].astype(str).str.strip().str.upper()

    # Clean currency symbols & commas on numeric columns
    numeric_candidates = [
        "open", "high", "low", "close", "price", "ltp",
        "last", "adj_close", "volume", "qty", "change", "change_pct",
    ]
    numeric_df = df.copy()
    for col in numeric_candidates:
        if col in numeric_df.columns:
            cleaned = (
                numeric_df[col]
                .astype(str)
                .str.replace("₹", "", regex=False)
                .str.replace("$", "", regex=False)
                .str.replace(",", "", regex=False)
                .str.replace("%", "", regex=False)
                .str.strip()
            )
            numeric_df[col] = pd.to_numeric(cleaned, errors="coerce")
            df[col] = numeric_df[col]

    return df, numeric_df, df.columns.tolist()


def extract_text_from_pdf(file_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(file_bytes))
    parts = []
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            parts.append(page_text.strip())
    return "\n\n".join(parts).strip()


def chunk_text(text: str, chunk_size: int = 600, overlap: int = 100) -> list[str]:
    """Split extracted text into overlapping chunks for lightweight RAG search."""
    if not text:
        return []
    chunks = []
    start = 0
    length = len(text)
    while start < length:
        end = min(length, start + chunk_size)
        chunks.append(text[start:end].strip())
        if end >= length:
            break
        start += max(1, chunk_size - overlap)
    return [c for c in chunks if c]
