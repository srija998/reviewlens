"""Fixed feedback categorisation taxonomy shared by prompts, models, and aggregation."""

CATEGORIES = [
    "Delivery Experience",
    "Pricing & Charges",
    "Food/Order Quality",
    "App/Technical Issues",
    "Customer Support & Refunds",
    "Offers & Discounts",
    "Payment Issues",
    "Competitor Comparison",
    "General Praise / Positive Experience",
    "Other",
]

CATEGORY_DESCRIPTIONS = {
    "Delivery Experience": "Delivery time, live tracking, delivery executive behaviour/rudeness/theft.",
    "Pricing & Charges": "The AMOUNT charged is unfair or unclear but is the amount that was "
    "agreed: delivery fee, packing fee, surge pricing, prices higher than the restaurant's own menu.",
    "Food/Order Quality": "Wrong items, missing items, spillage, quantity, taste, packaging damage.",
    "App/Technical Issues": "Bugs, crashes, login/OTP problems, location detection issues, UI complaints.",
    "Customer Support & Refunds": "Complaint handling, refund denial or delay, being given a coupon instead of a refund.",
    "Offers & Discounts": "Coupon availability, Swiggy One / super saver plan value, offer percentage.",
    "Payment Issues": "Money moved WRONGLY or not at all: payment gateway failures, payment "
    "stuck/declined, cash-on-delivery unavailable, and any billing error -- charged the wrong "
    "amount, double-charged, charged for a cancelled order, money debited without the order "
    "being placed. Unqualified mentions of a 'billing issue' or 'billing problem' belong here.",
    "Competitor Comparison": "Explicit comparison to Zomato, Zepto, Rapido, or other delivery apps.",
    "General Praise / Positive Experience": "Overall satisfaction with no specific complaint.",
    "Other": "Doesn't fit any category above.",
}

SENTIMENT_LABELS = ["positive", "neutral", "negative"]
URGENCY_LABELS = ["low", "medium", "high"]

# Ordered highest-impact-first from the CUSTOMER's perspective. When one review raises several
# topics ("I can't log in and I was double-charged"), the topic highest on this list becomes the
# primary_category and the rest become secondary_categories -- so the same pair of topics always
# resolves the same way instead of depending on which one the reviewer happened to mention first.
#
# Rationale for the order: money already at stake > the order never arriving safely > being
# denied recourse > being blocked from ordering at all > a single bad order > cost and value
# grievances > commentary that isn't a problem to fix.
#
# This ranks TOPICS, not severity. How badly a specific review needs attention stays in the
# `urgency` field -- a rude driver and a stolen order are both Delivery Experience, and urgency
# is what separates them. Reorder this list to change the policy; nothing else needs to change.
CATEGORY_PRECEDENCE = [
    "Payment Issues",
    "Delivery Experience",
    "Customer Support & Refunds",
    "App/Technical Issues",
    "Food/Order Quality",
    "Pricing & Charges",
    "Offers & Discounts",
    "Competitor Comparison",
    "General Praise / Positive Experience",
    "Other",
]

assert set(CATEGORY_PRECEDENCE) == set(CATEGORIES), (
    "CATEGORY_PRECEDENCE must rank every category in CATEGORIES exactly once"
)

PRECEDENCE_RANK = {category: i for i, category in enumerate(CATEGORY_PRECEDENCE)}


def apply_precedence(primary: str, secondaries: list[str]) -> tuple[str, list[str]]:
    """Re-rank one review's categories by CATEGORY_PRECEDENCE.

    Takes whatever the LLM assigned, dedupes it, and returns (primary, secondaries) with the
    highest-precedence category promoted to primary and the rest kept in precedence order.
    Deterministic, so it can be re-run over already-stored rows without calling the model.
    """
    ordered: list[str] = []
    for category in [primary, *secondaries]:
        if category not in ordered:
            ordered.append(category)
    ordered.sort(key=lambda c: PRECEDENCE_RANK.get(c, len(CATEGORY_PRECEDENCE)))
    return ordered[0], ordered[1:]
