"""All classification/router/summary prompts and few-shot examples, in one place."""
from taxonomy import CATEGORIES, CATEGORY_DESCRIPTIONS, SENTIMENT_LABELS, URGENCY_LABELS

TAXONOMY_BLOCK = "\n".join(f"- {c}: {CATEGORY_DESCRIPTIONS[c]}" for c in CATEGORIES)

SYSTEM_PROMPT = f"""You are a feedback classification engine for a food-delivery app.
Classify each review into this fixed taxonomy (use the exact category strings):

{TAXONOMY_BLOCK}

For each review, output:
- primary_category: the single best-fitting category above
- secondary_categories: 0-2 additional categories that also clearly apply (empty list if none)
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
            "primary_category": "General Praise / Positive Experience",
            "secondary_categories": ["Delivery Experience"],
            "sentiment": "positive",
            "sentiment_score": 0.9,
            "urgency": "low",
            "themes": ["on-time delivery", "polite delivery staff"],
            "rationale": "Unqualified praise for punctuality and delivery staff behaviour.",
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
            "primary_category": "App/Technical Issues",
            "secondary_categories": ["Payment Issues"],
            "sentiment": "negative",
            "sentiment_score": -0.6,
            "urgency": "medium",
            "themes": ["app crash", "payment page broken"],
            "rationale": "App crashes specifically at the payment step, blocking checkout.",
        },
    },
    {
        "review": "I wish I could give minus.. I placed the order at 8 pm, I was literally starving when I placed the order...and the rider updated the order delivered at 9.12 pm. Despite clear location and address mentioned by me...no action was taken by swiggy. I called on customer care, she told that the delivery boy updated the delivered by mistake but no refund can be issued by her. Pathetic service",
        "rating": 1,
        "output": {
            "primary_category": "Customer Support & Refunds",
            "secondary_categories": ["Delivery Experience"],
            "sentiment": "negative",
            "sentiment_score": -0.9,
            "urgency": "high",
            "themes": ["falsely marked delivered", "refund denied"],
            "rationale": "Order falsely marked delivered and support refused a refund or resolution.",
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

STRUCTURED_INTENTS = ["count", "top_category", "top_theme", "sentiment_breakdown", "sentiment_labels", "trend"]

GLOSSARY = {
    "sentiment": "Whether a review's tone is positive, neutral, or negative, judged by the AI "
    "from the review text (not the star rating).",
    "category": "The topic a review is about -- a fixed list of 10 topics like Delivery "
    "Experience or Pricing & Charges.",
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

CHAT_ROUTER_SYSTEM_PROMPT = f"""You route a user's question about customer feedback data to one
of three handlers.

Categories available for filtering: {CATEGORIES}
Sentiment values available for filtering: {SENTIMENT_LABELS}

Return JSON with:
- route: "STRUCTURED" if the question asks for a count, trend, aggregate, top category/theme,
  or comparison over time. "SEMANTIC" if it asks to find, show, list, or explain individual
  reviews -- with or without a topic (e.g. both "reviews about slow delivery" and "show me
  feedback from June 30" are SEMANTIC). "UNSUPPORTED" only if it asks to insert, update, delete,
  edit, or otherwise write/change feedback data (e.g. "delete review 5", "change this rating to
  5 stars", "add a new feedback entry") -- never for requests that just view, list, or search
  existing feedback, no matter what filters they mention.
- intent: only meaningful when route is "STRUCTURED" -- one of {STRUCTURED_INTENTS}
  ("count" = how many reviews matching filters, "top_category" = which category has the most
  reviews, "top_theme" = which themes are most common, "sentiment_breakdown" = % positive/
  neutral/negative among matching reviews, "sentiment_labels" = the question asks what a system
  concept/term/metric means -- sentiment values, categories, urgency levels, needs_review, or a
  dashboard metric like "sentiment/rating agreement" -- rather than asking about actual review
  data (a question about how this system or dashboard works, not about the reviews themselves,
  e.g. "what sentiments do you track?", "what is sentiment/rating agreement?", "what are the
  negative categories?"). "trend" = how a metric changed over
  time). Use "count" as the intent placeholder when route is "SEMANTIC" or "UNSUPPORTED".
- category: one of the categories above if the question is scoped to one, else null
- sentiment: one of the sentiment values above if the question is scoped to one (e.g. "negative
  feedback"), else null
- date_from / date_to: ISO dates if the question mentions a time scope (e.g. "this month",
  "last week"), else null. Assume "today" is {{today}}.
- refers_to_previous: true if this question refers back to specific feedback items already
  discussed earlier in this conversation (e.g. "these", "those", "that one", "the second one",
  "in these feedbacks") rather than describing new search/filter criteria of its own. When the
  conversation history shows this is that kind of follow-up, set this true and route as
  "SEMANTIC" -- never "UNSUPPORTED". False when there is no such history or the question stands
  on its own.
"""

CHAT_ROUTER_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "route": {"type": "string", "enum": ["STRUCTURED", "SEMANTIC", "UNSUPPORTED"]},
        "intent": {"type": "string", "enum": STRUCTURED_INTENTS},
        "category": {"type": ["string", "null"], "enum": CATEGORIES + [None]},
        "sentiment": {"type": ["string", "null"], "enum": SENTIMENT_LABELS + [None]},
        "date_from": {"type": ["string", "null"]},
        "date_to": {"type": ["string", "null"]},
        "refers_to_previous": {"type": "boolean"},
    },
    "required": ["route", "intent", "category", "sentiment", "date_from", "date_to", "refers_to_previous"],
    "additionalProperties": False,
}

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
dissatisfaction, low ratings, or negative stats in well_summary. If nothing positive stands out,
give a neutral factual highlight instead (e.g. review volume) rather than a negative one.

In narrative, well_summary, and top_pain_point, wrap the single most important clause and any
percentage figures in double asterisks so they can be rendered in bold, e.g. "**Delivery
Experience** is a major pain point" or "**42% of reviews**"."""