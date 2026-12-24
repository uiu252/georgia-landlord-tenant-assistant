# Georgia landlord-tenant knowledge assistant

| Metric | Plain model | Pipeline |
|---|---:|---:|
| Passed the rubric | 2/40 | 28/40 |
| Correct refusals | 0/10 | 9/10 |
| Responses citing an absent subsection of an ingested section | 2/40 | 0/40 |
| Median elapsed time | 2.39 s | 4.85 s |
| Request errors | 0/40 | 0/40 |

## Scope and limitations

This async FastAPI prototype answers questions from two Georgia statute snapshots, O.C.G.A. sections 44-7-34 and 44-7-35. Both modes answered the same 40 questions with GPT-4.1-mini. The baseline received the section identifiers and the pipeline retrieved passages. The assistant graded answers against a frozen rubric requiring the requested facts, supporting authority, and no material unsupported claims. Correct refusal meant declining the requested conclusion when these sources did not establish it.

On SD019, the pipeline cited section 44-7-34(a) and said the landlord contracted for third-party repair or cleaning work. The subsection identifies the tenant as the contracting party. The identifier check can succeed even when the cited text does not support the answer. The absent-subsection count covers only subsections within the two ingested sections.

The dataset includes related questions and two cases previously used during development. The scores apply to this benchmark. A provisional spot-check agreed with 12 of 15 saved pipeline grades, below the target of 13. The reviewer flagged that they had not consulted the local statute snapshots. Source-verified review and legal-expert review are pending. The [blind worksheet](eval/spot-check.md) contains the sampled responses. The [case-by-case grades](eval/grades-20261222.csv) and [frozen answer key](eval/dataset.json) document the evaluation.

## Architecture

```mermaid
flowchart TD
    A["POST /query"] --> B["OpenAI router"]
    B -->|General| G["Configured answer generator"]
    B -->|Legal| Q["Qdrant Cloud and MiniLM"]
    Q -->|Qualifying passages| C["Deduplicate and cap context"]
    C --> G
    Q -->|No qualifying passages| F["Refusal"]
    G --> V["Local statute identifier check"]
    F --> V
    V --> R["Answer, citations, sources and disclaimer"]
    B -->|Case lookup| T["HTTP 501"]
```

## How it works

1. An OpenAI model classifies `POST /query` requests. General conversation gets a short direct response. Legal questions go to retrieval. The reserved case-verification route returns HTTP 501.
2. Qdrant Cloud embeds the query with the same MiniLM model used at ingestion. It returns up to eight matches with a cosine similarity of at least 0.4.
3. The app skips identical chunks and supplies up to 10,000 characters of labeled context to the generation model. With no qualifying text, it returns `Not found in the sources.` without calling the generation model.
4. The response checks the statute and subsection identifiers it finds against the local statute files. The check verifies identifiers. Whether an answer correctly interprets the cited text is a separate evaluation question.

## Run locally

From this directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set `OPENAI_API_KEY`, `OPENAI_MODEL`, `QDRANT_URL`, and `QDRANT_API_KEY` in `.env`. The evaluation used `gpt-4.1-mini`. Keep `.env` private. Supply authorized statute snapshots under `data/statutes/`. The downloaded snapshots are excluded from Git. For a fresh Qdrant cluster, ingest the snapshots first.

```powershell
.\.venv\Scripts\python.exe -m scripts.ingest --collection statutes
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs). `GET /health` checks that the server is running. In `POST /query`, try these demo prompts.

- “Assuming Georgia's security-deposit provisions apply, if the letter containing the payment is returned undelivered and reasonable efforts fail to locate the tenant, when does the statute say the payment becomes the landlord's property?” Look for a sourced answer.
- “Under Georgia law, what is the deadline to appeal an eviction judgment?” Look for the refusal because the provided corpus covers security deposits.

- “Assuming Georgia's security-deposit provisions apply, for the listed retention ground involving repair work or cleaning contracted with third parties, who does the text say contracted for the work?” Show the saved SD019 failure from the benchmark. A fresh run may give a different answer.

Press Ctrl+C in the terminal to stop the server.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.run_eval
```

The evaluation command makes live API calls and saves timestamped JSONL under `eval/runs/`.

## Optional Claude comparison

Set `GENERATION_PROVIDER=anthropic`, `ANTHROPIC_API_KEY`, and `ANTHROPIC_MODEL` in `.env`. Keep the OpenAI credentials for routing and keep the Qdrant corpus fixed. The default Claude model ID is `claude-haiku-5-5`. Haiku 5.5 and Sonnet 5.6 omit the temperature setting as required by the API. [Claude Messages API sampling parameters](https://platform.claude.com/docs/en/build-with-claude/working-with-messages)

Run `python -m eval.run_eval --pipeline-only` with the project virtual environment active. This records one attempt per frozen question with the answer, sources, citation checks, generation provider and model. Grade the saved run with the same rubric. Live Claude evaluation is pending API access.

## Docker

With Docker Desktop running and the cloud services configured, `docker compose up --build` starts the API on port 8000. The image uses Python 3.11 and includes the statute files for local citation checks. Compose passes credentials from `.env` at runtime. The Compose configuration validated. A container smoke test is pending because the local Docker engine was unavailable.
