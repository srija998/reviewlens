# PulseAi

AI system that ingests customer feedback (150 real Swiggy app reviews), auto-categorises it into
a fixed taxonomy, scores sentiment, surfaces recurring themes, and generates an AI narrative
insight summary — plus a chatbot that answers questions over the feedback. Built for the PulseAI
mentorship mission.

## Architecture

```
data/reshape_data.py   clean the raw CSV (dedupe, strip, validate) -> data/processed/
backend/pipeline.py    batches reviews to OpenAI (structured JSON, few-shot), validates with
                        pydantic, retries on failure, falls back to rating-derived sentiment
backend/db.py           PostgreSQL + pgvector: feedback, classifications, embeddings, summaries
backend/aggregator.py   weekly/monthly grouping, sentiment %, category counts, theme
                        canonicalization (embedding-cluster near-duplicate theme phrases)
backend/summary.py      AI narrative summary (structured JSON) per period, cached in DB
backend/chatbot.py      routes a question to a fixed set of aggregate query templates
                        (STRUCTURED) or pgvector semantic search + grounded LLM answer (SEMANTIC)
backend/main.py         FastAPI routes wiring all of the above
frontend/               React + Vite + Chart.js dashboard consuming the API
```

See `ACCURACY.md` for the accuracy methodology and results, and the design plan for the full
rationale behind these choices.

## One data-driven design decision

The current 150-row dataset is concentrated entirely within July 2026, with 12-46 reviews per
ISO week -- enough volume for either granularity to produce a meaningful narrative. Both weekly
*grouping* and **monthly** buckets are implemented, and both `period_type=week` and
`period_type=month` are supported by every aggregate/summary endpoint; the dashboard currently
defaults to monthly. (This dataset previously spanned 2018-2023 with as few as 4 reviews in a
given week, which is why monthly was originally chosen as the default -- that reasoning no longer
applies to the current data, but the code path still supports both.)

## Setup

### 1. Backend

```
cd backend
python3 -m venv ../.venv && source ../.venv/bin/activate   # already created for you if you're
                                                              continuing this session
pip install -r requirements.txt
```

Copy `.env.example` to `.env` (at the repo root) and fill in:
- `OPENAI_API_KEY` — required for classification, summaries, and the chatbot
- `DATABASE_URL` — defaults to `postgresql://localhost:5432/pulseai`; adjust the user if
  your local Postgres role isn't your OS username

Create the database and schema (pgvector extension is created automatically):
```
createdb pulseai
python db.py
```

### 2. Data + ingestion

```
python ../data/reshape_data.py     # from backend/, or run directly: python data/reshape_data.py
python pipeline.py                 # classifies all 150 rows via OpenAI and stores everything
```

### 3. Run the API

```
uvicorn main:app --reload --port 8000
```

Routes: `GET /health`, `POST /feedback`, `GET /feedback`, `GET /feedback/{id}`,
`GET /aggregates?period=week|month`, `GET /summary?period_start=...&period_type=month`,
`POST /chat`.

### 4. Accuracy tests

```
python tests/test_accuracy.py     # prints a report
pytest tests/test_accuracy.py     # or run as a real test with pass/fail thresholds
```

Paste the results into `ACCURACY.md`.

### 5. Frontend

```
cd frontend
npm install
npm run dev
```

Opens on `http://localhost:5173`, talking to the API on `http://localhost:8000` by default
(override with `VITE_API_URL` in a `frontend/.env`).

## Tech stack

Python, FastAPI, pydantic (validates LLM JSON, triggers retries) · PostgreSQL + pgvector ·
OpenAI GPT (classification/sentiment/urgency/theme extraction, narrative summary) ·
Sentence-Transformers (local embeddings for the chatbot's semantic search) · pandas (cleaning,
aggregation) · React + Vite + Chart.js · python-dotenv.
