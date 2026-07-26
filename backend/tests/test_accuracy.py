"""Accuracy tests: LLM classifications vs. a hand-labeled 30-row stratified subset.

Run `python pipeline.py` (from backend/) at least once so the labeled rows have stored
classifications, then run this file with pytest, or `python tests/test_accuracy.py` for a
printed report. This measures real accuracy against ground truth -- separate from the
LLM-vs-rating divergence signal reported by aggregator.sentiment_rating_divergence, which is a
monitoring metric, not accuracy (see ACCURACY.md).
"""
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
import db  # noqa: E402

LABELED_CSV = Path(__file__).parent / "labeled_sample.csv"


def macro_f1(y_true: list[str], y_pred: list[str]) -> float:
    labels = sorted(set(y_true) | set(y_pred))
    f1s = []
    for label in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == label and p != label)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        f1s.append(f1)
    return sum(f1s) / len(f1s) if f1s else 0.0


def load_joined() -> pd.DataFrame:
    labeled = pd.read_csv(LABELED_CSV)

    with db.get_conn() as conn:
        rows = db.fetch_all_classified(conn)
    stored = pd.DataFrame(
        rows,
        columns=[
            "id", "review_date", "review_text", "rating", "primary_category",
            "secondary_categories", "sentiment", "sentiment_score", "urgency", "themes", "needs_review",
        ],
    )
    stored["review_date"] = pd.to_datetime(stored["review_date"])

    joined = labeled.merge(stored, on="review_text", how="inner", suffixes=("_gt", ""))
    return joined


def compute_metrics(joined: pd.DataFrame) -> dict:
    category_correct = (joined["gt_category"] == joined["primary_category"]).sum()
    sentiment_correct = (joined["gt_sentiment"] == joined["sentiment"]).sum()
    n = len(joined)
    return {
        "n": n,
        "category_accuracy": round(category_correct / n, 3) if n else None,
        "sentiment_accuracy": round(sentiment_correct / n, 3) if n else None,
        "sentiment_macro_f1": round(macro_f1(list(joined["gt_sentiment"]), list(joined["sentiment"])), 3) if n else None,
        "mismatches": joined[joined["gt_category"] != joined["primary_category"]][
            ["review_date", "review_text", "gt_category", "primary_category", "gt_sentiment", "sentiment"]
        ].to_dict("records"),
    }


def test_accuracy_meets_floor():
    joined = load_joined()
    if joined.empty:
        import pytest

        pytest.skip("No classified rows found for the labeled sample -- run `python pipeline.py` first.")
    metrics = compute_metrics(joined)
    assert metrics["n"] >= 20, "expected most of the 30 labeled rows to be classified and joinable"
    assert metrics["category_accuracy"] >= 0.5
    assert metrics["sentiment_accuracy"] >= 0.6


if __name__ == "__main__":
    joined = load_joined()
    if joined.empty:
        print("No classified rows found for the labeled sample. Run `python pipeline.py` first.")
    else:
        metrics = compute_metrics(joined)
        print(f"n={metrics['n']}")
        print(f"category_accuracy={metrics['category_accuracy']}")
        print(f"sentiment_accuracy={metrics['sentiment_accuracy']}")
        print(f"sentiment_macro_f1={metrics['sentiment_macro_f1']}")
        print(f"mismatches={len(metrics['mismatches'])}")
        for m in metrics["mismatches"]:
            print(" -", m["review_date"], "|", m["gt_category"], "->", m["primary_category"], "|", m["review_text"][:80])
