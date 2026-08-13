"""Answers CX questions by planning a read-only SQL query (or semantic search) and narrating it."""
import json
import os
from datetime import date
from typing import Optional

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

import chart_spec
import sql_agent
from prompts import (
    CHAT_NARRATIVE_SYSTEM_PROMPT,
    CHAT_PLAN_JSON_SCHEMA,
    CHAT_PLAN_SYSTEM_PROMPT,
    GLOSSARY_BLOCK,
)
from vector_store import search_similar

load_dotenv()

MODEL_USED = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
NARRATIVE_ROW_LIMIT = 30  # rows shown to the narrating model; the user still gets the full table
MAX_STEPS = 3  # a question needing more than this is being over-split, not answered better

_client = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


class Step(BaseModel):
    """One part of the question, and how to answer it."""

    question: str
    route: str
    sql: Optional[str] = None
    chart: bool = False


class Plan(BaseModel):
    steps: list[Step]


def plan_question(question: str, history: list) -> Plan:
    """One LLM call that splits the question into steps, routes each, and writes any SQL."""
    system_prompt = CHAT_PLAN_SYSTEM_PROMPT.replace("{today}", date.today().isoformat())
    messages = [{"role": "system", "content": system_prompt}, *history, {"role": "user", "content": question}]
    try:
        response = get_client().chat.completions.create(
            model=MODEL_USED,
            messages=messages,
            response_format={"type": "json_schema", "json_schema": {"name": "chat_plan", "schema": CHAT_PLAN_JSON_SCHEMA, "strict": True}},
        )
        plan = Plan(**json.loads(response.choices[0].message.content))
    except (ValidationError, json.JSONDecodeError, KeyError):
        plan = Plan(steps=[])
    if not plan.steps:
        return Plan(steps=[Step(question=question, route="SEMANTIC")])
    return Plan(steps=plan.steps[:MAX_STEPS])


def _history_messages(history: list) -> list[dict]:
    """Prior turns for the planner, with each answer's SQL attached so follow-ups can reuse it."""
    messages = []
    for turn in history:
        content = turn.get("content", "")
        if turn.get("role") == "assistant" and turn.get("sql"):
            content = f"{content}\n[SQL used: {turn['sql']}]"
        messages.append({"role": turn.get("role", "user"), "content": content})
    return messages


def _table_as_text(table: dict) -> str:
    header = " | ".join(table["columns"])
    rows = [" | ".join("" if v is None else str(v) for v in row) for row in table["rows"][:NARRATIVE_ROW_LIMIT]]
    body = "\n".join(rows) if rows else "(no rows)"
    note = ""
    if len(table["rows"]) > NARRATIVE_ROW_LIMIT:
        note = f"\n(showing {NARRATIVE_ROW_LIMIT} of {len(table['rows'])} rows)"
    return f"{header}\n{body}{note}"


def _narrate(question: str, table: dict) -> str:
    response = get_client().chat.completions.create(
        model=MODEL_USED,
        messages=[
            {"role": "system", "content": CHAT_NARRATIVE_SYSTEM_PROMPT},
            {"role": "user", "content": f"Question: {question}\n\nResults:\n{_table_as_text(table)}"},
        ],
    )
    return response.choices[0].message.content


def answer_sql(question: str, sql: str, chart_requested: bool = False) -> dict:
    try:
        table = sql_agent.run_query(sql)
    except sql_agent.UnsafeSQL as exc:
        return {
            "route": "UNSUPPORTED",
            "answer": f"I can only run read-only lookups, and the query I built for that was rejected ({exc}). Try rephrasing what you'd like to see.",
        }
    except Exception as exc:  # bad column, syntax error, timeout -- report instead of 500ing
        return {
            "route": "SQL",
            "answer": f"I couldn't run that lookup ({type(exc).__name__}). Could you rephrase the question?",
        }

    return {
        "route": "SQL",
        "answer": _narrate(question, table),
        "table": table,
        "sql": table["sql"],
        "chart": chart_spec.build(table, chart_requested),
    }


def answer_semantic(question: str) -> dict:
    hits = search_similar(question, top_k=5)
    if not hits:
        return {"route": "SEMANTIC", "answer": "I couldn't find any reviews matching that."}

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
    return {
        "route": "SEMANTIC",
        "answer": response.choices[0].message.content,
        "sources": [{"feedback_id": h["feedback_id"], "snippet": h["review_text"][:160]} for h in hits],
    }


def answer_glossary(question: str) -> dict:
    response = get_client().chat.completions.create(
        model=MODEL_USED,
        messages=[
            {
                "role": "system",
                "content": "Answer the user's question about what a term means using ONLY these "
                "definitions. Reply in one or two short, natural sentences. If the question "
                "assumes something that isn't how the system works, gently correct it.\n\n"
                + GLOSSARY_BLOCK,
            },
            {"role": "user", "content": question},
        ],
    )
    return {"route": "GLOSSARY", "answer": response.choices[0].message.content}


def answer_step(step: Step) -> dict:
    """Answer one step on its own. step.question stands alone, so it is what gets searched/narrated."""
    if step.route == "UNSUPPORTED":
        return {
            "route": "UNSUPPORTED",
            "answer": "I can only read and analyse existing feedback -- I can't add, edit, or delete data.",
        }
    if step.route == "GLOSSARY":
        return answer_glossary(step.question)
    if step.route == "SQL" and step.sql:
        return answer_sql(step.question, step.sql, chart_requested=step.chart)
    return answer_semantic(step.question)


def _merge(results: list[dict]) -> dict:
    """Fold multi-step results into one response. The UI shows one table and one chart, so the
    first step that produced a table owns those slots; every step contributes its prose."""
    merged = {
        "route": "MIXED",
        "answer": "\n\n".join(r["answer"] for r in results if r.get("answer")),
        "sources": [s for r in results for s in r.get("sources", [])],
    }
    for result in results:
        if result.get("table"):
            merged.update(table=result["table"], sql=result.get("sql"), chart=result.get("chart"))
            break
    return merged


def ask(question: str, history: Optional[list] = None) -> dict:
    history = _history_messages((history or [])[-8:])
    plan = plan_question(question, history)
    results = [answer_step(step) for step in plan.steps]
    return results[0] if len(results) == 1 else _merge(results)
