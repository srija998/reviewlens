"""Weekly/monthly grouping, canonicalized theme counts, and sentiment trend."""
from collections import defaultdict
from datetime import datetime
from typing import Optional

import pandas as pd

import db
from embeddings import embed_texts

THEME_CLUSTER_THRESHOLD = 0.72


def _rows_to_df(rows) -> pd.DataFrame:
    return pd.DataFrame(
        rows,
        columns=[
            "id", "review_date", "review_text", "rating",
            "primary_category", "secondary_categories", "sentiment",
            "sentiment_score", "urgency", "themes", "needs_review",
        ],
    )


def canonicalize_themes(all_themes: list[str]) -> dict[str, str]:
    """Cluster near-duplicate theme phrases by embedding cosine similarity.

    Returns a mapping raw_theme -> canonical_theme (the most frequent phrase in its cluster).
    """
    unique_themes = sorted(set(all_themes))
    if not unique_themes:
        return {}

    vectors = embed_texts(unique_themes)
    n = len(unique_themes)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    for i in range(n):
        for j in range(i + 1, n):
            sim = sum(a * b for a, b in zip(vectors[i], vectors[j]))
            if sim >= THEME_CLUSTER_THRESHOLD:
                union(i, j)

    clusters: dict[int, list[str]] = defaultdict(list)
    for i, theme in enumerate(unique_themes):
        clusters[find(i)].append(theme)

    counts = defaultdict(int)
    for t in all_themes:
        counts[t] += 1

    mapping = {}
    for members in clusters.values():
        canonical = max(members, key=lambda t: counts[t])
        for m in members:
            mapping[m] = canonical
    return mapping


def theme_counts_from_map(df: pd.DataFrame, theme_map: dict[str, str], n: int = 10) -> list[tuple[str, int]]:
    counts = defaultdict(int)
    for themes in df["themes"]:
        for t in themes or []:
            counts[theme_map.get(t, t)] += 1
    return sorted(counts.items(), key=lambda kv: -kv[1])[:n]


def secondary_category_counts(secondary_lists) -> dict[str, int]:
    """Count how often each category appears as a SECONDARY topic.

    Reviews raising several topics are filed under their highest-precedence one, so a category
    that is usually somebody's second problem is invisible in primary_category counts alone.
    These counts are mentions, not reviews: one review can add to two of them.
    """
    counts: dict[str, int] = defaultdict(int)
    for categories in secondary_lists:
        for category in categories or []:
            counts[category] += 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


# Pandas anchors weekly frequencies on the day the week ENDS, so "W-SUN" is the Monday-to-Sunday
# week people expect -- not "W-MON", which runs Tuesday to Monday. This also matches PostgreSQL's
# date_trunc('week', ...), which is Monday-based and is what the chatbot's SQL path uses.
PERIOD_FREQ = {"day": "D", "week": "W-SUN", "month": "M", "year": "Y"}

PERIOD_END_OFFSETS = {
    "day": pd.Timedelta(days=0),
    "week": pd.Timedelta(days=6),
    "month": pd.offsets.MonthEnd(0),
    "year": pd.offsets.YearEnd(0),
}


def build_period_stats(df: pd.DataFrame, period_type: str = "month", theme_map: Optional[dict] = None) -> list[dict]:
    freq = PERIOD_FREQ.get(period_type, "M")
    if theme_map is None:
        all_themes = [t for themes in df["themes"] for t in (themes or [])]
        theme_map = canonicalize_themes(all_themes)

    df = df.copy()
    df["period"] = df["review_date"].dt.to_period(freq).dt.start_time

    stats = []
    for period_start, group in df.groupby("period"):
        sentiment_counts = group["sentiment"].value_counts().to_dict()
        category_counts = group["primary_category"].value_counts().to_dict()

        theme_counts = defaultdict(int)
        for themes in group["themes"]:
            for t in themes or []:
                theme_counts[theme_map.get(t, t)] += 1

        stats.append(
            {
                "period_start": period_start,
                "period_end": period_start + PERIOD_END_OFFSETS.get(period_type, pd.offsets.MonthEnd(0)),
                "period_type": period_type,
                "total_count": len(group),
                "avg_rating": round(float(group["rating"].mean()), 2),
                "sentiment_pct": {
                    k: round(100 * v / len(group), 1) for k, v in sentiment_counts.items()
                },
                "category_counts": category_counts,
                "secondary_category_counts": secondary_category_counts(group["secondary_categories"]),
                "top_themes": sorted(theme_counts.items(), key=lambda kv: -kv[1])[:10],
            }
        )

    stats.sort(key=lambda s: s["period_start"])
    for i in range(1, len(stats)):
        prev, cur = stats[i - 1], stats[i]
        cur["volume_delta"] = cur["total_count"] - prev["total_count"]
        prev_neg = prev["sentiment_pct"].get("negative", 0.0)
        cur_neg = cur["sentiment_pct"].get("negative", 0.0)
        cur["negative_pct_delta"] = round(cur_neg - prev_neg, 1)
    if stats:
        stats[0]["volume_delta"] = None
        stats[0]["negative_pct_delta"] = None

    return stats


def sentiment_rating_divergence(df: pd.DataFrame) -> dict:
    """LLM sentiment vs rating-derived sentiment agreement, excluding needs_review fallback rows.

    This is a monitoring/divergence signal (surfacing sarcasm & mixed-sentiment reviews),
    NOT a ground-truth accuracy measure -- see ACCURACY.md for the real accuracy test.
    """
    scored = df[~df["needs_review"]].copy()
    if scored.empty:
        return {"agreement_rate": None, "n": 0, "divergent_ids": []}

    def rating_sentiment(r):
        if r >= 4:
            return "positive"
        if r == 3:
            return "neutral"
        return "negative"

    scored["rating_sentiment"] = scored["rating"].map(rating_sentiment)
    agree = scored["sentiment"] == scored["rating_sentiment"]
    divergent_ids = scored.loc[~agree, "id"].tolist()
    return {
        "agreement_rate": round(float(agree.mean()), 3),
        "n": len(scored),
        "divergent_ids": divergent_ids,
    }


def get_aggregates(
    period_type: str = "month",
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> dict:
    with db.get_conn() as conn:
        rows = db.fetch_all_classified(conn)
    df = _rows_to_df(rows)
    df["review_date"] = pd.to_datetime(df["review_date"])

    if date_from is not None:
        df = df[df["review_date"] >= pd.Timestamp(date_from)]
    if date_to is not None:
        df = df[df["review_date"] <= pd.Timestamp(date_to)]

    all_themes = [t for themes in df["themes"] for t in (themes or [])]
    theme_map = canonicalize_themes(all_themes)

    return {
        "periods": build_period_stats(df, period_type=period_type, theme_map=theme_map),
        "sentiment_rating_divergence": sentiment_rating_divergence(df),
        "overall_category_counts": df["primary_category"].value_counts().to_dict(),
        "overall_secondary_category_counts": secondary_category_counts(df["secondary_categories"]),
        "overall_sentiment_counts": df["sentiment"].value_counts().to_dict(),
        "overall_sentiment_pct": {
            k: round(100 * v / len(df), 1) for k, v in df["sentiment"].value_counts().items()
        } if len(df) else {},
        "overall_top_themes": theme_counts_from_map(df, theme_map),
        "overall_avg_rating": round(float(df["rating"].mean()), 2) if len(df) else None,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(get_aggregates("month"), default=str, indent=2))
