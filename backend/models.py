"""Pydantic schemas for feedback rows, LLM classification output, and API payloads."""
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, model_validator

from taxonomy import CATEGORIES, SENTIMENT_LABELS, URGENCY_LABELS

Category = Enum("Category", {c.replace(" ", "_").replace("&", "AND").replace("/", "_"): c for c in CATEGORIES})
Sentiment = Enum("Sentiment", {s: s for s in SENTIMENT_LABELS})
Urgency = Enum("Urgency", {u: u for u in URGENCY_LABELS})


class ClassificationOutput(BaseModel):
    primary_category: Category
    secondary_categories: list[Category] = Field(default_factory=list, max_length=2)
    sentiment: Sentiment
    sentiment_score: float = Field(ge=-1.0, le=1.0)
    urgency: Urgency
    themes: list[str] = Field(min_length=1, max_length=5)
    rationale: str = Field(max_length=140)

    @model_validator(mode="after")
    def check_sentiment_score_consistency(self):
        if self.sentiment == Sentiment.negative and self.sentiment_score > 0.2:
            raise ValueError("sentiment=negative is inconsistent with sentiment_score > 0.2")
        if self.sentiment == Sentiment.positive and self.sentiment_score < -0.2:
            raise ValueError("sentiment=positive is inconsistent with sentiment_score < -0.2")
        return self


class FeedbackIn(BaseModel):
    review_date: datetime
    review_description: str
    rating: int = Field(ge=1, le=5)


class ClassificationOut(BaseModel):
    model_config = {"protected_namespaces": ()}

    primary_category: str
    secondary_categories: list[str]
    sentiment: str
    sentiment_score: float
    urgency: str
    themes: list[str]
    rationale: str
    needs_review: bool
    model_used: str


class FeedbackOut(BaseModel):
    id: int
    review_date: datetime
    review_description: str
    rating: int
    classification: Optional[ClassificationOut] = None


class WeeklySummaryOut(BaseModel):
    period_start: datetime
    period_end: datetime
    period_type: str
    well_summary: str
    top_pain_point: str
    pain_point_metric: str
    recommendation: str
    narrative: str
    stats: dict


class ChatTurn(BaseModel):
    role: str
    content: str
    sql: Optional[str] = None


class ChatRequest(BaseModel):
    question: str
    history: list[ChatTurn] = Field(default_factory=list)


class ChatSource(BaseModel):
    feedback_id: int
    snippet: str


class ChatTable(BaseModel):
    columns: list[str]
    rows: list[list[Any]]


class ChatChart(BaseModel):
    type: str
    labels: list[str]
    values: list[float]
    x_label: str
    y_label: str
    truncated: bool = False


class ChatResponse(BaseModel):
    route: str
    answer: str
    sources: list[ChatSource] = Field(default_factory=list)
    table: Optional[ChatTable] = None
    sql: Optional[str] = None
    chart: Optional[ChatChart] = None
