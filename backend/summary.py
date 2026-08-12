"""Generates the AI narrative weekly/monthly insight summary."""
import json
import os
from datetime import datetime
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

import db
from aggregator import PERIOD_END_OFFSETS, PERIOD_FREQ, _rows_to_df, build_period_stats
from prompts import SUMMARY_JSON_SCHEMA, SUMMARY_SYSTEM_PROMPT

load_dotenv()

MODEL_USED = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

_client = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


def _top_pain_category(period_df: pd.DataFrame) -> Optional[str]:
    """The category carrying the most negative reviews, or None if the period has none.

    Returning None rather than falling back to the highest-volume category matters: with no
    negative reviews, that fallback handed the busiest category to the prompt labelled as a
    pain point, so a period where every review was positive could be summarised as having a
    problem in its best-performing area.
    """
    negative = period_df[period_df["sentiment"] == "negative"]
    if negative.empty:
        return None
    return negative["primary_category"].value_counts().idxmax()


def _top_positive_category(period_df: pd.DataFrame) -> Optional[str]:
    positive = period_df[period_df["sentiment"] == "positive"]
    if not positive.empty:
        return positive["primary_category"].value_counts().idxmax()
    return None


_PERIOD_LABEL = {"week": "week", "month": "month"}


def _apply_empty_section_fallbacks(
    summary_json: dict, period_type: str, pain_category: Optional[str], positive_category: Optional[str]
) -> None:
    """Replace sections the data cannot support with fixed copy.

    SUMMARY_JSON_SCHEMA marks every field required and is sent with strict=True, so the model
    always returns all five -- it has no way to signal "nothing to report here". The prompt asks
    for these same fallbacks, but asking is not a guarantee, and an invented pain point is the
    one failure mode a reader would take at face value. Overwriting here makes the copy
    deterministic rather than merely requested.
    """
    label = _PERIOD_LABEL.get(period_type, "period")
    if pain_category is None:
        summary_json["top_pain_point"] = f"There are no pain points this {label}."
        summary_json["pain_point_metric"] = ""
    if positive_category is None:
        summary_json["well_summary"] = f"No standout positives this {label}."


def _pick_quotes(period_df: pd.DataFrame, pain_category: Optional[str]) -> list[dict]:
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


def _period_is_open(period_start: pd.Timestamp, period_type: str) -> bool:
    """True while the period can still receive feedback (today falls on or before its last day).

    Open periods are deliberately never cached. Caching one would freeze both the narrative
    and the `stats` block at whatever the counts were on first view, while /aggregates keeps
    computing live from the DB -- so the weekly insight panel would contradict the metric
    cards next to it as soon as another review landed. The window has to stay uncached on
    both read and write: a row written mid-period would be served back unchanged forever
    once the period closed and cache reads resumed.
    """
    period_end = period_start + PERIOD_END_OFFSETS.get(period_type, pd.offsets.MonthEnd(0))
    return pd.Timestamp(period_end).normalize() >= pd.Timestamp.today().normalize()


def generate_period_summary(period_start: datetime, period_type: str = "month", force: bool = False) -> dict:
    period_start = pd.Timestamp(period_start)
    is_open = _period_is_open(period_start, period_type)

    if not force and not is_open:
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

    # Reuse the aggregator's mapping rather than repeating the frequency string: this line used to
    # carry its own copy, so the week boundary had to be corrected in two places to stay consistent.
    freq = PERIOD_FREQ.get(period_type, "M")
    period_df = df[df["review_date"].dt.to_period(freq).dt.start_time == period_start]

    pain_category = _top_pain_category(period_df)
    positive_category = _top_positive_category(period_df)
    quotes = _pick_quotes(period_df, pain_category)

    prompt_payload = {
        "stats": period_stats,
        "top_pain_category_guess": pain_category,
        "top_positive_category_guess": positive_category,
        "has_negative_feedback": pain_category is not None,
        "has_positive_feedback": positive_category is not None,
        "period_label": _PERIOD_LABEL.get(period_type, "period"),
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
    _apply_empty_section_fallbacks(summary_json, period_type, pain_category, positive_category)

    if not is_open:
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
