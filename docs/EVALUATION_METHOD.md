# Prompt 5 evaluation method (fixed before the new test evaluation)

This document records the history-aware blend and evaluation design **before**
running the new test-set evaluation. The earlier metadata-only model test
results had already been seen before this task; the new blended method is
therefore not claimed to be blind to those earlier results. The new test
evaluation is run once after this method is fixed, and is not used for tuning.

## Data and target

- Dataset: fixed-age YouTube dataset (`videos.pkl`, MD5 verified) loaded only through the
  isolated `bwrap` sandbox.
- Target: `log1p(views at calendar delta 6 from first reading)` — an
  **APPROXIMATE DAY-7 PROXY**, never verified day-7 views. The fixed-age YouTube dataset has no
  upload-date column.
- Time splits (with non-overlapping outcome windows):
  - Train: 2024-09-30 to 2024-11-10.
  - Calibration: 2024-11-17 to 2024-11-23.
  - Test: 2024-11-30 to 2024-12-04.
- Model features: `log_subscribers`, `log_duration`, `duration_missing`,
  `category_id`, `title_chars`, `title_words`. No target video view readings or
  future outcomes are used as features.
- Subscriber counts were captured in the same crawl as the first view reading,
  **after upload**, not from an as-of-upload snapshot. This is a documented
  temporal limitation.
- History is strictly pre-target: an earlier video by the same pseudonymous
  channel is eligible for a target row only when its approximate day-7
  observation window completed strictly before the target video's first
  reading (`earlier_d0 + 6 < target_d0`). `n` is the number of such eligible
  earlier videos. The recent creator average uses up to the 5 most recent
  eligible `log1p` outcomes.
- The train split has no usable history rows under this rule because of the
  dataset's scan-wave structure.

## LightGBM model

The metadata-only LightGBM regressor keeps the existing hyperparameters:
300 estimators, learning rate 0.05, 31 leaves, minimum 20 child samples,
subsample 0.9, colsample 0.9, random state 42. It is fitted on train only.

## History-aware blend

For every row, let:

- `m` = metadata model prediction in `log1p` space;
- `r(n)` = mean of up to the 5 most recent eligible earlier outcomes in
  `log1p` space (undefined when `n = 0`);
- `w(n) = 0` when `n = 0`, and `w(n) = w*` for `n >= 1`.

The predictor is:

```
blend = w(n) * r(n) + (1 - w(n)) * m
```

in `log1p` space. Thus `n = 0` is model-only, and all rows with completed
history share one scalar weight `w*`.

### Calibration creator split

Calibration is split by **creator**, not by row, using a deterministic
pseudonymous channel-hash parity. Let
`channel_hash = sha256(channel_title)` (pseudonymous, never stored raw), then
`int(sha256(channel_hash)[:2], 16) % 2`:

- **Group A (parity 0):** used only to choose `w*`.
- **Group B (parity 1):** used only to fit the conformal interval quantile.

The groups are disjoint creators. The same creator can never contribute rows
to both weight selection and conformal calibration. History in calibration
comes from very few creators: 9 creators in group A and 5 in group B, with
only 365 and 172 history rows respectively. One or two creators contribute
most rows, so the selected weight is fragile and this limitation is reported
honestly.

### Weight selection

`w*` is chosen from the fixed grid `{0.00, 0.05, ..., 1.00}` by minimum mean
absolute error in `log1p` space on **group A's history rows only** (`n >= 1`).
Ties go to the smaller weight. `w*` is then fixed for the test evaluation.

### Conformal interval

Using only **group B's rows** (all row types, with blend applied using the
fixed `w*`), compute absolute residuals `|y - blend|`. The split-conformal
quantile is the finite-sample `ceil((n_B + 1) * 0.8) / n_B` quantile of the
absolute residuals, with the `higher` interpolation method. The same quantile
`q` is used for every row:

```
log_lower = blend - q
log_upper = blend + q
```

Intervals are converted back to views with `expm1`. This is a global split-
conformal interval; per-history-group coverage on test is measured, not
guaranteed. Because calibration history comes from few creators, coverage
must be treated cautiously.

## Evaluation checks (test run once after method is fixed)

All model comparison rows use the 5,954 test rows across the current
2,622-creator pool, unless stated otherwise.

1. **Later-post temporal test:** train on older posts, test on later posts with
   only pre-post information; report the subscriber post-upload caveat.
2. **Baselines:**
   - **Creator recent average:** mean of up to 5 eligible earlier `log1p`
     outcomes; falls back to the train global mean when `n = 0`.
   - **LLM guessing:** fixed random sample drawn with `random.Random(20261231)`
     from test rows (`n = 60`, one row per sampled index), with model and
     recent-average metrics reported on the exact same sample. The subset
     contains features, history count and recent history average only. If no
     Gemini API key is present, the result is `NOT RUN`; no LLM numbers are
     simulated.
3. **80% coverage:** report overall and by history group (`0`, `1-2`, `3+`),
   plus MAE, RMSE, mean width and bias.
4. **Plan test vs most-followed:** current 2,622-creator pool, budget
   ₹10,00,000, same `SIMULATED` price formula; earliest test-period video per
   creator; blended predictions for our picks via PuLP vs greedy
   most-followed selection.
5. **Robustness:** 500 random candidate pools of 200 creators (seed
   `20261231`), comparing model-optimised, most-followed greedy and
   recent-average-optimised picks under the same budget and simulated prices.
   Report median realised total views proxy and win rates for each, keeping
   the original single result and reporting losses honestly.
6. **Failure analysis:** blended model MAE, RMSE, bias and coverage by
   category, subscriber size band and history-count band.
7. **App parity:** the deployed predictor reads `w*` and applies the same
   formula to catalog creator profiles using the recent 5-post average.
8. **Plan uncertainty wording:** summing per-creator low/high bounds is
   labelled a plain sum of per-creator 80% bounds, not an 80% plan interval.

## Reproducibility command

The complete evaluation (sandboxed training/evaluation plus the optional LLM
baseline status) is reproduced by:

```bash
python3 scripts/run_evaluation.py
```

No test-set result is used to choose `w*`, the conformal quantile or any
threshold in this method.

**Weight sensitivity:** an earlier calibration-only run with a different creator split chose w=0.85 (212 history rows); the final split chose w=0.40. No test data was used in either, but the weight depends strongly on the split.
