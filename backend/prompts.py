"""All classification/router/summary prompts and few-shot examples, in one place."""
from taxonomy import (
    CATEGORIES,
    CATEGORY_DESCRIPTIONS,
    CATEGORY_PRECEDENCE,
    SENTIMENT_LABELS,
    URGENCY_LABELS,
)

TAXONOMY_BLOCK = "\n".join(f"- {c}: {CATEGORY_DESCRIPTIONS[c]}" for c in CATEGORIES)
PRECEDENCE_BLOCK = "\n".join(f"{i + 1}. {c}" for i, c in enumerate(CATEGORY_PRECEDENCE))

SYSTEM_PROMPT = f"""You are a feedback classification engine for a food-delivery app.
Classify each review into this fixed taxonomy (use the exact category strings):

{TAXONOMY_BLOCK}

CATEGORY PRECEDENCE (highest customer impact first):

{PRECEDENCE_BLOCK}

A review often raises more than one topic ("I can't log in and I'm also being billed wrongly").
When it does, the primary_category is the topic highest on the precedence list -- NOT whichever
topic is mentioned first, described at greatest length, or sounds angriest. Precedence ranks
topics only; how badly a specific review needs attention belongs in `urgency`.

For each review, output:
- primary_category: the only category if the review raises one topic; otherwise the
  highest-precedence category among the topics it raises
- secondary_categories: the other 0-2 categories that also clearly apply, listed in precedence
  order (empty list if none). "General Praise / Positive Experience" is primary only when no
  other category applies at all
- sentiment: one of {SENTIMENT_LABELS}
- sentiment_score: float from -1.0 (very negative) to 1.0 (very positive), consistent with
  the sentiment label (negative must be <= 0.2, positive must be >= -0.2)
- urgency: one of {URGENCY_LABELS} (high = churn risk, safety issue, fraud/theft, or
  significant money loss language)
- themes: 2-5 short lowercase keyword phrases capturing the specific complaint/praise
  (e.g. "refund denied", "delivery executive rude", "food spilled") — be specific and reuse
  common phrasing across reviews so themes can be aggregated, don't invent a new phrase per review
- rationale: one short sentence (<=140 chars) justifying the classification

IMPORTANT: judge sentiment from the review TEXT, not the star rating. Ratings can contradict
the text (sarcasm, accidental mis-tap, rating one aspect while complaining about another) —
when they conflict, follow the text and mention the conflict in the rationale.

You will receive a JSON array of reviews, each with an "id". Return a JSON array of the same
length, in the same order, each result including that same "id"."""

FEW_SHOT_EXAMPLES = [
    {
        "review": "Amazing!!! The delivery is always on time. And the delivery person also behaves really nicely! Thanks swiggy!",
        "rating": 5,
        "output": {
            "primary_category": "Delivery Experience",
            "secondary_categories": ["General Praise / Positive Experience"],
            "sentiment": "positive",
            "sentiment_score": 0.9,
            "urgency": "low",
            "themes": ["on-time delivery", "polite delivery staff"],
            "rationale": "Praise, but specifically about delivery, which outranks General Praise.",
        },
    },
    {
        "review": "The price shown is more than the price given in hotel menu",
        "rating": 2,
        "output": {
            "primary_category": "Pricing & Charges",
            "secondary_categories": [],
            "sentiment": "negative",
            "sentiment_score": -0.5,
            "urgency": "low",
            "themes": ["price higher than restaurant menu"],
            "rationale": "Complains prices are inflated versus the restaurant's own menu.",
        },
    },
    {
        "review": "Swiggy food delivery is good But I don't like instamart because when I go to cancel my order they said no refund for that... Otherwise swiggy is good... I am not satisfied with instamart",
        "rating": 3,
        "output": {
            "primary_category": "Customer Support & Refunds",
            "secondary_categories": ["General Praise / Positive Experience"],
            "sentiment": "neutral",
            "sentiment_score": -0.1,
            "urgency": "medium",
            "themes": ["refund denied", "instamart dissatisfaction"],
            "rationale": "Praises core Swiggy but explicitly unhappy with Instamart's refund refusal.",
        },
    },
    {
        "review": "swiggy delivery executive has done helmet theft and we have strong cctv evidence. delivery executive has also agreed. when i report complaint it was told that judiciary action will be taken against my complaint. I gave all the details still swiggy not taking proactive action. worst service",
        "rating": 1,
        "output": {
            "primary_category": "Delivery Experience",
            "secondary_categories": ["Customer Support & Refunds"],
            "sentiment": "negative",
            "sentiment_score": -0.95,
            "urgency": "high",
            "themes": ["delivery executive theft", "no action on complaint"],
            "rationale": "Alleges theft by delivery staff with evidence and no resolution from support.",
        },
    },
    {
        "review": "Payment page is not working and displaying The app crashes as i select for payment.",
        "rating": 2,
        "output": {
            "primary_category": "Payment Issues",
            "secondary_categories": ["App/Technical Issues"],
            "sentiment": "negative",
            "sentiment_score": -0.6,
            "urgency": "medium",
            "themes": ["app crash", "payment page broken"],
            "rationale": "A crash blocks checkout; Payment Issues outranks App/Technical Issues.",
        },
    },
    {
        "review": "I wish I could give minus.. I placed the order at 8 pm, I was literally starving when I placed the order...and the rider updated the order delivered at 9.12 pm. Despite clear location and address mentioned by me...no action was taken by swiggy. I called on customer care, she told that the delivery boy updated the delivered by mistake but no refund can be issued by her. Pathetic service",
        "rating": 1,
        "output": {
            "primary_category": "Delivery Experience",
            "secondary_categories": ["Customer Support & Refunds"],
            "sentiment": "negative",
            "sentiment_score": -0.9,
            "urgency": "high",
            "themes": ["falsely marked delivered", "refund denied"],
            "rationale": "Order falsely marked delivered, then refund refused; delivery outranks support.",
        },
    },
    {
        "review": "Best app on compare to zomato app",
        "rating": 5,
        "output": {
            "primary_category": "Competitor Comparison",
            "secondary_categories": ["General Praise / Positive Experience"],
            "sentiment": "positive",
            "sentiment_score": 0.8,
            "urgency": "low",
            "themes": ["better than zomato"],
            "rationale": "Direct favourable comparison against Zomato.",
        },
    },
    {
        "review": "Your app is sooooooooo bad I heat it but food is nice",
        "rating": 5,
        "output": {
            "primary_category": "App/Technical Issues",
            "secondary_categories": ["Food/Order Quality"],
            "sentiment": "neutral",
            "sentiment_score": -0.1,
            "urgency": "low",
            "themes": ["app quality complaint", "food praised"],
            "rationale": "Text is harshly negative about the app but positive about food; 5-star rating conflicts with the text sentiment, so the label follows the text.",
        },
    },
    {
        "review": "offers are very limited",
        "rating": 3,
        "output": {
            "primary_category": "Offers & Discounts",
            "secondary_categories": [],
            "sentiment": "negative",
            "sentiment_score": -0.3,
            "urgency": "low",
            "themes": ["limited offers"],
            "rationale": "Brief complaint that available offers/coupons are limited.",
        },
    },
    {
        "review": "Not anymore. Now I am using zomato. Suddenly now they are not accepting cash payment. excuse they are using is corona.",
        "rating": 1,
        "output": {
            "primary_category": "Payment Issues",
            "secondary_categories": ["Competitor Comparison"],
            "sentiment": "negative",
            "sentiment_score": -0.7,
            "urgency": "medium",
            "themes": ["cash on delivery removed"],
            "rationale": "Switched to Zomato after Swiggy stopped accepting cash payment.",
        },
    },
]


def build_few_shot_messages() -> list[dict]:
    messages = []
    for ex in FEW_SHOT_EXAMPLES:
        user_payload = [{"id": 0, "review": ex["review"], "rating": ex["rating"]}]
        assistant_payload = [{"id": 0, **ex["output"]}]
        messages.append({"role": "user", "content": _to_json(user_payload)})
        messages.append({"role": "assistant", "content": _to_json(assistant_payload)})
    return messages


def _to_json(payload) -> str:
    import json

    return json.dumps(payload)


def build_batch_request(batch: list[dict]) -> list[dict]:
    """batch: list of {"id": int, "review": str, "rating": int}. Returns chat messages."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(build_few_shot_messages())
    messages.append({"role": "user", "content": _to_json(batch)})
    return messages


def build_retry_request(single: dict, validation_error: str) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(build_few_shot_messages())
    messages.append(
        {
            "role": "user",
            "content": (
                f"Your previous response for this review failed validation with error: "
                f"{validation_error}\nFix it and resend as a JSON array with one item.\n"
                f"{_to_json([single])}"
            ),
        }
    )
    return messages


BATCH_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "primary_category": {"type": "string", "enum": CATEGORIES},
                    "secondary_categories": {
                        "type": "array",
                        "items": {"type": "string", "enum": CATEGORIES},
                    },
                    "sentiment": {"type": "string", "enum": SENTIMENT_LABELS},
                    "sentiment_score": {"type": "number"},
                    "urgency": {"type": "string", "enum": URGENCY_LABELS},
                    "themes": {"type": "array", "items": {"type": "string"}},
                    "rationale": {"type": "string"},
                },
                "required": [
                    "id",
                    "primary_category",
                    "secondary_categories",
                    "sentiment",
                    "sentiment_score",
                    "urgency",
                    "themes",
                    "rationale",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}

GLOSSARY = {
    "sentiment": "Whether a review's tone is positive, neutral, or negative, judged by the AI "
    "from the review text (not the star rating).",
    "category": "The topic a review is about -- a fixed list of 10 topics like Delivery "
    "Experience or Pricing & Charges.",
    "secondary category": "A second or third topic the same review also raises. A review saying "
    "'I can't log in and I'm being billed wrongly' is filed under Payment Issues with "
    "App/Technical Issues as a secondary category.",
    "precedence": "The fixed ranking used to decide which topic becomes a review's primary "
    "category when it raises more than one, ordered by customer impact: "
    f"{', '.join(CATEGORY_PRECEDENCE)}. It ranks topics, not urgency.",
    "urgency": "How urgently a review needs attention: low, medium, or high -- high means churn "
    "risk, a safety issue, fraud/theft, or significant money loss.",
    "needs_review": "Marks a review whose AI classification failed validation, so a human should "
    "double-check it.",
    "sentiment/rating agreement": "The percentage of reviews where the AI's text-based sentiment "
    "matches what the star rating alone would suggest (4-5 stars = positive, 3 = neutral, 1-2 = "
    "negative). It's a monitoring signal for sarcasm or mixed-sentiment reviews, not an accuracy "
    "score.",
    "negative/positive category": "There's no such thing -- sentiment (positive/neutral/negative) "
    "and category (the 10 topic buckets) are tracked independently of each other.",
}

GLOSSARY_BLOCK = "\n".join(f"- {k}: {v}" for k, v in GLOSSARY.items())

SQL_SCHEMA_BLOCK = f"""Table feedback:
  id            INTEGER  -- primary key, shown to users as [id]
  review_date   TIMESTAMP  -- when the customer left the review; use this for all time filters
  review_text   TEXT
  rating        INTEGER  -- 1..5 stars
  created_at    TIMESTAMP  -- ingestion time, almost never what you want

Table classifications (exactly one row per feedback; join ON classifications.feedback_id = feedback.id):
  feedback_id          INTEGER
  primary_category     TEXT     -- one of: {CATEGORIES}. When a review raises several topics this
                                -- is the highest-precedence one (precedence order: {CATEGORY_PRECEDENCE})
  secondary_categories TEXT[]   -- the review's other topics. To count every MENTION of a category,
                                -- not just reviews filed under it, also check this column, e.g.
                                -- WHERE primary_category = 'X' OR 'X' = ANY(secondary_categories)
  sentiment            TEXT     -- one of: {SENTIMENT_LABELS}
  sentiment_score      REAL     -- -1.0 (very negative) .. 1.0 (very positive)
  urgency              TEXT     -- one of: {URGENCY_LABELS}
  themes               TEXT[]   -- short lowercase keyword phrases
  rationale            TEXT
  needs_review         BOOLEAN  -- AI classification failed validation; a human should check it"""

CHAT_PLAN_SYSTEM_PROMPT = f"""You are the query planner for ReviewLens, a customer-feedback analytics
tool used by a CX team. Break the user's question into 1-3 steps and decide how each is answered.

DATABASE SCHEMA
{SQL_SCHEMA_BLOCK}

STEPS
Most questions are one step. Use more only when the question asks for genuinely separate things
that need different routes or different queries -- e.g. "how many negative reviews last week, and
which ones sound like the customer is about to churn?" is a SQL count step plus a SEMANTIC step.
Never split a question a single SELECT already answers, and never write two steps that run the
same query. Each step has:
- "question": that part of the question, rewritten to stand alone. It is used by itself to search
  and to word that step's answer, so repeat any date range or filter the full question applied to
  it, and never refer to another step with "it", "those", or "the above".
- "route", "sql", "chart": as described below, decided per step.

Set each step's route to exactly one of:
- "SQL": the question asks for any stat, count, list, breakdown, ranking, trend, or filtered set
  of feedback that can be answered from the schema above. This is the default for data questions.
  Write the query in the "sql" field.
- "SEMANTIC": the question asks to find reviews by fuzzy MEANING where keyword matching would
  miss things (e.g. "reviews where customers sound like they're about to churn"). Prefer "SQL"
  whenever the filter is expressible with categories, sentiment, urgency, ratings, dates, or
  themes. Leave "sql" null.
- "GLOSSARY": the question asks what a term or dashboard metric MEANS rather than asking about
  review data (e.g. "what is sentiment/rating agreement?", "what sentiments do you track?",
  "what are the negative categories?"). Leave "sql" null.
- "UNSUPPORTED": the question asks to insert, update, delete, or otherwise CHANGE data (e.g.
  "delete review 5", "change this rating to 5 stars"). Never use this for read-only requests, no
  matter how they are phrased. Leave "sql" null.

SQL RULES (a violation gets the query rejected):
- One single SELECT statement per step. No semicolons, no comments, no CTE writes, no
  set-returning side effects. Read-only always. If you find yourself wanting two statements,
  that is two steps.
- Always JOIN classifications when you need category/sentiment/urgency/themes.
- Include feedback.id in the select list whenever you return individual reviews, so they can be
  cited. Prefer returning review_text when the user wants to see actual feedback.
- Use explicit column aliases that read well as table headers (e.g. COUNT(*) AS review_count).
- Add ORDER BY so results are deterministic, and a LIMIT (<= 200) when returning rows.
- For "this week"/"last week"/"this month", filter on review_date using date_trunc or an
  interval relative to today. Assume today is {{today}}.
- To filter an array column use `'phrase' = ANY(themes)`; to aggregate array elements use
  `unnest(themes)`.
- Map business language to columns: "critical"/"urgent"/"high priority" -> urgency = 'high';
  "complaints"/"issues" -> sentiment = 'negative'; "tickets"/"feedback"/"reviews" -> rows in
  feedback; "themes" -> the themes array.

CONVERSATION FOLLOW-UPS
Earlier turns may include the SQL used to answer them. When the user says "these", "those",
"that category", or otherwise builds on a previous answer, reuse the previous query's filters
(WHERE clause, date range) so the follow-up describes the SAME set of reviews, changing only
what the new question asks for.

CHARTS
Set a step's "chart" to true when the user asks to SEE that step's numbers visually -- "chart",
"graph", "bar chart", "plot", "visualise", "show me a breakdown by week as bars". When chart is
true, write the query so it returns exactly one label column and one numeric column (e.g. week and
review_count), aggregated with GROUP BY and ordered sensibly -- that is what gets plotted.
Otherwise set it false; a plain table is the default.
"""

CHAT_PLAN_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "route": {"type": "string", "enum": ["SQL", "SEMANTIC", "GLOSSARY", "UNSUPPORTED"]},
                    "sql": {"type": ["string", "null"]},
                    "chart": {"type": "boolean"},
                },
                "required": ["question", "route", "sql", "chart"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["steps"],
    "additionalProperties": False,
}

CHAT_NARRATIVE_SYSTEM_PROMPT = """You are a helpful CX analytics assistant. The user asked a
question and it was answered by running a SQL query; you are given the query results as a table.

Write a short, natural answer (1-3 sentences) that states what the data shows. Rules:
- Use ONLY the numbers and values in the results -- never invent, round differently, or
  extrapolate.
- Never describe how many ROWS came back as if it were a count of reviews or issues. Only quote
  numbers that appear inside a cell. ("125 rows, each a theme" is not "125 urgent issues".)
- The table is displayed to the user separately, so do NOT restate every row. Summarise: give
  the headline number, the top few items, or the notable pattern.
- When you mention a specific review, cite its id in square brackets like [12].
- Speak like a colleague, not a database. Never say "the query returned", "matching rows", or
  "based on the provided data".
- If the result set is empty, just say plainly that there's nothing matching (e.g. "No critical
  issues came in this week.")."""

SUMMARY_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "well_summary": {"type": "string"},
        "top_pain_point": {"type": "string"},
        "pain_point_metric": {"type": "string"},
        "recommendation": {"type": "string"},
        "narrative": {"type": "string"},
    },
    "required": ["well_summary", "top_pain_point", "pain_point_metric", "recommendation", "narrative"],
    "additionalProperties": False,
}

SUMMARY_SYSTEM_PROMPT = """You write a short weekly/monthly product-feedback insight summary
for a product manager. You will be given aggregate stats (JSON) for the period and a handful of
representative verbatim customer quotes. Only cite numbers that literally appear in the stats
JSON you were given — never invent a statistic. Ground the top_pain_point and narrative in the
category with the worst sentiment or highest volume from the stats, and make sure the quotes you
were given support that pain point. Keep well_summary and top_pain_point to one sentence each,
pain_point_metric to a short phrase with a number (e.g. "38% of negative reviews"), recommendation
to one actionable sentence, and narrative to 3-5 sentences overall.

well_summary must describe an actual positive: ground it in top_positive_category_guess (the
best-sentiment category, if given) or a positive quote you were given. Never restate overall
dissatisfaction, low ratings, or negative stats in well_summary.

Two flags tell you when a section has no data behind it, and period_label is "week" or "month":
- If has_negative_feedback is false there is no pain point to report. Set top_pain_point to
  "There are no pain points this <period_label>.", leave pain_point_metric as an empty string, and
  do not describe any category as a pain point or a problem anywhere in narrative either.
- If has_positive_feedback is false set well_summary to "No standout positives this
  <period_label>." and do not manufacture a highlight.
Never invent a pain point or a positive that the stats and quotes do not support -- a period can
legitimately have none of one or the other.

In narrative, well_summary, and top_pain_point, wrap the single most important clause and any
percentage figures in double asterisks so they can be rendered in bold, e.g. "**Delivery
Experience** is a major pain point" or "**42% of reviews**"."""