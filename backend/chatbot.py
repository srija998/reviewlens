"""Routes a question -> parametrized Postgres aggregate query OR pgvector semantic search + LLM answer."""
import json
import os
import re
from datetime import date
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

import db
from aggregator import _rows_to_df, canonicalize_themes
from prompts import CHAT_ROUTER_JSON_SCHEMA, CHAT_ROUTER_SYSTEM_PROMPT, GLOSSARY_BLOCK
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
    refers_to_previous: bool = False


def route_question(question: str, history: Optional[list] = None) -> RouterOutput:
    system_prompt = CHAT_ROUTER_SYSTEM_PROMPT.replace("{today}", date.today().isoformat())
    messages = [{"role": "system", "content": system_prompt}, *(history or []), {"role": "user", "content": question}]
    try:
        response = get_client().chat.completions.create(
            model=MODEL_USED,
            messages=messages,
            response_format={"type": "json_schema", "json_schema": {"name": "chat_router", "schema": CHAT_ROUTER_JSON_SCHEMA, "strict": True}},
        )
        payload = json.loads(response.choices[0].message.content)
        return RouterOutput(**payload)
    except (ValidationError, json.JSONDecodeError, KeyError):
        return RouterOutput(route="SEMANTIC", intent="count", category=None, date_from=None, date_to=None)


def _cited_ids_from_history(history: list) -> list[int]:
    """Feedback IDs the most recent assistant turn cited as [id], for resolving follow-ups."""
    for turn in reversed(history or []):
        if turn.get("role") == "assistant":
            return [int(m) for m in re.findall(r"\[(\d+)\]", turn.get("content", ""))]
    return []


def _context_from_history(history: list) -> Optional[dict]:
    """The filter (category/sentiment/date range) behind the most recent STRUCTURED answer."""
    for turn in reversed(history or []):
        if turn.get("role") == "assistant":
            return turn.get("context")
    return None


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
        return _phrase_naturally(GLOSSARY_BLOCK, question), []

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


def answer_follow_up(feedback_ids: list[int], question: str, history: list) -> tuple[str, list[dict]]:
    """Answers a "these/those" follow-up using the exact feedback rows cited earlier, not a new search."""
    with db.get_conn() as conn:
        rows = [db.fetch_feedback_by_id(conn, fid) for fid in feedback_ids]
    rows = [r for r in rows if r and r[0] is not None]
    if not rows:
        return "I couldn't find those reviews anymore.", []

    context = "\n".join(
        f"[{r[0]}] rating={r[3]}, category={r[4]}, sentiment={r[6]}, urgency={r[8]}: {r[2]}" for r in rows
    )
    response = get_client().chat.completions.create(
        model=MODEL_USED,
        messages=[
            {
                "role": "system",
                "content": "Answer the user's follow-up question using ONLY the numbered reviews "
                "below -- these are the specific reviews already discussed earlier in this "
                "conversation. Cite feedback IDs in square brackets like [12].",
            },
            *history,
            {"role": "user", "content": f"Reviews:\n{context}\n\nQuestion: {question}"},
        ],
    )
    answer = response.choices[0].message.content
    cited = {int(m) for m in re.findall(r"\[(\d+)\]", answer)}
    sources = [{"feedback_id": r[0], "snippet": r[2][:160]} for r in rows if r[0] in cited]
    return answer, sources


def answer_from_context(context: dict, question: str) -> tuple[str, list[dict]]:
    """Answers a follow-up by re-filtering to the same reviews a prior STRUCTURED answer used."""
    df = _filtered_df(context.get("category"), context.get("sentiment"), context.get("date_from"), context.get("date_to"))
    if df.empty:
        return _phrase_naturally("count is 0", question), []

    urgency_counts = df["urgency"].value_counts().to_dict()
    all_themes = [t for themes in df["themes"] for t in (themes or [])]
    theme_map = canonicalize_themes(all_themes)
    from collections import Counter

    top_themes = Counter(theme_map.get(t, t) for t in all_themes).most_common(5)

    fact = (
        f"{len(df)} reviews match the same filters as the previous answer; "
        f"urgency breakdown: {urgency_counts}; "
        f"top themes: {', '.join(f'{t} ({n})' for t, n in top_themes) or 'none'}"
    )
    sources = _as_sources(df) if len(df) <= 5 else []
    return _phrase_naturally(fact, question), sources


def ask(question: str, category: Optional[str] = None, date_from=None, date_to=None, history: Optional[list] = None) -> dict:
    history = (history or [])[-8:]
    route = route_question(question, history)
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

    if route.refers_to_previous:
        cited_ids = _cited_ids_from_history(history)
        if cited_ids:
            answer, sources = answer_follow_up(cited_ids, question, history)
            return {"route": "FOLLOW_UP", "answer": answer, "sources": sources}

        prior_context = _context_from_history(history)
        if prior_context:
            answer, sources = answer_from_context(prior_context, question)
            return {"route": "FOLLOW_UP", "answer": answer, "sources": sources, "context": prior_context}

        # Nothing to point back to (e.g. no prior answer at all) -- say so plainly rather than
        # silently running an unrelated fresh query.
        return {
            "route": "FOLLOW_UP",
            "answer": "I don't have specific reviews from earlier in this conversation to point "
            "to here -- could you tell me more precisely which feedback you mean (a category, "
            "date range, or feedback ID)?",
            "sources": [],
        }

    if route.route == "STRUCTURED":
        answer, sources = answer_structured(route, question)
        context = None if route.intent == "sentiment_labels" else {
            "category": route.category, "sentiment": route.sentiment, "date_from": route.date_from, "date_to": route.date_to
        }
        return {"route": "STRUCTURED", "answer": answer, "sources": sources, "context": context}

    answer, sources = answer_semantic(question, route)
    return {"route": "SEMANTIC", "answer": answer, "sources": sources}
