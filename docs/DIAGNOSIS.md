# Creator Pilot — Backtest and Pricing Diagnosis

Date: 2026-12-31. As-of date: **2024-12-10**. This note is scoped to diagnosis
only: the trained model in the repository, the pricing function and the
train/calibration/test split remain as implemented. All views are
**APPROXIMATE DAY-7 PROXY** values (calendar delta 6 from first reading), and
all prices are **SIMULATED**, not market quotations.

Test candidate pool: **2,622** creators (one earliest non-blacklisted
test-period video with an exact delta-6 target per creator), budget
**₹10,00,000**. The current measured results come from
`docs/research/model_eval.json`; see `docs/REPORT.md` for the full evaluation
and `docs/EVALUATION_METHOD.md` for the fixed blend method.

---

## 1. Current single-snapshot plan test

The table below uses the current blended model prediction (LightGBM with the
history-aware blend `w = 0.40` when history exists) under the current SIMULATED
pricing formula:
`round_to_1000(min(175000, 12000 + 0.04 * subscribers))`.

| Campaign | Creators | Simulated spend (₹) | Remaining (₹) | Predicted total views | Realised total proxy views | Realised mean | Realised median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Blended model-optimised PuLP picks | 11 | 992,000 | 8,000 | 1,436,487.6 | 11,717,944.0 | 1,065,267.6 | 170,726.0 |
| Most-followed greedy baseline | 6 | 999,000 | 1,000 | 398,958.9 | 70,485,469.0 | 11,747,578.2 | 70,032.0 |
| Recent-average-optimised PuLP picks | 23 | 1,000,000 | 0 | 1,165,266.5 | 9,398,188.0 | 408,616.9 | 79,229.0 |

Observation: the most-followed baseline wins this single snapshot's realised
total because it captures extreme upper-tail creators, while the blended model
plan has the higher realised median (170,726 vs 70,032). This is a negative
measured result and is retained. The recent-average optimiser sits between the
two on realised total.

### Robustness across random pools

Across 500 random pools of 200 creators (seed `20261231`, same budget and
SIMULATED prices):

| Strategy | Median realised total proxy | Mean realised total proxy | Win rate |
|---|---:|---:|---:|
| Blended model | 1,850,178.0 | 7,998,762.0 | 0.558 |
| Most-followed | 1,625,308.0 | 7,474,679.5 | 0.236 |
| Recent-average | 1,213,615.5 | 1,886,091.0 | 0.206 |

Pairwise model vs most-followed: 369 wins, 131 losses, 0 ties (rate 0.738).
The original single result is kept alongside this robustness view.

---

## 2. Optimiser objective

The optimiser maximises total priority-weighted predicted views subject to the
budget and constraints:

```
maximise    Σ_i  predicted_views_i * priority_weight_i * x_i
subject to  Σ_i  price_i * x_i <= budget
            x_i = 1                      for mandatory creators
            x_i = 0                      for excluded creators
            x_i = 0                      for conflict-cap-blocked creators
            price_i * x_i <= spend_cap_i where an auditor conflict cap applies
            x_i ∈ {0, 1}                 for every candidate i
```

It does **not** directly optimise realised views or views per rupee; it
maximises the sum of priority-weighted predicted views. In the campaign
backtest `priority_weight_i = 1.0` for all 2,622 candidates, with no mandatory,
excluded or auditor-conflict constraints.

### Why the plan counts differ

- **Backtest pool:** 2,622 candidates with subscriber counts up to 333 million.
  Under the current linear formula, **174 candidates (6.64%) hit the ₹1,75,000
  price cap**. There is no explicit creator-count limit; the solver selects
  whichever combination best fits the budget and predicted views.
- **Current app catalog:** the same 2,622-creator aggregate catalog is used by
  the app. Simulated prices range from ₹12,000 to ₹1,75,000 (median ₹22,000);
  the 174 capped creators are present there too. The difference between plan
  counts (11 vs 6 vs 23) comes from differing predicted-view scores and prices,
  not from different price formulas.
- All plans spend within the same ₹10,00,000 budget; remaining budget differs
  because the next affordable creator does not fit (11-pick plan leaves ₹8,000;
  most-followed leaves ₹1,000; recent-average fills the budget exactly).

---

## 3. What is not claimed

- **Pricing-scenario sensitivity:** the previous metadata-only sensitivity
  sweep (cap removal and sqrt pricing) was tied to the pre-blend model and is
  superseded. A full pricing-scenario sweep has not been rerun for the evaluation
  blend and is not claimed here.
- **Early-window history features:** the history-aware blend uses completed earlier
  approximate day-7 outcomes, not partial day-1–6 windows. Any further
  early-window feature work would need its own strict timestamp validation.
- **Market prices or verified day-7 performance:** prices are simulated and the
  target is an approximate proxy, not verified day-7 views.
