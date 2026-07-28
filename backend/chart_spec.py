"""Turns a SQL result table into a bar-chart spec for the chat UI.

Pure data shaping: no LLM call, no database access. Returns None whenever the results aren't
chartable, so the caller can just fall back to showing the table.
"""
from typing import Optional

MAX_BARS = 25
MAX_LABEL_LEN = 60  # beyond this a "label" is really review prose, not a category

# Numeric columns that are identifiers, not measurements -- charting them is meaningless.
ID_COLUMNS = {"id", "feedback_id", "classification_id"}


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _numeric_column(columns: list[str], rows: list[list]) -> Optional[int]:
    """Index of the rightmost all-numeric column that isn't an id (aggregates land last)."""
    for i in reversed(range(len(columns))):
        if columns[i].lower() in ID_COLUMNS:
            continue
        if all(_is_number(row[i]) for row in rows):
            return i
    return None


def _label_column(columns: list[str], rows: list[list], value_idx: int) -> Optional[int]:
    """Index of the best axis-label column: a short, non-numeric column that isn't an id."""
    for i in range(len(columns)):
        if i == value_idx or columns[i].lower() in ID_COLUMNS:
            continue
        if any(_is_number(row[i]) for row in rows):
            continue
        if max(len(str(row[i])) for row in rows) > MAX_LABEL_LEN:
            continue  # long free text -- not an axis label
        return i
    return None


def build(table: dict, requested: bool = False) -> Optional[dict]:
    """Bar-chart spec for `table`, or None if not requested / not chartable.

    Expects the {"columns": [...], "rows": [[...]]} shape returned by sql_agent.run_query.
    """
    if not requested:
        return None

    columns = table.get("columns") or []
    rows = table.get("rows") or []
    if len(columns) < 2 or not rows:
        return None

    value_idx = _numeric_column(columns, rows)
    if value_idx is None:
        return None
    label_idx = _label_column(columns, rows, value_idx)
    if label_idx is None:
        return None

    shown = rows[:MAX_BARS]  # keep the query's own ORDER BY rather than re-sorting
    return {
        "type": "bar",
        "labels": [str(row[label_idx]) for row in shown],
        "values": [row[value_idx] for row in shown],
        "x_label": columns[label_idx].replace("_", " "),
        "y_label": columns[value_idx].replace("_", " "),
        "truncated": len(rows) > MAX_BARS,
    }
