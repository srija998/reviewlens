"""Save/search feedback embeddings via pgvector in PostgreSQL."""
from datetime import datetime
from typing import Optional

from embeddings import embed_text
from db import get_conn, similarity_search, upsert_embedding


def store_embedding(conn, feedback_id: int, review_text: str) -> None:
    vector = embed_text(review_text)
    upsert_embedding(conn, feedback_id, vector)


def search_similar(
    query: str,
    top_k: int = 5,
    category: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> list[dict]:
    query_vector = embed_text(query)
    with get_conn() as conn:
        rows = similarity_search(conn, query_vector, top_k=top_k, category=category, date_from=date_from, date_to=date_to)
    return [
        {
            "feedback_id": r[0],
            "review_text": r[1],
            "review_date": r[2],
            "primary_category": r[3],
            "sentiment": r[4],
            "distance": r[5],
        }
        for r in rows
    ]
