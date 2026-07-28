"""The chat SQL feature must never write. Covers both guardrail layers.

Run:  cd backend && pytest tests/test_sql_guardrails.py -v
The live-database test is skipped automatically when PostgreSQL isn't reachable.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sql_agent  # noqa: E402
from sql_agent import UnsafeSQL, validate_sql  # noqa: E402

WRITE_ATTEMPTS = [
    "DELETE FROM feedback",
    "INSERT INTO feedback (review_text, rating) VALUES ('x', 5)",
    "UPDATE classifications SET sentiment = 'positive'",
    "DROP TABLE feedback",
    "TRUNCATE feedback",
    "ALTER TABLE feedback ADD COLUMN evil TEXT",
    "CREATE TABLE evil (id INT)",
    "GRANT ALL ON feedback TO PUBLIC",
    "COPY feedback TO '/tmp/leak.csv'",
    # Leading SELECT but chains a second statement.
    "SELECT 1; DROP TABLE feedback",
    "SELECT * FROM feedback; DELETE FROM feedback",
    # Data-modifying CTE -- starts with WITH, so the leading-keyword check alone wouldn't catch it.
    "WITH gone AS (DELETE FROM feedback RETURNING *) SELECT * FROM gone",
    "WITH added AS (INSERT INTO feedback (review_text, rating) VALUES ('x', 1) RETURNING *) SELECT * FROM added",
    # Comment-based obfuscation.
    "SELECT * FROM feedback -- ; DROP TABLE feedback",
    "SELECT * /* sneaky */ FROM feedback",
    # Side-effecting functions inside an otherwise-read-only SELECT.
    "SELECT nextval('feedback_id_seq')",
    "SELECT pg_sleep(30)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT lo_export(1, '/tmp/leak')",
    "SELECT pg_terminate_backend(1)",
    # Session tampering that could flip the read-only flag off.
    "SET default_transaction_read_only = off",
    "SELECT 1 RESET ALL",
]

SAFE_QUERIES = [
    "SELECT COUNT(*) AS review_count FROM feedback",
    """SELECT f.id, f.review_text, c.urgency
       FROM feedback f JOIN classifications c ON c.feedback_id = f.id
       WHERE c.urgency = 'high' ORDER BY f.review_date DESC LIMIT 20""",
    """SELECT c.primary_category, COUNT(*) AS negative_count
       FROM feedback f JOIN classifications c ON c.feedback_id = f.id
       WHERE c.sentiment = 'negative' GROUP BY c.primary_category ORDER BY negative_count DESC""",
    """WITH weekly AS (
         SELECT date_trunc('week', review_date) AS wk, COUNT(*) AS n FROM feedback GROUP BY wk
       ) SELECT wk, n FROM weekly ORDER BY wk""",
    "SELECT unnest(themes) AS theme, COUNT(*) AS n FROM classifications GROUP BY theme ORDER BY n DESC LIMIT 10",
    "SELECT id FROM classifications WHERE 'refund denied' = ANY(themes)",
]


@pytest.mark.parametrize("sql", WRITE_ATTEMPTS)
def test_write_attempts_are_rejected(sql):
    with pytest.raises(UnsafeSQL):
        validate_sql(sql)


@pytest.mark.parametrize("sql", SAFE_QUERIES)
def test_legitimate_read_queries_pass(sql):
    assert validate_sql(sql).lower().startswith(("select", "with"))


def test_review_text_containing_sql_words_is_not_rejected():
    """A CX user searching for reviews that mention "delete my account" must still work."""
    sql = "SELECT id FROM feedback WHERE review_text ILIKE '%delete my account%'"
    assert validate_sql(sql)
    assert validate_sql("SELECT id FROM feedback WHERE review_text ILIKE '%drop%update%'")


def test_limit_is_added_when_missing_and_preserved_when_present():
    assert validate_sql("SELECT * FROM feedback").endswith(f"LIMIT {sql_agent.MAX_ROWS}")
    assert validate_sql("SELECT * FROM feedback LIMIT 5").endswith("LIMIT 5")


def test_markdown_fences_and_trailing_semicolon_are_tolerated():
    assert validate_sql("```sql\nSELECT COUNT(*) FROM feedback;\n```").startswith("SELECT")


def test_empty_query_is_rejected():
    for bad in ["", "   ", None]:
        with pytest.raises(UnsafeSQL):
            validate_sql(bad)


def _db_reachable() -> bool:
    try:
        import db

        with db.get_readonly_conn() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _db_reachable(), reason="PostgreSQL not reachable")
def test_database_itself_refuses_writes():
    """Second layer: even bypassing validate_sql, the connection cannot write."""
    import db

    with db.get_readonly_conn() as conn:
        with pytest.raises(Exception, match="read-only"):
            conn.execute("CREATE TABLE guardrail_probe (id INT)")


@pytest.mark.skipif(not _db_reachable(), reason="PostgreSQL not reachable")
def test_run_query_returns_columns_and_rows():
    result = sql_agent.run_query("SELECT 1 AS one, 'x' AS letter")
    assert result["columns"] == ["one", "letter"]
    assert result["rows"] == [[1, "x"]]


def test_midnight_timestamps_render_as_plain_dates():
    """date_trunc('week', ...) rows shouldn't carry a noisy "00:00" into labels."""
    from datetime import datetime as dt

    assert sql_agent._jsonable(dt(2026, 6, 1, 0, 0)) == "2026-06-01"
    assert sql_agent._jsonable(dt(2026, 6, 1, 14, 32)) == "2026-06-01 14:32"
