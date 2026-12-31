# ReviewLens

**AI-powered customer feedback intelligence for CX teams.**

Turns unstructured app reviews into categorised, sentiment-scored, theme-clustered insights — and lets a CX team query the whole dataset in plain English.

![Python](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%20+%20pgvector-4169E1?logo=postgresql&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991?logo=openai&logoColor=white)

## Project Overview

ReviewLens is a full-stack feedback analytics platform built on a dataset of **150 real Swiggy app reviews**. Each review passes through an LLM pipeline that assigns a category, sentiment, urgency, and recurring themes, stores a vector embedding beside it, and exposes the result through an analytics dashboard.

The app has two faces: a **Customer view** for submitting a review (classified in real time), and a **CX Team view** with drill-down analytics, AI-written weekly reports, and a natural-language assistant that writes and runs its own read-only SQL.

## Problem Statement

A delivery app receives thousands of free-text reviews a month. Recurring pain points stay invisible until they surface as churn, because of three problems:

| Problem | Consequence |
|---|---|
| Reviews are unstructured free text | No way to count, filter, group, or trend them |
| Star ratings are unreliable | A 5-star review can say *"your app is sooooooooo bad"* — the rating hides the complaint |
| Answering a question means manual reading | *"How many refund complaints this week?"* takes hours, not seconds |

## Solution

1. **Structured extraction** — one LLM call per batch assigns a category from a fixed 10-item taxonomy, a sentiment label with a numeric score, an urgency level, and theme phrases (the prompt asks for 2–5). Sentiment is judged from the **review text, not the star rating**, so sarcasm and mis-taps are caught.
2. **A semantic layer** — every review is embedded into a 384-dimension vector in pgvector, enabling meaning-based search that keyword filters cannot express.
3. **Natural-language querying** — Ask AI routes each question, generates a PostgreSQL `SELECT`, runs it behind two independent read-only guardrails, and narrates the result with a table and optional chart.

## Key Features

| Feature | What it does |
|---|---|
| **Batch classification** | 8 reviews per LLM call with JSON-schema output, Pydantic validation, retries, and a safe fallback |
| **Sentiment/rating divergence** | Reports where AI text-sentiment disagrees with the star rating — a monitoring signal for sarcasm |
| **Theme canonicalisation** | Clusters near-duplicate phrases by embedding similarity so `"refund denied"` and `"refund not given"` aggregate together |
| **Weekly / monthly AI reports** | What went well, top pain point with a metric, and one actionable recommendation |
| **Ask AI (text-to-SQL)** | Answers data questions by writing and executing its own read-only SQL |
| **Semantic search** | pgvector cosine search for fuzzy questions like *"customers who sound about to churn"* |
| **Drill-down dashboard** | Filter analytics by day, week, month, year, or a custom date range; charts auto-generate in the chat when a result is chartable |
| **Reliability flagging** | Failed classifications are stored with `needs_review = true` and highlighted in the UI |

## System Architecture

```mermaid
flowchart LR
    subgraph Client["Frontend — React 19 + Vite"]
        UI["Role Select · Submit Feedback<br/>Dashboard · Weekly Reports · Ask AI"]
    end
    subgraph API["Backend — FastAPI"]
        MAIN["main.py — REST routes"]
        PIPE["pipeline.py — classify + store"]
        AGG["aggregator.py — stats + themes"]
        SUM["summary.py — AI reports"]
        CHAT["chatbot.py — query router"]
        SQLA["sql_agent.py — SQL guardrails"]
    end
    OAI["OpenAI gpt-4o-mini"]
    ST["Sentence-Transformers<br/>all-MiniLM-L6-v2 (local)"]
    TBL[("PostgreSQL + pgvector<br/>feedback · classifications<br/>embeddings · weekly_summaries")]

    UI -->|HTTP / JSON| MAIN
    MAIN --> PIPE & AGG & SUM & CHAT
    CHAT --> SQLA
    PIPE & SUM & CHAT --> OAI
    PIPE & AGG & CHAT --> ST
    PIPE & AGG & SUM --> TBL
    SQLA -->|read-only connection| TBL
```

The frontend holds no business logic — it calls REST endpoints and renders. The backend splits a thin routing layer (`main.py`) from independent domain modules, so classification, aggregation, summarisation, and chat each run and test on their own. Every prompt lives in one file (`prompts.py`) rather than scattered across the modules that use them.

## Tech Stack

| Layer | Technology | Why this choice |
|---|---|---|
| API | **FastAPI** + **Pydantic v2** | One schema validates both API payloads and LLM output. A custom `model_validator` catches contradictions a JSON schema cannot, e.g. `sentiment="negative"` with a positive score. Auto-generated docs at `/docs` |
| Database | **PostgreSQL** | Relational integrity matters: one classification per review, cascading deletes, and `TEXT[]` array columns for themes without a join table |
| Vector search | **pgvector** | Embeddings live in the *same* database as relational data, so semantic search can filter by category and date in one query — no separate vector DB to sync |
| Classification | **OpenAI gpt-4o-mini** | Strict JSON-schema structured output makes malformed responses nearly impossible; cheap enough to batch, capable enough for sarcasm |
| Embeddings | **Sentence-Transformers** (`all-MiniLM-L6-v2`) | Runs **locally** — no API cost or latency for the thousands of embedding calls theme clustering needs. 384 dims balances size and quality |
| Aggregation | **pandas** | Period grouping, value counts, and deltas in a few lines instead of complex SQL window functions |
| Frontend | **React 19 + Vite** · **Chart.js** | Component-per-widget dashboard with fast HMR; lightweight declarative charts |

## Project Structure

```
reviewlens/
├── backend/
│   ├── main.py          # FastAPI app: 7 routes, CORS, response mapping
│   ├── models.py        # Pydantic schemas; taxonomy.py — the fixed 10 categories
│   ├── prompts.py       # Every prompt, few-shot example, JSON schema, glossary
│   ├── pipeline.py      # Batch classify → validate → retry → fallback → store
│   ├── embeddings.py    # Local Sentence-Transformers wrapper; vector_store.py — pgvector I/O
│   ├── db.py            # Schema DDL, connections (incl. read-only), SQL helpers
│   ├── aggregator.py    # Period stats, theme clustering, divergence metric
│   ├── summary.py       # AI weekly/monthly insight report + caching
│   ├── chatbot.py       # Ask AI: 4-way routing, narration, semantic answers
│   ├── sql_agent.py     # Validates + executes LLM-generated SQL read-only
│   ├── chart_spec.py    # Pure logic: is this result chartable, and how?
│   └── tests/           # SQL guardrails, chart spec, accuracy + labeled_sample.csv
├── frontend/src/        # App.jsx (role gate, tabs, filter state), api.js,
│                        # dateUtils.js, components/ (12 charts/tables/forms)
├── data/                # raw/ (150 Swiggy reviews), processed/ (git-ignored),
│                        # reshape_data.py (dedupe, unescape HTML, validate)
├── run.sh               # One-command startup: Postgres + backend + frontend
├── ACCURACY.md          # How accuracy is measured, and known failure modes
└── .env.example         # Required environment variables
```

## Application Workflow

```mermaid
sequenceDiagram
    participant U as Customer / CX
    participant F as Frontend
    participant A as FastAPI
    participant O as OpenAI
    participant E as Embedding Model
    participant P as PostgreSQL

    U->>F: Submit review (text + rating)
    F->>A: POST /feedback
    A->>O: Classify (schema-constrained)
    O-->>A: category, sentiment, urgency, themes
    A->>A: Validate with Pydantic
    Note over A: On failure → retry twice → rating fallback (needs_review)
    A->>E: Embed review text
    A->>P: INSERT feedback + classification + embedding
    A-->>F: Classified review

    U->>F: Open CX dashboard
    F->>A: GET /aggregates?period=week
    A->>P: Fetch all classified rows
    A->>E: Embed theme phrases → cluster → period stats
    A-->>F: Metrics, distributions, trends, top themes

    U->>F: Ask "critical issues this week?"
    F->>A: POST /chat
    A->>O: Plan route + write SQL
    A->>A: Validate SQL, run on read-only connection
    A->>O: Narrate the result table
    A-->>F: Answer + table + optional chart
```

## AI Pipeline

> **Note:** classification, sentiment, and theme extraction are **one** LLM call, not three separate models. They are described separately because they are distinct outputs with distinct validation rules.

### 1. Classification

Reviews go out **8 per request**, each tagged with an `id` for order-safe mapping. The request carries the full taxonomy, **10 few-shot examples** covering the hardest cases (sarcasm, mixed sentiment, rating/text conflict), and a strict JSON schema constraining the model to exact category strings.

Pydantic then validates enums, list lengths, score range, and rationale length. A failed row is re-sent **individually** with the validation error attached, up to 2 times; if that still fails, sentiment is derived from the star rating and the row is flagged `needs_review`. The fallback is deliberate — the pipeline never drops a review and never stores an invalid one.

**Taxonomy:** Delivery Experience · Pricing & Charges · Food/Order Quality · App/Technical Issues · Customer Support & Refunds · Offers & Discounts · Payment Issues · Competitor Comparison · General Praise / Positive Experience · Other

### 2. Sentiment Analysis

Each review gets a label (`positive` / `neutral` / `negative`) **and** a continuous score from `-1.0` to `1.0`. Two rules make this reliable:

- **Text over rating** — the prompt instructs the model to judge tone from the text and note the conflict in its rationale when the rating disagrees.
- **Score/label consistency** — a Pydantic validator rejects `negative` above `0.2` and `positive` below `-0.2`, catching a model that hedges between the two fields.

The dashboard also reports a **sentiment / rating agreement** rate. This is a *monitoring* signal for sarcasm, not an accuracy score — fallback rows are excluded so they cannot inflate it. See [ACCURACY.md](ACCURACY.md) for the real accuracy test against 30 hand-labeled rows.

### 3. Theme Extraction

The prompt asks for 2–5 short lowercase phrases per review (e.g. `"refund denied"`); validation accepts 1–5, since a single-issue review legitimately yields one theme. Left alone these fragment badly, so a second stage canonicalises them: each unique phrase is embedded locally, pairs with cosine similarity **≥ 0.72** are merged using union-find, and each cluster adopts its most frequent phrase as the canonical label. This is why "Top Themes" shows real recurring issues instead of hundreds of near-identical one-offs.

### 4. Weekly Summary

For a chosen week or month, the backend computes period stats, identifies the worst-sentiment category, and picks representative quotes (the 2 most negative in that category plus the 2 most positive overall). Stats and quotes go to the LLM, which returns a schema-constrained report: `well_summary` (a genuine positive), `top_pain_point`, `pain_point_metric` (a quantified phrase like *"38% of negative reviews"*), `recommendation`, and a 3–5 sentence `narrative`.

The prompt forbids inventing statistics — only numbers present in the supplied stats JSON may be cited. Reports are cached per period; `force=true` regenerates one.

### 5. Ask AI

A single planning call routes each question one of four ways:

| Route | When | How it answers |
|---|---|---|
| **SQL** | Any countable, filterable, or rankable question *(the default)* | Writes a `SELECT`, executes it read-only, narrates the table |
| **SEMANTIC** | Fuzzy-meaning questions keyword filters would miss | pgvector search over the 5 nearest reviews, cited by ID |
| **GLOSSARY** | *"What does sentiment/rating agreement mean?"* | Answers from fixed definitions — never touches review data |
| **UNSUPPORTED** | Any attempt to insert, update, or delete | Politely refuses |

**SQL safety uses two independent layers**, because prompt instructions are not a security boundary. `validate_sql()` rejects anything that isn't a single bare `SELECT`/`WITH` — no semicolons, comments, dollar-quoting, or forbidden keywords (including data-modifying CTEs) — with string literals masked first, so a review containing the word *"delete"* doesn't trip the filter. Independently, `get_readonly_conn()` hands back a connection PostgreSQL itself refuses writes on, with a 5-second statement timeout. A query without its own `LIMIT` also gets one appended, capping any single result at 200 rows.

The last 8 turns are passed back to the planner **with each answer's SQL attached**, so follow-ups like *"now break those down by week"* reuse the previous query's filters.

## Database Design

Four tables, with `feedback` as the parent and cascading deletes throughout.

| Table | Key columns | Purpose |
|---|---|---|
| `feedback` | `id`, `review_date`, `review_text`, `rating` (CHECK 1–5) | Raw customer input. `UNIQUE (review_date, review_text, rating)` makes ingestion idempotent |
| `classifications` | `feedback_id` (UNIQUE FK), `primary_category`, `secondary_categories` `TEXT[]`, `sentiment`, `sentiment_score`, `urgency`, `themes` `TEXT[]`, `rationale`, `needs_review`, `model_used` | All AI-derived fields, one row per review |
| `embeddings` | `feedback_id` (PK FK), `embedding VECTOR(384)` | Vectors for semantic search |
| `weekly_summaries` | `period_start`, `period_type`, `summary_json` `JSONB`, `stats` `JSONB` | Cached AI reports, unique per period |

**Design decisions worth noting:**

- **Classifications are a separate table**, not columns on `feedback` — raw customer data and AI-derived data have different lifecycles, so re-running the pipeline with a better model replaces classifications without touching source reviews.
- **`UNIQUE` constraints on both child tables** enable clean `ON CONFLICT DO UPDATE` upserts, and **JSONB summaries** let the report structure evolve without a migration.
- **Indexes** on `primary_category`, `sentiment`, and `review_date` — every dashboard filter uses those three. **`model_used` is stored per row**, so classifications from different models stay traceable.

## API Endpoints

Interactive docs at `http://localhost:8001/docs` once running.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `POST` | `/feedback` | Submit a review — classified, embedded, and stored synchronously |
| `GET` | `/feedback` | Paginated list; filter by `category`, `sentiment`, `date_from`, `date_to` (max 200) |
| `GET` | `/feedback/{id}` | Single review with its classification |
| `GET` | `/aggregates` | Period stats (`day`/`week`/`month`/`year`), distributions, top themes, divergence |
| `GET` | `/summary` | AI report for a period (`week`/`month`); cached unless `force=true` |
| `POST` | `/chat` | Ask AI — returns answer, route taken, and optionally a table, SQL, chart, or sources |

## Dashboard Features

The app opens on a **role gate** — *Continue as Customer* or *Continue as CX Team*. The **Customer view** is a rating + free-text form; on submit the review is classified immediately and dashboard aggregates refresh. The **CX Team view** has three tabs:

| Tab | Contents |
|---|---|
| **Dashboard** | Metric cards (total feedback · top category · average rating · sentiment/rating agreement); Category Distribution bar chart; Sentiment doughnut with count tooltips; Week-over-Week volume chart; Top Themes ranked list; paginated feedback table (10/page) filterable by category and sentiment, with `needs_review` rows highlighted |
| **Weekly Reports** | Week picker labelled with each week's review count, plus the generated AI report — clauses and percentages the model marks are rendered in bold |
| **Ask AI** | Chat returning a narrated answer plus, by route, a result table, auto-generated bar chart, cited review IDs, and an expandable **"View query"** panel showing the exact SQL that ran |

**Period filter:** All time · Daily · Weekly · Monthly · Yearly, plus a custom from/to range. Drill-downs cascade — picking a year populates the month dropdown, a month populates the day dropdown — and each option shows its review count, defaulting to the most recent.

## Installation

**Prerequisites:** Python 3.9+ · Node 20+ · PostgreSQL 14+ with `pgvector` available · an OpenAI API key

```bash
git clone <repository-url> && cd reviewlens
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
createdb reviewlens          # pgvector is enabled by the schema script
cp .env.example .env      # then add your OPENAI_API_KEY
```

> The first backend start downloads the `all-MiniLM-L6-v2` model (~90 MB) — a one-time cost.

## Environment Variables

Create a `.env` file in the `reviewlens/` directory:

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `OPENAI_API_KEY` | **Yes** | — | Classification, summaries, and Ask AI |
| `OPENAI_MODEL` | No | `gpt-4o-mini` | Any model supporting strict JSON-schema output |
| `DATABASE_URL` | No | `postgresql://localhost:5432/reviewlens` | PostgreSQL connection string |
| `EMBEDDING_MODEL` | No | `all-MiniLM-L6-v2` | Must stay 384-dimensional to match the schema |

The frontend optionally reads `VITE_API_URL` (default `http://localhost:8001`).

## How to Run the Project

**One command** (macOS with Postgres.app) — starts PostgreSQL if needed, creates the database, applies the schema, installs frontend dependencies on first run, and launches both servers with a port pre-check. `Ctrl-C` stops both.

```bash
./run.sh                                          # or: BACKEND_PORT=8001 ./run.sh
```

**Manual:**

```bash
cd backend && python db.py            # 1. apply the database schema
cd ../data && python reshape_data.py  # 2. clean the raw dataset
cd ../backend && python pipeline.py   # 3. classify + ingest 150 reviews (uses OpenAI)
uvicorn main:app --reload --port 8001 # 4. terminal A — backend
cd ../frontend && npm run dev         # 5. terminal B — frontend
cd ../backend && pytest tests/        # (optional) guardrail + chart-spec tests
```

Open **http://localhost:5173** for the app and **http://localhost:8001/docs** for the API.

## Troubleshooting

**`NotImplementedError: Cannot copy out of meta tensor` from `/aggregates`**

`requirements.txt` pins `sentence-transformers` but not its `transformers` dependency, so a fresh install resolves to the newest release. From `transformers` 4.56 onwards, model weights are materialised off the meta device, and that load path is not thread-safe. FastAPI serves the sync routes from a threadpool, so two dashboard requests arriving together (e.g. `period=week` and `period=month`) both raced to build the embedding model on a cold cache — one won, the rest raised this error.

`get_model()` in `embeddings.py` now serialises the load behind a lock, so the first caller loads the model while the others wait for the cache. If a future `transformers` release breaks the pairing in some other way, pin it in `requirements.txt` next to `sentence-transformers`.

**`Address already in use` on startup** — `run.sh` pre-checks both ports and names the process holding one. Either stop the running stack or shift the port: `BACKEND_PORT=8001 ./run.sh`.

## Example Usage

**Ask AI questions that work today:**

| Question | Route taken |
|---|---|
| *"How many negative reviews per category?"* | SQL → table + narration |
| *"Show me a bar chart of reviews by week"* | SQL → chart |
| *"Which customers sound like they're about to churn?"* | SEMANTIC → vector search with cited IDs |
| *"What does sentiment / rating agreement mean?"* | GLOSSARY |
| *"Delete review 5"* | UNSUPPORTED → refused |

**Submit a review via the API:**

```bash
curl -X POST http://localhost:8001/feedback \
  -H "Content-Type: application/json" \
  -d '{"review_date":"2026-07-20T10:00:00","review_description":"Order arrived cold and 40 minutes late, support refused a refund.","rating":1}'
```

The response includes the assigned category, sentiment score, urgency, extracted themes, and the model's one-line rationale.

## Future Improvements

- **Real authentication** — the role gate is a UI selection, not enforced access control
- **Cached / incremental aggregation** — `/aggregates` recomputes over the full dataset on every request
- **Faster theme clustering** — pairwise comparison is O(n²) and won't scale past a few thousand unique phrases
- **Background ingestion** — move bulk classification to a job queue so large uploads don't block
- **CSV upload in the UI** and **more chart types** — ingestion is a command-line step today, and the chat generates bar charts only
- **Containerisation** — Docker Compose would remove the macOS/Postgres.app assumption in `run.sh`

## Challenges Faced

| Challenge | How it was solved |
|---|---|
| **LLM output can't be trusted to be valid** | Layered defence: strict JSON schema → Pydantic validation → individual retry with the error text → rating-derived fallback flagged `needs_review`. No review is dropped or stored invalid |
| **Themes fragmented into near-duplicates** | Local embedding + cosine clustering with union-find, so semantically identical phrases collapse into one canonical theme |
| **LLM-generated SQL is an injection surface** | Two independent guardrails — a structure validator with string literals masked, plus a connection PostgreSQL refuses writes on. Either alone would suffice; both always apply |
| **Star ratings contradict review text** | Made text authoritative by design, then added a divergence metric to surface disagreements instead of hiding them |
| **The narrating model conflated row counts with review counts** | Explicit prompt constraints (quote only values inside cells, never the row count) and a 30-row cap on what the narrator sees |
| **Cascading dashboard filters** | Year → month → day dropdowns each reset their children and default to the most recent, with a `custom` period type so "All time" stays a real state change |

## Acknowledgements

- **Dataset** — 150 publicly available Swiggy app reviews, cleaned and reshaped for this project
- **Open source** — FastAPI, pgvector, Sentence-Transformers, pandas, React, Chart.js
- **Guidance** — thanks to my mentor for review and direction throughout the build.

## License

No license has been applied to this repository yet. It is shared for review and educational purposes.
