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
```

Numerical outcomes come from Python code, the trained LightGBM model and PuLP.
The optional Gemini layer only parses natural language; deterministic fallback
parsing always works without an API key. The LLM never invents metrics.

## Important labels and assumptions

- **APPROXIMATE DAY-7 PROXY**: Candidate B has no upload timestamp. The target is
  `log1p(views at calendar delta 6 from the first reading)`, roughly +/-1 day
  age uncertainty. It is never described as verified day-7 views.
- **SIMULATED prices**: every creator price is simulated with
  `round_to_1000(min(175000, 12000 + 0.04 * subscribers))`. These are not market
  quotations.
- **DUMMY vs MODEL**: if the trained artifact is missing, the API falls back to
  a clearly labelled `DUMMY` predictor. With the trained artifact present,
  predictions are labelled `MODEL (APPROXIMATE DAY-7 PROXY)`.
- **History-aware blend**: when a creator has completed earlier posts, the
  deployed model blends its LightGBM point prediction with the creator's recent
  5-post average in `log1p` space (`w = 0.40`; `w = 0` at zero history). The same
  shared logic is used in evaluation and inference; the evaluation caveats and
  negative results are in `docs/REPORT.md`.
- **Plan-level range**: the summed creator bounds are labelled as a plain sum
  of per-creator 80% bounds, not a joint 80% plan interval.
- **Wikipedia attention proxy**: Trend Scout forecasts are a proxy for creator
  opportunity, not measured creator growth.
- **Auditor flags**: unusual-pattern flags are for human review only and are
  never fraud accusations. Rising-topic + flagged-creator conflicts cap spend
  and display "Verify before paying".
- **As-of date**: all planning uses `2024-12-10`, after the test outcome windows
  complete. The trend snapshot is filtered to this date.

## Repository structure

```
backend/
  app/
    agents/        # reserved for agent modules; agent logic in services/
    api/           # reserved for route modules
    core/config.py
    data/          # committed pseudonymous catalog + trend snapshot
    ml/features.py, ml/blend.py
    schemas/campaign.py
    services/      # predictor, optimizer, parser, agents, explanations, orchestrator
    main.py
  data/raw/        # gitignored raw Candidate B pickle
  data/processed/  # gitignored sanitized LLM subset
  models/          # gitignored trained artifact
  tests/
  requirements.txt
  ruff.toml
  run.py
frontend/src/      # React + TypeScript product UI
scripts/           # dataset validation, catalog builder, trends, evaluation, LLM baseline, manual topic export
docs/research/     # committed aggregate evidence (validation, model eval, LLM result, manual topic labels)
docs/REPORT.md     # measured results and requirement status
docs/EVALUATION_METHOD.md  # pre-test blend and evaluation method
.github/workflows/ci.yml
```

## Local setup

### Backend

```bash
cd backend
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

Optional environment variables (never commit secrets):

- `GEMINI_API_KEY`: enables optional Gemini intent parsing. Without it, the
  deterministic parser is used.
- `CP_FORCE_DUMMY=1`: force the labelled DUMMY predictor for demos/tests.

### Frontend

```bash
cd frontend
npm ci
npm run dev
```

The frontend defaults to `http://localhost:8000`; override with
`VITE_API_BASE_URL` if needed.

### Demo flow

Use the default sentence:

> Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh,
> prioritising education and technology.

Then refine with:

> Reduce budget to ₹6 lakh.

The UI shows the revised plan, dropped creators, predicted-view change, conflict
flags ("Verify before paying"), "Why not this creator?", "What was given up?",
"What could prove this wrong?", revision history and plan approval.

## Dataset and model pipeline

Candidate B: Zenodo record [14602718](https://zenodo.org/records/14602718),
file `backend/data/raw/candidate_b/videos.pkl`
(MD5 `c87a70e4ff0c437d58513f5e60830225`). Raw data and model artifacts are
gitignored. The dataset has no upload-date column; first readings span
2024-09-30 to 2024-12-04.

Any script loading the pickle must run through the isolated wrapper
(`bwrap --unshare-net --unshare-pid`, empty environment, read-only repo except
explicit output directories):

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/dataset_validation.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/build_demo_catalog.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/train_model.py
```

Unclear creator titles exported by the sandbox build (git-ignored temporary
file) may be labelled in resumable Gemini batches outside the sandbox; only
label and confidence are saved, and temporary files are removed after the
labelled rebuild:

```bash
backend/.venv/bin/python scripts/label_unclear_topics.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/build_demo_catalog.py
```

Trend snapshot (network required; snapshot through 2024-12-10 is committed):

```bash
backend/.venv/bin/python scripts/fetch_trends.py
```

One-command Prompt 5 evaluation (sandboxed train/calibration/test evaluation,
then the fixed-sample LLM baseline; records `NOT RUN` when `GEMINI_API_KEY` is
absent and never prints the key):

```bash
python3 scripts/run_evaluation.py
```

Optional LLM baseline alone:

```bash
backend/.venv/bin/python scripts/llm_baseline.py
```

Manual 50-label topic check export (pseudonymous labels in committed research;
titles only in the git-ignored processed file):

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/export_topic_manual_check.py
```

Measured evidence is written to `docs/research/`. See `docs/REPORT.md` for
measured results, baselines and limitations, and `docs/EVALUATION_METHOD.md` for
the pre-test blend procedure.

Privacy: the committed catalog uses sequential pseudonymous IDs `CP-001`...
`CP-2622` for the current 2,622-creator pool. Creator names, channel titles,
video titles and raw IDs are excluded from committed docs, logs and API
responses. Raw datasets and manual-check title files must not be committed.

## Checks

```bash
cd backend
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m pytest -q

cd ../frontend
npm run lint
npm run build
```

CI runs the same checks on Python 3.14 and Node 22 via
`.github/workflows/ci.yml`.

## Licence and attribution

Candidate B is distributed on Zenodo under the terms stated on its record; see
<https://zenodo.org/records/14602718> for attribution and licence details.
Wikipedia pageview data comes from the Wikimedia Pageviews API.

