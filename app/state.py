# app/state.py
"""Shared in-memory runtime state for the stock scanner backend."""

app_state: dict = {
    "raw_df": None,
    "numeric_df": None,
    "columns": [],
    "source": "default",
    "watchlist": set(),
    "known_symbols": set(),
    "prev_prices": {},
    "pdf_chunks": [],
}

DATA_STORE: dict = {
    "df": None,
    "source": "default",
}
