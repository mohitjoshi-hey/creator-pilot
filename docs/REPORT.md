# Creator Pilot — Measured Report

As-of date: **2024-12-10**. All numbers below are measured outputs from the
repository scripts and tests; nothing is fabricated. `PARTIAL` and `NOT DONE`
items are marked explicitly.

## Requirement status summary

| # | Requirement | Status |
|---|-------------|--------|
| 1 | Dataset source verification, safe isolated loading, schema and privacy-safe evidence | DONE |
| 2 | Dataset feasibility (creator depth, observations, missing data) and gate decision | DONE |
| 3 | Target definition, chronological splits and leakage prevention | DONE |
| 4 | Trained ML predictor (Influencer Intel) | DONE |
| 5 | Uncertainty intervals, calibration and insufficient-history handling | DONE |
| 6 | Evaluation metrics and baselines (history, LLM, most-followed campaign) | PARTIAL — LLM baseline NOT RUN (no key) |
| 7 | PuLP campaign optimisation with constraints and simulated pricing | DONE |
| 8 | Prediction-sensitivity test proving prediction changes can change the plan | DONE |
| 9 | Three agents: Trend Scout, Influencer Intel, Campaign Auditor | DONE |
| 10 | Natural-language product flow, explanations and "why not" / "given up" / "prove wrong" | DONE |
| 11 | Human-in-the-loop revisions, approval, revision history and ₹10L → ₹6L demo | DONE |
| 12 | Conflict handling: rising topic + suspicious creator → cap, "Verify before paying", no accusation | DONE |
| 13 | As-of date, DUMMY/SIMULATED labels, privacy/security hygiene | DONE |
| 14 | Tests, CI, documentation and repo hygiene | DONE locally; remote CI run not verified |

---

## 1. Dataset source verification, safe loading, schema, privacy

**Status: DONE**

- Candidate B: Zenodo record 14602718 (`videos.pkl`, 62,370,491 bytes).
- MD5 verified actual = expected = `c87a70e4ff0c437d58513f5e60830225`.
- Pickle opcode scan allowlist passed; loaded only inside `bwrap`
  (`--unshare-net --unshare-pid`, empty environment, read-only repo bind,
  writable output dirs only). `CP_SANDBOX=1` enforced by scripts.
- 62,389 rows, 9 columns: `title`, `view_timeseries`, `thumbnail_url`,
  `video_id`, `subscribers`, `channel_title`, `category`, `blacklisted`,
  `duration`. **No upload-date column.**
- Committed research evidence contains aggregates only. Committed demo catalog
  uses pseudonymous IDs `CP-001`…`CP-029`; raw files and model artifact are
  gitignored.

Proving command:

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/dataset_validation.py
backend/.venv/bin/python -m pytest -q backend/tests/test_dataset_artifacts.py
```

## 2. Dataset feasibility and gate decision

**Status: DONE**

Measured from `docs/research/dataset_validation.json`:

- Unique channels: 21,834 (median 1 video/channel, mean 2.86, max 199).
  Channels with ≥3 videos: 5,025; ≥5: 2,537; ≥10: 1,095; ≥20: 476.
- First-reading dates: 2024-09-30 → 2024-12-04 (59 distinct days); last
  observed reading 2024-12-20.
- Readings per video: min 1, median 24, mean 25.37, max 44; ≥7 readings: 61,704.
- Consecutive gaps: total 1,520,677; 1-day gaps 1,299,519; 2-day gaps 206,657;
  >1-day gaps 221,158; max gap 26 days.
- Approximate day-7 proxy (calendar delta 6 from first reading): 53,973 exact;
  7,855 nearest delta-5/7 fallback; 61,828 within ±1 day (99.1%).
  **Verified day-7 outcome: false**.
- Blacklisted `True`: 1,293 rows (2.07%); excluded from modelling.
- Duration (seconds): 60,975 non-null, 1,414 missing, p10 27, median 211,
  p90 2,964.2, max 3,506,986; ≤60s 17,918.
- Subscribers: 62,389 non-null, median 369,000, min 8,460, max 333,000,000.
  Subscribers are captured in the same fetch as the first view reading
  (post-upload), documented as a limitation.
- Dataset gate rule: test period must have ≥100 creators with ≥3 usable earlier
  videos. Measured: **367 creators → PASS**. No YouNiverse fallback needed.

Proving command: same as section 1.

## 3. Target definition, splits and leakage prevention

**Status: DONE**

Target: `log1p(views at calendar delta 6 from first reading)` — an
**APPROXIMATE day-7 proxy**, never verified day-7 views.

Chronological splits with non-overlapping outcome windows (delta 6 + strict):

| Split | First-reading window | Outcome window end | Videos | Creators | Exact targets (all rows) | Rows with ≥1 usable earlier | Rows/creators with ≥3 usable earlier |
|---|---|---|---|---|---|---|---|
| Train | 2024-09-30 → 2024-11-10 | 2024-11-16 | 17,804 | 7,123 | 14,721 | 0 / 0 | 0 / 0 |
| Calibration | 2024-11-17 → 2024-11-23 | 2024-11-29 | 19,667 | 8,008 | 19,346 | 539 / 14 | 167 / 2 |
| Test | 2024-11-30 → 2024-12-04 | 2024-12-10 | 7,464 | 3,303 | 5,988 | 3,568 / 1,229 | 2,221 / 367 |

Purge gaps: 7 days train→calibration and 7 days calibration→test. History
eligibility requires the earlier video's outcome window (`d0 + 6`) to finish
strictly before the target video's `d0`. Model features exclude target views,
same-period sibling outcomes and future information; only title length/word
count are used from text. Train has 0 usable-history rows because of the
dataset's scan-wave structure; documented as a limitation.

Proving command:

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/dataset_validation.py
backend/.venv/bin/python -m pytest -q backend/tests/test_dataset_artifacts.py -k "validation or model_eval"
```

## 4. Trained ML predictor (Influencer Intel)

**Status: DONE (with documented limitations)**

- Model: LightGBM regressor, 300 estimators, learning rate 0.05, 31 leaves,
  min child samples 20, subsample 0.9, colsample 0.9, random state 42.
- Features (6): `log_subscribers`, `log_duration`, `duration_missing`,
  `category_id`, `title_chars`, `title_words`.
- Rows after excluding blacklisted/invalid targets: train 14,560; calibration
  19,111; test 5,954.
- Artifact: `backend/models/creator_pilot_model.joblib` (gitignored). API
  serves `MODEL (APPROXIMATE DAY-7 PROXY)` when present, otherwise falls back to
  a labelled `DUMMY` predictor.
- Per-creator feature explanations use LightGBM `pred_contrib`; history
  comparison reports insufficient history when fewer than 3 completed earlier
  approximate outcomes exist.

Proving command:

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/train_model.py
```

## 5. Uncertainty intervals, calibration and insufficient history

**Status: DONE**

- Split-conformal 80% intervals calibrated only on calibration residuals:
  finite-sample quantile level 0.800063, conformal quantile
  `q = 2.38761` log1p units, mean interval width `4.77522` log1p units.
- Calibration (n = 19,111): MAE 1.46656, RMSE 1.86718, coverage 0.80012.
- Test overall (n = 5,954): MAE **1.47038**, RMSE **1.85957**, median absolute
  error 1.24358, 80% interval coverage **0.80904** (80.9%), mean width 4.77522,
  mean bias −0.13312.

Test performance by history availability (approximate day-7 proxy):

| History group | n | Model MAE | Model RMSE | Model coverage | Recent-creator-avg MAE | Global-train-mean MAE |
|---|---:|---:|---:|---:|---:|---:|
| 0 usable earlier (insufficient) | 3,385 | 1.52338 | 1.91745 | 0.78818 | 1.87065 | 1.87065 |
| 1–2 usable earlier (limited) | 955 | 1.41740 | 1.82288 | 0.83874 | **1.03499** | 1.84099 |
| ≥3 usable earlier (sufficient) | 1,614 | 1.39057 | 1.75484 | 0.83519 | **1.25810** | 1.83171 |
| All rows | 5,954 | 1.47038 | 1.85957 | 0.80904 | 1.57056 | 1.85534 |

Honest finding: the metadata-only model beats creator-history and global-mean
baselines overall and for creators with no history, but **loses to the recent
creator-average baseline when 1+ usable earlier outcomes exist** (1–2 history:
1.417 vs 1.035 MAE; ≥3: 1.391 vs 1.258 MAE). This is a real limitation of
excluding view-history features from the model and should be addressed by a
future history-aware model with strict temporal validation.

Proving command: training script above (writes `docs/research/model_eval.json`).

## 6. Baselines and evaluation

**Status: PARTIAL — creator-history and campaign baselines measured; LLM
guessing baseline NOT RUN because no API key was available.**

- **Creator-history baseline**: recent average of eligible earlier outcomes
  (up to 5 most recent); falls back to global train mean when no history.
  Test all-rows MAE 1.57056 vs model 1.47038; see section 5 for history groups.
- **LLM-guess baseline**: `scripts/llm_baseline.py` checks runtime
  `GEMINI_API_KEY` without printing it. In this environment it recorded:
  `{"status": "NOT RUN", "reason": "GEMINI_API_KEY is not present in the
  environment."}` in `docs/research/llm_baseline.json`. No simulated LLM numbers
  were invented.
- **Campaign-level baseline on test period** (2,622 creators with an exact
  test-period target; budget ₹10,00,000; same SIMULATED price formula; earliest
  test video per creator; blacklisted excluded). Realised values are
  approximate day-7 proxies:

| Campaign | Creators | Simulated spend | Remaining | Predicted total views | Realised total views proxy | Realised mean | Realised median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Our model-optimised PuLP picks | 8 | ₹999,000 | ₹1,000 | 1,268,415.9 | 7,476,188.0 | 934,523.5 | 558,201.0 |
| Most-followed greedy baseline | 6 | ₹999,000 | ₹1,000 | 438,961.1 | **70,485,469.0** | 11,747,578.2 | 70,032.0 |

Honest finding: our model-optimised picks **did not beat** the most-followed
baseline on realised total views in this single test-period snapshot. The
most-followed baseline captured extreme upper-tail creators; our picks had a
higher realised median (558,201 vs 70,032) but far lower total. This is a
negative measured result and is not hidden. The required comparison test
enforces that the measurement exists and uses the same budget/spend.

Proving commands:

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/train_model.py
backend/.venv/bin/python scripts/llm_baseline.py
backend/.venv/bin/python -m pytest -q backend/tests/test_dataset_artifacts.py -k "model_eval or campaign_baseline"
```

## 7. PuLP campaign optimisation

**Status: DONE**

- Real PuLP model solved with HiGHS (`highspy==1.16.1`).
- Binary creator selection, budget constraint, mandatory inclusions, exclusions,
  conflict spend caps, priority-weighted predicted views objective.
- Validation errors for unknown creators, mandatory + excluded overlap, cost of
  mandatory creators exceeding budget, and infeasible solver statuses.
- Pricing is explicitly `SIMULATED`: `round_to_1000(min(175000, 12000 + 0.04 *
  subscribers))`.

Proving command:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_optimizer.py
```

## 8. Prediction-sensitivity test

**Status: DONE**

Tests demonstrate that changing predictions changes the selected plan:

- `test_changing_predictions_changes_plan`: identical prices/budget, swapping
  which candidate has higher predicted views swaps the selected creator
  (`CP-001` → `CP-002`).
- `test_service_plan_changes_when_predictor_predictions_change`: two predictor
  implementations with different high-value creators produce different selected
  creator sets through the full campaign service.

Proving command:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_optimizer.py -k "predictions"
```

## 9. Three agents

**Status: DONE**

- **Trend Scout**: Wikimedia Pageviews snapshot through as-of date
  2024-12-10; Statsmodels `ExponentialSmoothing` on `log1p` daily pageviews,
  14-day horizon. Measured forecasts (14-day forecast mean vs last-14-day mean):
  Artificial intelligence **+10.59% rising** (10,750.9 → 11,889.6); Electric
  vehicle **+8.02% rising** (858.8 → 927.6); Physical fitness **+1.88% stable**;
  Video game **+1.52% stable**; Personal finance **−3.83% stable**.
  Clearly labelled Wikipedia attention proxy only.
- **Influencer Intel**: trained predictor, 80% intervals, feature contributions,
  history comparison, honest insufficient-history messaging.
- **Campaign Auditor**: content classification, brand relevance score/reasons,
  unusual-pattern flags (median day-6/day-0 growth ratio > 40 or max
  day-over-day jump > 8, low day completeness < 0.7), human-review assessment.
  Never accuses fraud. Catalog currently has 6 flagged profiles among 29.

Proving commands:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_agents_explanations.py
python3 scripts/fetch_trends.py   # network required to refresh snapshot
```

## 10. Natural-language product flow and explanations

**Status: DONE**

- One-sentence campaign input parsed by deterministic parser
  (`parse_method="deterministic_fallback"` without an API key); supports
  ₹/rs/inr, lakh/lac/crore/k/thousand/plain amounts, priorities, creator
  include/exclude directives, YouTube-only platform warning, missing-budget
  default warning.
- Optional Gemini intent parsing with deterministic fallback; `llm_available`
  is reported by `/health` without exposing the key.
- Plan UI shows budget, allocation, predicted views with 80% ranges, feature
  explanations, history caveats, simulated pricing labels, agent panels,
  conflict banners and revision history.
- Deterministic explanations: "Why not this creator?" with substitution
  trade-off; "What was given up?" with dropped/added creators and opportunity
  cost; "What could prove this wrong?" with lower-bound, insufficient-history,
  review-flag, trend-proxy and simulated-pricing falsification evidence.

Proving commands:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_parser.py backend/tests/test_api.py backend/tests/test_agents_explanations.py
cd frontend && npm run lint && npm run build
```

## 11. Human-in-the-loop revisions, approval and demo scenario

**Status: DONE**

- Refinements: change budget, priorities, exclude creator, include mandatory
  creator; each creates a new immutable `PlanRevision`; approval marks the
  current revision approved while preserving history.
- Demo flow measured on trained model (29-creator catalog):
  - v1: budget ₹10,00,000; allocated ₹9,92,000; 28 creators; predicted total
    140,865.5 views (approximate day-7 proxy).
  - Refinement "Reduce budget to ₹6 lakh." → v2: budget ₹6,00,000; allocated
    ₹5,99,000; 18 creators; predicted total 118,249.5 views; predicted change
    −22,616; dropped creators include CP-010 (₹1,34,000), CP-008 (₹1,20,000),
    CP-001 (₹28,000), CP-014 (₹22,000) and six others.
- API flow tested end-to-end including approval and revision count.

Proving command:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_api.py backend/tests/test_agents_explanations.py -k "campaign or revision or approval"
```

## 12. Conflict handling

**Status: DONE**

- Rule: trend matched + rising direction AND Campaign Auditor requires review →
  conflict active; spend cap = 10% of current budget rounded to nearest ₹1,000;
  capped/blocked creators display "Verify before paying"; explanation includes
  both pieces of evidence and states it is a flag for human review, not an
  accusation.
- Measured for default demo goal (AI productivity app, ₹10 lakh):
  CP-011 (Science & Technology, matched to rising Artificial intelligence trend)
  conflict active with cap ₹1,00,000 for ₹1L budget; simulated price ₹30,000 so
  it remains selectable within cap (and at ₹6L the cap would be ₹60,000).
  CP-022, CP-029, CP-002, CP-027, CP-007 are auditor-flagged without an active
  rising-topic conflict.
- A test verifies conflict flags, cap math, verify-before-paying wording and
  that allocations respect caps.

Proving command:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_agents_explanations.py -k "conflict or auditor"
```

## 13. As-of date, labels, privacy and security

**Status: DONE**

- Single as-of date `2024-12-10` in `backend/app/core/config.py`, used for
  trend snapshot loading/filtering, campaign response and explanations. Test
  outcome windows end 2024-12-10, so no post-as-of outcomes influence planning.
- UI and API labels: `SIMULATED` pricing always; `MODEL (APPROXIMATE DAY-7
  PROXY)` or `DUMMY` prediction labels; trend panel states Wikipedia attention
  is only a proxy.
- Raw dataset, processed subset and model artifact are gitignored and not
  committed. Committed catalog/research use pseudonymous IDs and aggregate
  statistics only; tests assert no forbidden raw fields.
- No secrets committed; optional Gemini key read only from runtime environment
  and never printed/logged. Sandbox runs with empty environment.

Proving command:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_dataset_artifacts.py
git status --short
```

## 14. Tests, CI, documentation and repository hygiene

**Status: DONE locally (18 backend tests; frontend lint/build pass; GitHub
Actions workflow added but its remote run is not verified). Submission ZIP,
PDF presentation and demo video: NOT DONE (not produced in this milestone).**

- Backend tests (18 passed): parser, optimizer budget/mandatory/excluded/cap
  and prediction sensitivity, conflict/auditor/history/explanations/revisions/
  approval, API health and ₹10L→₹6L flow/approval, dataset/model/campaign
  evidence and privacy checks.
- Local checks run:
  - `cd backend && .venv/bin/python -m ruff check ../scripts && .venv/bin/python -m ruff format --check ../scripts` → clean.
  - `backend/.venv/bin/python -m ruff check .` → all checks passed.
  - `backend/.venv/bin/python -m ruff format --check .` → formatted.
  - `backend/.venv/bin/python -m pytest -q` → 18 passed.
  - `frontend: npm run lint` → clean; `npm run build` → built successfully
    (Vite warns bundle chunk >500 kB; not an error).
- CI: `.github/workflows/ci.yml` runs Python 3.14 Ruff lint/format/Pytest and
  Node 22 `npm ci`/lint/build.
- Commits made locally at logical milestones; no push performed.

Proving commands:

```bash
cd backend && .venv/bin/python -m ruff check . && .venv/bin/python -m ruff format --check . && .venv/bin/python -m pytest -q
cd ../frontend && npm run lint && npm run build
```

## Key limitations and assumptions

1. Candidate B has no upload timestamp; target is an approximate day-7 proxy
   (`delta 6` from first reading), not verified day-7 performance.
2. Subscriber counts are post-upload crawl observations, not historical
   as-of-upload snapshots.
3. Train period has zero usable-history rows; history comparison is feasible
   only in calibration/test. The model beats history baselines overall but
   loses to recent creator averages when ≥1 earlier outcome exists.
4. Campaign-level test result was negative vs the most-followed baseline on
   realised total views; reported honestly.
5. LLM guessing baseline is NOT RUN without `GEMINI_API_KEY`; deterministic
   parsing is fully functional without an LLM.
6. All creator prices are SIMULATED and the 29-creator demo catalog is a
   pseudonymous aggregate subset; it is not a live marketplace.
7. Wikipedia pageview attention is only a proxy for creator opportunity.
8. Auditor flags are human-review signals, not accusations of fraud.

## Codebase review verification (2026-12-28)

A full-codebase review re-checked the committed evidence files against this
report and re-ran the backend test suite (`18 passed`). The measured values in
sections 1–14 match `docs/research/dataset_validation.json` and
`docs/research/model_eval.json`. No model, pricing, split or application code
was changed by the review. The consolidated research synthesis is in
`docs/research/RESEARCH.md`; the overall conclusions and readiness assessment
are in `docs/CONCLUSION.md`.

