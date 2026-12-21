# UK Data Jobs Intelligence Platform

Collects UK Data / ML job postings every day from **Adzuna** and **Reed**, stores them in Postgres, and (in later weeks) enriches them with an LLM, analyses them, predicts salaries, and answers questions via RAG.

> **Status:** Week 1 collection ✅ · Week 2 LLM enrichment ✅ (eval ✅) · Week 3 analysis & dashboard ✅

## Architecture (Week 1)

```
GitHub Actions (daily cron)
        │
        ▼
 jobsintel.collect ──► Adzuna API  (search, snippets, 250 calls/day cap)
        │         ──► Reed API    (search + /jobs/{id} for full descriptions)
        ▼
 Postgres (Neon / Supabase)
   ├─ jobs              one row per posting, upserted by (source, source_id)
   ├─ collection_runs   calls / inserted / updated / errors per run
   └─ jobs_salary_clean view: real annual salaries only (no Adzuna estimates, no day rates)
```

## Design decisions worth mentioning in interviews

| Decision | Why |
|---|---|
| Two sources | Adzuna only returns ~500-char snippets. Reed's details endpoint gives full descriptions for LLM extraction / RAG. |
| `salary_is_predicted` kept | Adzuna estimates missing salaries itself. Training on those means learning Adzuna's model: target leakage. |
| `salary_period` inferred | Contract roles quote £500/day in the same field as £60k/year. |
| `first_seen` / `last_seen` | Lets you measure how long roles stay open. |
| Full description never overwritten by a snippet | The upsert keeps the richer text. |
| Hard call budget per run | A bug can't burn the monthly API quota. |
| `description_hash` | Cache key so each description is paid for once in the LLM step. |

## Week 2: LLM enrichment

Each full job description goes to Gemini (Flash-Lite) with a **JSON schema** (structured output), and the reply is validated with **Pydantic** (`jobsintel/extraction.py`):

```json
{"skills": ["Python", "SQL", "AWS"], "experience_years_min": 3, "seniority": "senior",
 "work_mode": "hybrid", "visa_sponsorship": "yes", "role_family": "data_scientist"}
```

- Skills are normalised (`Amazon Web Services` / `aws` → `AWS`) so counts are meaningful.
- Results go to `job_enrichments` with model, prompt version, tokens, latency and estimated cost per job.
- Re-enriches only when a description changes (`description_hash`) or the prompt version changes.
- **Evaluation:** 50 jobs hand-labelled *before* looking at model output (`eval/labels.csv`), scored with skill precision/recall/F1 and per-field accuracy → `eval/report.md`.

```bash
python -m jobsintel.enrich --limit 3 --show      # try a few
python -m jobsintel.enrich --limit 200           # batch (also runs daily in GitHub Actions)
python -m jobsintel.enrich --stats               # tokens, cost per 1,000 jobs, coverage
python -m jobsintel.evaluate sample --n 50       # make the labelling set
streamlit run dashboard/label_app.py             # label in the browser (flags answers that contradict the advert)
python -m jobsintel.evaluate score               # precision / recall / accuracy report
```

**Results** (`gemini-flash-lite-latest`, prompt v2, 50 jobs): skills precision **61%**, recall **85%** (F1 71%);
experience years **90%**, visa **90%**, role type **78%**, work mode **78%**, seniority **70%** (62% with prompt v1,
before a written seniority rulebook shared by the prompt and the labelling app). A first pass of the
labels missed many skills the adverts do ask for (CI/CD, APIs, MLOps), which made the model look worse (precision 44%);
the labelling app now flags skills mentioned in the advert but missing from the label. Full error list in [`eval/report.md`](eval/report.md).

## Week 3: analysis & dashboard

Cleaning rules live in SQL views (`sql/003_analysis.sql`) so every number uses the same definitions:

- `jobs_clean` drops paid **training-course adverts** (e.g. "fees apply", "job guaranteed or your money back") and **repeat postings** of the same advert.
- `jobs_analysis` = clean + LLM fields + a trustworthy salary (annual, employer-stated, never Adzuna's estimate).
- `v_skill_demand`, `v_role_summary`, `v_salary_by_location`, `v_skill_salary_premium` answer the main questions.

```bash
python -m jobsintel.insights          # writes reports/insights.md with key findings
streamlit run dashboard/app.py        # interactive dashboard (filters, top skills, salaries, "which jobs want my skills?")
```

## Setup

1. **API keys** (free)
   - Adzuna: https://developer.adzuna.com → App ID + App Key
   - Reed: https://www.reed.co.uk/developers/jobseeker → API key
2. **Database**: create a free Postgres on [Neon](https://neon.tech) (pick region *London / eu-west-2*) and copy the connection string.
3. **Local run**
   ```bash
   python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   cp .env.example .env                                   # fill in keys
   pytest -q                                              # no network needed

   python -m jobsintel.collect --dry-run --terms "data scientist" --max-pages 1   # test keys -> data/*.jsonl
   python -m jobsintel.collect --init-db                  # create tables
   python -m jobsintel.collect                            # real run
   ```
4. **Daily automation**: push to GitHub, then *Settings → Secrets and variables → Actions* and add `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `REED_API_KEY`, `DATABASE_URL`, `GEMINI_API_KEY`. Trigger once from the *Actions* tab ("Run workflow") to check.

## Useful queries

```sql
-- How much data so far?
SELECT source, count(*), count(*) FILTER (WHERE description_is_full) AS full_desc
FROM jobs GROUP BY source;

-- New jobs per day
SELECT date(first_seen), count(*) FROM jobs GROUP BY 1 ORDER BY 1 DESC;

-- API usage per run
SELECT started_at, source, api_calls, inserted, updated, cardinality(errors) AS errs
FROM collection_runs ORDER BY started_at DESC LIMIT 10;
```

## Roadmap

- [x] Week 1: collection
- [x] Week 2: LLM enrichment (skills, seniority, remote, visa)
- [x] Week 2: 50-job labelled eval set + report
- [x] Week 3: SQL analysis + dashboard
- [ ] Week 4: salary model (baseline → LightGBM, SHAP, MLflow)
- [ ] Week 5: RAG chatbot + CV matching
- [ ] Week 6: FastAPI, Docker, deploy, CI/CD
- [ ] Week 7–8: write-up, demo video

Job data: Jobs by Adzuna, Reed.co.uk.
