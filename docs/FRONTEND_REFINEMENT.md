# Creator Pilot — Frontend Refinement

Date: 2026-12-28. This document records the frontend design and UX refinement
milestone. It covers what changed, design decisions, components, preserved
functionality, verification and remaining limitations. No backend contract,
model output, pricing rule or campaign metric was changed.

## 1. What changed

- Replaced the monolithic `frontend/src/App.tsx` screen with a coherent
  application shell and focused feature components.
- Added a restrained design system in `frontend/src/components/ui.tsx`:
  shared buttons, status tags, panels, section headings, alerts, empty states
  and input styling.
- Built a responsive workspace shell (`AppShell.tsx`): persistent sidebar on
  desktop, compact top bar and wrapping navigation on smaller screens.
- Rebuilt the campaign planner entry point (`PlannerWorkspace.tsx`) with clear
  instructions, example briefs, validation, loading state and inline errors.
- Separated campaign status/approval (`CampaignStatusBar.tsx`), overview
  refinement (`CampaignHeader.tsx`) and the tab workspaces so the refinement
  composer is only shown on Overview instead of repeating above every section.
- Redesigned the overview (`OverviewTab.tsx`) into compact budget and outcome
  summaries, a contextual review alert, a predicted-reach chart with 80%
  uncertainty whiskers, brief constraints and a "what could prove this plan
  wrong?" section.
- Redesigned creator allocation (`CreatorsTab.tsx`) as a comparison table with
  Selected / All creators / Review flags filters, expandable per-creator detail,
  explanation and audit context, include/exclude controls, status tags and a
  "Why not this creator?" panel.
- Organised the intelligence agents into one evidence workspace
  (`IntelligenceTab.tsx`) covering Influencer Intel, Trend Scout and Campaign
  Auditor, with explicit proxy/limitation language and human-review framing.
- Added revision management (`HistoryTab.tsx`) with before-and-after metric
  comparison, dropped/added creators, opportunity cost, an all-revisions table
  and approval status.
- Added semantic page metadata and a simple CP monogram favicon.
- Added global base styles for typography, font smoothing and reduced-motion
  support.

## 2. Design decisions

### Visual language

- **Neutral foundation:** `#f7f7f8` page canvas, white surfaces, zinc border and
  text scale.
- **One restrained accent:** indigo-600 for primary actions, selected navigation
  and model data bars.
- **Semantic colour only where meaningful:** emerald for approval/success,
  amber for review/conflict warnings, red for errors and destructive actions.
- **No decorative gradients, glow effects, glassmorphism, floating shapes or
  emoji icons.** Lucide icons are limited to navigation and functional actions.
- **Quiet surfaces:** thin zinc borders, small radii (`rounded-md`/`rounded-lg`)
  and no generic drop shadows. Only tooltips use a subtle shadow for layering.
- **Consistent typography:** Inter/system sans, compact page titles
  (`text-2xl` once on the planner, `text-lg` section titles), small uppercase
  labels for metadata and tabular numerals for comparable metrics.

### Information architecture

- Navigation exposes only real sections: **Overview**, **Campaign Planner**,
  **Creators**, **Intelligence** and **Revision History**.
- Campaign-only sections appear after a campaign exists; before that the
  planner is the only workspace entry, matching real functionality.
- The campaign shell distinguishes a persistent compact status bar (revision,
  status, prediction label, budget and approval) from the Overview refinement
  composer. Refinement no longer consumes vertical space above unrelated tabs.
- Creator explanations are progressive: rows stay scannable, and expansion
  reveals selection rationale, Influencer Intel feature contributions,
  prediction caveats, auditor evidence and trend context.
- Non-selected and blocked creators are visually distinct from selected rows;
  conflict caps and review flags are inline warnings, never hidden in tooltips.
- Revision phrasing and tables use measured API values. No metrics, activity
  feeds or notifications were invented.

### Charts

- Kept Recharts and the existing API data.
- Added axis label (`Views (approximate day-7 proxy)`), formatted compact tick
  values, a legend for point estimate and 80% interval, an error bar using the
  actual `lower_views`/`upper_views`, and an explicit caption stating that only
  the top 12 selected creators are shown.
- Tooltips retain full INR and view formatting plus the 80% interval and
  simulated allocation.
- Empty states are shown when no selected creators exist.

### Responsive and interaction behaviour

- Desktop (≥1024px): fixed-width 240px sidebar within a 1440px outer frame;
  main workspace capped at `max-w-6xl`.
- Tablet/mobile: compact header shows as-of date, prediction label and pricing
  label; navigation wraps instead of clipping; cards stack; creator table rows
  become labelled stacks; wide tables get contained horizontal scrolling.
- All controls use semantic `button`, `label`, `form`, `table`, `dl` and
  `textarea` elements, visible focus rings, disabled states, `aria-current`,
  `aria-expanded` and `aria-pressed` where relevant.
- Loading states show a spinner only for the active request and disable
  conflicting actions; no fake progress bars.
- Success, warning and error feedback stays inline in context. Approval shows
  both a changed status tag/disabled approved button and the server approval
  message; API errors surface the backend detail when available.

## 3. Components modified or added

| File | Role |
|---|---|
| `frontend/src/App.tsx` | App state, health fetch, generate/refine/approve orchestration and tab selection |
| `frontend/src/components/ui.tsx` | Shared design-system primitives and input class |
| `frontend/src/components/AppShell.tsx` | Desktop sidebar, mobile header/navigation and content frame |
| `frontend/src/components/PlannerWorkspace.tsx` | Campaign brief form, examples, validation, loading and errors |
| `frontend/src/components/CampaignHeader.tsx` | Overview campaign summary, approval and refinement workflow |
| `frontend/src/components/CampaignStatusBar.tsx` | Compact campaign status/approval bar for non-overview tabs |
| `frontend/src/components/OverviewTab.tsx` | Campaign metrics, review alert, chart, constraints and falsifiability |
| `frontend/src/components/CreatorsTab.tsx` | Allocation comparison, filters and creator search |
| `frontend/src/components/CreatorRow.tsx`, `CreatorDetails.tsx`, `WhyNotPanel.tsx` | Creator detail expansion, audit context and why-not panel |
| `frontend/src/components/IntelligenceTab.tsx` | Influencer Intel, Trend Scout and Campaign Auditor presentation |
| `frontend/src/components/InsightsPerformance.tsx`, `InsightsTopics.tsx` | Performance and topic-trend insight panels |
| `frontend/src/components/HistoryTab.tsx` | Revision comparison, given-up analysis, revision table and approval status |
| `frontend/src/index.css` | Base typography, background, font resets and reduced-motion handling |
| `frontend/index.html` | Creator Pilot page title |
| `frontend/public/favicon.svg` | Neutral CP monogram favicon |

Existing API client and types files (`frontend/src/api.ts`,
`frontend/src/types.ts`) were kept as the integration contract. Backend code,
model artifacts, simulated pricing, agent logic and API endpoints were not
modified for this milestone.

## 4. Existing functionality preserved

- Campaign generation from a natural-language brief, including parser warnings.
- Full API integration with the existing FastAPI backend; no mock responses.
- Model predictions, approximate day-7 proxy labelling and 80% interval display.
- PuLP/HiGHS allocation, budget tracking, mandatory/excluded creators.
- Conflict handling: rising-topic + review-flag spend caps with
  "Verify before paying" and human-review wording.
- Refinement in natural language, including the ₹10 lakh → ₹6 lakh demo action.
- Include/exclude creator actions from the creator rows.
- Immutable revision history, change summaries, dropped creators, added
  creators, opportunity cost and "what could prove this plan wrong?".
- Approval action and approval confirmation state.
- Honest labels: `MODEL (APPROXIMATE DAY-7 PROXY)`, `SIMULATED`, `DUMMY`
  fallback, Wikipedia attention proxy and non-accusatory auditor flags.
- Pseudonymous creator identifiers and existing catalog contents.

## 5. Tests performed

- **Backend tests (current repository after the 70% supported-spend rule):**
  `DATABASE_URL=:memory: backend/.venv/bin/python -m pytest -q` — `164 passed`.
- The browser interaction checks below were run during the original frontend
  refinement milestone against that milestone's backend; a later hardening pass added
  targeted headless Chrome click checks for creator search, conflict override,
  chat questions, page refreshes, wrong-address fallback and reload after a
  backend restart (see `docs/REPORT.md`). Current frontend lint/test/build
  checks pass (`36` Node tests).
- **Frontend lint:** `npm run lint` in `frontend/` — passed with no reported
  errors or warnings.
- **Frontend production build:** `npm run build` in `frontend/` — passed
  (`tsc -b && vite build`) with no large-chunk warning: the chart-heavy
  Insights page is lazy-loaded (main JS 403 kB, lazy Insights 439 kB).
- **Actual browser interaction test:** ran headless Google Chrome via the
  Chrome DevTools Protocol against a live local FastAPI backend and the
  production Vite preview. The script exercised:
  - initial planner state and examples;
  - campaign generation (v1 overview, metrics and labels);
  - creator details expansion;
  - Intelligence content;
  - budget refinement ₹10 lakh → ₹6 lakh and v1→v2 comparison/history;
  - creator exclusion and inclusion creating later revisions;
  - approval and confirmation state;
  - responsive layout checks at 1440×1000 desktop, 768×1024 tablet and
    390×844 mobile.
- **Browser results:** all exercised flows completed against the real API;
  console errors = `0`; no page-level horizontal overflow was detected on the
  tested desktop/tablet/mobile layouts; all four mobile navigation destinations
  and the mobile planner were checked.
- **Backend interaction log:** campaign create, refine (multiple), and approve
  requests returned HTTP 200; no 5xx responses occurred.

This was ad-hoc browser automation, not a committed end-to-end test suite.
No automated accessibility audit (for example axe) or visual-regression suite
was run.

## 6. Remaining UI limitations

- Hardening update: the chart-heavy `InsightsPage` now loads lazily, so no
  chunk exceeds 500 kB (main 403 kB, lazy Insights 439 kB). Further tab-level
  splitting remains optional.
- Charts show the top 12 selected creators rather than all selected creators or
  a separate budget-distribution chart; the full rows remain in the Creators
  tab.
- The refinement composer lives on Campaign Planner by design. Other pages keep
  a single small “Change plan” link; moving refinement into a dedicated drawer
  or modal would be a possible future UX enhancement.
- Approval messages from the backend and frontend formatting both use Indian
  digit grouping (`₹6,00,000`).
- No persisted dark theme, toast system or command palette was added; these are
  not required by the current API or workflow.
- Browser verification is local and ad hoc; CI currently runs lint/build/tests
  but not browser interaction tests.

