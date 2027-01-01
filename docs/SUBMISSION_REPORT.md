# Creator Pilot — Submission Report

**As-of date:** 2024-12-10 · **Measured on:** 2027-01-01 · **Product:** AI-native
creator campaign planning and optimisation for YouTube (India, INR).

Creator Pilot turns one natural-language campaign brief into a budgeted,
explainable creator plan. The manager can question it, change budget or
constraints, compare revisions and approve the final plan. All numbers come from
the dataset, the trained model, deterministic agents or the manager; the
optional language model only understands language and explains supplied values.
No result below is estimated or fabricated.

## 1. Data and preparation

**Source and licence.** The fixed-age YouTube dataset is Zenodo record
[14602718](https://zenodo.org/records/14602718), “YouTube Videos With View Count
Time Series”, DOI `10.5281/zenodo.14602718`, licensed **Creative Commons
Attribution 4.0 International (CC BY 4.0)** as recorded in DataCite metadata.
The file is `videos.pkl` (62,370,491 bytes; MD5
`c87a70e4ff0c437d58513f5e60830225`). Raw data and temporary title files are
gitignored; the raw pickle is loaded only inside the `bwrap` sandbox with no
network and an empty environment.

**Schema and feasibility.** The dataset has 62,389 videos and 9 columns,
including a view-count time series, subscribers, category, duration and
blacklist flag. **There is no upload-date column**. Readings per video range
from 1 to 44 (median 24); first-reading dates span 2024-09-30 to 2024-12-04.
There are 21,834 unique channels (median 1 video/channel); 5,025 channels have
≥3 videos and 2,537 have ≥5. Blacklisted rows (1,293; 2.07%) are excluded.

**Target and proxy.** The target is
`log1p(views at calendar delta 6 from the first reading)` — an
**APPROXIMATE DAY-7 PROXY**, not verified day-7 views. 53,973 videos have the
exact delta-6 reading and 61,828 (99.1%) are within ±1 day. The feasibility
gate required ≥100 test-period creators with ≥3 usable earlier videos; measured
result was **367 creators → PASS**, so no YouNiverse fallback was needed.

**Splits and leakage control.** Chronological splits have 7-day purge gaps:

| Split | First-reading window | Outcome window end | Rows | Creators |
|---|---|---|---:|---:|
| Train | 2024-09-30 → 2024-11-10 | 2024-11-16 | 14,560 | 5,713 |
| Calibration | 2024-11-17 → 2024-11-23 | 2024-11-29 | 19,111 | 7,805 |
| Test | 2024-11-30 → 2024-12-04 | 2024-12-10 | 5,954 | 2,622 |

An earlier video counts as history for a target only when its delta-6 outcome
window completed strictly before the target's first reading
(`earlier_d0 + 6 < target_d0`). Model features never use target views, future
information or same-period sibling outcomes. One disclosed limitation remains:
subscriber counts were captured in the same crawl as the first view reading,
after upload, not at a historical as-of-upload snapshot.

**Privacy.** The committed catalog contains 2,622 pseudonymous profiles
(`CP-001`…`CP-2622`) with aggregate features, topic labels and simulated price
inputs. Creator names, channel names, video titles and raw IDs are excluded
from the UI, API, logs and committed docs. The trained artifact contains only
numeric parameters, feature names and aggregate metadata; it is tracked in Git
under CC BY 4.0 attribution.

## 2. Model and methodology

**Influencer Intel.** A LightGBM regressor (300 estimators, learning rate 0.05,
31 leaves, min child samples 20, subsample/colsample 0.9, random state 42) uses
6 pre-target features: `log_subscribers`, `log_duration`, `duration_missing`,
`category_id`, `title_chars` and `title_words`. Title/name text is never used
except length and word count. A history-aware blend is applied in `log1p`
space:

```
blend = w(n) * recent_creator_average + (1 - w(n)) * model
w(0) = 0;  w(n ≥ 1) = 0.40;  recent_creator_average = mean of up to 5 eligible earlier outcomes
```

The same shared module is used in evaluation and inference. A split-conformal
80% interval uses calibration quantile `q = 2.36933` log1p units (calibration
group B: 172 history rows from 5 creators; finite-sample level 0.800103).
Feature contributions come from LightGBM `pred_contrib`; insufficient history
is reported honestly when fewer than 3 earlier outcomes exist. With the tracked
artifact present, `/health` reports `predictor_mode: "trained_model"`; if it is
missing, the UI/API clearly label a `DUMMY` predictor instead.

**Agents and optimiser.** Trend Scout forecasts 11 fixed topics from Wikipedia
Pageviews through the as-of date using Statsmodels exponential smoothing
(14-day horizon; bounded priority-weight multiplier 0.90–1.10; topics with
median daily views <100 and catch-all `other` have no effect). Campaign Auditor
produces brand relevance and review flags for unusual patterns; flags are
review prompts, never fraud accusations. A rising topic plus an auditor flag
holds a creator at a ₹0 spend cap and shows “Verify before paying”; only an
explicit manager override after a human-check confirmation lifts the hold.
The PuLP/HiGHS optimiser selects creators and allocates budget under the budget
cap, mandatory/excluded creators, per-creator spend caps, maximum budget share
and minimum-creator constraints. Prices are explicitly **SIMULATED**
(`round_to_1000(min(175000, 12000 + 0.04 * subscribers))`), not market quotes.

**Language model and free-tier limit.** Gemini is optional and used only to
parse the brief/chat message and optionally compose a grounded explanation
from computed JSON. Each chat message can make **at most two Gemini calls**
(one to understand, one to compose); exact `Include CP-###.` / `Exclude CP-###.`
commands make zero calls. If Gemini returns a 429/resource-exhausted/free-tier
quota error, calls pause for a cooldown (default 60 s), the deterministic
fallback is used for the rest of the message, and the API/UI shows a clear
fallback notice and source label. The LLM never supplies or alters numbers.

## 3. Test and evaluation results

**Final temporal test (n = 5,954; `docs/research/model_eval.json`):**

| Metric | Blended model | Model-only point | Recent-creator-avg | Global train mean |
|---|---:|---:|---:|---:|
| MAE (log1p) | **1.37637** | 1.47038 | 1.57056 | 1.85534 |
| RMSE (log1p) | **1.76428** | 1.85957 | 2.06163 | 2.32615 |
| Mean bias (y − pred) | −0.12792 | −0.13312 | −0.09428 | +0.02070 |
| 80% coverage / width | **0.83020 / 4.73866** | — | — | — |

**By history availability (honest weak spots):**

| History group | n | Blended MAE | Blended coverage 80% | Model-only MAE | Recent-avg MAE |
|---|---:|---:|---:|---:|---:|
| 0 usable earlier | 3,385 | 1.52338 | 0.78405 | 1.52338 | 1.87065 |
| 1–2 usable earlier | 955 | 1.11774 | 0.90995 | 1.41740 | **1.03499** |
| ≥3 usable earlier | 1,614 | **1.22108** | 0.87980 | 1.39057 | 1.25810 |
| All rows | 5,954 | **1.37637** | 0.83020 | 1.47038 | 1.57056 |

The blend improves all-row and ≥3-history MAE, but loses to recent-average for
1–2 earlier videos and the single global quantile is not group-conditional
(coverage 78.4% / 91.0% / 88.0% vs nominal 80%). MAE remains high because the
approximate day-7 proxy has wide view dispersion.

**LLM baseline (fixed n = 60 sample, seed 20261231).** Gemini
`gemini-3.5-flash-lite` guessing from the same pre-target features scored MAE
1.72871 / RMSE 2.21322, worse than blended model (1.34064 / 1.75949),
model-only (1.42951 / 1.86902) and recent-average (1.47679 / 1.85073).

**Campaign-level check (₹10,00,000, same SIMULATED prices, 2,622 creators).**
On the single full test snapshot, model-optimised PuLP picks (11 creators,
₹9,92,000 spend) had realised total proxy views 11,717,944 vs most-followed
greedy baseline 70,485,469 (6 creators, ₹9,99,000); the result is **negative**
and reported honestly. Model picks had higher realised median (170,726 vs
70,032). Across 500 random pools of 200 creators, the model had the best median
realised total (1,850,178 vs 1,625,308 most-followed), win rate 0.558, and beat
most-followed head-to-head 369/131/0. No test result was used to tune the model.

**Trend backtest.** Across 33 rolling-origin windows, Statsmodels model MAE
(log1p) 0.1684 vs naive 0.1648, RMSE 0.2106 vs 0.2070, model wins 18 vs 15; the
model did **not** beat the naive baseline on mean error. Wikipedia attention is
only a proxy.

**Product check — sunscreen brief (real trained model, no Gemini key, 70%
category/tag supported-spend rule):** “We are launching a sunscreen for college
students and we have ₹10 lakh.” produced 22 selected creators (16 supported, 6
unsupported), ₹10,00,000 SIMULATED allocated, supported spend share **71.4%**,
predicted total **346,061.1** views (plain sum of per-creator 80% bounds
32,352.0–3,699,687.8; APPROXIMATE DAY-7 PROXY). The AI-productivity brief gave
a different plan (topics study/tech, 23 selected creators, 18 supported and 5
unsupported, ₹9,99,000 allocated, **70.97%** supported spend, 425,613.8 views)
with zero selected creator overlap. “Reduce budget to ₹6 lakh.” produced v2
with 20 creators (16 supported, 4 unsupported), ₹6,00,000 SIMULATED allocated,
**73.5%** supported spend, predicted total **259,709.7** views (delta
−86,351.4; bounds 24,276.2–2,776,551.9), dropped 4 creators and added 2, and
preserved revision history. Approval recorded “Approved revision v2 (20
creators, ₹6,00,000 simulated spend).” The AI-productivity brief's ₹10L → ₹6L
flow selected 23 creators (70.97% supported spend, 425,613.8 views) then 17
creators (₹5,98,000, 70.23% supported spend, 258,575.9 views; change
−167,037.9), dropping 7 and adding 1. Selected unsupported creators are
visibly marked; if the 70% target is unattainable the plan maximises the
attainable supported share and states the shortfall.

Local deterministic timings (Gemini disabled, fresh process, 70% rule) were
1.87 s create and 1.59 s refine for the AI-productivity brief, and 1.50 s
create and 1.41 s refine for the sunscreen brief. Earlier live Gemini
(`gemini-3.5-flash-lite`) measurements before the 70% rule change took 7.87 s
to create (plan 2.23 s, solve 175 ms) and 6.00 s to refine (plan 1.64 s, solve
122 ms), so the under-3 s target is **not met** with live network latency.
Locally measured gzip under the 70% rule compressed the AI-productivity create
response from 308,074 to 22,971 bytes (refine 276,027 to 21,924 bytes) and the
sunscreen create response from 253,627 to 20,108 bytes (refine 242,286 to
20,377 bytes); decoded payloads are unchanged.

## 4. Product, deployment and evidence

The UI covers Planner (brief and assumptions), Overview (decision, approve,
download CSV, warnings), Creators (picked/needs review/excluded/search),
Insights (performance, topic trends, review flags), History and Methodology.
It shows SIMULATED and APPROXIMATE DAY-7 PROXY labels wherever prices or
estimates appear, and shows “What was given up?”, “Why not this creator?” and
“What could prove this wrong?”. Chat can never approve a plan; only the Approve
button does.

Deployment readiness: CORS is restricted to configured `FRONTEND_URL`;
`VITE_API_BASE_URL` is read at build time; API keys live only in host settings;
campaigns persist in SQLite (`DATABASE_URL`, compressed JSON with pseudonymous
IDs). Saved plans survive a restart only if the host provides a persistent
disk; on free hosting without one they can reset. The tracked model artifact
makes `/health` report `trained_model`; frontend host config
(`frontend/vercel.json` and `frontend/public/_redirects`)
serves `index.html` for every path including `/creators`. A saved campaign
that returns 404 shows “Your earlier plan has expired. Please create it again.”
and clears the saved ID only on 404, not timeout/network errors. The live host
URL itself must be connected to the user's hosting account and verified in a
private window; it is not fabricated here.

Checks on 2027-01-02: backend **164 passed**, Ruff lint/format clean; frontend
lint clean, **36** Node tests passed, production build succeeded with no
chunk-size warning (Insights page lazy-loaded; main JS 403 kB, lazy Insights
439 kB). An earlier fresh working-tree copy with no `.env` installed from the
README
commands; with Gemini unset, `/health` reported `trained_model: true` and
`llm_available: false`, HTTP create → refine → approve persisted across a
restart in SQLite, and Vite preview served `index.html` for `/creators` and the
other routes. Headless Chrome click checks on the local preview covered creator
search, conflict override, chat questions, refreshing every page, wrong-address
fallback and reload after backend restart. These are local results; remote CI
and live host verification are separate steps.

## 5. Limitations and assumptions

- The fixed-age YouTube dataset has no upload date: target is an approximate day-7 proxy (calendar
  delta 6, roughly ±1 day age uncertainty), not verified day-7 performance.
- Subscribers were crawled after upload, not at a historical as-of-upload time;
  this is a disclosed temporal leak risk.
- Train has zero usable-history rows; blend weight came from 9 calibration
  creators (365 history rows) and conformal calibration from 5 creators (172
  rows), dominated by few creators. Earlier metadata-only test results had
  already been seen before the blend evaluation (not a blind confirmatory
  test); weight sensitivity chose w=0.85 under an earlier split, so w=0.40 is
  fragile.
- All creator prices are deliberately SIMULATED; the 2,622-creator catalog is
  a pseudonymous aggregate pool, not a live marketplace.
- Campaign-level result is negative vs most-followed on one full snapshot and
  positive on typical random pools; both are shown.
- Trend Scout is a Wikipedia attention proxy and did not beat its naive
  backtest on mean error. Auditor flags require human review and are not
  accusations.
- Topic labels are heavily imbalanced (`other` 1,177 of 2,622; `skincare` 8),
  a 50-label review flagged likely mislabels, attempts to improve labels were
  rejected because coverage worsened, and no improved labelling was evaluated
  on a fresh 50-creator sample. The views model was not changed.
- Optional Gemini parsing requires a runtime key and network; free-tier quotas
  can trigger the deterministic fallback notice, and live Gemini latency kept
  create/refine above the 3 s target. A 50-label manual topic check remains
  pending manager review (the earlier 27/30 number was Gemini self-consistency,
  not accuracy).
- Only YouTube is supported; no real creator outreach or market price feed is
  included.
