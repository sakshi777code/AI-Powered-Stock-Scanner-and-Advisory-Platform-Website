"""Lazy-loaded vector store with zero-dependency in-memory fallback.

Avoids crashing application startup when PostgreSQL / PGVector or
langchain_community are not configured locally.
"""
import os

_vectorstore = None
_init_attempted = False


def get_vectorstore():
    global _vectorstore, _init_attempted
    if _init_attempted:
        return _vectorstore

    _init_attempted = True
    conn_str = os.getenv("PGVECTOR_URL", "")
    if not conn_str:
        return None

    try:
        from langchain_community.embeddings import HuggingFaceEmbeddings
        from langchain_community.vectorstores import PGVector

        embeddings = HuggingFaceEmbeddings(
            model_name=os.getenv(
                "EMBEDDING_MODEL",
                "sentence-transformers/all-MiniLM-L6-v2",
            )
        )
        _vectorstore = PGVector(
            connection_string=conn_str,
            collection_name=os.getenv("PGVECTOR_COLLECTION", "global_documents"),
            embedding_function=embeddings,
        )
    except Exception as exc:
        print(f"PGVector unavailable, using in-memory RAG fallback: {exc}")
        _vectorstore = None

    return _vectorstore
