import re
from .vector_store import get_vectorstore
from app.state import app_state


def _keyword_score(query_tokens: set[str], text: str) -> int:
    text_tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    return len(query_tokens & text_tokens)


def retrieve_context(query: str, k: int = 4) -> str:
    """Retrieve context from PGVector if configured, else from in-memory PDF/dataset context."""
    store = get_vectorstore()
    if store is not None:
        try:
            docs = store.similarity_search(query, k=k)
            if docs:
                return "\n\n".join(doc.page_content for doc in docs)
        except Exception as exc:
            print(f"Vector search error: {exc}")

    # Fallback 1: Uploaded PDF chunks in memory
    chunks = app_state.get("pdf_chunks") or []
    q_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
    parts = []

    if chunks:
        ranked = sorted(
            chunks,
            key=lambda c: _keyword_score(q_tokens, c),
            reverse=True,
        )
        parts.extend(ranked[:k])

    # Fallback 2: Summarize active stock dataset rows relevant to the query
    df = app_state.get("raw_df")
    if df is not None and not df.empty:
        summary_lines = []
        matched = df[
            df["symbol"].astype(str).str.lower().apply(
                lambda s: s in query.lower() or s.split(".")[0] in query.lower()
            )
        ]
        sample = matched if not matched.empty else df.head(10)
        for _, row in sample.iterrows():
            row_str = ", ".join(f"{col}: {val}" for col, val in row.items())
            summary_lines.append(row_str)
        parts.append("Active stock dataset:\n" + "\n".join(summary_lines))

    return "\n\n".join(parts)
