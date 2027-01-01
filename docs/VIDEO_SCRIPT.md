# Creator Pilot — Two-Minute Demo Video Script

**Brief used:** “We are launching a sunscreen for college students and we have
₹10 lakh.” **Format:** screen recording + voiceover. **Target length:** 2:00
(timestamps below are cumulative). Spoken copy is ~265 words (~2 minutes at a
comfortable pace). Show the real UI; keep SIMULATED and APPROXIMATE DAY-7 PROXY
labels visible on screen. Do not show real creator names, channel names or
video titles.

| Time | Screen action | Voiceover |
|---|---|---|
| 0:00–0:15 | Open Creator Pilot Overview / Campaign Planner. Show the single brief box and three example briefs, including the sunscreen example. | “Creator Pilot turns one campaign brief into a creator spending plan a marketing manager can question, change and approve. No forms, no spreadsheets, no black-box dashboard.” |
| 0:15–0:35 | Select/type: “We are launching a sunscreen for college students and we have ₹10 lakh.” Click **Generate plan**. Wait for the plan (show loading state briefly, then Planner result card). | “We’re launching a sunscreen for college students with a ten-lakh-rupee budget. The brief is interpreted into product, audience, budget and three topics: skincare, beauty and student life.” |
| 0:35–1:00 | Open **Overview**. Show recommendation card: 22 selected creators, ₹10,00,000 budget, ₹10,00,000 planned SIMULATED spend, 71.4% category/tag-supported planned spend (target ≥70%), estimated views and range, SIMULATED and APPROXIMATE DAY-7 PROXY labels. Point to the short “Why this plan”, “What was given up” and “What could prove this wrong” areas. | “The first plan picks 22 creators and allocates the full ten lakh at SIMULATED prices. It puts 71.4% of planned spend on creators whose category or tags support the topics, within the 70% rule. It estimates 346,061 views on an APPROXIMATE DAY-7 PROXY, with a plain sum of creator ranges from about 32 thousand to 3.7 million. The overview also states why this plan, what was given up, and what evidence could prove it wrong.” |
| 1:00–1:30 | In the message box type/click **Reduce budget to ₹6 lakh** and send. Show the revised plan and change explanation (73.5% supported spend). Open **History** briefly to show v1 → v2. | “Now the manager cuts the budget to six lakh in plain language. The optimiser re-solves: 20 creators, six lakh SIMULATED allocation, 73.5% supported spend, and about 259,710 estimated views — down 86,351. It dropped four creators and added two, and every revision stays in history. Chat can discuss or change the plan, but it can never approve it.” |
| 1:30–1:50 | Open **Creators**. Click **Why this creator? CP-1177** (or show its detail) and point to the “Category/tags weak · allowed within 70% spend rule” tag, predicted 48,223 views, 80% range 4,510–515,527, ₹56,000 SIMULATED allocation and brand relevance 0.65. If a creator is on payment hold, pause for a few seconds on its “Verify before paying” card. Open **Insights** briefly to show performance, topic trends and review flags. | “Why CP-1177? It predicts 48,223 views with a 4,510 to 515,527 range for a ₹56,000 SIMULATED allocation, and brand relevance is 0.65. Its category and tags do not indicate the campaign topics, so it is clearly marked as allowed only inside the 70% supported-spend rule. Insights shows performance, topic trends from Wikipedia attention as a proxy, and review flags. Flags are things to check — never fraud accusations.” |
| 1:50–2:00 | Return to **Overview**, click **Approve plan**. Show approval confirmation and CSV download option. End on the approved banner with labels. | “One click approves revision two: 20 creators and ₹6,00,000 simulated spend. Every estimate is labelled, every trade-off is explained, and the manager remains in control.” |

**Recording checklist**

- Use a clean browser window with the backend reporting
  `predictor_mode: "trained_model"` on `/health` and Gemini enabled.
- Read all numbers from the screen at recording time; do not rely on the
  numbers written in this script if the screen differs.
- Do not display `.env`, API keys, real creator/channel names, video titles or
  raw IDs.
- If a creator is on payment hold, show the “Verify before paying” card for a
  few seconds.
- Keep the recording at or under two minutes.
