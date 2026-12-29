# Creator Pilot — Conclusion

Date: 2026-12-28. As-of date: **2024-12-10**. This conclusion is derived only
from the measured evidence in `docs/research/`, `docs/REPORT.md` and
`docs/DIAGNOSIS.md`, plus the repository code and test suite.

## Overall conclusion

Creator Pilot successfully delivers the requested end-to-end product: a
natural-language campaign request is parsed deterministically (with optional
Gemini fallback), creator performance is predicted by a trained LightGBM model
with split-conformal 80% intervals, PuLP/HiGHS optimises budget-constrained
selections, Trend Scout and Campaign Auditor supply supporting evidence, and
the React UI exposes explanations, revisions, conflict banners and approval.
All numerical outcomes come from Python/ML/optimisation; the optional LLM only
parses language and never invents metrics.

## What the evidence supports

- **Dataset feasibility:** Candidate B is suitable under an explicit
  approximation. The dataset gate passed with **367** test-period creators
  having ≥3 usable earlier videos (threshold 100), so no YouNiverse fallback
  was required.
- **Leakage discipline:** chronological train/calibration/test splits have
  7-day purge gaps, non-overlapping outcome windows and strict history
  eligibility. Assertions and artifact tests pass.
- **Prediction quality:** test MAE **1.47038**, RMSE **1.85957**, 80% interval
  coverage **80.9%** (n = 5,954). The model beats the creator-history baseline
  overall (1.47038 vs 1.57056 MAE) and for zero-history creators (1.52338 vs
  1.87065).
- **Uncertainty:** calibration coverage 80.012% with conformal quantile 2.38761
  log1p units; interval width is wide, reflecting genuine metadata-only
  uncertainty.
- **Product behaviour:** the ₹10L → ₹6L refinement flow works, produces
  immutable revisions with dropped-creator and trade-off explanations, and
  supports approval. Tests cover budget, mandatory/excluded creators, conflict
  caps, prediction sensitivity, parser behaviour, API flow and privacy checks
  (**18 passed** locally).
- **Honesty and privacy:** SIMULATED pricing, APPROXIMATE day-7 proxy, DUMMY
  fallback, Wikipedia-attention-proxy and human-review-only auditor labels are
  present throughout API/UI; committed catalog and evidence use pseudonymous
  IDs and aggregates only.

## What the evidence does not support

- **Verified day-7 performance:** Candidate B has no upload timestamp; the
  target is an approximate proxy (calendar delta 6 from first reading), not
  verified day-7 views.
- **Superiority when history exists:** the metadata-only model **loses** to the
  recent creator-average baseline for creators with 1–2 earlier videos
  (1.41740 vs 1.03499 MAE) and ≥3 earlier videos (1.39057 vs 1.25810 MAE).
- **Campaign-level superiority:** on the test-period backtest, model-optimised
  picks realised **7,476,188** proxy views vs **70,485,469** for the
  most-followed greedy baseline. The baseline's total is dominated by one
  extreme creator (99.48%), but the required comparison is still a negative
  measured result.
- **LLM guessing baseline:** NOT RUN because `GEMINI_API_KEY` was absent; no
  numbers were fabricated.
- **Market pricing:** all prices are SIMULATED; the demo catalog is a
  29-creator pseudonymous subset, not a live marketplace.
- **Causal trend impact:** Wikipedia attention is only a proxy and has not been
  shown to translate into creator audience or conversion growth.
- **Optimality of the pricing cap:** the pricing sensitivity diagnosis shows
  outcomes are sensitive to the simulated pricing rule (cap removal changes
  picks from 8 to 18 and realised proxy total from 7,476,188 to 940,735).

## Limitations to carry forward

1. No upload timestamps; target age uncertainty is roughly ±1 day.
2. Subscriber counts are post-upload observations, not as-of-upload snapshots.
3. Train split has zero usable-history rows; history comparison is only
   feasible in calibration/test.
4. Model features exclude view-history features; a history-aware model with
   strict temporal validation is the clearest modelling improvement.
5. LLM baseline and optional Gemini paths remain unverified without an API key.
6. Remote GitHub Actions run was not verified in this environment; local Ruff,
   Pytest (18 passed), ESLint and Vite build evidence stands from the previous
   milestone.

## Readiness and recommended next steps

- **Hackathon prototype readiness:** usable and defensible as a thin,
  explainable product flow with honest measured evidence and documented
  negative results.
- **Still outstanding for submission:** PDF presentation (max 5 pages), live
  prototype deployment, two-minute demo video and ZIP package; optional
  `GEMINI_API_KEY` run for the LLM baseline; history-aware model research.
- **Do not claim:** verified day-7 accuracy, fraud detection, market pricing,
  or superiority over the most-followed baseline on realised views.

## Document map

- Research synthesis: `docs/research/RESEARCH.md`
- Full measured report: `docs/REPORT.md`
- Pricing/backtest diagnosis: `docs/DIAGNOSIS.md`
- Prompt log: `OPENCODE_LOG.md`

