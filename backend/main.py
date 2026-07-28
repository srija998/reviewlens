"""Starts FastAPI, lists routes."""
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

import chatbot
import db
from aggregator import get_aggregates
from models import ChatRequest, ChatResponse, ClassificationOut, FeedbackIn, FeedbackOut, WeeklySummaryOut
from pipeline import classify_batch, process_review
from summary import generate_period_summary

app = FastAPI(title="PulseAi API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _row_to_feedback_out(row) -> FeedbackOut:
    (fid, review_date, review_text, rating, primary_category, secondary_categories,
     sentiment, sentiment_score, urgency, themes, rationale, needs_review, model_used) = row
    classification = None
    if primary_category is not None:
        classification = ClassificationOut(
            primary_category=primary_category,
            secondary_categories=secondary_categories or [],
            sentiment=sentiment,
            sentiment_score=sentiment_score,
            urgency=urgency,
            themes=themes or [],
            rationale=rationale or "",
            needs_review=needs_review,
            model_used=model_used or "",
        )
    return FeedbackOut(id=fid, review_date=review_date, review_description=review_text, rating=rating, classification=classification)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/feedback", response_model=FeedbackOut)
def create_feedback(feedback: FeedbackIn):
    batch = [{"id": 0, "review": feedback.review_description, "rating": feedback.rating}]
    results = classify_batch(batch)
    classification, needs_review = results[0]

    with db.get_conn() as conn:
        feedback_id = process_review(conn, feedback.review_date, feedback.review_description, feedback.rating, classification, needs_review)
        row = db.fetch_feedback_by_id(conn, feedback_id)
    return _row_to_feedback_out(row)


@app.get("/feedback", response_model=list[FeedbackOut])
def list_feedback(
    limit: int = Query(50, le=200),
    offset: int = 0,
    category: Optional[str] = None,
    sentiment: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
):
    with db.get_conn() as conn:
        rows = db.fetch_feedback(conn, limit=limit, offset=offset, category=category, sentiment=sentiment, date_from=date_from, date_to=date_to)
    return [_row_to_feedback_out(r) for r in rows]


@app.get("/feedback/{feedback_id}", response_model=FeedbackOut)
def get_feedback(feedback_id: int):
    with db.get_conn() as conn:
        row = db.fetch_feedback_by_id(conn, feedback_id)
    if row is None or row[0] is None:
        raise HTTPException(status_code=404, detail="feedback not found")
    return _row_to_feedback_out(row)


@app.get("/aggregates")
def aggregates(
    period: str = Query("month", pattern="^(day|week|month|year)$"),
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
):
    return get_aggregates(period_type=period, date_from=date_from, date_to=date_to)


@app.get("/summary", response_model=WeeklySummaryOut)
def summary(period_start: datetime, period_type: str = Query("month", pattern="^(week|month)$"), force: bool = False):
    try:
        result = generate_period_summary(period_start, period_type=period_type, force=force)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return result


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    history = [t.model_dump() for t in request.history]
    result = chatbot.ask(request.question, category=request.category, date_from=request.date_from, date_to=request.date_to, history=history)
    return result
