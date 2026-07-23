# Accuracy & Reliability

This document separates two different signals that are easy to conflate:

1. **Accuracy** — LLM classification vs. real hand-labeled ground truth. This is the actual
   quality measurement.
2. **Divergence** — LLM sentiment vs. star-rating-derived sentiment, on the *full* dataset. This
   is a monitoring signal that surfaces sarcasm and mixed-sentiment reviews, **not** an accuracy
   measure (rows that fall back to rating-derived sentiment after failed validation would
   trivially "agree" with the rating and inflate this number, so `needs_review=true` rows are
   excluded from it).

## 1. Accuracy — hand-labeled 30-row stratified sample

`backend/tests/labeled_sample.csv` hand-labels 6 reviews from each star rating (1-5, 30 rows
total, stratified because the cleaned 150-row dataset happens to have exactly 30 rows per
rating) with a ground-truth `primary_category` and `sentiment`, judged from the review text.

Run:
```
cd backend
python pipeline.py            # ingest + classify the full dataset (needs OPENAI_API_KEY)
python tests/test_accuracy.py # or: pytest tests/test_accuracy.py
```

**Results:** _run the commands above after adding your OpenAI key to `.env` — the script joins
the labeled sample against the stored classifications and prints `category_accuracy`,
`sentiment_accuracy`, `sentiment_macro_f1`, and the list of mismatched rows. Paste that output
here._

```
n=<pending>
category_accuracy=<pending>
sentiment_accuracy=<pending>
sentiment_macro_f1=<pending>
```

## 2. Divergence — LLM sentiment vs. rating-derived sentiment (full 150 rows)

`GET /aggregates` returns `sentiment_rating_divergence: {agreement_rate, n, divergent_ids}`
(see `backend/aggregator.py::sentiment_rating_divergence`). A low agreement rate is *not* a sign
of a bad classifier — it's expected here, because this dataset contains reviews where the star
rating contradicts the text, e.g.:

- `"Your app is sooooooooo bad I heat it but food is nice"` — rated **5 stars**, but the text
  reads negative about the app. The classifier is expected to follow the text (see the matching
  few-shot example in `backend/prompts.py`) and therefore *diverge* from the rating — that's the
  classifier working correctly, not failing.
- `"I have done payment with paytm and order didn't came... very good service swiggy very
  good."` — rated **1 star** with a sarcastic "very good" — another expected divergence case.

## 3. Known failure modes

- **Sarcasm** ("...very good service...", said negatively) — the model can be fooled by
  surface-positive wording; the rationale field is used in the demo to show the reasoning so
  misclassifications are auditable, not silent.
- **Mixed-sentiment reviews** where one aspect is praised and another criticized in the same
  review (e.g. praising food while criticizing the app) — handled via `secondary_categories` and
  a single net `sentiment`, which necessarily loses some nuance for genuinely 50/50 reviews.
- **Rating/text contradiction** — see the divergence metric above; the pipeline always trusts the
  text over the star rating by design.
- **Code-switched / broken-English phrasing** ("Swing app issue thir ,it only selected incorrect
  address...") — short, ungrammatical, or phonetically-spelled reviews are harder to classify
  confidently; these are exactly the kind of row most likely to trip validation and hit the
  rating-derived fallback (`needs_review=true`).
- **Validation fallback rate** — check `SELECT count(*) FROM classifications WHERE needs_review;`
  after ingestion. A non-zero-but-small count is expected and is the reliability mechanism
  (see `backend/pipeline.py`) working as designed, not a bug.
