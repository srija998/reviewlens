"""Re-classify every stored review through the current prompt, taxonomy, and precedence rules.

Use this after changing classification logic -- taxonomy, precedence, prompts, or the model.
pipeline.py re-reads the CSV, so it only covers the originally ingested rows and skips anything
submitted through the UI since. This reads the feedback table, so it covers every review.

Only the classifications row is replaced. Reviews and embeddings are untouched: the text has not
changed, so the existing vectors are still valid.

    python reclassify.py
"""
import db
from pipeline import BATCH_SIZE, MODEL_USED, classify_batch


def run() -> None:
    with db.get_conn() as conn:
        rows = conn.execute("SELECT id, review_text, rating FROM feedback ORDER BY id").fetchall()
        print(f"re-classifying {len(rows)} reviews in batches of {BATCH_SIZE}")

        for start in range(0, len(rows), BATCH_SIZE):
            chunk = rows[start : start + BATCH_SIZE]
            batch = [{"id": fid, "review": text, "rating": rating} for fid, text, rating in chunk]
            results = classify_batch(batch)

            for fid, _, _ in chunk:
                classification, needs_review = results[fid]
                db.upsert_classification(conn, fid, classification, MODEL_USED, needs_review)

            print(f"  {min(start + BATCH_SIZE, len(rows))}/{len(rows)}")

    print("done -- cached period summaries are now stale, regenerate them with force=true")


if __name__ == "__main__":
    run()
