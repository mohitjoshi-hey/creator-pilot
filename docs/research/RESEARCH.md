# Creator Pilot — Research Synthesis

As-of date: **2024-12-10**. Last updated: **2026-12-31**. This document
consolidates the committed measured research for Creator Pilot. It contains no
invented numbers; every value is taken from
`docs/research/dataset_validation.json`, `docs/research/model_eval.json`,
`docs/research/llm_baseline.json`, `docs/research/topic_manual_check_50.json`
or the committed `backend/app/data/demo_creators.json`. Full narrative results
are in `docs/REPORT.md`; the pre-test evaluation method is in
`docs/EVALUATION_METHOD.md`; pricing notes are in `docs/DIAGNOSIS.md`.

## 1. Research question

Can a natural-language creator campaign goal be converted into an optimised,
explainable creator allocation using a trained performance model with honest
uncertainty, trend evidence, audit flags and real budget optimisation — without
temporal leakage, fabricated metrics or misleading labels?

## 2. Dataset feasibility and validation

- **Source:** Fixed-age YouTube dataset, Zenodo record 14602718, `videos.pkl` (62,370,491
  bytes), MD5 `c87a70e4ff0c437d58513f5e60830225` verified, pickle opcode
  allowlist passed, loaded only inside `bwrap`
  (`--unshare-net --unshare-pid`, empty environment, read-only repo except
  output directories).
- **Schema:** 62,389 rows, 9 columns (`title`, `view_timeseries`,
  `thumbnail_url`, `video_id`, `subscribers`, `channel_title`, `category`,
  `blacklisted`, `duration`). **No upload-date column.**
- **Creator depth:** 21,834 unique channels; median 1 video/channel, mean 2.86,
  max 199. Channels with ≥3 videos: 5,025; ≥5: 2,537; ≥10: 1,095; ≥20: 476.
- **Observation coverage:** First-reading dates 2024-09-30 → 2024-12-04 (59
  distinct days); last observed reading 2024-12-20. Readings per video: min 1,
  median 24, mean 25.37, max 44; 61,704 videos have ≥7 readings.
- **Observation gaps:** 1,520,677 consecutive gaps total; 1,299,519 are 1-day,
  206,657 are 2-day, 221,158 are >1-day; max gap 26 days.
- **Target proxy:** No upload timestamp exists. The target is defined as
  `log1p(views at calendar delta 6 from first reading)` — an **APPROXIMATE
  day-7 proxy**, never a verified day-7 outcome. Exact delta-6 available for
  53,973 videos; 7,855 use nearest delta-5/7; 61,828 (99.1%) are within ±1 day.
- **Quality fields:** 1,293 rows (2.07%) blacklisted and excluded from
  modelling. Duration: 60,975 non-null, 1,414 missing, median 211s, p10 27s,
  p90 2,964.2s. Subscribers: 62,389 non-null, median 369,000, min 8,460, max
  333,000,000; subscribers are captured in the same fetch as the first view
  reading (**after upload**), documented as a limitation.
- **Gate decision:** Test period must have ≥100 creators with ≥3 usable earlier
  videos. Measured: **367 creators → PASS**. No YouNiverse fallback needed.

## 3. Temporal split and leakage controls

Chronological splits with non-overlapping outcome windows (delta 6 + strict):

| Split | First-reading window | Outcome window end | Model rows | Creators | Usable-history rows |
|---|---|---|---:|---:|---:|
| Train | 2024-09-30 → 2024-11-10 | 2024-11-16 | 14,560 | 5,713 | 0 |
| Calibration | 2024-11-17 → 2024-11-23 | 2024-11-29 | 19,111 | 7,805 | 537 |
| Test | 2024-11-30 → 2024-12-04 | 2024-12-10 | 5,954 | 2,622 | 2,569 |

Purge gaps are 7 days between train→calibration and 7 days between
calibration→test. History eligibility requires the earlier video's outcome
window (`d0 + 6`) to finish strictly before the target video's first reading.
Target-video views, same-period sibling outcomes and future information are
excluded from model features. Subscriber counts are post-upload crawl
observations and are disclosed as a temporal limitation.

**Known structural limitation:** Train has zero usable-history rows because of
the dataset's scan-wave structure, so history-aware modelling cannot be
validated on train.

## 4. Trained model and history-aware blend (Influencer Intel)

- **Model:** LightGBM regressor (300 estimators, learning rate 0.05, 31 leaves,
  min child samples 20, subsample 0.9, colsample 0.9, random state 42).
- **Features (6):** `log_subscribers`, `log_duration`, `duration_missing`,
  `category_id`, `title_chars`, `title_words`.
- **Blend:** `blend = w(n) * recent_creator_average + (1 - w(n)) * model` in
  `log1p` space. `n` = eligible earlier videos whose outcome window completed
  strictly before target first reading; recent average uses the up to 5 most
  recent eligible outcomes; `w(0) = 0`; `w(n ≥ 1) = w* = 0.40`.
- **Weight selection:** calibration creators split deterministically by double
  hash parity (`channel_hash = sha256(channel_title)`;
  `int(sha256(channel_hash)[:2], 16) % 2`). Group A (3,842 creators, 9,446 rows)
  selected `w* = 0.40` on 365 history rows from 9 creators (MAE 1.05156); group
  B (3,963 creators, 9,665 rows) had 172 history rows from 5 creators (all
  `n = 1`). Groups share no creators.
- **Intervals:** split-conformal 80% quantile fitted once on group B:
  `q = 2.36933` log1p units, finite-sample level 0.800103, mean width 4.73866;
  group B calibration coverage 0.80021 (n = 9,665), MAE 1.45838.
- **Caveats:** Train has no usable-history rows; the selected weight and
  conformal interval rely on very few history creators; earlier metadata-only
  test results had already been seen before this blend evaluation. The method
  was fixed in `docs/EVALUATION_METHOD.md` before the final test run.

## 5. Test metrics, coverage and baselines

Test overall (n = 5,954):

| Metric | Blended model | Model-only point | Recent-creator-avg baseline | Global train mean |
|---|---:|---:|---:|---:|
| MAE (log1p) | **1.37637** | 1.47038 | 1.57056 | 1.85534 |
| RMSE (log1p) | **1.76428** | 1.85957 | 2.06163 | 2.32615 |
| Median abs error | 1.14030 | 1.24358 | 1.20932 | 1.53085 |
| Mean bias (y − pred) | −0.12792 | −0.13312 | −0.09428 | +0.02070 |
| 80% coverage | 0.83020 | — | — | — |
| Mean 80% width | 4.73866 | — | — | — |

By history availability (blended model unless noted):

| History group | n | Blended MAE | Blended RMSE | Coverage 80% | Model-only MAE | Recent-avg MAE |
|---|---:|---:|---:|---:|---:|---:|
| 0 usable earlier | 3,385 | 1.52338 | 1.91745 | 0.78405 | 1.52338 | 1.87065 |
| 1–2 usable earlier | 955 | 1.11774 | 1.48398 | 0.90995 | 1.41740 | **1.03499** |
| ≥3 usable earlier | 1,614 | **1.22108** | 1.57118 | 0.87980 | 1.39057 | 1.25810 |
| All rows | 5,954 | **1.37637** | 1.76428 | 0.83020 | 1.47038 | 1.57056 |

**Finding:** the blend improves overall MAE over both model-only and
recent-average baselines and beats recent-average for ≥3 earlier videos, but
still loses to recent-average for 1–2 earlier videos. The global conformal
interval is miscalibrated by group (78.4% zero-history, 91.0% 1–2, 88.0% ≥3).

### Baselines

- **Creator-history baseline:** recent mean of up to 5 eligible earlier exact
  delta-6 outcomes; falls back to global train mean when none exist. All-rows
  MAE 1.57056 vs blended 1.37637.
- **LLM guessing baseline:** fixed random sample `n = 60` (seed `20261231`, 57
  unique creators, 25 history rows), same pre-target features/history only,
  never target values. `gemini-3.5-flash-lite` run measured MAE **1.72871**,
  RMSE **2.21322**, mean bias −0.94247. On the same sample: blended model MAE
  1.34064, model-only 1.42951, recent-average 1.47679. The LLM was worse than
  the model and both simple baselines; no simulated fallback was used.

## 6. Campaign-level plan test, robustness and failures

Single test-period campaign on the current **2,622**-creator pool; budget
₹10,00,000; same SIMULATED price formula; earliest test video per creator;
realised values are approximate day-7 proxies.

| Campaign | Creators | Spend (₹) | Remaining (₹) | Predicted total views | Realised total proxy | Realised mean | Realised median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Blended model PuLP picks | 11 | 992,000 | 8,000 | 1,436,487.6 | 11,717,944.0 | 1,065,267.6 | **170,726.0** |
| Most-followed greedy baseline | 6 | 999,000 | 1,000 | 398,958.9 | **70,485,469.0** | 11,747,578.2 | 70,032.0 |
| Recent-average PuLP picks | 23 | 1,000,000 | 0 | 1,165,266.5 | 9,398,188.0 | 408,616.9 | 79,229.0 |

**Finding:** on the single test snapshot our model does not beat the
most-followed baseline on realised total proxy views (11,717,944 vs
70,485,469); most-followed captures extreme upper-tail creators, while our plan
has a higher realised median (170,726 vs 70,032). This negative result is kept.

**500-pool robustness** (200 creators per pool, seed `20261231`, same budget
and SIMULATED prices):

| Strategy | Median realised total | Mean realised total | Win rate | Strict win rate |
|---|---:|---:|---:|---:|
| Blended model | **1,850,178.0** | **7,998,762.0** | **0.558** | 0.558 |
| Most-followed | 1,625,308.0 | 7,474,679.5 | 0.236 | 0.236 |
| Recent-average | 1,213,615.5 | 1,886,091.0 | 0.206 | 0.206 |

Pairwise model vs most-followed: 369 wins / 131 losses / 0 ties (rate 0.738).
The model is stronger in typical random pools while losing the specific
single full-pool snapshot to an extreme upper-tail observation.

**Failure analysis (all 5,954 test rows):** worst categories by MAE are Travel &
Events 1.95020 (n = 73, coverage 63.0%), Pets & Animals 1.73475 (n = 45, 75.6%),
Film & Animation 1.52749 (n = 175, 76.6%) and News & Politics 1.52346
(n = 1,035, 78.0%); best are Autos & Vehicles 1.11453 (n = 152, 92.8%) and
Gaming 1.14473 (n = 759, 88.7%). By subscriber band MAE ranges from 1.30238
(under 100k, n = 1,399) to 1.40889 (2m+, n = 1,219), all with coverage
82.4–84.2%. By history count MAE is worst at 0 history (1.52338, n = 3,385,
coverage 78.4%) and 6+ history (1.29304, n = 1,150, 85.8%), and best at 3–5
history (1.04275, n = 464, 93.3%). Full tables are in `docs/REPORT.md` and
`docs/research/model_eval.json`.

## 7. Supporting agents and product evidence

- **Trend Scout:** Wikipedia Pageviews snapshot through 2024-12-10, 11 fixed
  topics, Statsmodels `ExponentialSmoothing` on `log1p` daily pageviews,
  14-day horizon. Rising: Study +36.22% (median daily views 2,524.0) and
  Technology & AI +10.59% (10,870.5). Stable: Skincare +0.15%, Beauty +1.93%,
  Fitness +1.88%, Gaming +1.52%, Finance −3.83%, Food +3.45%, Travel +3.78%.
  Student life and Other are insufficient/neutral. Rolling-origin backtest over
  33 windows: model MAE 0.1684 vs naive 0.1648; model wins 18 vs 15. Bounded
  priority multiplier 0.90–1.10; low-data and `other` have no effect.
- **Campaign Auditor:** unusual view trajectories and incomplete observation
  windows are review flags only, never fraud accusations. 54 of 2,622 catalog
  profiles flagged.
- **Conflict handling:** rising matched trend + auditor review flag holds the
  creator at a **₹0 spend cap** and displays "Verify before paying" until the
  manager explicitly confirms a human-review override. In the default demo
  goal (topics study + tech), 6 creators are active conflict holds.
- **Demo flow (current trained blended model, 2,622 profiles, with the 70%
  category/tag supported-spend rule):** v1 ₹10L plan selects 23 creators,
  spends ₹9,99,000, puts 70.97% of planned spend on category/tag-supported
  creators, and predicts 425,613.8 approximate day-7 proxy views; refinement
  "Reduce budget to ₹6 lakh." produces v2 with 17 creators, spends ₹5,98,000,
  puts 70.23% of planned spend on supported creators, and predicts 258,575.9
  views (change −167,037.9), dropping 7 creators and adding 1; approval
  records revision v2 as approved. Unsupported creators selected inside the
  allowance are explicitly marked; if 70% is unattainable the plan maximises
  the attainable supported share and states the shortfall. Plan-level range is
  labelled as a plain sum of per-creator 80% bounds, not a joint 80% plan
  interval.

## 8. Evidence files and reproduction

- `docs/EVALUATION_METHOD.md` — pre-test blend/evaluation method and caveats.
- `docs/research/dataset_validation.json` — dataset and split evidence.
- `docs/research/model_eval.json` — blend, calibration, test, coverage,
  baselines, campaign, robustness and failure analysis.
- `docs/research/llm_baseline.json` — fixed-sample LLM baseline result.
- `docs/research/topic_manual_check_50.json` — 50 pseudonymous labels pending
  manager hand-review; raw titles in git-ignored
  `backend/data/processed/topic_manual_check_titles_50.json`.
- `docs/REPORT.md` — full measured report.
- `docs/DIAGNOSIS.md` — current pricing/backtest notes.

```bash
python3 scripts/run_evaluation.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/export_topic_manual_check.py
backend/.venv/bin/python -m ruff check .
backend/.venv/bin/python -m ruff format --check .
backend/.venv/bin/python -m pytest -q
```
