"""PostgreSQL + pgvector connection, schema setup, and query helpers."""
import os
from contextlib import contextmanager
from datetime import datetime
from typing import Optional

import psycopg
from pgvector.psycopg import register_vector
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://localhost:5432/reviewlens")
EMBEDDING_DIM = 384

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS feedback (
    id SERIAL PRIMARY KEY,
    review_date TIMESTAMP NOT NULL,
    review_text TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (review_date, review_text, rating)
);

CREATE TABLE IF NOT EXISTS classifications (
    id SERIAL PRIMARY KEY,
    feedback_id INTEGER NOT NULL REFERENCES feedback(id) ON DELETE CASCADE,
    primary_category TEXT NOT NULL,
    secondary_categories TEXT[] NOT NULL DEFAULT '{}',
    sentiment TEXT NOT NULL,
    sentiment_score REAL NOT NULL,
    urgency TEXT NOT NULL,
    themes TEXT[] NOT NULL DEFAULT '{}',
    rationale TEXT,
    needs_review BOOLEAN NOT NULL DEFAULT false,
    model_used TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (feedback_id)
);

CREATE TABLE IF NOT EXISTS embeddings (
    feedback_id INTEGER PRIMARY KEY REFERENCES feedback(id) ON DELETE CASCADE,
    embedding VECTOR(384) NOT NULL
);

CREATE TABLE IF NOT EXISTS weekly_summaries (
    id SERIAL PRIMARY KEY,
    period_start TIMESTAMP NOT NULL,
    period_end TIMESTAMP NOT NULL,
    period_type TEXT NOT NULL,
    summary_json JSONB NOT NULL,
    stats JSONB NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT now(),
    UNIQUE (period_start, period_type)
);

CREATE INDEX IF NOT EXISTS idx_classifications_category ON classifications(primary_category);
CREATE INDEX IF NOT EXISTS idx_classifications_sentiment ON classifications(sentiment);
CREATE INDEX IF NOT EXISTS idx_feedback_review_date ON feedback(review_date);
"""


@contextmanager
def get_conn():
    conn = psycopg.connect(DATABASE_URL, autocommit=True)
    try:
        register_vector(conn)
        yield conn
    finally:
        conn.close()


@contextmanager
def get_readonly_conn(statement_timeout: str = "5s"):
    """Connection that PostgreSQL itself refuses writes on.

    This is the hard guardrail behind the chat SQL feature: even if a write slipped past
    sql_agent's validation, the server rejects it ("cannot execute INSERT in a read-only
    transaction"). statement_timeout caps runaway queries.
    """
    conn = psycopg.connect(DATABASE_URL, autocommit=True)
    try:
        conn.execute("SET default_transaction_read_only = on")
        conn.execute(f"SET statement_timeout = '{statement_timeout}'")
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    with get_conn() as conn:
        conn.execute(SCHEMA_SQL)


def insert_feedback(conn, review_date: datetime, review_text: str, rating: int) -> int:
    row = conn.execute(
        """
        INSERT INTO feedback (review_date, review_text, rating) VALUES (%s, %s, %s)
        ON CONFLICT (review_date, review_text, rating) DO UPDATE SET rating = EXCLUDED.rating
        RETURNING id
        """,
        (review_date, review_text, rating),
    ).fetchone()
    return row[0]


def upsert_classification(conn, feedback_id: int, classification: dict, model_used: str, needs_review: bool) -> None:
    conn.execute(
        """
        INSERT INTO classifications
            (feedback_id, primary_category, secondary_categories, sentiment,
             sentiment_score, urgency, themes, rationale, needs_review, model_used)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (feedback_id) DO UPDATE SET
            primary_category = EXCLUDED.primary_category,
            secondary_categories = EXCLUDED.secondary_categories,
            sentiment = EXCLUDED.sentiment,
            sentiment_score = EXCLUDED.sentiment_score,
            urgency = EXCLUDED.urgency,
            themes = EXCLUDED.themes,
            rationale = EXCLUDED.rationale,
            needs_review = EXCLUDED.needs_review,
            model_used = EXCLUDED.model_used
        """,
        (
            feedback_id,
            classification["primary_category"],
            classification["secondary_categories"],
            classification["sentiment"],
            classification["sentiment_score"],
            classification["urgency"],
            classification["themes"],
            classification["rationale"],
            needs_review,
            model_used,
        ),
    )


def upsert_embedding(conn, feedback_id: int, embedding) -> None:
    conn.execute(
        """
        INSERT INTO embeddings (feedback_id, embedding) VALUES (%s, %s)
        ON CONFLICT (feedback_id) DO UPDATE SET embedding = EXCLUDED.embedding
        """,
        (feedback_id, embedding),
    )


def fetch_feedback(
    conn,
    limit: int = 50,
    offset: int = 0,
    category: Optional[str] = None,
    sentiment: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
):
    clauses = []
    params: list = []
    if category:
        # Matches the category in either role, so the row count here reconciles with the mention
        # count the dashboard chart plots. Filtering on primary alone would return fewer rows
        # than the bar for that category is tall.
        clauses.append("(c.primary_category = %s OR %s = ANY(c.secondary_categories))")
        params.extend([category, category])
    if sentiment:
        clauses.append("c.sentiment = %s")
        params.append(sentiment)
    if date_from:
        clauses.append("f.review_date >= %s")
        params.append(date_from)
    if date_to:
        clauses.append("f.review_date <= %s")
        params.append(date_to)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.extend([limit, offset])
    rows = conn.execute(
        f"""
        SELECT f.id, f.review_date, f.review_text, f.rating,
               c.primary_category, c.secondary_categories, c.sentiment, c.sentiment_score,
               c.urgency, c.themes, c.rationale, c.needs_review, c.model_used
        FROM feedback f
        LEFT JOIN classifications c ON c.feedback_id = f.id
        {where}
        ORDER BY f.review_date DESC
        LIMIT %s OFFSET %s
        """,
        params,
    ).fetchall()
    return rows


def fetch_feedback_by_id(conn, feedback_id: int):
    return conn.execute(
        """
        SELECT f.id, f.review_date, f.review_text, f.rating,
               c.primary_category, c.secondary_categories, c.sentiment, c.sentiment_score,
               c.urgency, c.themes, c.rationale, c.needs_review, c.model_used
        FROM feedback f
        LEFT JOIN classifications c ON c.feedback_id = f.id
        WHERE f.id = %s
        """,
        (feedback_id,),
    ).fetchone()


def fetch_all_classified(conn):
    return conn.execute(
        """
        SELECT f.id, f.review_date, f.review_text, f.rating,
               c.primary_category, c.secondary_categories, c.sentiment, c.sentiment_score,
               c.urgency, c.themes, c.needs_review
        FROM feedback f
        JOIN classifications c ON c.feedback_id = f.id
        ORDER BY f.review_date
        """
    ).fetchall()


def similarity_search(
    conn,
    query_embedding,
    top_k: int = 5,
    category: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
):
    clauses = []
    params: list = [query_embedding]
    if category:
        clauses.append("(c.primary_category = %s OR %s = ANY(c.secondary_categories))")
        params.extend([category, category])
    if date_from:
        clauses.append("f.review_date >= %s")
        params.append(date_from)
    if date_to:
        clauses.append("f.review_date <= %s")
        params.append(date_to)
    where = f"AND {' AND '.join(clauses)}" if clauses else ""
    params.append(top_k)
    return conn.execute(
        f"""
        SELECT f.id, f.review_text, f.review_date, c.primary_category, c.sentiment,
               e.embedding <=> %s::vector AS distance
        FROM embeddings e
        JOIN feedback f ON f.id = e.feedback_id
        LEFT JOIN classifications c ON c.feedback_id = f.id
        WHERE true {where}
        ORDER BY distance ASC
        LIMIT %s
        """,
        params,
    ).fetchall()


def upsert_weekly_summary(conn, period_start, period_end, period_type: str, summary_json: dict, stats: dict) -> None:
    import json

    conn.execute(
        """
        INSERT INTO weekly_summaries (period_start, period_end, period_type, summary_json, stats)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (period_start, period_type) DO UPDATE SET
            period_end = EXCLUDED.period_end,
            summary_json = EXCLUDED.summary_json,
            stats = EXCLUDED.stats,
            created_at = now()
        """,
        (period_start, period_end, period_type, json.dumps(summary_json), json.dumps(stats, default=str)),
    )


def fetch_weekly_summary(conn, period_start, period_type: str):
    return conn.execute(
        "SELECT period_start, period_end, period_type, summary_json, stats FROM weekly_summaries "
        "WHERE period_start = %s AND period_type = %s",
        (period_start, period_type),
    ).fetchone()


if __name__ == "__main__":
    init_db()
    print("ReviewLens schema ready.")
