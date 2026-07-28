"""chart_spec turns a SQL result table into a bar spec, or declines when it wouldn't make sense.

Run:  cd backend && pytest tests/test_chart_spec.py -v
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import chart_spec  # noqa: E402

WEEKLY = {
    "columns": ["week", "review_count"],
    "rows": [["2026-06-01", 40], ["2026-06-08", 33], ["2026-06-15", 51]],
}


def test_not_built_unless_requested():
    assert chart_spec.build(WEEKLY, requested=False) is None
    assert chart_spec.build(WEEKLY) is None


def test_bar_spec_from_label_plus_count():
    spec = chart_spec.build(WEEKLY, requested=True)
    assert spec["type"] == "bar"
    assert spec["labels"] == ["2026-06-01", "2026-06-08", "2026-06-15"]
    assert spec["values"] == [40, 33, 51]
    assert spec["x_label"] == "week"
    assert spec["y_label"] == "review count"  # underscores humanised for the axis title
    assert spec["truncated"] is False


def test_row_order_from_sql_is_preserved():
    """The query's ORDER BY is the intended order; charting must not re-sort it."""
    spec = chart_spec.build(WEEKLY, requested=True)
    assert spec["values"] == [40, 33, 51]


def test_declines_when_there_is_no_numeric_column():
    table = {"columns": ["category", "sentiment"], "rows": [["Delivery", "negative"]]}
    assert chart_spec.build(table, requested=True) is None


def test_declines_on_empty_or_single_column_results():
    assert chart_spec.build({"columns": ["n"], "rows": [[5]]}, requested=True) is None
    assert chart_spec.build({"columns": ["a", "b"], "rows": []}, requested=True) is None


def test_ids_are_never_charted_as_values():
    """A list of individual reviews has a numeric id, but plotting ids is meaningless."""
    table = {
        "columns": ["id", "primary_category"],
        "rows": [[458, "App/Technical Issues"], [461, "Delivery Experience"]],
    }
    assert chart_spec.build(table, requested=True) is None


def test_long_free_text_is_not_used_as_an_axis_label():
    table = {
        "columns": ["review_text", "rating"],
        "rows": [["x" * 200, 2], ["y" * 200, 1]],
    }
    assert chart_spec.build(table, requested=True) is None


def test_picks_label_and_value_out_of_a_wider_table():
    table = {
        "columns": ["feedback_id", "primary_category", "review_count"],
        "rows": [[1, "Delivery Experience", 18], [2, "Pricing & Charges", 10]],
    }
    spec = chart_spec.build(table, requested=True)
    assert spec["labels"] == ["Delivery Experience", "Pricing & Charges"]
    assert spec["values"] == [18, 10]


def test_truncates_to_max_bars_and_flags_it():
    table = {
        "columns": ["theme", "n"],
        "rows": [[f"theme {i}", i] for i in range(chart_spec.MAX_BARS + 10)],
    }
    spec = chart_spec.build(table, requested=True)
    assert len(spec["labels"]) == chart_spec.MAX_BARS
    assert spec["truncated"] is True


def test_booleans_are_not_treated_as_numeric_values():
    table = {"columns": ["category", "needs_review"], "rows": [["Delivery", True]]}
    assert chart_spec.build(table, requested=True) is None
