"""Clean the raw feedback CSV: dedupe, strip junk, validate, write processed CSV."""
import html
import re
from pathlib import Path

import pandas as pd

RAW_PATH = Path(__file__).parent / "raw" / "swiggy_sample_150.csv"
PROCESSED_PATH = Path(__file__).parent / "processed" / "feedback_clean.csv"

WHITESPACE_RE = re.compile(r"\s+")


def clean_text(text: str) -> str:
    text = html.unescape(text)
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text


def reshape(raw_path: Path = RAW_PATH, processed_path: Path = PROCESSED_PATH) -> pd.DataFrame:
    df = pd.read_csv(raw_path)

    df["review_description"] = df["review_description"].astype(str).map(clean_text)
    df["review_date"] = pd.to_datetime(df["review_date"], errors="coerce")
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")

    before = len(df)
    df = df[df["review_description"].str.len() > 0]
    df = df[df["review_date"].notna()]
    df = df[df["rating"].between(1, 5)]
    df["rating"] = df["rating"].astype(int)
    df = df.drop_duplicates(subset=["review_date", "review_description"])
    df = df.sort_values("review_date").reset_index(drop=True)
    dropped = before - len(df)

    processed_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(processed_path, index=False)
    print(f"reshape_data: {before} rows in, {len(df)} rows out, {dropped} dropped -> {processed_path}")
    return df


if __name__ == "__main__":
    reshape()
