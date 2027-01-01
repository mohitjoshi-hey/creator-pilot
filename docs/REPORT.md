# Creator Pilot — Measured Report

As-of date: **2024-12-10**. Last updated: **2027-01-01** for the Prompt 6
hardening pass and topic-label limits; core evidence remains the Prompt 5
history-aware blend evaluation. Every number below is a measured output from the
repository scripts and tests in `docs/research/`; nothing is fabricated.
`PARTIAL` and pending items are marked explicitly.

## Requirement status summary

| # | Requirement | Status |
|---|-------------|--------|
| 1 | Dataset source verification, safe isolated loading, schema and privacy-safe evidence | DONE |
| 2 | Dataset feasibility (creator depth, observations, missing data) and gate decision | DONE |
| 3 | Target definition, chronological splits and leakage prevention | DONE |
| 4 | Trained ML predictor (Influencer Intel), now with history-aware blend | DONE |
| 5 | Uncertainty intervals, calibration and insufficient-history handling | DONE |
| 6 | Prompt 5 evaluation: temporal test, history/LLM/campaign baselines, coverage, robustness, failure analysis | DONE (measured; negative results reported) |
| 7 | PuLP campaign optimisation with constraints and simulated pricing | DONE |
| 8 | Prediction-sensitivity test proving prediction changes can change the plan | DONE |
| 9 | Three agents: Trend Scout, Influencer Intel, Campaign Auditor | DONE |
| 10 | Natural-language product flow, explanations and "why not" / "given up" / "prove wrong" | DONE |
| 11 | Human-in-the-loop revisions, approval, revision history and ₹10L → ₹6L demo | DONE |
| 12 | Conflict handling: rising topic + suspicious creator → ₹0 hold, "Verify before paying", override after confirmed review | DONE |
| 13 | As-of date, DUMMY/SIMULATED labels, privacy/security hygiene | DONE |
| 14 | Tests, CI, documentation and repo hygiene | DONE locally; remote CI run not verified |
| 15 | Prompt 5 manual 50-label topic check | PENDING manager hand-review; titles are in the git-ignored file listed in `docs/research/topic_manual_check_50.json` |

---

## 1. Dataset source verification, safe loading, schema, privacy

**Status: DONE**

- Fixed-age YouTube dataset: Zenodo record 14602718 (`videos.pkl`, 62,370,491 bytes).
- MD5 verified actual = expected = `c87a70e4ff0c437d58513f5e60830225`.
- Pickle opcode scan allowlist passed; loaded only inside `bwrap`
  (`--unshare-net --unshare-pid`, empty environment, read-only repo bind,
  writable output dirs only). `CP_SANDBOX=1` enforced by scripts.
- 62,389 rows, 9 columns: `title`, `view_timeseries`, `thumbnail_url`,
  `video_id`, `subscribers`, `channel_title`, `category`, `blacklisted`,
  `duration`. **No upload-date column.**
- Committed research evidence contains aggregates only. The committed catalog
  in `backend/app/data/demo_creators.json` has **2,622** pseudonymous profiles
  (`CP-001`…`CP-2622`), matching the current test-period pool; raw files remain
  gitignored while the trained model artifact is tracked with CC BY 4.0
  attribution.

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
  Subscribers are captured in the same crawl as the first view reading
  (**after upload**), documented as a temporal limitation.
- Dataset gate rule: test period must have ≥100 creators with ≥3 usable earlier
  videos. Measured: **367 creators → PASS**. No YouNiverse fallback needed.

## 3. Target definition, splits and leakage prevention

**Status: DONE**

Target: `log1p(views at calendar delta 6 from first reading)` — an
**APPROXIMATE DAY-7 PROXY**, never verified day-7 views.

Chronological splits (model rows after excluding blacklisted/invalid targets):

| Split | First-reading window | Outcome window end | Model rows | Creators | Usable-history rows |
|---|---|---|---:|---:|---:|
| Train | 2024-09-30 → 2024-11-10 | 2024-11-16 | 14,560 | 5,713 | 0 |
| Calibration | 2024-11-17 → 2024-11-23 | 2024-11-29 | 19,111 | 7,805 | 537 |
| Test | 2024-11-30 → 2024-12-04 | 2024-12-10 | 5,954 | 2,622 | 2,569 |

The wider pre-filter validation counts (including rows without valid model
features) are 17,804 / 19,667 / 7,464 videos; exact proxy target rows are
14,721 / 19,346 / 5,988. Purge gaps are 7 days train→calibration and 7 days
calibration→test. History eligibility requires the earlier video's outcome
window (`d0 + 6`) to finish strictly before the target video's first reading
(`earlier_d0 + 6 < target_d0`). Model features exclude target views,
same-period sibling outcomes and future information; only title length/word
count are used from text. Train has **0 usable-history rows** because of the
dataset's scan-wave structure; documented as a limitation.

Test-period creator pool: **2,622** creators. Of these, **2,174** catalog
profiles have at least one completed earlier approximate day-7 outcome in the
catalog history fields (placement truth: view-based history only includes
windows completed before the as-of date); 448 have none. The test-row history
groups are 0: 3,385 rows, 1–2: 955 rows, ≥3: 1,614 rows.

Proving command:

```bash
python3 scripts/run_evaluation.py
```

## 4. Trained ML predictor and Prompt 5 history-aware blend

**Status: DONE (with documented limitations)**

### Model

- LightGBM regressor: 300 estimators, learning rate 0.05, 31 leaves, min child
  samples 20, subsample 0.9, colsample 0.9, random state 42. Fitted on train
  only.
- Features (6): `log_subscribers`, `log_duration`, `duration_missing`,
  `category_id`, `title_chars`, `title_words`.
- Excluded: target and any target-video view readings, title/name text (only
  length/word count used), future or same-period sibling outcomes.
- Per-creator feature explanations use LightGBM `pred_contrib`; history
  comparison reports insufficient history when fewer than 3 completed earlier
  approximate outcomes exist.
- Artifact: `backend/models/creator_pilot_model.joblib` (tracked under CC BY
  4.0 attribution; numeric parameters and aggregate metadata only). API serves
  `MODEL (APPROXIMATE DAY-7 PROXY)` when present, otherwise falls back to a
  labelled `DUMMY` predictor.

### Blend formula

```
blend = w(n) * recent_creator_average + (1 - w(n)) * model    in log1p space
```

- `n` = earlier videos by the same pseudonymous channel whose approximate
  day-7 outcome window completed strictly before the target first reading.
- `recent_creator_average` = mean of up to the **5** most recent eligible
  earlier outcomes in `log1p` space.
- `w(0) = 0` (model only); `w(n) = w* = 0.40` for all `n ≥ 1`.
- The same formula and shared module (`backend/app/ml/blend.py`) are used by
  `scripts/train_model.py` and the deployed `TrainedPredictor`; catalog native
  profiles carry `history_recent_avg_views_proxy` for the recent-5 window.

### Pre-test method and calibration split

`docs/EVALUATION_METHOD.md` records the method fixed before the final test run.
Train has no usable-history rows; calibration creators were split
deterministically by double-hash parity:
`channel_hash = sha256(channel_title)`,
`int(sha256(channel_hash)[:2], 16) % 2`:

| Calibration group | Creators | Rows | History creators | History rows | Role |
|---|---:|---:|---:|---:|---|
| A (parity 0) | 3,842 | 9,446 | 9 | 365 | Choose `w*` from grid 0.00–1.00 by MAE on history rows |
| B (parity 1) | 3,963 | 9,665 | 5 | 172 | Fit split-conformal 80% quantile once using `w* = 0.40` |

Group A selected `w* = 0.40` with MAE **1.05156** on its 365 history rows
(n distribution 1: 123, 2: 76, 4: 7, 9: 159). Group B has 172 history rows from
5 creators, all with `n = 1`; conformal quantile **`q = 2.36933`** log1p units,
finite-sample level **0.800103**, group B calibration MAE 1.45838, RMSE 1.83972,
coverage **0.80021**, mean width **4.73866**.

Caveats recorded in `docs/research/model_eval.json`:

- Train has no usable-history rows; `w*` was selected on only 9 calibration
  creators (365 rows), dominated by one high-history creator.
- The two calibration creator groups are disjoint, but history rows come from
  very few creators, so the weight and coverage are fragile.
- Earlier metadata-only test results had already been seen before this blend
  evaluation; this is not a blind confirmatory test of the blend.
- Subscriber counts were captured after upload, not at historical as-of-upload
  time.

## 5. Test metrics and 80% coverage (final test run, n = 5,954)

**Status: DONE**

Test overall (`docs/research/model_eval.json`):

| Metric | Blended model | Model-only point | Recent-creator-avg baseline | Global train mean |
|---|---:|---:|---:|---:|
| n | 5,954 | 5,954 | 5,954 | 5,954 |
| MAE (log1p) | **1.37637** | 1.47038 | 1.57056 | 1.85534 |
| RMSE (log1p) | **1.76428** | 1.85957 | 2.06163 | 2.32615 |
| Median abs error | 1.14030 | 1.24358 | 1.20932 | 1.53085 |
| Mean bias (y − pred) | −0.12792 | −0.13312 | −0.09428 | +0.02070 |
| 80% coverage | **0.83020** | — | — | — |
| Mean 80% width (log1p) | 4.73866 | — | — | — |

Coverage and error by history availability:

| History group | n | Blended MAE | Blended RMSE | Blended coverage 80% | Mean width | Model-only MAE | Recent-avg MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 usable earlier (insufficient) | 3,385 | 1.52338 | 1.91745 | 0.78405 | 4.73866 | 1.52338 | 1.87065 |
| 1–2 usable earlier (limited) | 955 | 1.11774 | 1.48398 | 0.90995 | 4.73866 | 1.41740 | **1.03499** |
| ≥3 usable earlier (sufficient) | 1,614 | **1.22108** | 1.57118 | 0.87980 | 4.73866 | 1.39057 | 1.25810 |
| All rows | 5,954 | **1.37637** | 1.76428 | 0.83020 | 4.73866 | 1.47038 | 1.57056 |

Honest reading:

- The blend improves all-row MAE over both model-only (1.37637 vs 1.47038) and
  recent-average (1.37637 vs 1.57056), and beats recent-average for creators
  with ≥3 earlier videos (1.22108 vs 1.25810).
- It still **loses to recent-average for 1–2 earlier videos** (1.11774 vs
  1.03499).
- The single global conformal quantile is not group-conditional: coverage is
  78.4% for zero-history rows, 91.0% for 1–2 history rows and 88.0% for ≥3
  history rows, while overall it is 83.0% (nominal 80%).
- The all-row MAE remains high; this is an approximate day-7 proxy task with
  wide view-count dispersion, not precise view forecasting.

## 6. Prompt 5 required checks

### 6a. Later-post temporal test

**DONE.** Train uses older first-reading dates only; test uses later dates;
outcome windows do not overlap (7-day purge gaps); model features exclude
target views and future information; history requires each earlier video's
outcome window to close strictly before the target's first reading. Subscriber
counts were recorded in the same crawl as the first view reading, **after
upload**, and are disclosed as a temporal leak risk in the evidence and app
caveats. Assertions and leakage flags are all true in `model_eval.json`.

### 6b. Baselines: creator recent average and LLM guessing

**DONE.** Creator recent-average baseline uses the mean of up to 5 eligible
earlier `log1p` outcomes, falling back to the global train mean at `n = 0`. On
all test rows its MAE is 1.57056 (vs blended 1.37637); by history group see
section 5.

LLM guessing baseline uses the fixed random sample drawn before test results
were inspected: `random.Random(20261231)` selecting **n = 60** test rows
(57 unique creators, 25 rows with usable history). The prompt gives only the
same pre-target features and history information, never `target_log1p`. Three
batches of 20 calls were made to `gemini-3.5-flash-lite` with a 12-second
interval and retry on malformed/short responses; no simulated fallback was
used. Measured `docs/research/llm_baseline.json`:

| Method on the same n = 60 sample | MAE (log1p) | RMSE (log1p) | Mean bias (y − pred) |
|---|---:|---:|---:|
| **Blended model** | **1.34064** | **1.75949** | −0.21702 |
| Model-only point | 1.42951 | 1.86902 | −0.27847 |
| Recent-creator-avg baseline | 1.47679 | 1.85073 | −0.09261 |
| LLM guess (`gemini-3.5-flash-lite`, n = 60) | 1.72871 | 2.21322 | −0.94247 |

The LLM baseline ran successfully but was worse than the model and both
simple baselines on this sample (it over-predicted on average; negative
y − pred bias −0.94247).

### 6c. Coverage

**DONE.** Overall 80% interval coverage is **0.83020** (n = 5,954), with mean
width 4.73866 log1p units. By history group: 0 history 0.78405 (n = 3,385);
1–2 history 0.90995 (n = 955); ≥3 history 0.87980 (n = 1,614). See section 5.

### 6d. Campaign plan test vs most-followed baseline

**DONE — negative shared-cost result reported honestly.** Test candidate pool
= **2,622** creators with an exact test-period target; budget **₹10,00,000**;
same **SIMULATED** price formula; earliest test-period video per creator;
blacklisted excluded. Realised values are approximate day-7 proxies.

| Campaign | Creators | Simulated spend | Remaining | Predicted total views | Realised total views proxy | Realised mean | Realised median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Our blended model-optimised PuLP picks | 11 | ₹9,92,000 | ₹8,000 | 1,436,487.6 | 11,717,944.0 | 1,065,267.6 | **170,726.0** |
| Most-followed greedy baseline | 6 | ₹9,99,000 | ₹1,000 | 398,958.9 | **70,485,469.0** | 11,747,578.2 | 70,032.0 |
| Recent-average-optimised PuLP picks | 23 | ₹10,00,000 | ₹0 | 1,165,266.5 | 9,398,188.0 | 408,616.9 | 79,229.0 |

On this single test snapshot, our model-optimised plan **does not beat** the
most-followed baseline on realised total proxy views (11,717,944 vs
70,485,469), nor does the recent-average optimiser (9,398,188). The
most-followed baseline captures extreme upper-tail creators; our plan has a
higher realised median (170,726 vs 70,032). This negative result is kept and
not hidden. The campaign test uses the same budget and prices as the
most-followed baseline (not equal spend: each plan spends what its feasible
selection allows under the same budget and price list).

### 6e. Robustness: 500 random candidate pools of 200 creators

**DONE.** Seed `20261231`; same ₹10,00,000 budget and SIMULATED prices; model
and recent-average use PuLP and most-followed is greedy by subscribers. Win
rates share ties equally; strict win rate counts unique wins. The original
single result above is kept.

| Strategy | Median realised total proxy | Mean realised total proxy | p25 | p75 | Win rate | Strict win rate |
|---|---:|---:|---:|---:|---:|---:|
| Blended model | **1,850,178.0** | **7,998,762.0** | 1,109,925.2 | 3,524,760.0 | **0.558** | 0.558 |
| Most-followed | 1,625,308.0 | 7,474,679.5 | 541,427.2 | 2,853,106.8 | 0.236 | 0.236 |
| Recent-average | 1,213,615.5 | 1,886,091.0 | 875,322.5 | 1,826,052.8 | 0.206 | 0.206 |

Pairwise model vs most-followed across the 500 pools: **369 wins / 131 losses
/ 0 ties** (win rate 0.738). The model is stronger in the typical random pool
while still losing the specific single full-pool snapshot to an extreme
upper-tail observation.

### 6f. Failure analysis by category, size band and history count

**DONE.** All rows use the blended model on the 5,954 test rows; `n` sums to
5,954 for each breakdown.

Worst categories by MAE are Travel & Events (1.95020, coverage 63.0%),
Pets & Animals (1.73475, 75.6%), Film & Animation (1.52749, 76.6%) and News &
Politics (1.52346, 78.0%); best are Autos & Vehicles (1.11453, 92.8%) and
Gaming (1.14473, 88.7%). Complete category table:

| Category | n | MAE (log1p) | RMSE (log1p) | Coverage 80% | Mean bias |
|---|---:|---:|---:|---:|---:|
| Autos & Vehicles | 152 | 1.11453 | 1.40788 | 92.8% | +0.03673 |
| Comedy | 66 | 1.26226 | 1.66241 | 87.9% | +0.32227 |
| Education | 333 | 1.19441 | 1.56281 | 89.8% | −0.12609 |
| Entertainment | 1,274 | 1.45465 | 1.87331 | 82.0% | −0.00130 |
| Film & Animation | 175 | 1.52749 | 1.90915 | 76.6% | +0.13755 |
| Gaming | 759 | 1.14473 | 1.50107 | 88.7% | +0.02684 |
| Howto & Style | 309 | 1.36441 | 1.82773 | 84.1% | −0.24873 |
| Music | 521 | 1.32948 | 1.71339 | 82.9% | −0.04384 |
| News & Politics | 1,035 | 1.52346 | 1.88803 | 78.0% | −0.55633 |
| Nonprofits & Activism | 61 | 1.27028 | 1.59899 | 83.6% | −0.10124 |
| People & Blogs | 392 | 1.29170 | 1.68743 | 86.0% | +0.17231 |
| Pets & Animals | 45 | 1.73475 | 2.30889 | 75.6% | −0.38615 |
| Science & Technology | 143 | 1.37232 | 1.70473 | 82.5% | −0.06833 |
| Sports | 616 | 1.40181 | 1.72829 | 82.5% | −0.11296 |
| Travel & Events | 73 | 1.95020 | 2.33559 | 63.0% | −1.07451 |

| Size band (subscribers) | n | MAE | RMSE | Coverage 80% | Mean bias |
|---|---:|---:|---:|---:|---:|
| under 100k | 1,399 | 1.30238 | 1.71316 | 84.2% | −0.15213 |
| 100k to 500k | 2,054 | 1.39248 | 1.77379 | 82.7% | −0.14371 |
| 500k to 2m | 1,282 | 1.40039 | 1.78647 | 82.8% | −0.06076 |
| 2m and above | 1,219 | 1.40889 | 1.78243 | 82.4% | −0.14418 |

| History count band | n | MAE | RMSE | Coverage 80% | Mean bias |
|---|---:|---:|---:|---:|---:|
| 0 | 3,385 | 1.52338 | 1.91745 | 78.4% | −0.16566 |
| 1 | 631 | 1.12824 | 1.46925 | 91.4% | +0.11583 |
| 2 | 324 | 1.09728 | 1.51225 | 90.1% | −0.04249 |
| 3–5 | 464 | 1.04275 | 1.29313 | 93.3% | −0.01776 |
| 6+ | 1,150 | 1.29304 | 1.67032 | 85.8% | −0.21912 |

### 6g. One-command reproduction

```bash
python3 scripts/run_evaluation.py
```

This runs the sandboxed `scripts/train_model.py` evaluation (writing
`docs/research/model_eval.json` and the tracked model artifact) and then
runs `scripts/llm_baseline.py` on the fixed n = 60 sample, merging the LLM
status/result into `model_eval.json` and `docs/research/llm_baseline.json`.
With a runtime Gemini key it records `RUN`; without one it records `NOT RUN`
and never invents LLM numbers. The manual 50-label topic file is generated
separately by:

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/export_topic_manual_check.py
```

## 7. PuLP campaign optimisation and pricing

**Status: DONE**

- Real PuLP model solved with HiGHS (`highspy==1.16.1`).
- Binary creator selection, budget constraint, mandatory inclusions,
  exclusions, conflict spend caps, priority-weighted predicted views objective.
- Validation errors for unknown creators, mandatory + excluded overlap, cost of
  mandatory creators exceeding budget, and infeasible solver statuses.
- Pricing is explicitly `SIMULATED`:
  `round_to_1000(min(175000, 12000 + 0.04 * subscribers))`.
- In the 2,622-creator catalog, 174 creators (6.64%) reach the ₹1,75,000 price
  cap; catalog simulated prices range from ₹12,000 to ₹1,75,000 (median
  ₹22,000). All prices are simulated, not market quotes.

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
- `test_trained_predictor_uses_evaluated_blend_and_conformal_interval`: checks
  the deployed predictor uses the evaluated `w = 0.40` log-space blend and
  conformal interval formula.

Proving command:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_optimizer.py backend/tests/test_prediction_blend.py -k "prediction or blend"
```

## 9. Three agents

**Status: DONE**

- **Trend Scout:** 11 fixed topics from Wikipedia Pageviews through as-of date
  2024-12-10; Statsmodels `ExponentialSmoothing` on `log1p` daily pageviews,
  14-day horizon; bounded priority-weight multiplier 0.90–1.10; topics with
  median daily views under 100 and catch-all `other` have no trend effect.
  Measured: **Study +36.22% rising** (median 2,524.0; forecast mean 3,326 vs
  last-14 2,442); **Technology & AI +10.59% rising** (10,870.5; 11,890 vs
  10,751); Skincare +0.15% stable; Beauty +1.93% stable; Fitness +1.88%
  stable; Gaming +1.52% stable; Finance −3.83% stable; Food +3.45% stable;
  Travel +3.78% stable; Student life and Other have insufficient data/neutral
  effect. Rolling-origin backtest over 33 windows: model MAE 0.1684 vs naive
  0.1648, RMSE 0.2106 vs 0.2070, model wins 18 vs naive 15 — the model does
  not beat the naive baseline on mean error, reported honestly. Do not
  oversell Trend Scout: it is a bounded proxy signal, not a demonstrated edge.
  Wikipedia attention is only a proxy.
- **Influencer Intel:** trained LightGBM with history-aware blend, 80%
  split-conformal intervals, feature contributions, history comparison and
  honest insufficient-history messaging.
- **Campaign Auditor:** content classification, brand relevance score/reasons,
  unusual-pattern flags (median day-6/day-0 growth ratio > 40, max
  day-over-day jump > 8, or low day completeness < 0.7), human-review
  assessment. Never accuses fraud. Catalog currently has **54** flagged
  profiles among 2,622.

Proving commands:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_agents_explanations.py
backend/.venv/bin/python -m pytest -q backend/tests/test_prediction_blend.py
python3 scripts/fetch_trends.py   # network required to refresh snapshot
```

## 10. Natural-language product flow and explanations

**Status: DONE**

- One-sentence campaign input parsed by deterministic parser
  (`parse_method="deterministic_fallback"` without LLM availability); supports
  ₹/rs/inr, lakh/lac/crore/k/thousand/plain amounts, priorities, creator
  include/exclude directives, YouTube-only platform warning, missing-budget
  default warning.
- Optional Gemini intent parsing with deterministic fallback; `llm_available`
  and `llm_model` are reported by `/health` without exposing the key. Each
  Gemini call has a user-facing wait of `GEMINI_TIMEOUT_MS` (default `6000` ms)
  enforced by a daemon-thread wrapper; the SDK HTTP deadline stays at least
  `10000` ms because the SDK rejects shorter deadlines. Timeouts and failures
  fall back to deterministic output and log only the exception type.
- Plan UI shows budget, allocation, predicted views with 80% ranges, feature
  explanations, blend/history caveats, simulated pricing labels, agent panels,
  conflict banners and revision history.
- Plan-level bounds are explicitly labelled: **"Plain sum of per-creator 80%
  bounds; not a joint 80% plan interval."** The same note is carried in
  `PlanRevision.total_range_note`, `RevisionSummary.total_range_note`, the
  deterministic assistant answers and the Overview UI.
- Deterministic explanations: "Why not this creator?" with substitution
  trade-off; "What was given up?" with dropped/added creators and opportunity
  cost; "What could prove this wrong?" with lower-bound, insufficient-history,
  review-flag, trend-proxy and simulated-pricing falsification evidence.
- Agent effects are never forced: when Trend Scout or the Auditor changes no
  allocation for a brief, the UI labels that input's effect **"No change"** and
  the explanation says the plan is unchanged.

Proving commands:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_parser.py backend/tests/test_api.py backend/tests/test_agents_explanations.py backend/tests/test_prediction_blend.py
cd frontend && npm run lint && npm run build
```

## 11. Human-in-the-loop revisions, approval and demo scenario

**Status: DONE**

- Refinements: change budget, priorities, exclude creator, include mandatory
  creator; each creates a new immutable `PlanRevision`; approval marks the
  current revision approved while preserving history.
- Supported-spend rule: at least 70% of planned spend must go to creators
  whose category or tags support the campaign topic(s). If the target is
  unattainable, the optimiser maximises the attainable supported-spend share
  and states the shortfall; selected unsupported creators are clearly marked.
- Demo flow measured on the current trained blended model (2,622-creator
  catalog) under the 70% supported-spend rule:
  - AI-productivity brief v1: budget ₹10,00,000; allocated ₹9,99,000
    (remaining ₹1,000); **23** creators (18 supported, 5 unsupported);
    supported spend share **70.97%**; predicted total **425,613.8** approximate
    day-7 proxy views; plain sum of per-creator 80% bounds
    39,792.8–4,550,134.0.
  - Refinement "Reduce budget to ₹6 lakh." → v2: budget ₹6,00,000; allocated
    ₹5,98,000 (remaining ₹2,000); **17** creators (12 supported, 5
    unsupported); supported spend share **70.23%**; predicted total
    **258,575.9** views (change −167,037.9); plain sum of bounds
    24,172.8–2,764,402.5.
  - Dropped creators (pseudonymous IDs): CP-018, CP-044, CP-1131, CP-1188,
    CP-1475, CP-2138, CP-301. Added creator: CP-2446. Overlap = 16 creators.
  - Approval message: "Approved revision v2 (17 creators, ₹5,98,000 simulated
    spend)." Revision history is preserved.
- Brief sensitivity measured locally with the trained model and Gemini
  disabled under the same 70% rule: the sunscreen brief produced topics
  skincare/beauty/student life, 22 selected creators (16 supported, 6
  unsupported), ₹10,00,000 SIMULATED allocated, supported spend share
  **71.4%**, and 346,061.1 predicted proxy views (bounds
  32,352.0–3,699,687.8); its "Reduce budget to ₹6 lakh." refinement produced
  v2 with 20 selected creators (16 supported, 4 unsupported), ₹6,00,000
  allocated, **73.5%** supported spend, 259,709.7 predicted proxy views
  (change −86,351.4; bounds 24,276.2–2,776,551.9), dropping 4 and adding 2
  creators. The AI-productivity brief produced topics study/tech, 23 selected
  creators, ₹9,99,000 SIMULATED allocated, **70.97%** supported spend and
  425,613.8 predicted proxy views. Selected creator overlap and topic overlap
  between the sunscreen and AI-productivity v1 plans were both 0.
- Local deterministic timings (fresh process, Gemini disabled, 70% rule):
  AI-productivity create 1.87 s then refine 1.59 s; sunscreen create 1.50 s
  then refine 1.41 s. These local runs were under 3 s, but the under-3 s
  target is not guaranteed across cold starts.
- Live Gemini (`gemini-3.5-flash-lite`, earlier 2027-01-01 run before the 70%
  supported-spend rule; not re-run here): create wall 7.87 s (plan 2.23 s,
  solve 175 ms, `brief_source=ai`); refine wall 6.00 s (plan 1.64 s, solve
  122 ms, `assistant_source=ai`, v2). An earlier live run measured 5.36 s
  create and 8.54 s refine. The under-3 s target is **not met** when live
  Gemini latency is included; worst-case wait when Gemini stalls is the 6 s
  user timeout plus deterministic plan time, then fallback.
- Gzip (`GZipMiddleware(minimum_size=1000)`) reduces wire bytes without
  changing payload contents: measured locally under the 70% rule,
  AI-productivity create 308,074 B decoded → 22,971 B gzipped (≈13.4×
  smaller) and refine 276,027 B → 21,924 B; sunscreen create 253,627 B →
  20,108 B and refine 242,286 B → 20,377 B. Earlier live wire measurements
  were 248,744 B → 19,762 B (create) and 234,197 B → 19,247 B (refine). The
  decoded JSON payload is still large; gzip improves transfer size only.

Proving command:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_api.py backend/tests/test_agents_explanations.py -k "campaign or revision or approval"
```

## 12. Conflict handling

**Status: DONE**

- Rule: matches a rising trend (`≥ +5%` 14-day forecast) AND Campaign Auditor
  requires review → conflict active. The creator is held at a **₹0 spend cap**
  (not selectable), displays **"Verify before paying"**, and the explanation
  shows both pieces of evidence and states it is a flag for human review, not
  an accusation. The manager may override only after explicitly confirming a
  human review; override creates a new revision, makes the creator eligible
  and keeps the original evidence visible. (This ₹0 hold rule supersedes the
  earlier 10%-of-budget cap described in older drafts, which did not block
  normally priced creators.)
- Default demo goal (AI productivity app, ₹10 lakh, topics study + tech)
  measured with the trained model: 54 catalog profiles carry auditor flags;
  **6** relevant rising-topic + flagged creators are active conflicts and are
  held at ₹0: CP-966, CP-753, CP-2174, CP-1368, CP-1706 and CP-865.
- Tests verify zero cap, verify-before-pay wording, non-accusatory wording,
  override confirmation behaviour and that conflicting creators are blocked.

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
  is only a proxy. Blend caveats state the point estimate blends model and
  recent creator average with `w = 0.40` when history exists (model only at
  `n = 0`).
- Raw dataset and processed subset are gitignored and not committed. The
  trained model artifact is tracked under CC BY 4.0 attribution and contains
  only numeric parameters and aggregate metadata. Committed catalog/research
  use pseudonymous IDs and aggregate statistics only; tests assert no forbidden
  raw fields. The 50-label manual topic check stores titles only in git-ignored
  `backend/data/processed/topic_manual_check_titles_50.json`.
- No secrets committed; optional Gemini key read only from runtime environment
  and never printed/logged. Sandbox runs with empty environment.

Proving command:

```bash
backend/.venv/bin/python -m pytest -q backend/tests/test_dataset_artifacts.py
git status --short
```

## 14. Topic label manual check and self-consistency wording

**Status: PENDING USER REVIEW for the 50-label manual check; wording fixed.**

- The previous 27/30 recheck compared Gemini labels with Gemini labels on the
  same titles. It is a **self-consistency recheck, not ground-truth accuracy**;
  the script and documentation now call it that.
- `docs/research/topic_manual_check_50.json` contains 50 pseudonymous labels
  sampled deterministically across the 11 fixed topics (seed `20261231`), with
  null `manual_topic` and `manual_correct` fields and no titles/names.
- Up to 10 titles per sampled creator are stored only in the git-ignored
  `backend/data/processed/topic_manual_check_titles_50.json` for the manager
  to check by hand. Report disagreements using pseudonymous `CP-…` IDs only;
  never copy titles or channel names into committed docs, UI, API logs or chat.

## 15. Tests, CI, documentation and repository hygiene

**Status: DONE locally; remote CI run not verified.**

- Backend tests: **164 passed** (`DATABASE_URL=:memory: .venv/bin/python -m
  pytest -q`). Coverage includes parser, optimizer budget/mandatory/excluded/cap
  and prediction sensitivity, 70% category/tag supported-spend rule and
  fallback/marking, conflict/auditor/history/explanations/revisions/approval,
  API health and ₹10L→₹6L flow/approval, dataset/model/campaign evidence,
  Prompt 5 blend/calibration/robustness/failure/privacy checks, plan-sum
  wording and Prompt 6 hardening checks.
- Local checks:
  - Backend Ruff lint and format checks → clean (after final code/test edits).
  - Backend pytest → `164 passed`.
  - Frontend `npm run lint` → clean; `npm test` → `36 passed`; `npm run build`
    → built successfully with no chunk-size warning (lazy-loaded Insights page;
    main JS 403 kB, lazy Insights 439 kB).
  - Fresh-clone verification from the README commands: dependencies installed,
    backend `/health` returned `trained_model: true` and `llm_available: false`
    with Gemini unset, HTTP create → refine → approve succeeded and survived a
    backend restart through SQLite, and Vite preview served the app shell for
    `/creators` and all product routes.
  - Headless Chrome click checks (Prompt 6, local backend + production preview):
    opening `/` with no campaign showed the planner brief; generating the AI
    brief created v1; creator search for `skincare` returned 8 matches; the
    conflict override button on CP-966 created revision v2 with
    `override_applied=true`; chat answered “Why this creator? CP-1475” and a
    free-text go-live what-if without changing the plan; refreshing `/overview`,
    `/creators`, `/campaign-insights`, `/campaign-history`, `/campaign-planner`
    and `/methodology` succeeded; `/definitely-wrong-address` fell back to
    Overview; after restarting the backend on the same SQLite file, reload
    restored revision v2 with no error; runtime exceptions = 0.
- CI: `.github/workflows/ci.yml` runs Python 3.14 Ruff lint/format/Pytest and
  Node 22 `npm ci`/lint/`npm test`/build. Remote GitHub Actions run is not
  verified here.
- Drafted deployment-readiness documents: `docs/SYSTEM_DESIGN.md`,
  `docs/SUBMISSION_REPORT.md` and `docs/VIDEO_SCRIPT.md`. The live hosted URL,
  PDF export and recorded two-minute video still require the submission account
  and private-window verification. Each chat message makes at most two Gemini
  calls; free-tier quota errors activate a cooldown, deterministic fallback and
  a visible notice.

Proving commands:

```bash
cd backend && .venv/bin/python -m ruff check . && .venv/bin/python -m ruff format --check . && .venv/bin/python -m pytest -q
cd ../frontend && npm run lint && npm test && npm run build
```

## Key limitations and assumptions

1. The fixed-age YouTube dataset has no upload timestamp; target is an approximate day-7 proxy
   (`delta 6` from first reading), not verified day-7 performance.
2. Subscriber counts are post-upload crawl observations, not historical
   as-of-upload snapshots.
3. Train period has zero usable-history rows; the blend weight comes from 9
   calibration creators (365 history rows) and conformal calibration history
   from 5 creators (172 rows), dominated by few creators. Earlier metadata-only
   test results had already been seen before this blend evaluation.
4. The blend improves overall MAE but still loses to recent-average for 1–2
   earlier videos (1.11774 vs 1.03499 MAE); interval coverage is miscalibrated
   by history group (78.4% / 91.0% / 88.0%).
5. Campaign-level single test result is negative vs the most-followed baseline
   on realised total proxy views (11,717,944 vs 70,485,469), while the 500-pool
   robustness check favours the model (higher median and 0.558 win rate). Both
   are reported honestly.
6. LLM baseline is measured on n = 60 fixed sample and is worse than the model
   and simple baselines; optional Gemini parsing requires a runtime key and can
   add network latency.
7. All creator prices are SIMULATED and the 2,622-creator catalog is a
   pseudonymous aggregate pool, not a live marketplace.
8. Wikipedia pageview attention is only a proxy for creator opportunity.
9. Auditor flags are human-review signals, not accusations of fraud.
10. Manual 50-label topic check is still pending manager review; the earlier
    27/30 number is Gemini self-consistency, not accuracy.

**Weight sensitivity:** an earlier calibration-only run with a different creator split chose w=0.85 (212 history rows); the final split chose w=0.40. No test data was used in either, but the weight depends strongly on the split.

### Limits — topic labelling and fresh-50 review (Prompt 6 item 16)

- The 2,622-creator catalog topic distribution is heavily imbalanced and
  `other` dominates: `other` 1,177, `gaming` 476, `tech` 207, `fitness` 173,
  `travel` 171, `food` 115, `finance` 98, `beauty` 93, `study` 79,
  `student life` 25, `skincare` 8. Catalog metadata records 710
  keyword-labelled and 1,912 Gemini-labelled creators.
- A review of the original 50-label sample flagged many likely mislabels, some
  high-confidence (such as children's cartoons as travel and dance/craft
  channels as beauty or study). These labels feed the campaign relevance
  filter.
- Attempts to improve the labels (a keyword relabel v2 and a Gemini audit)
  worsened label coverage and were rejected; `scripts/build_demo_catalog.py`
  and `backend/app/data/demo_creators.json` were left unchanged.
- The original sample in `docs/research/topic_manual_check_50.json` is
  untouched with null manual fields. No improved labelling was evaluated on a
  fresh 50-creator sample, and the views model was not changed. This remains a
  documented limitation; no claim of improved topic accuracy or human
  ground-truth accuracy is made.

### Limits — response time and size (Prompt 6 item 22)

- The under-3 s plan target is **not** guaranteed with live Gemini: measured
  7.87 s create and 6.00 s refine wall time. A stalled Gemini call waits up to
  the 6 s user timeout plus deterministic plan time before falling back.
- Local deterministic requests mostly ran under 3 s, but one cold create
  measured 3.04 s. Gzip reduces wire transfer to about 18–20 KB, while the
  decoded JSON payload remains about 225–249 KB; results are unchanged.
