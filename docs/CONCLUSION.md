# Creator Pilot — Conclusion

Date: 2027-01-01. As-of date: **2024-12-10**. This conclusion is derived only
from the measured evidence in `docs/research/`, `docs/REPORT.md` and the
repository code and test suite, updated for the Prompt 6 hardening pass.

## Overall conclusion

Creator Pilot delivers the requested end-to-end product: a natural-language
campaign request is parsed deterministically with an optional Gemini path,
creator performance is predicted by a trained LightGBM model blended with a
creator's recent completed-post average when history exists, split-conformal
80% intervals are reported, PuLP/HiGHS optimises budget-constrained selections,
Trend Scout and Campaign Auditor supply supporting evidence, and the React UI
exposes explanations, revisions, conflict holds and approval. All numerical
outcomes come from Python/ML/optimisation; the optional LLM only parses
language and never invents metrics.

## What the evidence supports

- **Dataset feasibility:** The fixed-age YouTube dataset is suitable under an explicit
  approximation. The dataset gate passed with **367** test-period creators
  having ≥3 usable earlier videos (threshold 100), so no YouNiverse fallback
  was required. The current test pool is **2,622** creators.
- **Leakage discipline:** chronological train/calibration/test splits have
  7-day purge gaps, non-overlapping outcome windows and strict history
  eligibility. The weight-selection and conformal calibration creator groups
  are disjoint. Assertions and artifact tests pass.
- **Prediction quality:** the blended model improves test MAE over both the
  metadata-only model and the recent-average baseline: **1.37637** vs
  **1.47038** vs **1.57056** (n = 5,954; RMSE 1.76428). It beats recent-average
  for creators with ≥3 earlier videos (1.22108 vs 1.25810), but still loses
  for 1–2 earlier videos (1.11774 vs 1.03499). This is a real negative result.
- **Calibration and uncertainty:** overall 80% coverage is **83.0%** with mean
  width 4.73866 log1p units; calibration group B coverage is 80.021% with
  `q = 2.36933`. Coverage by history group is not uniform: 78.4% (0 history),
  91.0% (1–2), 88.0% (≥3).
- **LLM baseline:** measured on the fixed n = 60 sample (57 unique creators) as
  `gemini-3.5-flash-lite`, MAE **1.72871**, RMSE **2.21322**. The blended model
  on the same sample has MAE 1.34064, so the LLM was worse; no numbers were
  simulated.
- **Campaign optimisation:** on the single 2,622-creator test snapshot under
  the same ₹10,00,000 budget and SIMULATED prices, model-optimised picks spent
  ₹9,92,000 and realised **11,717,944** proxy views vs **70,485,469** for the
  most-followed baseline — a negative total result driven by an extreme
  upper-tail creator. Our plan had a higher realised median (170,726 vs
  70,032). In the 500-pool robustness check, the model had the highest median
  (1,850,178), highest win rate (0.558) and beat most-followed pairwise in 369
  of 500 pools (131 losses).
- **Product behaviour:** the ₹10L → ₹6L refinement flow works on the current
  trained blended model under the 70% category/tag supported-spend rule: AI
  brief v1 selects 23 creators, spends ₹9,99,000 and predicts 425,613.8 views
  with 70.97% supported spend; v2 selects 17 creators, spends ₹5,98,000 and
  predicts 258,575.9 views (change −167,037.9) with 70.23% supported spend,
  dropping 7 and adding 1. The sunscreen brief selects 22 creators, spends
  ₹10,00,000 and predicts 346,061.1 views with 71.4% supported spend; its ₹6L
  refinement selects 20 creators, spends ₹6,00,000 and predicts 259,709.7
  views with 73.5% supported spend. Unsupported selected creators are marked,
  and an unattainable 70% target falls back to the highest supported share
  with a stated shortfall. Immutable revisions, explanations, conflict holds
  and approval are covered by tests (**164 backend passed** locally; **36
  frontend tests** passed).
- **App parity:** the deployed predictor uses the same shared blend formula and
  `w = 0.40` artifact value as the evaluation; the plan-level range is labelled
  as a plain sum of per-creator 80% bounds, not a joint 80% interval.
- **Honesty and privacy:** SIMULATED pricing, APPROXIMATE day-7 proxy, DUMMY
  fallback, Wikipedia-attention-proxy and human-review-only auditor labels are
  present throughout API/UI; committed catalog and evidence use pseudonymous
  IDs and aggregates only. The 27/30 topic recheck is described as Gemini
  self-consistency, not accuracy.

## What the evidence does not support

- **Verified day-7 performance:** The fixed-age YouTube dataset has no upload timestamp; the
  target is an approximate proxy (calendar delta 6 from first reading), not
  verified day-7 views.
- **Consistent history advantage:** the blend was selected on only 9
  calibration creators (365 rows) and calibrated on 172 history rows from 5
  creators; earlier metadata-only test results had already been seen. It still
  loses to recent-average for 1–2 earlier videos and has group-dependent
  coverage.
- **Campaign-level superiority on the single snapshot:** model-optimised picks
  realised 11,717,944 proxy views vs 70,485,469 for most-followed. The
  most-followed total is dominated by one extreme observation, but this remains
  a negative measured result.
- **LLM superiority:** the measured LLM baseline (MAE 1.72871) was worse than
  the model and both simple baselines on the fixed sample.
- **Market pricing:** all prices are SIMULATED; the 2,622-creator catalog is a
  pseudonymous aggregate pool, not a live marketplace.
- **Causal trend impact:** Wikipedia attention is only a proxy and has not been
  shown to translate into creator audience or conversion growth.
- **Topic label accuracy:** the 50-label manual topic check is still
  `pending_manual_review`; no human accuracy result exists yet. Topic labels are
  also heavily imbalanced (`other` 1,177 of 2,622; `skincare` 8); attempted
  relabelling worsened coverage and no improved labelling was evaluated on a
  fresh 50-creator sample.

## Limitations to carry forward

1. No upload timestamps; target age uncertainty is roughly ±1 day.
2. Subscriber counts are post-upload observations, not as-of-upload snapshots.
3. Train split has zero usable-history rows; history comparison is only
   feasible in calibration/test with very few creators contributing history.
4. Global split-conformal intervals are not group-conditional by history count.
5. The earlier 27/30 number is Gemini self-consistency, not ground truth; the
   manager has not yet completed the 50-label manual check.
6. Topic labels remain imbalanced and unverified: `other` is 1,177 of 2,622
   creators and `skincare` only 8; no improved fresh-50 evaluation was done.
7. Optional Gemini parsing requires a runtime key and network access; live
   Gemini measured 7.87 s create and 6.00 s refine (above the 3 s target;
   earlier run before the 70% supported-spend rule), while current local
   deterministic plans under the 70% rule measured 1.50–1.87 s create and
   1.41–1.59 s refine. Gzip reduced local responses from 254–308 KB decoded to
   about 20–23 KB; decoded payloads remain large.
8. Remote GitHub Actions run was not verified in this environment; local Ruff,
   Pytest (164 passed), ESLint, 36 Node tests and Vite build evidence stands.

## Readiness and recommended next steps

- **Hackathon prototype readiness:** usable and defensible as a thin,
  explainable product flow with honest measured evidence and documented
  negative results.
- **Still outstanding for submission:** manager completion of the 50-label
  manual topic check; PDF presentation (max 5 pages), live deployment,
  two-minute demo video and ZIP package.
- **Do not claim:** verified day-7 accuracy, consistent superiority over
  recent-average or most-followed, fraud detection, market pricing, or topic
  label ground-truth accuracy.

## Document map

- Research synthesis: `docs/research/RESEARCH.md`
- Full measured report: `docs/REPORT.md`
- Pre-test Prompt 5 method: `docs/EVALUATION_METHOD.md`
- Manual topic check: `docs/research/topic_manual_check_50.json`
- Pricing/backtest notes: `docs/DIAGNOSIS.md`
- Prompt log: `OPENCODE_LOG.md`
