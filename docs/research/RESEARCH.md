# Creator Pilot — Research Synthesis

As-of date: **2024-12-10**. This document consolidates the committed measured
research for Creator Pilot. It contains no invented numbers; every value is
taken from `docs/research/dataset_validation.json`,
`docs/research/model_eval.json` or `docs/research/llm_baseline.json`. Full
narrative results are in `docs/REPORT.md`; pricing diagnostics are in
`docs/DIAGNOSIS.md`.

## 1. Research question

Can a natural-language creator campaign goal be converted into an optimised,
explainable creator allocation using a trained performance model with honest
uncertainty, trend evidence, audit flags and real budget optimisation — without
temporal leakage, fabricated metrics or misleading labels?

## 2. Dataset feasibility and validation

- **Source:** Candidate B, Zenodo record 14602718, `videos.pkl` (62,370,491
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
  reading (post-upload), documented as a limitation.
- **Gate decision:** Test period must have ≥100 creators with ≥3 usable earlier
  videos. Measured: **367 creators → PASS**. No YouNiverse fallback needed.

## 3. Temporal split and leakage controls

Chronological splits with non-overlapping outcome windows (delta 6 + strict):

| Split | First-reading window | Outcome window end | Videos | Creators | Exact targets | Rows with ≥1 usable earlier | Rows/creators with ≥3 usable earlier |
|---|---|---|---:|---:|---:|---:|---:|
| Train | 2024-09-30 → 2024-11-10 | 2024-11-16 | 17,804 | 7,123 | 14,721 | 0 / 0 | 0 / 0 |
| Calibration | 2024-11-17 → 2024-11-23 | 2024-11-29 | 19,667 | 8,008 | 19,346 | 539 / 14 | 167 / 2 |
| Test | 2024-11-30 → 2024-12-04 | 2024-12-10 | 7,464 | 3,303 | 5,988 | 3,568 / 1,229 | 2,221 / 367 |

Purge gaps are 7 days between train→calibration and 7 days between
calibration→test. History eligibility requires the earlier video's outcome
window (`d0 + 6`) to finish strictly before the target video's first reading.
Target-video views, same-period sibling outcomes and future information are
excluded from model features.

**Known structural limitation:** Train has zero usable-history rows because of
the dataset's scan-wave structure, so history-aware modelling cannot be
validated on train.

## 4. Trained model (Influencer Intel)

- **Model:** LightGBM regressor (300 estimators, learning rate 0.05, 31 leaves,
  min child samples 20, subsample 0.9, colsample 0.9, random state 42).
- **Features (6):** `log_subscribers`, `log_duration`, `duration_missing`,
  `category_id`, `title_chars`, `title_words`.
- **Rows after excluding blacklisted/invalid targets:** train 14,560;
  calibration 19,111; test 5,954.
- **Uncertainty:** Split-conformal 80% intervals calibrated only on calibration
  residuals. Conformal quantile `q = 2.38761` log1p units; mean interval width
  `4.77522` log1p units.
- **Calibration (n = 19,111):** MAE 1.46656, RMSE 1.86718, coverage 0.80012.
- **Test overall (n = 5,954):** MAE **1.47038**, RMSE **1.85957**, median
  absolute error 1.24358, 80% interval coverage **0.80904** (80.9%), mean width
  4.77522, mean bias −0.13312.

Test metrics by history availability (approximate day-7 proxy):

| History group | n | Model MAE | Model RMSE | Model coverage | Recent-creator-avg MAE | Global-train-mean MAE |
|---|---:|---:|---:|---:|---:|---:|
| 0 usable earlier | 3,385 | 1.52338 | 1.91745 | 0.78818 | 1.87065 | 1.87065 |
| 1–2 usable earlier | 955 | 1.41740 | 1.82288 | 0.83874 | **1.03499** | 1.84099 |
| ≥3 usable earlier | 1,614 | 1.39057 | 1.75484 | 0.83519 | **1.25810** | 1.83171 |
| All rows | 5,954 | 1.47038 | 1.85957 | 0.80904 | 1.57056 | 1.85534 |

**Finding:** the metadata-only model beats the creator-history baseline
overall and for creators with no history, but loses to the recent
creator-average baseline when ≥1 usable earlier outcome exists.

## 5. Baselines and evaluation

- **Creator-history baseline:** recent mean of up to 5 eligible earlier exact
  delta-6 outcomes; falls back to global train mean when none exist. Test
  all-rows MAE 1.57056 vs model 1.47038.
- **LLM guessing baseline:** status **NOT RUN** — no `GEMINI_API_KEY` was
  available; `docs/research/llm_baseline.json` records the reason and no
  simulated numbers were invented.
- **Campaign-level baseline on test period** (2,622 candidates with an exact
  test-period target; budget ₹10,00,000; same SIMULATED pricing; earliest test
  video per creator; blacklisted excluded):

| Campaign | Creators | Simulated spend | Remaining | Predicted total views | Realised total views (proxy) | Realised mean | Realised median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Model-optimised PuLP picks | 8 | ₹999,000 | ₹1,000 | 1,268,415.9 | 7,476,188.0 | 934,523.5 | 558,201.0 |
| Most-followed greedy baseline | 6 | ₹999,000 | ₹1,000 | 438,961.1 | **70,485,469.0** | 11,747,578.2 | 70,032.0 |

**Finding:** model-optimised picks did **not** beat the most-followed baseline
on realised total proxy views. The baseline's total is dominated by one
upper-tail observation (BT-303 contributes 70,116,577, or 99.48%, of
70,485,469). Our picks had a higher realised median (558,201 vs 70,032). This
negative result is retained and reported honestly.

## 6. Pricing and optimiser diagnostics (summary of DIAGNOSIS.md)

- **Optimiser:** real PuLP/HiGHS binary selection maximising
  `Σ predicted_views_i * priority_weight_i * x_i` subject to budget, mandatory
  inclusions, exclusions and conflict spend caps. It does not directly
  optimise realised views or views per rupee.
- **Pricing:** SIMULATED formula
  `round_to_1000(min(175000, 12000 + 0.04 * subscribers))`. The cap is reached
  at ≥4,075,000 subscribers; 174 of 2,622 backtest candidates (6.64%) hit it.
  The 29-creator demo catalog has prices ₹14,000–₹134,000; none hit the cap.
- **Why 8 picks in backtest vs 28 in demo:** backtest includes five ₹175,000
  capped picks (₹875,000) plus three cheaper picks (₹124,000), while the demo
  catalog has 29 mostly cheaper creators whose full price sum is ₹1,084,000.
- **Pricing sensitivity:** removing the cap changes model-optimised picks to 18
  creators and realised proxy total to 940,735; sqrt-proportional pricing keeps
  8 picks and realised 5,984,152. These are diagnostics only; repository
  pricing code was not changed.
- **Third diagnostic plan (recent-average greedy):** under current pricing
  picks 10 creators, spends ₹1,000,000, realised proxy total 10,587,332 —
  between the model plan and most-followed baseline.
- **Early-window history features:** possible under strict timestamp filtering,
  but train support is sparse (50 rows / 22 creators with any day 1–6
  observation before target first reading; none with an earlier day-6 reading),
  so calibration and validation would be thin.

## 7. Supporting agents and product evidence

- **Trend Scout:** Wikipedia Pageviews snapshot (126 days, 2024-08-07 →
  2024-12-10) + Statsmodels `ExponentialSmoothing` on `log1p` daily pageviews,
  14-day horizon. Rising: Artificial intelligence +10.59%, Electric vehicle
  +8.02%. Stable/proxy-only: Physical fitness +1.88%, Video game +1.52%,
  Personal finance −3.83%.
- **Campaign Auditor:** flags unusual view trajectories and incomplete windows
  for human review only; never accuses fraud. 6 of 29 demo profiles flagged.
- **Conflict handling:** rising matched trend + auditor review flag caps spend
  at 10% of current budget rounded to nearest ₹1,000 and shows
  "Verify before paying".
- **Demo flow:** 29-creator pseudonymous catalog; ₹10L plan selects 28 creators
  / spends ₹9,92,000 / predicted 140,865.5 views; refinement "Reduce budget to
  ₹6 lakh." produces v2 with 18 creators / spends ₹5,99,000 / predicted
  118,249.5 views; revision history and approval are preserved.

## 8. Evidence files and reproduction

- `docs/research/dataset_validation.json` — dataset and split evidence.
- `docs/research/model_eval.json` — model, calibration, test, baselines.
- `docs/research/llm_baseline.json` — LLM baseline status.
- `docs/REPORT.md` — full measured report.
- `docs/DIAGNOSIS.md` — pricing and backtest diagnosis.

```bash
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/dataset_validation.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/build_demo_catalog.py
python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/train_model.py
backend/.venv/bin/python scripts/llm_baseline.py
backend/.venv/bin/python -m pytest -q
```

