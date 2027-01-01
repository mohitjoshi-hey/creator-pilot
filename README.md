# Creator Pilot

AI-native creator campaign planning and optimisation platform. A marketing
manager describes a campaign in one natural-language sentence; Creator Pilot
predicts creator performance, applies trend and audit evidence, optimises a
budget-constrained creator plan with PuLP, and explains what was selected, what
was given up, and what evidence could prove the plan wrong.

## Architecture

```
React + TypeScript frontend
        |
FastAPI backend
        |
Campaign orchestrator
        |
        +-- Influencer Intel  (LightGBM model + history-aware blend + split-conformal intervals)
        +-- Trend Scout       (Wikipedia pageviews + Statsmodels forecast)
        +-- Campaign Auditor  (unusual-pattern flags + brand relevance)
        |
PuLP optimisation engine
        |
Deterministic explanation layer (+ optional Gemini parsing/explanation)
        |
SQLite campaign persistence (revisions, approval, chat state)
```

Numerical outcomes come from Python code, the trained LightGBM model and PuLP.
The optional Gemini layer only understands language and explains supplied
values; deterministic fallback parsing always works without an API key. The LLM
never invents metrics. See [`docs/SYSTEM_DESIGN.md`](docs/SYSTEM_DESIGN.md) for
the full data flow, tool rationale and deployment shape.

## Important labels and assumptions

- **APPROXIMATE DAY-7 PROXY**: The fixed-age YouTube dataset has no upload timestamp. The target is
  `log1p(views at calendar delta 6 from the first reading)`, roughly +/-1 day
  age uncertainty. It is never described as verified day-7 views.
- **SIMULATED prices**: every creator price is simulated with
  `round_to_1000(min(175000, 12000 + 0.04 * subscribers))`. These are not market
  quotations.
- **DUMMY vs MODEL**: if the trained artifact is missing, the API falls back to
  a clearly labelled `DUMMY` predictor. The trained artifact is tracked in this
  repository, so `/health` normally reports
  `"predictor_mode": "trained_model"` and `"trained_model": true`.
- **History-aware blend**: when a creator has completed earlier posts, the
  deployed model blends its LightGBM point prediction with the creator's recent
  5-post average in `log1p` space (`w = 0.40`; `w = 0` at zero history). The same
  shared logic is used in evaluation and inference; evaluation caveats and
  negative results are in [`docs/REPORT.md`](docs/REPORT.md) and the concise
  submission report [`docs/SUBMISSION_REPORT.md`](docs/SUBMISSION_REPORT.md).
- **Plan-level range**: the summed creator bounds are labelled as a plain sum
  of per-creator 80% bounds, not a joint 80% plan interval.
- **Wikipedia attention proxy**: Trend Scout forecasts are a proxy for creator
  opportunity, not measured creator growth.
- **Auditor flags**: unusual-pattern flags are for human review only and are
  never fraud accusations. Rising-topic + flagged-creator conflicts cap spend
  at ₹0 and display "Verify before paying".
- **As-of date**: all planning uses `2024-12-10`, after the test outcome windows
  complete. The trend snapshot is filtered to this date.

## Repository structure

```
backend/
  app/
    core/config.py
    data/          # committed pseudonymous catalog + trend snapshot
    ml/features.py, ml/blend.py
    agents/        # Influencer Intel, Trend Scout, Campaign Auditor
    schemas/campaign.py
    services/      # predictor, optimizer, parser, explanations, orchestrator
    main.py
  data/raw/        # gitignored raw fixed-age dataset pickle
  data/processed/  # gitignored temporary sanitized files
  models/          # tracked trained artifact (CC BY 4.0 attribution)
  tests/
  requirements.txt
  ruff.toml
  run.py
frontend/          # React + TypeScript product UI
  public/_redirects # Netlify SPA fallback
  vercel.json       # Vercel SPA rewrite to index.html
scripts/           # dataset validation, catalog builder, trends, evaluation, LLM baseline
docs/
  SYSTEM_DESIGN.md
  SUBMISSION_REPORT.md
  VIDEO_SCRIPT.md
  REPORT.md
  EVALUATION_METHOD.md
  research/        # committed aggregate evidence
.github/workflows/ci.yml
```

## Requirements

- Python **3.14** (tested with 3.14.4)
- Node.js **22** and npm (tested with Node 22.24.0 / npm 10.9.9)
- `bwrap` (bubblewrap) only if rebuilding the catalog/trend/model from the raw
  dataset or running the sandboxed evaluation scripts
- Optional: `GEMINI_API_KEY` only in local gitignored `backend/.env` or host
  settings; never commit it.

## Fresh-clone quick start

```bash
git clone https://github.com/mohitjoshi-hey/creator-pilot.git
cd creator-pilot
```

**Terminal 1 — backend:**

```bash
cd backend
python3.14 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

The backend starts on `http://127.0.0.1:8000`. Verify it:

```bash
curl http://127.0.0.1:8000/health
```

With the tracked artifact present, the response includes
`"predictor_mode":"trained_model"` and `"trained_model":true`. Campaigns persist
by default in `backend/data/campaigns.sqlite3` (gitignored). Set
`DATABASE_URL=:memory:` for an ephemeral local session.

**Terminal 2 — frontend:**

```bash
cd frontend
npm ci
npm run dev
```

Open the URL Vite prints (normally `http://localhost:5173`). The frontend
defaults to `http://localhost:8000`; copy `frontend/.env.example` to
`frontend/.env.local` and set `VITE_API_BASE_URL` only if your backend runs
elsewhere.

## Demo flow

Use either the default AI-productivity brief or the sunscreen demo:

> We are launching a sunscreen for college students and we have ₹10 lakh.

Then refine with:

> Reduce budget to ₹6 lakh.

The UI shows the revised plan, dropped creators, predicted-view change,
conflict flags ("Verify before paying"), "Why not this creator?", "What was
given up?", "What could prove this wrong?", revision history and plan approval.
A two-minute walkthrough script is in
[`docs/VIDEO_SCRIPT.md`](docs/VIDEO_SCRIPT.md).

## Environment variables

Backend (`.env.example` documents names only; never commit a filled `.env`):

- `GEMINI_API_KEY`: optional; enables Gemini language understanding/explanation.
- `GEMINI_MODEL`: optional model code (default `gemini-3.5-flash-lite`).
- `GEMINI_TIMEOUT_MS`: user-facing Gemini wait in milliseconds (default `6000`).
  The SDK HTTP deadline stays at least `10000` because the SDK rejects shorter
  deadlines; after the wait, the deterministic fallback is used.
- `GEMINI_QUOTA_COOLDOWN_SECONDS`: fallback cooldown after a free-tier quota
  limit (default `60`).
- `FRONTEND_URL`: allowed frontend origin(s), comma-separated. When unset,
  defaults to local ports 5173, 5174 and 4173 on `localhost` and `127.0.0.1`.
- `DATABASE_URL`: SQLite path (`sqlite:////absolute/path.sqlite3`,
  `sqlite:///relative.sqlite3` or `:memory:`). Unset uses
  `backend/data/campaigns.sqlite3`.
- `CP_FORCE_DUMMY=1`: force the labelled DUMMY predictor for demos/tests.

Frontend host/build setting only:

- `VITE_API_BASE_URL`: backend base URL (for local dev defaults to
  `http://localhost:8000`).

Each chat message can make **at most two Gemini calls** (one to understand the
message, one to compose a grounded reply). Exact `Include CP-###.` /
`Exclude CP-###.` commands make zero Gemini calls. On a 429/free-tier quota or
rate-limit error, Gemini calls pause for the cooldown, deterministic fallback is
used, and the reply/health response shows a clear fallback notice.

## Deployment notes

**Frontend (static host).** Build with `cd frontend && npm ci && npm run build`
and publish `frontend/dist`. SPA fallback is configured in two host formats:

- Vercel: `frontend/vercel.json` rewrites every path to `/index.html`.
- Netlify: `frontend/public/_redirects` maps `/*` to `/index.html` with status
  200.

Direct visits and refreshes on `/creators`, `/campaign-insights`,
`/campaign-history` and other paths then load the app instead of 404. Set
`VITE_API_BASE_URL` in the frontend host's environment settings at build time.

**Backend (web service).** From `backend/`, run:

```bash
uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
```

Configure in host settings only:

- `FRONTEND_URL` = deployed frontend origin (no wildcard)
- `DATABASE_URL` = SQLite file on a mounted persistent disk (for example
  `sqlite:////var/data/creator_pilot.sqlite3`). Saved plans survive a restart
  only if the host provides a persistent disk; on free hosting without one they
  can reset when the instance's ephemeral filesystem is replaced
- optional `GEMINI_API_KEY` / `GEMINI_MODEL`
- ensure the tracked `backend/models/creator_pilot_model.joblib` is present in
  the deployed checkout so `/health` reports `trained_model`

If a browser has an old saved campaign ID and the backend returns 404, the app
shows “Your earlier plan has expired. Please create it again.” and clears only
that saved ID; timeout/network errors keep it.

A live URL is not created by this repository alone — connect the backend and
frontend to your hosting account, set the two host environments, and verify the
URL in a private window from goal to approval.

## Dataset, model pipeline and reproduction

**Source:** Fixed-age YouTube dataset, Zenodo record
[14602718](https://zenodo.org/records/14602718), file `videos.pkl`
(62,370,491 bytes, MD5 `c87a70e4ff0c437d58513f5e60830225`). Licence:
**Creative Commons Attribution 4.0 International (CC BY 4.0)**, as recorded in
the DOI's DataCite metadata (`10.5281/zenodo.14602718`). Raw data and temporary
title files are gitignored. The trained model artifact is tracked because
CC BY 4.0 permits redistribution with attribution.

To rebuild from raw data, place the downloaded file at
`backend/data/raw/candidate_b/videos.pkl`:

```bash
mkdir -p backend/data/raw/candidate_b
curl -L 'https://zenodo.org/records/14602718/files/videos.pkl?download=1' \
  -o backend/data/raw/candidate_b/videos.pkl
md5sum backend/data/raw/candidate_b/videos.pkl
# expected: c87a70e4ff0c437d58513f5e60830225
```

Any script loading the pickle must run through the isolated wrapper
(`bwrap --unshare-net --unshare-pid`, empty environment, read-only repo except
explicit output directories):

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/dataset_validation.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/build_demo_catalog.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/train_model.py
python3 scripts/run_evaluation.py
```

`run_evaluation.py` runs the sandboxed evaluation and the fixed-sample LLM
baseline (recording `NOT RUN` when `GEMINI_API_KEY` is absent; it never prints
the key). Measured evidence is written to `docs/research/`; the committed
catalog and trend snapshot are already present, so the app runs immediately
without downloading raw data.

Unclear creator titles exported by the sandbox build (git-ignored temporary
file) may be labelled in resumable Gemini batches outside the sandbox; only
label and confidence are saved. Temporary title files must never be committed
or included in a submission ZIP:

```bash
backend/.venv/bin/python scripts/label_unclear_topics.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/build_demo_catalog.py
```

Trend snapshot refresh (network required; snapshot through 2024-12-10 is
committed):

```bash
backend/.venv/bin/python scripts/fetch_trends.py
```

Manual 50-label topic check export (pseudonymous labels in committed research;
titles only in the git-ignored processed file):

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/export_topic_manual_check.py
```

## Checks

```bash
cd backend
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m pytest -q

cd ../frontend
npm run lint
npm test
npm run build
```

Latest local verification (2027-01-02): backend **164 passed**, Ruff clean;
frontend lint clean, **36** tests passed, production build succeeded with no
chunk-size warning (the chart-heavy Insights page is lazy-loaded; main JS
403 kB, lazy Insights 439 kB). Headless Chrome click checks against the local
backend and production preview covered the no-campaign planner landing,
creator search, conflict override, chat questions, page refreshes, wrong-address
fallback and reload after a backend restart. A fresh working-tree copy with no
`.env` also installed and ran these steps; with Gemini unset, `/health` reported
`trained_model: true` / `llm_available: false`, an HTTP create → refine →
approve flow survived a backend restart in SQLite, and Vite preview served
`index.html` for `/creators` and the other routes. CI runs the same checks on
Python 3.14 and Node 22 via `.github/workflows/ci.yml`, including `npm test`.

## Privacy

The committed catalog uses sequential pseudonymous IDs `CP-001`…`CP-2622`.
Creator names, channel titles, video titles and raw IDs are excluded from
committed docs, logs, API responses and UI. Raw datasets, SQLite runtime files
and manual-check title files must not be committed or included in the
submission ZIP. Before packaging, scan the repository, its history and the
ZIP for names, titles, raw IDs and key patterns.

## Licence and attribution

- **Fixed-age YouTube dataset:** Zenodo record 14602718, “YouTube Videos With View Count Time
  Series”, DOI `10.5281/zenodo.14602718`, **Creative Commons Attribution 4.0
  International (CC BY 4.0)**. Attribution to the dataset authors as listed on
  the Zenodo record. The committed pseudonymous catalog and trained model
  artifact are derived from this dataset.
- **Wikipedia pageview data:** Wikimedia Pageviews API; Wikimedia terms and
  attribution apply to the committed aggregate trend snapshot.

See [`docs/REPORT.md`](docs/REPORT.md) for full measured evidence and
[`docs/SUBMISSION_REPORT.md`](docs/SUBMISSION_REPORT.md) for the concise
submission report.
