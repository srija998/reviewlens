"""Generates the AI narrative weekly/monthly insight summary."""
import json
import os
from datetime import datetime
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

import db
from aggregator import _rows_to_df, build_period_stats
from prompts import SUMMARY_JSON_SCHEMA, SUMMARY_SYSTEM_PROMPT

load_dotenv()

MODEL_USED = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

_client = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


def _top_pain_category(period_df: pd.DataFrame, period_stats: dict) -> str:
    negative = period_df[period_df["sentiment"] == "negative"]
    if not negative.empty:
        return negative["primary_category"].value_counts().idxmax()
    if period_stats["category_counts"]:
        return max(period_stats["category_counts"], key=period_stats["category_counts"].get)
    return "Other"


def _top_positive_category(period_df: pd.DataFrame) -> Optional[str]:
    positive = period_df[period_df["sentiment"] == "positive"]
    if not positive.empty:
        return positive["primary_category"].value_counts().idxmax()
    return None


def _pick_quotes(period_df: pd.DataFrame, pain_category: str) -> list[dict]:
    negative_quotes = (
        period_df[(period_df["primary_category"] == pain_category) & (period_df["sentiment"] == "negative")]
        .sort_values("sentiment_score")
        .head(2)
    )
    positive_quotes = period_df.sort_values("sentiment_score", ascending=False).head(2)
    picked = pd.concat([negative_quotes, positive_quotes]).drop_duplicates(subset="id")
    return [
        {"id": int(r.id), "text": r.review_text, "category": r.primary_category, "sentiment": r.sentiment}
        for r in picked.itertuples()
    ]


def generate_period_summary(period_start: datetime, period_type: str = "month", force: bool = False) -> dict:
    period_start = pd.Timestamp(period_start)

    if not force:
        with db.get_conn() as conn:
            cached = db.fetch_weekly_summary(conn, period_start.to_pydatetime(), period_type)
        if cached:
            _, period_end, _, summary_json, stats = cached
            return {
                "period_start": period_start,
                "period_end": period_end,
                "period_type": period_type,
                **summary_json,
                "stats": stats,
            }

    with db.get_conn() as conn:
        rows = db.fetch_all_classified(conn)
    df = _rows_to_df(rows)
    df["review_date"] = pd.to_datetime(df["review_date"])

    all_stats = build_period_stats(df, period_type=period_type)
    matching = [s for s in all_stats if pd.Timestamp(s["period_start"]) == period_start]
    if not matching:
        raise ValueError(f"No feedback found for period_start={period_start} ({period_type})")
    period_stats = matching[0]

    freq = "W-MON" if period_type == "week" else "M"
    period_df = df[df["review_date"].dt.to_period(freq).dt.start_time == period_start]

    pain_category = _top_pain_category(period_df, period_stats)
    quotes = _pick_quotes(period_df, pain_category)

    prompt_payload = {
        "stats": period_stats,
        "top_pain_category_guess": pain_category,
        "top_positive_category_guess": _top_positive_category(period_df),
        "quotes": quotes,
    }
    response = get_client().chat.completions.create(
        model=MODEL_USED,
        messages=[
            {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(prompt_payload, default=str)},
        ],
        response_format={"type": "json_schema", "json_schema": {"name": "period_summary", "schema": SUMMARY_JSON_SCHEMA, "strict": True}},
    )
    summary_json = json.loads(response.choices[0].message.content)

    with db.get_conn() as conn:
        db.upsert_weekly_summary(
            conn,
            period_start.to_pydatetime(),
            pd.Timestamp(period_stats["period_end"]).to_pydatetime(),
            period_type,
            summary_json,
            period_stats,
        )

    return {
        "period_start": period_start,
        "period_end": period_stats["period_end"],
        "period_type": period_type,
        **summary_json,
        "stats": period_stats,
    }
