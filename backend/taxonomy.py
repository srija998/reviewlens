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
    "Pricing & Charges": "Delivery fee, packing fee, surge pricing, prices higher than the restaurant's own menu.",
    "Food/Order Quality": "Wrong items, missing items, spillage, quantity, taste, packaging damage.",
    "App/Technical Issues": "Bugs, crashes, login/OTP problems, location detection issues, UI complaints.",
    "Customer Support & Refunds": "Complaint handling, refund denial or delay, being given a coupon instead of a refund.",
    "Offers & Discounts": "Coupon availability, Swiggy One / super saver plan value, offer percentage.",
    "Payment Issues": "Payment gateway failures, cash-on-delivery unavailable, payment stuck/declined.",
    "Competitor Comparison": "Explicit comparison to Zomato, Zepto, Rapido, or other delivery apps.",
    "General Praise / Positive Experience": "Overall satisfaction with no specific complaint.",
    "Other": "Doesn't fit any category above.",
}

SENTIMENT_LABELS = ["positive", "neutral", "negative"]
URGENCY_LABELS = ["low", "medium", "high"]
