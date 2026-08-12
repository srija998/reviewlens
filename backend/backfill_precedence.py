"""One-off: re-rank already-stored classifications under CATEGORY_PRECEDENCE.

Rows classified before precedence existed had their primary chosen by the LLM's own sense of
which topic dominated, so a review raising Payment Issues + App/Technical Issues could be filed
under either one. This re-applies the precedence rule to what is already in the database.

It only reorders categories that the LLM already assigned -- no model calls, no new categories,
sentiment/urgency/themes untouched. Safe to re-run; a second run reports 0 changes.

    python backfill_precedence.py --dry-run   # report what would change
    python backfill_precedence.py             # apply
"""
import argparse
from collections import Counter

import db
from taxonomy import apply_precedence


def fetch_rows(conn):
    return conn.execute(
        "SELECT feedback_id, primary_category, secondary_categories FROM classifications"
    ).fetchall()


def run(dry_run: bool) -> None:
    flips: Counter = Counter()
    changed = 0

    with db.get_conn() as conn:
        rows = fetch_rows(conn)
        for feedback_id, primary, secondaries in rows:
            new_primary, new_secondaries = apply_precedence(primary, list(secondaries or []))
            if new_primary == primary and new_secondaries == list(secondaries or []):
                continue

            changed += 1
            if new_primary != primary:
                flips[f"{primary} -> {new_primary}"] += 1

            if not dry_run:
                conn.execute(
                    "UPDATE classifications SET primary_category = %s, secondary_categories = %s "
                    "WHERE feedback_id = %s",
                    (new_primary, new_secondaries, feedback_id),
                )

    verb = "would change" if dry_run else "changed"
    print(f"{changed}/{len(rows)} classifications {verb}")
    for flip, count in flips.most_common():
        print(f"  {count:>5}  {flip}")
    if dry_run and changed:
        print("\nRe-run without --dry-run to apply.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="report changes without writing")
    run(parser.parse_args().dry_run)
