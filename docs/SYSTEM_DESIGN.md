# Creator Pilot — System Design

As-of date: **2024-12-10**. This document describes the runtime architecture,
data flow and the reason each component exists. Numerical outcomes always come
from Python, the trained model, the optimiser or the dataset; the optional
language model only interprets language and explains supplied values.

## Architecture diagram

```mermaid
flowchart TD
    U[Marketing manager] -->|goal, budget, chat/edits, approval| FE[React + TypeScript SPA]
    FE -->|HTTPS JSON: VITE_API_BASE_URL| API[FastAPI backend]
    API --> ORCH[Campaign orchestrator<br/>CampaignService]
    ORCH --> PARSE[Intent parser<br/>deterministic rules + optional Gemini]
    ORCH --> INTEL[Influencer Intel<br/>trained LightGBM + history blend + conformal intervals]
    ORCH --> TREND[Trend Scout<br/>Wikipedia pageviews + Statsmodels forecast]
    ORCH --> AUDIT[Campaign Auditor<br/>brand relevance + unusual-pattern review flags]
    ORCH --> OPT[Decision and optimisation engine<br/>PuLP / HiGHS budget optimiser]
    ORCH --> EXPL[Grounded explanation builder<br/>computed context + deterministic template]
    EXPL -. optional compose .-> LLM[Gemini API]
    PARSE -. optional understand .-> LLM
    ORCH --> DB[(SQLite campaign store<br/>revisions, approval, chat state)]
    CAT[(Committed pseudonymous catalog<br/>2,622 CP profiles)] --> INTEL
    CAT --> TREND
    CAT --> AUDIT
    CAT --> OPT
    SNAP[(Committed Wikipedia trend snapshot<br/>through 2024-12-10)] --> TREND
    ART[(Tracked trained model artifact<br/>CC BY 4.0 attribution)] --> INTEL
    RAW[Raw fixed-age dataset<br/>gitignored; rebuilding only] -. sandboxed scripts .-> ART
    RAW -. sandboxed scripts .-> CAT
    FE -->|SPA fallback serves index.html<br/>for /creators etc.| HOST[Static host config<br/>Vercel rewrites / Netlify _redirects]
```

## Components and data flow

1. **React frontend** (`frontend/`) owns the six pages (Overview, Campaign
   Planner, Creators, Campaign Insights, Campaign History, Methodology), the
   shared chat box and the approval action. With no campaign, `/` opens the
   Planner brief directly; the chart-heavy Insights page is lazy-loaded only
   when opened, and the fixed chat box starts collapsed on narrow screens. It
   talks only to the API base URL in `VITE_API_BASE_URL`. It stores only the
   active campaign ID in `localStorage`; a 404 clears that ID and shows “Your
   earlier plan has expired. Please create it again.” A timeout or network
   error keeps the ID.
2. **FastAPI backend** (`backend/app/main.py`) exposes health, create, read,
   refine, creator-search, conflict-override and approve endpoints. CORS is
   restricted to `FRONTEND_URL` (comma-separated origins allowed), defaulting
   to local Vite origins, and gzip compresses responses over 1000 bytes without
   changing payload contents. `/health` reports `predictor_mode`
   (`trained_model` or `dummy`), `trained_model`, as-of date, labels and LLM
   availability/quota state without exposing keys.
3. **Campaign orchestrator** (`CampaignService`) parses the brief, runs the
   agents, builds the optimiser inputs, preserves immutable plan revisions,
   persists campaigns and produces explanations. It rejects unknown creators
   and contradictory include/exclude constraints.
4. **Influencer Intel** uses a LightGBM regressor trained on six pre-target
   features, blended in `log1p` space with the creator's recent eligible
   history (`w = 0.40` for `n ≥ 1`, `w = 0` at `n = 0`), plus a split-conformal
   80% interval. The target is an **APPROXIMATE DAY-7 PROXY**, never verified
   day-7 views. If the artifact is missing, a clearly labelled `DUMMY`
   predictor is used instead.
5. **Trend Scout** loads the committed Wikipedia pageview snapshot through
   `2024-12-10`, forecasts 11 fixed topics with Statsmodels exponential
   smoothing and backtests vs a naive baseline. The backtest did not beat the
   naive baseline on mean error, so this is presented as a bounded proxy signal,
   not a demonstrated edge. It contributes a bounded priority-weight multiplier
   (0.90–1.10) and rising-topic context. Wikipedia attention is only a proxy
   for creator opportunity.
6. **Campaign Auditor** classifies catalog topics, scores brand relevance and
   flags unusual patterns or incomplete observations for human review. Flags
   are prompts to check, never fraud accusations. A rising topic plus a flag
   holds the creator at a ₹0 spend cap with “Verify before paying”; only an
   explicit manager override after a human-check confirmation lifts the hold.
7. **Decision and optimisation engine** solves a PuLP binary selection and
   budget-allocation model with HiGHS: budget limit, mandatory/excluded
   creators, per-creator simulated spend caps, editable maximum budget share
   and minimum creator count. Prices are **SIMULATED**
   (`round_to_1000(min(175000, 12000 + 0.04 * subscribers))`), not market
   quotes.
8. **Explanation layer** builds computed JSON context from the current revision,
   then produces deterministic explanations. Optional Gemini may only rephrase
   that context after a numeric-grounding check; any ungrounded number is
   rejected and the deterministic reply is shown.
9. **SQLite campaign store** persists each campaign's parsed brief, latest full
   revision, earlier revision summaries, approval and chat state across process
   restarts. Saved plans survive a restart only if the host provides a
   persistent disk; on free hosting without one they can reset. `DATABASE_URL`
   can be `sqlite:///relative.db`, `sqlite:////absolute/path.db` or `:memory:`;
   when unset, it uses `backend/data/campaigns.sqlite3` (gitignored). Payloads
   are compressed JSON containing only pseudonymous `CP-###` IDs and computed
   data.

## Data and model pipeline

- Source: Fixed-age YouTube dataset, Zenodo record 14602718, `videos.pkl`, MD5
  `c87a70e4ff0c437d58513f5e60830225`, licensed **CC BY 4.0**. The raw pickle is
  gitignored and is loaded only inside the sandboxed script wrapper.
- The committed catalog contains aggregates for 2,622 pseudonymous creators.
  No creator names, channel names, video titles or raw IDs are emitted by the
  API, UI or committed docs.
- The trained artifact `backend/models/creator_pilot_model.joblib` is tracked
  in Git because CC BY 4.0 permits redistribution with attribution; it contains
  only numeric parameters, feature names and aggregate metadata. If it is
  missing, it can be rebuilt from the raw dataset with the README commands.
- Tests and evaluation scripts are deterministic and offline unless a test
  explicitly mocks Gemini.

## Language-model boundary and free-tier limit

The LLM understands and converses; it never chooses creators, allocates money
or supplies metrics. Each chat message can make **at most two Gemini calls**:
one to interpret the message and one to compose a grounded reply. Exact
`Include CP-###.` / `Exclude CP-###.` commands make zero Gemini calls. Each
Gemini call has a user-facing wait of `GEMINI_TIMEOUT_MS` (default 6000 ms)
enforced by a daemon-thread wrapper; the SDK HTTP deadline stays at least
10000 ms because the SDK rejects shorter deadlines. If Gemini is unavailable,
times out, fails, or returns a 429/resource-exhausted/free-tier quota error,
the backend uses the deterministic fallback; quota errors also activate a
cooldown (`GEMINI_QUOTA_COOLDOWN_SECONDS`, default 60 seconds) that skips
further Gemini calls during that window. The UI/API shows the fallback
notice/source label clearly. API keys are read only from host environment
variables (or local gitignored `backend/.env`), never from source or frontend
builds.

## Hosting and deployment shape

- **Frontend static host**: `npm run build` produces `frontend/dist`.
  `frontend/vercel.json` rewrites every path to `/index.html`; Netlify reads
  `frontend/public/_redirects` (`/* /index.html 200`). These make direct opens
  and refreshes such as `/creators` work. Set `VITE_API_BASE_URL` in the host's
  build environment.
- **Backend host**: run `uvicorn app.main:app --host 0.0.0.0 --port $PORT` from
  `backend/` with a persistent disk for SQLite, and set `FRONTEND_URL`,
  `DATABASE_URL`, and optional `GEMINI_API_KEY` / `GEMINI_MODEL` in host
  settings only. Saved plans survive a restart only with a persistent disk; on
  free hosting without one they can reset. The tracked model artifact makes
  `/health` report `predictor_mode: "trained_model"` / `trained_model: true`
  without training at boot.

## Why each tool is used

| Tool | Why it exists here |
|---|---|
| React + TypeScript + Vite | Fast, typed product UI for a multi-page, stateful planning workspace. |
| FastAPI + Pydantic | Small typed API with schema validation around the Python planning engine. |
| LightGBM | Handles non-linear tabular relationships in the 6-feature creator performance model on a small dataset. |
| Scikit-learn / joblib | Standard model pipeline support and artifact serialisation. |
| Split conformal calibration | Gives honest approximate 80% intervals without assuming normal errors. |
| Pandas / NumPy / PyArrow / DuckDB | Data preparation, aggregate feature building and fast local analysis of the parquet/pickle dataset. |
| Statsmodels | Interpretable exponential smoothing for short 11-topic Wikipedia attention series with rolling-origin backtests. |
| PuLP + HiGHS | Exact small/medium budget-allocation optimisation with constraints, mandatory/excluded creators and spend caps. |
| SQLite (stdlib) | Zero-service persistent campaign storage suitable for a single backend instance with a mounted disk. |
| Gemini API (optional) | Natural-language understanding and grounded conversation; deterministic fallback keeps the product usable without it or under free-tier limits. |
| React Router-free history API | The app needs only six routes and no extra routing dependency. |
| Recharts / Lucide React / Axios | Existing lightweight charting, icon and HTTP client already used by the frontend. |
| Pytest + Ruff + ESLint + Vite build | Fast reproducible checks for Python correctness/style and frontend lint/build. |
| `bwrap` sandbox scripts | Isolate loading the raw pickle with no network and only explicit output write paths. |
