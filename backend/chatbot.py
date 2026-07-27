"""Routes a question -> parametrized Postgres aggregate query OR pgvector semantic search + LLM answer."""
import json
import os
from datetime import date
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

import db
from aggregator import _rows_to_df, canonicalize_themes
from prompts import CHAT_ROUTER_JSON_SCHEMA, CHAT_ROUTER_SYSTEM_PROMPT
from taxonomy import SENTIMENT_LABELS
from vector_store import search_similar

load_dotenv()

MODEL_USED = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

_client = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


class RouterOutput(BaseModel):
    route: str
    intent: str
    category: Optional[str] = None
    sentiment: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None


def route_question(question: str) -> RouterOutput:
    system_prompt = CHAT_ROUTER_SYSTEM_PROMPT.replace("{today}", date.today().isoformat())
    try:
        response = get_client().chat.completions.create(
            model=MODEL_USED,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question},
            ],
            response_format={"type": "json_schema", "json_schema": {"name": "chat_router", "schema": CHAT_ROUTER_JSON_SCHEMA, "strict": True}},
        )
        payload = json.loads(response.choices[0].message.content)
        return RouterOutput(**payload)
    except (ValidationError, json.JSONDecodeError, KeyError):
        return RouterOutput(route="SEMANTIC", intent="count", category=None, date_from=None, date_to=None)


def _filtered_df(category: Optional[str], sentiment: Optional[str], date_from: Optional[str], date_to: Optional[str]) -> pd.DataFrame:
    with db.get_conn() as conn:
        rows = db.fetch_all_classified(conn)
    df = _rows_to_df(rows)
    df["review_date"] = pd.to_datetime(df["review_date"])
    if category:
        df = df[df["primary_category"] == category]
    if sentiment:
        df = df[df["sentiment"] == sentiment]
    if date_from:
        df = df[df["review_date"] >= pd.Timestamp(date_from)]
    if date_to:
        df = df[df["review_date"] <= pd.Timestamp(date_to) + pd.Timedelta(hours=23, minutes=59, seconds=59)]
    return df


def _phrase_naturally(fact: str, question: str) -> str:
    """Turn a computed fact into a short, natural chatbot sentence (no invented numbers)."""
    response = get_client().chat.completions.create(
        model=MODEL_USED,
        messages=[
            {
                "role": "system",
                "content": "You are a helpful chatbot. Answer the user's question in one short, "
                "natural sentence, using only the data given to you -- never invent or change any "
                "number. Answer like a person would speak, not like a database. Never use phrases "
                "like 'matches your filters', 'matching reviews', or 'no feedback matches those "
                "filters' -- just say the actual answer plainly (e.g. 'There's 1 negative review "
                "from that week' instead of '1 review matches your filters', or 'I didn't find any "
                "reviews for that' instead of 'no feedback matches those filters').",
            },
            {"role": "user", "content": f"Question: {question}\nData: {fact}"},
        ],
    )
    return response.choices[0].message.content


def _as_sources(df: pd.DataFrame) -> list[dict]:
    return [{"feedback_id": int(row.id), "snippet": row.review_text[:160]} for row in df.itertuples()]


def answer_structured(route: RouterOutput, question: str) -> tuple[str, list[dict]]:
    if route.intent == "sentiment_labels":
        fact = "This project evaluates three sentiment categories: " + ", ".join(SENTIMENT_LABELS) + "."
        return _phrase_naturally(fact, question), []

    df = _filtered_df(route.category, route.sentiment, route.date_from, route.date_to)
    if df.empty:
        return _phrase_naturally("count is 0", question), []

    if route.intent == "count":
        fact = f"count is {len(df)}"
        sources = _as_sources(df) if len(df) <= 5 else []
        return _phrase_naturally(fact, question), sources

    if route.intent == "top_category":
        top = df["primary_category"].value_counts().idxmax()
        n = df["primary_category"].value_counts().max()
        fact = f"top category is '{top}', with {n} reviews in it out of {len(df)} reviews total"
        return _phrase_naturally(fact, question), []

    if route.intent == "top_theme":
        all_themes = [t for themes in df["themes"] for t in (themes or [])]
        theme_map = canonicalize_themes(all_themes)
        from collections import Counter

        counts = Counter(theme_map.get(t, t) for t in all_themes)
        if not counts:
            return _phrase_naturally("count is 0", question), []
        top_themes = counts.most_common(5)
        formatted = ", ".join(f"{t} ({n})" for t, n in top_themes)
        return _phrase_naturally(f"top themes, most common first: {formatted}", question), []

    if route.intent == "sentiment_breakdown":
        pct = df["sentiment"].value_counts(normalize=True).mul(100).round(1).to_dict()
        fact = f"out of {len(df)} reviews: " + ", ".join(f"{k} {v}%" for k, v in pct.items())
        return _phrase_naturally(fact, question), []

    if route.intent == "trend":
        monthly = df.groupby(df["review_date"].dt.to_period("M")).size()
        formatted = ", ".join(f"{p}: {n}" for p, n in monthly.items())
        return _phrase_naturally(f"review volume by month: {formatted}", question), []

    sources = _as_sources(df) if len(df) <= 5 else []
    return _phrase_naturally(f"count is {len(df)}", question), sources


def answer_semantic(question: str, route: RouterOutput) -> tuple[str, list[dict]]:
    date_from = pd.Timestamp(route.date_from).to_pydatetime() if route.date_from else None
    date_to = (pd.Timestamp(route.date_to) + pd.Timedelta(hours=23, minutes=59, seconds=59)).to_pydatetime() if route.date_to else None
    hits = search_similar(question, top_k=5, category=route.category, date_from=date_from, date_to=date_to)
    if route.sentiment:
        hits = [h for h in hits if h["sentiment"] == route.sentiment]

    if not hits:
        return "I couldn't find any reviews matching that.", []

    context = "\n".join(
        f"[{h['feedback_id']}] ({h['review_date'].strftime('%Y-%m-%d')}, {h['sentiment']}, {h['primary_category']}) {h['review_text']}"
        for h in hits
    )
    response = get_client().chat.completions.create(
        model=MODEL_USED,
        messages=[
            {
                "role": "system",
                "content": "Answer the user's question using ONLY the numbered reviews below. "
                "Cite feedback IDs in square brackets like [12]. If the reviews don't answer the "
                "question, say so.",
            },
            {"role": "user", "content": f"Reviews:\n{context}\n\nQuestion: {question}"},
        ],
    )
    answer = response.choices[0].message.content
    sources = [{"feedback_id": h["feedback_id"], "snippet": h["review_text"][:160]} for h in hits]
    return answer, sources


def ask(question: str, category: Optional[str] = None, date_from=None, date_to=None) -> dict:
    route = route_question(question)
    if route.route == "UNSUPPORTED":
        return {
            "route": "UNSUPPORTED",
            "answer": "I can only answer questions about existing feedback -- I can't add, edit, or delete data.",
            "sources": [],
        }
    if category and not route.category:
        route.category = category
    if date_from and not route.date_from:
        route.date_from = str(date_from)
    if date_to and not route.date_to:
        route.date_to = str(date_to)

    if route.route == "STRUCTURED":
        answer, sources = answer_structured(route, question)
        return {"route": "STRUCTURED", "answer": answer, "sources": sources}

    answer, sources = answer_semantic(question, route)
    return {"route": "SEMANTIC", "answer": answer, "sources": sources}
