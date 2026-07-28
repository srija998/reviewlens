"""Validates and runs LLM-generated SQL read-only.

Two independent guardrails, because prompt instructions alone are not a security boundary:
  1. validate_sql() -- rejects anything that isn't a single bare SELECT/WITH.
  2. db.get_readonly_conn() -- PostgreSQL itself refuses writes on the connection.
Either one alone would stop a write; both are applied on every query.
"""
import re
from datetime import date, datetime
from decimal import Decimal

import db

MAX_ROWS = 200

# Statement types and side-effecting functions that must never appear. Matched against SQL with
# string literals masked out, so a review containing the word "delete" doesn't trip it.
# INSERT/UPDATE/DELETE/MERGE matter even though queries must start with SELECT/WITH, because
# PostgreSQL allows data-modifying CTEs (WITH x AS (DELETE ... RETURNING *) SELECT * FROM x).
FORBIDDEN = re.compile(
    r"\b("
    r"insert|update|delete|drop|alter|create|truncate|merge|"
    r"grant|revoke|copy|vacuum|analyze|reindex|cluster|refresh|"
    r"call|do|execute|prepare|deallocate|"
    r"set|reset|discard|listen|unlisten|notify|load|lock|comment|"
    r"nextval|setval|pg_sleep|pg_read_file|pg_read_binary_file|pg_ls_dir|pg_stat_file|"
    r"lo_import|lo_export|dblink|pg_terminate_backend|pg_cancel_backend|pg_reload_conf"
    r")\b",
    re.I,
)


class UnsafeSQL(Exception):
    """Raised when generated SQL is not a plain read-only SELECT."""


def _mask_string_literals(sql: str) -> str:
    """Blank out 'single quoted' contents so their words aren't mistaken for SQL keywords."""
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def validate_sql(sql: str) -> str:
    """Return the query to execute, or raise UnsafeSQL. Appends a LIMIT when one is missing."""
    if not sql or not sql.strip():
        raise UnsafeSQL("empty query")

    cleaned = sql.strip()
    if cleaned.startswith("```"):  # strip markdown fences the model sometimes adds
        cleaned = re.sub(r"^```(?:sql)?\s*|\s*```$", "", cleaned, flags=re.I).strip()
    cleaned = cleaned.rstrip(";").strip()

    # Comments and dollar-quoting are pure obfuscation vectors here; a legitimate generated
    # query never needs them.
    if "--" in cleaned or "/*" in cleaned or "$$" in cleaned:
        raise UnsafeSQL("comments and dollar-quoted strings are not allowed")

    masked = _mask_string_literals(cleaned)

    if ";" in masked:
        raise UnsafeSQL("only a single statement is allowed")
    if not re.match(r"^\s*(select|with)\b", masked, re.I):
        raise UnsafeSQL("only SELECT queries are allowed")

    forbidden = FORBIDDEN.search(masked)
    if forbidden:
        raise UnsafeSQL(f"'{forbidden.group(1).lower()}' is not allowed in a read-only query")

    if not re.search(r"\blimit\b", masked, re.I):
        cleaned = f"{cleaned} LIMIT {MAX_ROWS}"
    return cleaned


def _jsonable(value):
    if isinstance(value, datetime):
        # date_trunc results land on midnight; the "00:00" is noise in a header or chart label.
        if (value.hour, value.minute, value.second, value.microsecond) == (0, 0, 0, 0):
            return value.date().isoformat()
        return value.isoformat(sep=" ", timespec="minutes")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value)
    return value


def run_query(sql: str) -> dict:
    """Validate then execute read-only. Returns {"columns": [...], "rows": [[...]], "sql": str}."""
    safe_sql = validate_sql(sql)
    with db.get_readonly_conn() as conn:
        cur = conn.execute(safe_sql)
        columns = [d.name for d in (cur.description or [])]
        rows = cur.fetchmany(MAX_ROWS)
    return {
        "columns": columns,
        "rows": [[_jsonable(v) for v in row] for row in rows],
        "sql": safe_sql,
    }
