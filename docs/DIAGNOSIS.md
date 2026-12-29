# Creator Pilot — Backtest and Pricing Diagnosis

Date: 2026-12-28

Scope: diagnosis only. The trained model, pricing functions in application
code, and train/calibration/test split were **not** changed. All views below
are **APPROXIMATE DAY-7 PROXY** values (calendar delta 6 from first reading),
and all prices are **SIMULATED**, not market quotations.

Test candidate pool: **2,622** creators (one earliest non-blacklisted
test-period video with an exact delta-6 target per creator), budget **₹10,00,000**.
Creators are referred to only by pseudonymous IDs `BT-001`…`BT-2622`; no creator
names, titles or raw identifiers are included. Existing model predictions and
current pricing reproduce `docs/research/model_eval.json` exactly.

---

## 1. Per-pick detail for both current test plans

Pricing in this section is the current formula:
`round_to_1000(min(175000, 12000 + 0.04 * subscribers))` (SIMULATED).

### Plan A — Model-optimised PuLP picks (current pricing)

| Pseudonymous ID | Subscribers | Price (₹, SIMULATED) | Predicted views (proxy) | Real views (proxy) |
|---|---:|---:|---:|---:|
| BT-562 | 16,300,000 | 175,000 | 223,156.1 | 1,147,887 |
| BT-731 | 18,600,000 | 175,000 | 197,091.5 | 52,051 |
| BT-1381 | 744,000 | 42,000 | 35,274.5 | 54,952 |
| BT-1877 | 40,400,000 | 175,000 | 362,564.1 | 3,541,284 |
| BT-2001 | 746,000 | 42,000 | 30,812.3 | 3,470 |
| BT-2093 | 14,400,000 | 175,000 | 193,637.6 | 1,061,450 |
| BT-2313 | 17,900,000 | 175,000 | 185,916.9 | 1,611,873 |
| BT-2619 | 690,000 | 40,000 | 39,962.8 | 3,221 |
| **Total** | | **999,000** | **1,268,415.9** | **7,476,188** |

Summary: 8 creators; spend ₹999,000; remaining ₹1,000; predicted total
1,268,415.9; realised total 7,476,188; realised mean 934,523.5; realised median
558,201.

### Plan B — Most-followed greedy baseline (current pricing)

Greedy order: descending subscribers, buying each creator whose price fits the
remaining budget.

| Pseudonymous ID | Subscribers | Price (₹, SIMULATED) | Predicted views (proxy) | Real views (proxy) |
|---|---:|---:|---:|---:|
| BT-303 | 333,000,000 | 175,000 | 165,169.0 | 70,116,577 |
| BT-1937 | 97,500,000 | 175,000 | 75,482.5 | 40,957 |
| BT-2033 | 94,200,000 | 175,000 | 26,330.6 | 99,107 |
| BT-413 | 81,100,000 | 175,000 | 121,780.9 | 206,482 |
| BT-1784 | 56,200,000 | 175,000 | 44,069.5 | 14,591 |
| BT-146 | 2,810,000 | 124,000 | 6,128.6 | 7,755 |
| **Total** | | **999,000** | **438,961.1** | **70,485,469** |

Summary: 6 creators; spend ₹999,000; remaining ₹1,000; predicted total
438,961.1; realised total 70,485,469; realised mean 11,747,578.2; realised
median 70,032.

Observation: BT-303 alone contributes 70,116,577 of the baseline's 70,485,469
realised total (99.48%). The result is dominated by one extreme upper-tail
creator observation.

---

## 2. Optimiser objective and why 8 picks in the backtest vs 28 in the demo

### Exact objective

The optimiser maximises total priority-weighted predicted views subject to the
budget:

```
maximise    Σ_i  predicted_views_i * priority_weight_i * x_i
subject to  Σ_i  price_i * x_i <= budget
            x_i = 1                      for mandatory creators
            x_i = 0                      for excluded creators
            x_i = 0                      for conflict-cap-blocked creators
            price_i * x_i <= spend_cap_i where an auditor conflict cap applies
            x_i ∈ {0, 1}                 for every candidate i
```

It does **not** directly maximise realised views or views per rupee; it
maximises the sum of priority-weighted predicted views. In the backtest:
`priority_weight_i = 1.0` for all 2,622 candidates, and there are no mandatory,
excluded or conflict-cap constraints. The solver is PuLP with HiGHS on the same
predictions, prices and split used in `model_eval.json`.

### Why 8 picks in the backtest vs 28 in the demo

- **Backtest pool**: 2,622 candidates with subscriber counts up to 333 million.
  Under the current linear price formula, **174 candidates hit the ₹175,000
  price cap**. The model's 8 picks include **5 capped picks at ₹175,000 each**
  (= ₹875,000) plus three cheaper picks (₹42,000 + ₹42,000 + ₹40,000 =
  ₹124,000), totaling ₹999,000. Remaining ₹1,000 is below every candidate's
  minimum price, so no further creator can fit.
- **Demo pool**: only 29 curated pseudonymous creators in
  `backend/app/data/demo_creators.json`. Their prices range ₹14,000–₹134,000
  (median ₹25,000; **none reach the ₹175,000 cap**); all 29 prices sum to
  ₹1,084,000. With a ₹1,000,000 budget the solver selects 28 of 29, spending
  ₹992,000 and leaving only the one unselected creator CP-003 (price ₹92,000)
  out; remaining ₹8,000 cannot afford it either.
- Both plans run out of affordable remaining budget; the count difference is
  driven by the backtest having many expensive high-predicted-view candidates
  (including capped ones) while the demo catalog has only 29 mostly cheaper
  candidates. There is no explicit creator-count limit in the optimiser.

---

## 3. How many creators hit the price cap?

Price cap in the current simulated formula: ₹1,75,000 (raw formula
`12,000 + 0.04 * subscribers` reaches the cap at subscribers ≥ **4,075,000**).

- Among all 2,622 backtest candidates: **174 creators** (6.64%) hit the price
  cap; all 174 have simulated price exactly ₹175,000.
- Among current plan picks:
  - Model-optimised picks: **5 of 8** at ₹175,000.
  - Most-followed greedy baseline: **5 of 6** at ₹175,000.
  - Recent-creator-average greedy plan: **4 of 10** at ₹175,000.
- Demo catalog: **0 of 29** creators reach the ₹175,000 price cap. (The demo
  also has a separate auditor conflict spend cap of 10% of budget, which is not
  the price-formula cap.)

---

## 4. Pricing sensitivity check

All scenarios use the same 2,622 candidates, same model predictions, same
targets, same ₹10,00,000 budget and same realised proxy values. Only the
diagnostic pricing rule changes; no repo pricing code was modified.

Scenarios:

1. **Current**: `round_to_1000(min(175000, 12000 + 0.04 * subscribers))`.
2. **No price cap**: `round_to_1000(12000 + 0.04 * subscribers)` (cap removed,
   same linear base and rounding).
3. **Price proportional to sqrt(subscribers), no cap**:
   `round_to_1000(k * sqrt(subscribers))`, where `k = 43.609288` is calibrated
   so the median candidate price equals the current median candidate price
   (₹22,000; median sqrt(subscribers) = 504.48). No cap is applied.

### Aggregate results — all three plans × all three pricing scenarios

| Pricing scenario | Plan | Creators | Simulated spend (₹) | Remaining (₹) | Predicted total views | Realised total views (proxy) | Realised mean | Realised median |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Current (linear + ₹175k cap) | Model-optimised | 8 | 999,000 | 1,000 | 1,268,415.9 | 7,476,188 | 934,523.5 | 558,201 |
| Current (linear + ₹175k cap) | Most-followed greedy | 6 | 999,000 | 1,000 | 438,961.1 | 70,485,469 | 11,747,578.2 | 70,032 |
| Current (linear + ₹175k cap) | Recent-average greedy | 10 | 1,000,000 | 0 | 322,854.7 | 10,587,332 | 1,058,733.2 | 224,296.5 |
| Linear, no cap | Model-optimised | 18 | 1,000,000 | 0 | 685,909.3 | 940,735 | 52,263.1 | 30,445.5 |
| Linear, no cap | Most-followed greedy | 2 | 1,000,000 | 0 | 48,301.1 | 8,906 | 4,453.0 | 4,453.0 |
| Linear, no cap | Recent-average greedy | 6 | 999,000 | 1,000 | 168,317.4 | 7,690,909 | 1,281,818.2 | 117,983.5 |
| Sqrt-proportional, no cap | Model-optimised | 8 | 999,000 | 1,000 | 1,197,005.5 | 5,984,152 | 748,019.0 | 97,816 |
| Sqrt-proportional, no cap | Most-followed greedy | 2 | 999,000 | 1,000 | 202,626.3 | 71,063,062 | 35,531,531.0 | 35,531,531.0 |
| Sqrt-proportional, no cap | Recent-average greedy | 13 | 1,000,000 | 0 | 378,020.1 | 11,443,149 | 880,242.2 | 277,867 |

### Selected pseudonymous IDs by scenario

- **Current / Model-optimised:** BT-562, BT-731, BT-1381, BT-1877, BT-2001,
  BT-2093, BT-2313, BT-2619
- **Current / Most-followed:** BT-303, BT-1937, BT-2033, BT-413, BT-1784,
  BT-146
- **Current / Recent-average:** BT-615, BT-1046, BT-1855, BT-964, BT-799,
  BT-1157, BT-787, BT-1149, BT-808, BT-606
- **Linear no cap / Model-optimised:** BT-328, BT-398, BT-420, BT-462, BT-498,
  BT-821, BT-989, BT-1054, BT-1291, BT-1381, BT-1407, BT-1964, BT-2001,
  BT-2027, BT-2351, BT-2512, BT-2534, BT-2619
- **Linear no cap / Most-followed:** BT-180, BT-570
- **Linear no cap / Recent-average:** BT-615, BT-1046, BT-1855, BT-799,
  BT-787, BT-1446
- **Sqrt no cap / Model-optimised:** BT-498, BT-562, BT-1648, BT-1877, BT-2093,
  BT-2326, BT-2534, BT-2619
- **Sqrt no cap / Most-followed:** BT-303, BT-342
- **Sqrt no cap / Recent-average:** BT-615, BT-1046, BT-1855, BT-964, BT-799,
  BT-1157, BT-787, BT-1149, BT-808, BT-1199, BT-812, BT-1162, BT-774

Interpretation: the model-optimised plan loses to the most-followed baseline on
realised total under current pricing (7,476,188 vs 70,485,469) and sqrt pricing
(5,984,152 vs 71,063,062), but beats it under uncapped linear pricing (940,735
vs 8,906) because the most-followed baseline can then afford only 2 creators.
Removing the cap also cuts the model-optimised plan to 18 picks and lowers its
realised total from 7,476,188 to 940,735. Sqrt pricing keeps the model plan at
8 picks but lowers realised total to 5,984,152. These are measured diagnostics,
not proposed replacement pricing.

---

## 5. Third plan: recent-creator-average greedy

Definition used for the diagnostic plan:

- For each of the 2,622 test candidates, score = mean `log1p` of the up-to-5
  most recent eligible earlier videos' exact delta-6 proxy views by that
  creator, where eligibility requires the earlier video's outcome window
  (`d0 + 6`) to end strictly before the target video's first reading date.
- If a creator has no eligible earlier exact-delta-6 outcome, use the global
  train mean `log1p` as fallback (proxy display value 2,030.4 views). 882 of
  2,622 candidates have usable exact-delta-6 history.
- Sort descending by score, tie-break by descending subscribers, then ascending
  target first-reading date, then pseudonymous ID; greedily buy each creator
  whose price fits the remaining budget. This mirrors the most-followed
  baseline's greedy selection mechanism, using recent-average instead of
  subscribers as the rank key.

### Current-pricing picks for the recent-average plan

| Pseudonymous ID | Subscribers | Price (₹, SIMULATED) | History count | Recent avg proxy views | Predicted views (proxy) | Real views (proxy) |
|---|---:|---:|---:|---:|---:|---:|
| BT-615 | 17,800,000 | 175,000 | 1 | 4,617,285 | 107,493.1 | 7,146,662 |
| BT-1046 | 1,220,000 | 61,000 | 1 | 4,300,364 | 13,096.3 | 11,984 |
| BT-1855 | 411,000 | 28,000 | 1 | 921,408 | 2,972.1 | 156,738 |
| BT-964 | 9,300,000 | 175,000 | 3 | 509,443.7 | 15,340.4 | 759,876 |
| BT-799 | 1,340,000 | 66,000 | 1 | 410,864 | 19,813.9 | 277,867 |
| BT-1157 | 6,830,000 | 175,000 | 1 | 317,173 | 91,857.2 | 389,461 |
| BT-787 | 2,010,000 | 92,000 | 1 | 284,651 | 21,381.2 | 79,229 |
| BT-1149 | 11,300,000 | 175,000 | 28 | 267,675.2 | 30,845.2 | 1,591,851 |
| BT-808 | 699,000 | 40,000 | 1 | 260,321 | 18,827.6 | 170,726 |
| BT-606 | 34,900 | 13,000 | 1 | 40,491 | 1,227.6 | 2,938 |
| **Total** | | **1,000,000** | | | **322,854.7** | **10,587,332** |

Current-pricing summary: 10 creators, realised total 10,587,332, realised mean
1,058,733.2, realised median 224,296.5. Under the sensitivity scenarios it
selects 6 creators / realised 7,690,909 (no cap) and 13 creators / realised
11,443,149 (sqrt pricing). Its realised total sits between the model plan and
the most-followed baseline under current pricing.

---

## 6. Early-window views as history features?

**Could earlier videos' first 1–6 day views, observed before the target went
up, be history features?** Yes in principle, but only under a strict
timestamp-as-of rule:

- Use only earlier videos by the same creator and only readings whose
  observation dates are **strictly before** the target video's first reading
  (and, defensively, before the approximate upload day `d0 - 1`; the dataset
  has no upload timestamp, so target first-reading date is a proxy).
- Never use target-window readings, later observations, same-wave siblings, or
  future outcomes. Build per-target features as of the target's cutoff.
- Partial early windows (e.g. only days 1–5 observed before target) need
  missingness indicators or masks; do not impute future days.

### Row counts (non-blacklisted exact-target model rows; earlier videos non-blacklisted)

| Split | Exact-target rows | Rows with ≥1 earlier video having any day 1–6 observation before target first reading | Creators | Earlier-video relationships | Rows with ≥3 such earlier videos | Creators with ≥3 | Rows with earlier video's day-6 observation before target first reading | Rows strictly before approximate upload day (`d0-1`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Train | 14,560 | **50** (0.34%) | 22 | 156 | 29 | 5 | 0 | 50 |
| Calibration | 19,111 | **539** (2.82%) | 15 | 1,908 | 166 | 2 | 537 | 539 |

Context for all non-blacklisted split videos (not just exact-target model
rows): train **82 of 17,431** rows / 22 creators / 253 relationships;
calibration **539 of 19,248** rows / 15 creators / 1,908 relationships.

Notes:

- The exact-delta-6 history definition gave 0 usable rows in train and 539 in
  calibration; allowing partial day 1–6 observations before the target first
  reading adds **50 train rows** but only tiny creator coverage (22 creators,
  and 5 creators with ≥3 earlier videos). Calibration coverage is also thin
  (15 creators; 2 with ≥3 earlier videos).
- In train, no earlier video's day-6 reading was observed before target first
  reading; only partial day 1–5 readings are available before target first
  reading for those 50 rows. Calibration has 537 rows with an earlier day-6
  reading available.
- Therefore early-window history features are technically possible without
  temporal leakage under strict timestamp filtering, but train/calibration
  support is sparse and would need careful validation and missingness handling.

---

## Review note (2026-12-28)

A full-codebase review verified this diagnosis file is consistent with the
current split definitions, model predictions and SIMULATED pricing function; no
repository pricing or model code was modified. Consolidated research is in
`docs/research/RESEARCH.md`, and overall conclusions are in
`docs/CONCLUSION.md`.

