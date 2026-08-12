"""Classify -> validate -> store logic for feedback rows."""
import json
import os
from datetime import datetime

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import ValidationError

import db
from models import ClassificationOutput
from prompts import BATCH_JSON_SCHEMA, build_batch_request, build_retry_request
from taxonomy import apply_precedence
from vector_store import store_embedding

load_dotenv()

MODEL_USED = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
BATCH_SIZE = 8
MAX_RETRIES = 2

_client = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


def _call_llm(messages: list[dict], schema_name: str, schema: dict) -> dict:
    response = get_client().chat.completions.create(
        model=MODEL_USED,
        messages=messages,
        response_format={"type": "json_schema", "json_schema": {"name": schema_name, "schema": schema, "strict": True}},
    )
    content = response.choices[0].message.content
    if content is None:
        # A refusal or a truncated response leaves content unset. Raising the same error the
        # callers already handle sends the batch down the retry -> needs_review path instead of
        # letting a TypeError escape and 500 the /feedback endpoint.
        raise json.JSONDecodeError("model returned no content", "", 0)
    return json.loads(content)


def _validate(item: dict) -> ClassificationOutput:
    return ClassificationOutput(
        primary_category=item["primary_category"],
        secondary_categories=item["secondary_categories"],
        sentiment=item["sentiment"],
        sentiment_score=item["sentiment_score"],
        urgency=item["urgency"],
        themes=item["themes"],
        rationale=item["rationale"],
    )


def _to_storage_dict(item: dict, validated: ClassificationOutput) -> dict:
    # The prompt already asks for precedence order, but re-apply it here so the rule is
    # guaranteed rather than merely requested -- an LLM that mis-ranks a multi-topic review
    # still lands in the same bucket as every other review raising that pair of topics.
    primary, secondaries = apply_precedence(
        validated.primary_category.value,
        [c.value for c in validated.secondary_categories],
    )
    return {
        "primary_category": primary,
        "secondary_categories": secondaries,
        "sentiment": validated.sentiment.value,
        "sentiment_score": validated.sentiment_score,
        "urgency": validated.urgency.value,
        "themes": validated.themes,
        "rationale": validated.rationale,
    }


def _rating_fallback(rating: int) -> dict:
    if rating >= 4:
        sentiment, score = "positive", 0.5
    elif rating == 3:
        sentiment, score = "neutral", 0.0
    else:
        sentiment, score = "negative", -0.5
    return {
        "primary_category": "Other",
        "secondary_categories": [],
        "sentiment": sentiment,
        "sentiment_score": score,
        "urgency": "low",
        "themes": ["needs_review"],
        "rationale": "Automatic fallback: LLM classification failed validation twice.",
    }


def _retry_single(single: dict) -> tuple[dict, bool]:
    """Returns (classification_dict, needs_review)."""
    last_error = "unknown validation error"
    for _ in range(MAX_RETRIES):
        try:
            wrapped = _call_llm(
                build_retry_request(single, last_error),
                "batch_classification",
                BATCH_JSON_SCHEMA,
            )
            item = wrapped["results"][0]
            validated = _validate(item)
            return _to_storage_dict(item, validated), False
        except (ValidationError, KeyError, IndexError, json.JSONDecodeError) as exc:
            last_error = str(exc)
    return _rating_fallback(single["rating"]), True


def classify_batch(batch: list[dict]) -> dict[int, tuple[dict, bool]]:
    """batch: list of {"id", "review", "rating"}. Returns {id: (classification_dict, needs_review)}."""
    results: dict[int, tuple[dict, bool]] = {}
    try:
        wrapped = _call_llm(build_batch_request(batch), "batch_classification", BATCH_JSON_SCHEMA)
        items_by_id = {item["id"]: item for item in wrapped["results"]}
    except (json.JSONDecodeError, KeyError):
        items_by_id = {}

    for entry in batch:
        item = items_by_id.get(entry["id"])
        if item is None:
            results[entry["id"]] = _retry_single(entry)
            continue
        try:
            validated = _validate(item)
            results[entry["id"]] = (_to_storage_dict(item, validated), False)
        except ValidationError:
            results[entry["id"]] = _retry_single(entry)
    return results


def process_review(conn, review_date: datetime, review_text: str, rating: int, classification: dict, needs_review: bool) -> int:
    feedback_id = db.insert_feedback(conn, review_date, review_text, rating)
    db.upsert_classification(conn, feedback_id, classification, MODEL_USED, needs_review)
    store_embedding(conn, feedback_id, review_text)
    return feedback_id


def run_pipeline(processed_csv_path: str) -> list[int]:
    import pandas as pd

    df = pd.read_csv(processed_csv_path)
    feedback_ids: list[int] = []

    with db.get_conn() as conn:
        for start in range(0, len(df), BATCH_SIZE):
            chunk = df.iloc[start : start + BATCH_SIZE]
            batch = [
                {"id": int(idx), "review": row.review_description, "rating": int(row.rating)}
                for idx, row in chunk.iterrows()
            ]
            results = classify_batch(batch)
            for idx, row in chunk.iterrows():
                classification, needs_review = results[int(idx)]
                fid = process_review(
                    conn,
                    pd.to_datetime(row.review_date),
                    row.review_description,
                    int(row.rating),
                    classification,
                    needs_review,
                )
                feedback_ids.append(fid)
            print(f"processed rows {start}-{start + len(chunk) - 1}")
    return feedback_ids


if __name__ == "__main__":
    ids = run_pipeline("../data/processed/feedback_clean.csv")
    print(f"ingested {len(ids)} feedback rows")
