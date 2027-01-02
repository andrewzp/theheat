# Quality Trend & Rejection Log

> September 29 evaluation boundary: the grades below are historical editorial
> observations. They are not independent factual qualification, a controlled
> comparison, or authorization to resume posting. The historical resumption rule
> below is retained as history and is superseded by current evidence, policy,
> revision and publication controls. Never revert those controls to resume.
>
> New comparisons use `src/evaluation/copy_comparison.py`: exact same-evidence
> pairs, explicit factual dispositions and provenance, supplied blinded order,
> and hash-bound human ratings. Record punch, clarity and unnecessary words;
> report eligible/rated/unrated denominators, ties and abstentions separately.
> No human ratings means no preference result. A shorter rejected or unverified
> candidate cannot establish a quality win. No new live quality measurement is
> claimed by adding this contract. Retain source/QC timing and archive limits.

Two views of the same thing: **are the bot's tweets getting better over time, or not.**

## The resumption bar

> **Posting resumes when the majority of corpus-graded drafts in a cycle earn A grades.**
> Set 2026-04-26. Posting paused until then.

We grade drafts on an A through F rubric in `docs/DRAFT_CORPUS.md` (the longitudinal corpus archive). This file pulls the headline metric out of every grading cycle so trend is visible at a glance, plus logs rejection events so the "what got cut" history is traceable.

## A-grade rate by cycle

| Date | Drafts | A | B | C | D/F | A-rate | ≥50%? | Notes |
|------|-------:|--:|--:|--:|---:|------:|:-----:|-------|
| 2026-04-24 | 35 | 3 | 6 | 6 | 20 | **9%** | ✗ | Pre-voice-engine-v2 baseline. Most rejects were continent-only locations + "powers N homes" formulas. |
| 2026-04-25 | 7 | 3 | 3 | 1 | 0 | **43%** | ✗ | First post-v2 cycle. Largest single jump. Era anchors landing for the first time. |
| 2026-04-27 | 11 | 1 | 5 | 1 | 4 | **9%** | ✗ | Regression. Banned-formula opener variants returned via Sonnet rewrite path. Era anchors over-deployed. Plus one political-anchor (Elon, since pruned). Humor-lens evaluation surfaced what's failing. |
| 2026-04-29 | 3 | 0 | 2 | 0 | 0 | **0%** | ✗ | Three records, all using era anchors — third cycle with this pattern. User direction same day: park era anchors at 1-in-10. Voice engine v3 shipped: gate + addendum-mismatch fix + SYSTEM_PROMPT vehicle-agnostic rewrite. Next 3 cycles will show whether the gate empirically works. |
| 2026-05-12 | 0 | — | — | — | — | **—** | ✗ | No pending drafts (queue empty). All four production kills diagnosed and fixed: PR #82 (station-name regex for `4 NE` + ANG suffix), PR #80 (FRP bundle-side rounding), PR #82 (ocean_sst User-Agent header), PR #82 (river_gauges graceful degradation). PR #76 also added writer-side length-cap retry + KILL; PR #82 added JSON-parse retry + KILL. The 18:39 UTC alerts run is the first cycle against the fixes — first chance for fresh drafts to reach pending under the new voice + guardrails. Andrew also manually rejected Mankato cold record 2026-05-11 with voice direction: "defensive 'A record is a record' closer" (now banned via PR #74 HARD RULE). |
| 2026-05-13 | 4 | 0 | 1 | 3 | 0 | **0%** | ✗ | First graded two-bot cycle. 3 fire drafts (Mali, Campeche, Mongolia) all used identical formula opener + seasonal-explanation structure — fire template convergence identified as new failure mode (P6). Chuuk FSM monthly_high (76-year record) is the one B: clean data, no Wodehouse violation, but expository second sentence instead of a punchline. P3 self-kill failure not observed (positive). FRP bundle rounding (#80) confirmed working (309.6, 364.7, 307.6 MW values clean). |
| 2026-05-14 | 5 | 0 | 1 | 4 | 0 | **0%** | ✗ | 4 carry-overs from May 13 (grades unchanged: 1B/3C) + 1 new monthly_low (Bethel, ME — 16yr archive, 1°F margin) graded C. Cold-record quality floor identified: writer over-passes shallow-archive cold records that fail the editorial bar Andrew established (Mankato reject May 11). No named mechanics across all 5 drafts. P5 confirmed in two-bot context for 4th consecutive cycle (Apr 25, Apr 27, May 13, May 14). P6 empirical test still pending (fire drafts pre-date PR #89 fix). |
| 2026-05-15 | 10 | 1 | 5 | 4 | 0 | **10%** | ✗ | First coral_bleaching cycle (8 of 10 drafts); 1 fire (BC, P6 fix confirmed — different opener); 1 monthly_low (Bethel Maine B-). Galapagos A- = first A-grade in two-bot corpus (ratio framing + buffer-failure system clause). 7/8 coral drafts identical two-sentence template → P7 added. ~~P2~~ FRP rounding moved to Resolved (2 clean cycles). ~~P3~~ fire self-kill 3rd cycle without observation (approaching Resolved). P5 (name humor moves) now 4 cycles evidence. |
| 2026-05-16 | 10 | 1 | 4 | 5 | 0 | **10%** | ✗ | First coral_bleaching cycle. 8 coral drafts; 7 template-converge on DHW-explanation structure (new failure mode P7). Galapagos earns A- (24.5°C-weeks = double mortality threshold; cold upwelling buffer framing = ecosystem incongruity). Austral Islands B+ (geographic expansion framing). BC fire breaks formula opener — P6 fix confirmed empirically. No Wodehouse violations. No P3 fire self-kills (2nd consecutive). 10 new drafts; 4 carryovers from May 13 not re-counted. |
| 2026-05-17 | 14 | 1 | 7 | 6 | 0 | **7%** | ✗ | 14 pending: 4 carry-over fire/record from May 12-13, 1 monthly_low (Bethel Maine), 1 fire (BC), 8 coral_bleaching (first appearance of signal type). Single A-: Galapagos coral (24.5°C-weeks, double mortality tier; cold-upwelling incongruity + "stress accumulates fast" deadpan closer). 3 B+: Madagascar coral + Austral Islands coral (location-specific second sentences doing real work) + Chuuk carry-over. DHW explanation convergence: 5 of 8 coral drafts use near-identical second-sentence explanation by draft [10]; new failure mode → P7 added. BC fire [6] confirms PR #85 opener-variety fix working but "today" baked in (stale). Fire carry-overs [1]/[2]/[4] also stale (4-5 days; operator-reject needed). P5 cycles updated (4 cycles). F3 critic (PR #120) now in pipeline; unclear whether coral batch passed through it. |
| 2026-05-18 | 12 | 1 | 7 | 3 | 0 | **9%** | ✗ | First coral bleaching batch (9 drafts). Template convergence: 8 of 9 coral drafts share identical 2-sentence structure; 4 use near-verbatim DHW-persistence formula as second sentence. Costa Rica Pacific (A-): "heat that builds has nowhere to drain" — best closer since Apr 26 Mali. Galapagos (B+, score 88): strongest signal but conditional closer costs the A-. P3 self-kills and P4 Wodehouse violations both absent (fixes holding). Triage ON (PR #134, 2026-05-17) — sub-threshold coral drafts (7.2, 4.4°C-weeks) in this queue predate triage; expect fewer in next cycle. New proposals: coral bleaching template convergence (P6) + DHW formula over-deployment (P7). Staleness: 4 fire drafts flagged (BC explicit "today" + 3 fire "is radiating" >5 days); bulk-reject skipped — `gh` CLI unavailable; operator must use dashboard. |
| 2026-05-19 | 14 | 3 | 6 | 5 | 0 | **21%** | ✗ | First graded coral_bleaching batch (9 drafts). 3 A-: Madagascar (DHW contrast-reveal "persistence is what kills"), Galapagos (upwelling-failure + double mortality threshold), Costa Rica Pacific (no-upwelling "nowhere to drain"). 4 B+: Fiji/Nauru/Austral Islands coral + Siberia fire (P6 template broken; timing incongruity embedded). 2 B-: Bethel ME monthly_low + Stahl Peak snow extreme (5× record understated). 5 C/C+: 2 sub-threshold coral + Southern Borneo (low floor threshold) + Nooksack (station artifact "Mf Nooksack") + BC fire (stale). New proposals: P7 coral opener formula convergence, P8 snow ratio as punchline. P5 partially confirmed (fire drafts lack named mechanics). |
| 2026-05-20 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. 18 carry-overs from May 12–18, all previously graded. Draft [18] (Siberia fire "today") newly crosses 48h staleness threshold (~69h). 5 fire drafts total await operator rejection (Drafts 1, 2, 4, 6, 18). No new proposals; no active proposal evidence updates. Triage ON; no-draft cause unconfirmed (triage-cap/score-gate/writer-kill cascade possible — operator should check suppression ledger). |
| 2026-05-22 | 0 | — | — | — | — | **—** | ✗ | No fresh drafts. 18 carry-overs all graded in prior cycles (May 13–19). 5 stale fire drafts identified for bulk-reject (drafts 1/2/4/6 fire + draft 18 Siberia "today"); bulk-reject skipped — gh CLI absent (7th consecutive skip). Queue static since May 15; 7 days without new drafts reaching pending. Likely cause: seasonal quiet or triage stage filtering; check `triage_cap` suppression ledger and `source_health`. No proposal evidence updates. |
| 2026-05-23 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. 13 carry-overs (down from 18 — operator rejected 5 stale fire drafts on 2026-05-22 per BRIEFING.md: Mali + Campeche + Mongolia fire + BC fire + Siberia fire). 0 new staleness candidates; all 13 remaining drafts lack real-time-baked language. 4th consecutive no-fresh-draft grading cycle. Queue static since 2026-05-18T15:52Z. Routine beacon write attempted under new 0.9.1.0 Step 9.5 prompt. Proposals re-ordered by leverage (P5 > P7 > P8 > P_new). No proposal evidence updates. |
| 2026-05-24 | 0 | — | — | — | — | **—** | — | No fresh drafts. 13 carry-overs (same queue as May 23; no new operator actions). 0 bulk-reject candidates by policy; gh CLI absent (8th consecutive skip). Queue static since May 18T18:06Z. Most likely new suppression bottleneck: evidence contract gate (0.9.0.0) — operator should check `stage="evidence_contract"` suppression ledger for May 18–24. No proposal evidence updates. |
| 2026-05-25 | 0 | — | — | — | — | **—** | — | No fresh drafts. 13 carry-overs (same 13 as May 24). 5th consecutive no-fresh-draft cycle. Queue static since 2026-05-18T15:52Z (7 days, ~42 cron cycles). Evidence contract gate (`stage="evidence_contract"`, 0.9.0.0) remains the most likely suppression bottleneck — operator should verify kill count in suppression ledger before concluding signal drought. Coral drafts 7–10 days old; NOAA CRW DHW updated daily; operator must verify freshness before publishing. `gh` CLI absent (9th consecutive staleness-skip, May 13→May 25). No proposal evidence updates. |
| 2026-05-26 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. 13 carry-overs (same queue as May 25). **6th consecutive no-fresh-draft cycle**; queue static since May 18T15:52Z (8 days, ~48 cron cycles). No bulk-reject candidates by policy; `gh` CLI absent (10th consecutive skip). Coral drafts now 8–11 days old; operator must verify NOAA CRW DHW values before publishing. Evidence contract gate most likely suppression bottleneck — operator should check `evidence_contract` kill counts in suppression ledger for May 22–26. No proposal evidence updates. |
| 2026-06-07 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | First fresh draft in 19 days. Barrow, Alaska precipitation_extreme (213.8 mm/3d, 42.5% above record): B+ (permafrost drainage ecosystem specificity; "sheets across the surface instead" — implied contrast, soft close vs. A-grade declaratives). Restate-math minor violation (63.8 mm above the record of 150.0 mm). n=1; not statistically meaningful. 0.9.15.0 gpm S3 feed appears to have unlocked precipitation_extreme type. TTL sweep cleared 13 carry-overs including 3 A-/B+ coral drafts. P5 not observed (ecosystem specificity deployed naturally). |
| 2026-06-08 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. 1 carry-over (Barrow Alaska precipitation_extreme, B+ from Jun 7 — not re-graded). Queue static since Jun 7T04:07Z (~35h). No proposal evidence updates. Staleness check: draft ~35h old, no real-time-baked language — clear. |
| 2026-06-09 | 0 | — | — | — | — | **—** | — | No fresh drafts. Queue now empty (0 pending; Barrow AK precipitation_extreme draft cleared between Jun 8 ~15:00 UTC and Jun 9 ~15:00 UTC — likely published or operator-rejected). No proposal evidence updates. P_new (cold record quality floor) moved to Resolved: 6 consecutive fresh-draft cycles without observation (May 15–19 + Jun 7). `gh` CLI absent (13th consecutive staleness skip). |
| 2026-06-10 | 0 | — | — | — | — | **—** | — | No fresh drafts. Queue confirmed empty (0 pending; verified Jun 9 clear still holds). No proposal evidence updates. P_new archived in Jun 9 run; P5/P7/P8 at last-known counts. Pipeline healthy (0.9.22.0+). `gh` CLI absent (14th consecutive staleness skip). |
| 2026-06-11 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Queue confirmed empty (3rd consecutive no-fresh-draft cycle since Jun 7). Barrow Alaska B+ carry-over cleared between Jun 8–9 by operator (under 7d TTL, not auto-expired; likely published). No new drafts since Jun 7T04:07Z (4 days). No proposal evidence updates; P_new archived Jun 9. `gh` CLI absent (15th consecutive staleness skip). |
| 2026-06-12 | 0 | — | — | — | — | **N/A** | — | No pending drafts. Jun 7 Barrow draft confirmed posted. 1 approved draft (Chesnee SC monthly_low, Jun 10, score 86) graded B+ as voice observation (not pending). Same B+/A- implied-close gap as Barrow Jun 7: "threaten gardens well into early summer" implies frost vs. declarative form. New proposal P_close added. P_new not triggered — Chesnee counter-evidence (35yr archive, 7°F margin, SE US — fails all kill criteria). Bot at 0.9.47.0 (voice engine unchanged). `gh` CLI absent (16th consecutive staleness skip). |
| 2026-06-13 | 2 | 0 | 0 | 2 | 0 | **0%** | ✗ | 2 fresh drafts: monthly_low (Red Dog Mine AK — P_new re-activated, 17yr/1°F/Arctic Circle, C+); dust_event debut (Riyadh — 2,083 μg/m³ flat without WHO ref, C). P_close 3rd cycle (Red Dog Mine: mechanism-only close — most concrete evidence yet). P_dust new proposal added. Supply flags WRITER_SAMPLES=2+CRITIC_REVISE now live. No Wodehouse violations. Bot at 0.9.67.0. |
| 2026-06-14 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. 2 carry-overs from Jun 13 (Red Dog Mine C+, Riyadh C — not re-graded). Both ~31h old; neither stale by policy. No proposal evidence updates. P_close/P_new/P_dust unchanged from Jun 13 counts. |
| 2026-06-15 | 9 retro | 6 | 2 | 1 | 0 | **67%** | ✓ | Retroactive grades: 9 drafts posted/approved/rejected Jun 2–15; 0 pending. **First cycle above 50% bar (retroactive caveat).** Suppression-failure + ecosystem isolation mechanics driving A-range. P_new confirmed (Red Dog Mine rejected — 17yr, 1°F, Arctic; 2nd cycle). P7 counter-evidence (2 coral drafts used alt opener forms → Resolved). New types: hot10 (B+), dust_event (B). Chesnee SC (approved Jun 10) missing posted_at — possible posting failure. |
| 2026-06-16 | 0 | — | — | — | — | **N/A** | — | 0 pending drafts. No new evidence for any active proposal. Pipeline active (triage_cap + critic + writer + fact_check kills observed in Jun 15 22:27 suppression log). Chesnee SC posting flag from Jun 15 unresolved — operator verify. 20th consecutive staleness-skip. |
| 2026-06-17 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | 1 new draft: Urumqi China dust_event (B- — "traps it" declarative close vs Riyadh's "disperses it"; better close, same WHO-calibration gap). 4 of 5 gist drafts since Jun 8 already graded in Jun 12–15 entries (Chesnee A-, Beaver Dams A-, Riyadh C/B, Red Dog Mine C+). P_dust 2nd cycle confirmed (Urumqi: 2,260 μg/m³ = 151× WHO PM2.5 daily; unstated). P8 retired (4 fresh-draft cycles without snow_extreme since May 19). 21st consecutive staleness skip. |
| 2026-06-18 | 2 | 0 | 2 | 0 | 0 | **0%** | ✗ | 2 fresh precipitation_extreme drafts. Barrow AK (71.2 mm single-day, prior record 0.0 mm — B+): elite signal, over-packed sentence 2, P_close implied close ("any of it"). Amsterdam (314.4 mm / 7d, 4.8% above prior — B): thin margin, restate-math, P_close implied close ("stack up faster than they drain"). Opener template convergence across all 3 precipitation_extreme corpus drafts → P9 added. P_close 5th cycle. 22nd consecutive staleness skip. n=2. |
| 2026-06-19 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Queue empty. All 3 Jun 18 precipitation_extreme drafts operator-rejected (Barrow daily B+, Amsterdam B, Barrow 7-day [ungraded, created Jun 18T15:43Z after prior grading window]). First operator rejection of a B+ graded draft (Barrow 71.2mm/prior 0.0mm). No proposal evidence updates. 23rd consecutive staleness skip. |
| 2026-06-22 | 1 retro | 1 | 0 | 0 | 0 | **100%** | (n=1) | Retroactive grade: Barrow 7-day precip (A-) — flagged ungraded in Jun 19/21. "Has nowhere to go" = first precipitation_extreme declarative-consequence close (P_close positive evidence). Restate-math confirmed (P9 3rd cycle). Queue empty (4th consecutive day). 25th staleness skip. |
| 2026-06-23 | 3 | 1 | 2 | 0 | 0 | **33%** | ✗ | 3 fresh drafts (created Jun 22T17–19Z, after prior grading window). Cope Rch TX all_time_high (A-): "push extremes fast" = declarative-consequence, P_close positive evidence; accelerating-warming + ecosystem specificity. Columbus GA all_time_high (B): 1°F margin, dual-mechanism second sentence, P_close 6th cycle failing. Mediterranean SST regional_sst_anomaly (B): comparative-implied close ("retains heat faster than open-ocean basins"), "today" staleness risk at Jun 24T17:12Z, unexplained NOAA 2.5°C threshold (A3 filed). 26th consecutive staleness skip. |
| 2026-06-24 | 2 | 0 | 2 | 0 | 0 | **0%** | ✗ | 2 fresh drafts. Randolph UT monthly_high B+ (134yr archive, ecosystem specificity "normally blunts" — P_close 7th cycle failing, implied-consequence form). Al Aḥmadī Kuwait air_quality_hazard B (10.1× WHO stated, shamal mechanism — P_close 7th cycle failing, resolution-close subtype "by evening"; P_dust positive: WHO ratio present unlike dust_event drafts). First air_quality_hazard in corpus. Draft [2] "June 24" date-baked — stale by Jun 26T14:50. 27th consecutive staleness skip. |
| 2026-06-25 | 5 | 0 | 4 | 1 | 0 | **0%** | ✗ | 5 fresh drafts. Siberia fire B+ (965.6 MW, highest in corpus; companion-fire peer comparison + "burns deep" = P_close positive). Barrow precip B+ (ratio-to-annual-precip P_close positive; P9 template 5th). Michigan monthly_low B (lake-effect, P_close failing). Taiz Yemen dust_event ×2 (C+/B-): P_dust 3rd cycle, all 4 dust_event corpus drafts template-converged. P_close 8th cycle: 3 failing, 2 positive. 28th consecutive staleness skip. |
| 2026-06-26 | 3 | 0 | 1 | 2 | 0 | **0%** | ✗ | 3 fresh drafts (all precipitation_extreme). Anchorage B (183.8 mm/3d, 22.5% margin, orographic stall mechanism, P_close mechanism-only failing). Amsterdam C+ (157.1 mm, 4.73% margin, canal-capacity incongruity, P_close implied-consequence failing). Aktobe C+ (150.8 mm, 0.53% margin, steppe-aridity + half-year ratio, P_close borderline). Threshold artifact: all 3 cite "previous 3-day record of 150.0 mm" — detection threshold used as prior record (`previous_record_year: null`). P9 6th cycle: all 3 use opener template; all 3 have restate-math. P_close 9th cycle: Anchorage mechanism-only + Amsterdam implied-consequence failing; Aktobe half-year ratio borderline. 29th consecutive staleness skip. |
| 2026-06-21 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Queue empty (~2.5d since last resolved drafts Jun 18). P_new archived (2nd time) — 3 consecutive cycles without cold-record: Jun 15/17/18. No evidence updates for P_close/P9/P_dust/P5. 24th consecutive staleness skip. |
| 2026-06-27 | 2 | 0 | 1 | 1 | 0 | **0%** | ✗ | Fire + precipitation_extreme. Fire (Canadian Prairies/BC, 1,517.9–2,979.4 MW): B+ — comic triple, three-fire national cluster, period-form closer; BC fires at ~3,000 MW undersold by minimum-threshold framing in S3. Precipitation (Amsterdam, 157.1 mm, 4.7% above record): C+ — ecosystem specificity correct, signal too thin (score 74, 7.1 mm margin, maritime climate). P6 fire formula fix holding (3rd post-ship fire draft). P5 natural mechanic deployment 2nd consecutive cycle (comic triple + ecosystem specificity deployed without explicit naming). P_precip_floor new proposal: writer over-passes shallow-margin precipitation records in wet-climate locations. n=2, not statistically meaningful. 13th consecutive gh staleness skip. |
| 2026-06-29 | 5 | 4 | 1 | 0 | 0 | **80%** | ✓ | 5 fresh (1 Jun-28 carry-over not re-graded). [2] marine_heatwave A- (floor/ceiling inversion; "already the floor of a new streak" — first marine_heatwave in corpus). [4] Congo fire A- (first A-grade fire in two-bot corpus; ecosystem incongruity "convective lid"). [5] Prudhoe Bay A- (91°F at 70°N; latitude peer-comparison; P_compound 2nd cycle). [6] Amsterdam A- (declarative close "nowhere for the water to go"; P9 8th cycle; P_precip_floor 2nd cycle). [3] France reganom B+ (pre-#349; P_close failing). P_close 11th cycle: 3 pos/1 fail/1 n/a. **BAR CLEARED: 80% > 50% resumption bar.** 31st consecutive staleness skip. Immediate operator attention: [1] Mediterranean stale ~Jun 30T04Z, [2] marine_heatwave stale ~Jun 30T17Z. |
| 2026-06-28 | 5 | 0 | 4 | 1 | 0 | **0%** | ✗ | 5 fresh (2 Jun-27 carry-overs not re-graded). [3] Taiz dust_event C+ (P_dust 4th cycle, no WHO anchor, mechanism-only P_close fail; 5th consecutive dust_event template-converged). [4] Mediterranean SST B+ (P_close borderline positive "nowhere fast to go" — closest to declarative in batch). [5] Astana precip B+ (51.1/3.9 mm = 13× implicit; steppe closer; P9 7th cycle). [6] Beaver Dams all_time_high B+ (P_close implied fail; P_compound new — archive+margin double-qualifier). [7] Casper monthly_low B (P_close implied fail; P_compound 2nd obs). P_close 10th cycle. New proposal P_compound. No Wodehouse violations (7th consecutive clean cycle). 30th consecutive staleness skip. |
| 2026-06-30 | 9 | 2 | 5 | 2 | 0 | **22%** | ✗ | 10 pending (1 stale excl.: Mediterranean regional_sst_anomaly "today" ~59h). 2 A-: GMST marine_heatwave (floor/ceiling inversion "already the floor of a new streak" — first marine_heatwave graded this cycle); Prudhoe Bay all_time_high (92 score, 101°F at 70°N, latitude peer-comparison). 5 B: France reganom B+, Astana B+, Antwerpen B+, Amsterdam B, Colorado B-. 2 C+: Phalodi + Taiz dust_event (P_dust 5th+6th cycle, zero named mechanics, WHO anchor absent). P9 9th cycle: 3/3 fresh precip drafts (Astana/Antwerpen/Colorado) show opener template + restate-math. P5: dust_event still no named mechanics (2nd consecutive cycle). regional_anomaly debut: France reganom B+ (score 88, 6-city +8.4°C avg, 2.8σ — first reganom in corpus post-#349). A-rate: 22% (below bar cleared Jun 29; different signal mix, fewer A-prone types). 32nd consecutive staleness skip. |
| 2026-07-01 | 4 | 0 | 3 | 1 | 0 | **0%** | ✗ | 14 pending (10 carry-overs from Jun 28–30, unchanged; 4 fresh). Basrah, Iraq absolute_extreme B (83 score, "offers no evaporative relief" P_close positive, but sentence 1 names its own internal tier — "the 47°C absolute-extreme threshold for the Northern Subtropical band"). Morrill Fire, Nebraska fire_footprint B (first of type; "the underlying sand can begin to shift" is the batch's best closer; same tier-jargon cap — "the 250,000-hectare tier that marks a continent-scale footprint"). Al Baṣrah al Qadīmah, Iraq absolute_extreme B- (same Basra metro area as the Jun-30 draft, 3 days later; same tier-jargon; softer mechanism-only close). Wadi Halfa, Sudan dust_event C+ (8th consecutive dust_event draft, still no WHO/consequence anchor; two-step lift/settle mechanism is the best-constructed dust mechanism yet). **New pattern promoted to active proposal P_tier** (was A3, awaiting-evidence since Jun 23): 4 of 14 pending drafts across 3 signal types state an internal scoring-tier name verbatim instead of describing the world. 2 stale carry-overs newly flagged: [1] Mediterranean SST (~83h, "today") and [2] GMST marine_heatwave (~70h, "today's reading") — both bulk-reject candidates, `gh` unavailable. **Operational note:** `main`'s copies of these docs are stale since Jun 8; this cycle continues grading on the unmerged `daily-plan-current` rolling branch, which carries 23 days of cycles (Jun 9–Jun 30) main doesn't have yet. 33rd consecutive staleness skip. |
| 2026-07-02 | 3 | 0 | 2 | 1 | 0 | **0%** | ✗ | 17 pending (14 carry-overs from Jun 28–Jul 1, unchanged; 3 fresh). Ft Green, Florida all_time_high B ×2 (102°F, 26yr archive, 1°F margin — P_compound double-qualifier; same reading + margin on consecutive days, likely duplicate-location cluster; first draft "the lid lifts fast" B, second reused weaker "overcome that convective ceiling" close C+). Basrah, Iraq absolute_extreme B (48°C, 3rd Basra-area draft in 3 days; P_tier tier-jargon leak — "threshold marking absolute extremes for this latitude band" — same cap as Jul 1's two Basra drafts). P_tier 4th cycle / 6th instance. P_compound 4th cycle. P_close 13th cycle (1 positive, 1 failing, 1 borderline). No dust_event/precipitation_extreme drafts this cycle — P9/P_dust/P5 no new evidence; P_precip_floor archived (3 consecutive cycles without a qualifying observation). 2 carry-overs still stale and unactioned: Mediterranean SST (3rd cycle) and GMST marine_heatwave (2nd cycle). New: all 3 `absolute_extreme` corpus drafts ([11]/[13]/[16]) now have forecast dates that have elapsed by grading time — none crosses the mechanical 48h threshold but all misstate the date if posted. 34th consecutive staleness skip. |
| 2026-07-03 | 3 | 1 | 1 | 1 | 0 | **33%** | ✗ | 20 pending (17 carry-overs from Jun 28–Jul 2, unchanged; 3 fresh). Canadian Arctic fire A- (792 MW, "reaches carbon the frozen ground has held for millennia" — 3rd P_close-positive carbon-release fire close after Jun 25 Siberia, strongest yet). Near-duplicate Canadian Arctic fire B+ (same 792 MW signal, drafted 68 seconds after the first, weaker "centuries"/"organic soil layers" close). Typhoon Bavi C+ (first `cyclone_rapid_intensification` in corpus; "the rapid-intensification threshold is 30 kt in 24 hours" — P_tier's 4th signal type; ratio-as-punchline close undercut by sharing its clause with the tier-jargon leak; raw JTWC URL appended to the tweet text — likely bundle-leak bug, flagged for the engineer, not folded into the grade). P_close 14th cycle (2 positive). P_tier 5th cycle / 7th instance / 4th signal type. Duplicate-generation pattern now confirmed a 3rd time across a 3rd signal type (Ft Green all_time_high, Basrah absolute_extreme, now Canadian Arctic fire). 3 carry-overs newly/still stale: Mediterranean SST (4th cycle), GMST marine_heatwave (3rd cycle), and [11]/[13] Basra-area absolute_extreme both newly cross the 48h mechanical threshold on top of their already-elapsed forecast dates. 35th consecutive staleness skip. **Operational note: `main` still unmerged since Jun 8 — 25 consecutive daily cycles stranded on `daily-plan-current`, including the Jun 29 bar-clearing (80%) cycle.** |
| 2026-07-04 | 10 | 2 | 4 | 0 | 0 | **20%** | ✗ | **Complete queue turnover** — all 20 of Jul 3's pending drafts (including the 4 stale reject-candidates) are gone; 10 fresh drafts, zero carry-overs; cause unconfirmed (bulk-reject/publish/TTL — operator should verify). Largest statistically-meaningful sample since Jun 29 (n=5). 2 A-: Typhoon Bavi (2nd `cyclone_rapid_intensification` draft — avoids the P_tier violation that capped Jul 3's 1st instance at C+, lands the type's first P_close-positive close: "storms... can intensify faster than forecasters or ships can react"); Loxahatchee FL all_time_high ("the column runs free" overcomes a P_compound double-qualifier opener). 2 B+: Island Pond VT all_time_high (P_compound, P_close failing/hedged); Antwerpen precip — **value-identical re-issue of the Jun 30 B+ draft under a new draft_id**, graded on precedent not fresh evidence. 6 B: Barrow + Astana precip (**P9 reopened** — both repeat the archived opener-template + restate-math pattern on the very first reappearance, exactly as the Jul 3 archive note predicted; Astana's close is P_close FAILING at a new low — a bare fact with no mechanism or consequence, stranding the batch's best joke: 358mm/week vs ~300mm/year); Basrah + Al Başrah al Qadīmah absolute_extreme (4th/5th Basra-area instances, both repeat the P_tier tier-jargon leak, P_tier caps at B regardless of P_close quality — consistent with [11]/[16] precedent); Rocky Mountains CO fire (mid-latitude drought-mechanism-only class, same as Jun 30's Colorado B-, graded B on slightly better ecosystem specificity); Urumqi dust_event (P_dust confirmed again, no WHO anchor). P_close 15th cycle (3 positive, 6 failing). P_tier 6th cycle / 9 instances / still 4 signal types. P_compound 5th cycle. P9 reopened after 1 cycle archived. `gh` CLI absent, 36th consecutive skip. |
| 2026-07-05 | 5 | 1 | 3 | 1 | 0 | **20%** | ✗ | 15 pending (10 carry-overs from Jul 4, unchanged; 5 fresh). 1 A-: eastern Siberia fire (556.1 MW; "doesn't just burn the surface — it thaws the ground beneath it" — 4th corpus confirmation that the permafrost-carbon fire mechanic reliably clears P_close, joining Jun 25 Siberia and Jul 3 Canadian Arctic ×2). 1 B+: Johannesburg air_quality_hazard (10.9× WHO stated, richer causal chain than Jun 24's Al Aḥmadī — "Highveld winter" + household-burning source attribution — but P_close failing, accumulation-not-consequence close). 1 B: Doha, Qatar absolute_extreme — **P_tier confirmed outside the Basra-area cluster for the first time** (same tier-jargon phrase on a city 1,500+ km from Basrah), P_close positive (best close of the signal type yet — "closing off the evaporative cooling that makes extreme dry heat survivable") but still capped at B, reconfirming P_tier is a hard ceiling regardless of close quality. 1 B-: 3rd Urumqi dust_event draft — same station, 3rd distinct reading, near-verbatim repeat of the same resolution-form close for a 3rd time (new duplicate-location subtype: frozen mechanism, varying reading). 1 C+: Phalodi, India dust_event (10th dust_event corpus draft, no WHO anchor, resolution-form close, no named mechanic). P_close 16th cycle (2 positive, 3 failing). P_tier 7th cycle / 10 instances / 1st cross-location confirmation. P_dust 9th cycle (11 of 11 dust_event instances without WHO anchor). P9/P_compound not tested this cycle (no precipitation_extreme or record-type draft). `gh` CLI absent, 37th consecutive skip. **Operational note: `main` still unmerged since Jun 8 — 28 consecutive daily cycles stranded on `daily-plan-current`.** |
| 2026-07-06 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — queue is an exact match to Jul 5's 15 graded drafts (same `draft_id`s, scores, text); no re-grading performed, all grades stand. No active-proposal evidence updates (P_close/P_tier/P_dust/P9/P_compound/P5 all unchanged from Jul 5). **2 strict staleness bulk-reject candidates newly identified:** [4] Basrah and [6] Al Başrah al Qadīmah `absolute_extreme`, both >48h old (56.2h/52.8h) with a forecast date (July 4) now 2 days elapsed — same Basra-area class flagged Jul 1–3. Write skipped: `gh` CLI absent, no gist-write tool available via the GitHub MCP server this session (38th consecutive skip, May 13 → Jul 6) — logged for operator manual reject. [15] Doha's forecast date (July 5) has also elapsed but is under 48h — flagged to watch, not yet a strict candidate. **Operational note: `main` still unmerged since Jun 8 — 29 consecutive daily cycles stranded on `daily-plan-current`, including the Jun 29 bar-clearing (80%) cycle.** |
| 2026-10-28 | 15 | 0 | 7 | 6 | 2 | **0%** | ✗ | 15 fresh (no graded cycles on main since Jul 6). 2 B (Quetta, Riyadh dust_event — first WHO-anchored dust drafts), 5 B-, 6 C+ (P_tier ×5: cyclone threshold/advisory jargon, VIIRS "top tier"), 2 D (identical Guam/Typhoon Champi NWS paraphrase, stale, panic register). Same-event saturation: Isaias ×3, Klang/Shah Alam, Guam ×2. |
| 2026-10-29 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — queue is an exact match to Oct 28's 15 graded drafts (oldest 22 days, newest 12); no re-grading, grades stand. No proposal evidence updates. All 15 remain staleness bulk-reject candidates; gist write blocked (invalid `gh` token / 403), skipped. Nothing new has reached pending since Oct 17 — operator should check suppression ledger / source health. |
| 2026-10-31 | 4 | 0 | 3 | 1 | 0 | **0%** | ✗ | 4 fresh, queue turned over (Oct 28's 15 gone; intake resumed Oct 30). 3 B- (Riyadh dust_event, Riyadh PM2.5 — same city/day duplicate, Brazil MODIS fire 978.7 MW), 1 C+ (Urumqi, disclaimer close). All PM drafts carry WHO multiples (P_dust counter-evidence, cycle 2). P_close 0/4 positive. No bulk-reject needed (oldest 35h); gist write blocked, skipped. |
| 2026-11-02 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — queue is an exact match to Oct 31's 4 graded drafts; no re-grading, grades stand. No proposal evidence updates. 3 strict staleness candidates (Riyadh ×2, Urumqi; 69–84h, Oct 30 forecasts elapsed); gist write blocked (invalid `gh` token / 403), skipped. Intake quiet since Oct 31 03:28 UTC. |
| 2026-11-03 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — 1 pending is Oct 31's Brazil fire (B-, graded). Other 3 Nov 2 carry-overs gone from queue (cause unconfirmed). No proposal evidence updates. Intake dry since Oct 31 03:28 UTC. |
| 2026-11-04 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Verkhoyansk hot10 B (clean exact data, no close/punch; first hot10 graded). Oct 31 Brazil fire carry-over (B-) not re-graded, ~98h old. P_close +1. Gist write skipped (invalid token). |
| 2026-11-06 | 1 | 0 | 0 | 1 | 0 | **0%** | ✗ | n=1 fresh: Riyadh dust_event B- (WHO 55× stated — P_dust counter-evidence cycle 3; strong peak/mean setup spent on "model forecast, not station-measured" disclaimer close — P_close +1; "near 6,015" hedge). Carry-overs Brazil fire (B-) and Verkhoyansk (B) not re-graded. Verkhoyansk now a strict staleness candidate (109h, Wed forecast elapsed). Gist write skipped (invalid token). |
| 2026-11-08 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — 2 pending are Verkhoyansk (B) and Riyadh (B-), both graded Nov 4/6. Both now strict staleness candidates (forecast days elapsed, 4.5d/2.5d). Gist write skipped (invalid token). No proposal evidence updates. |
| 2026-11-09 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Shymkent hot10 B (clean exact data, forecast-labelled; no close, milder violation than Verkhoyansk). P_close +1. hot10 skeleton identical to Verkhoyansk (n=2, watch only). Verkhoyansk + Riyadh are strict staleness candidates; Shymkent forecast day elapsed, crosses 48h Nov 10. Gist write skipped (`gh` token invalid). |
| 2026-11-10 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — queue identical to Nov 9 (Verkhoyansk B, Riyadh B-, Shymkent B; all previously graded). Verkhoyansk + Riyadh strict staleness candidates; Shymkent ~45h, crosses 48h today. Gist write skipped (invalid token / API path blocked). No proposal evidence updates. |
| 2026-11-11 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — 2 pending are Riyadh dust (B-) and Shymkent hot10 (B), both previously graded; Verkhoyansk left the queue. Both now strict staleness candidates (6.1d / 69h, forecast days elapsed). Gist write skipped (invalid token). No proposal evidence updates. State gist at 7.79 MB with size warnings. |
| 2026-11-12 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — queue identical to Nov 11 (Riyadh dust B-, Shymkent hot10 B; previously graded). Intake not dry: 2 Ulan Bator hot10 drafts (Nov 9, Nov 10) auto-published, bypassing pending; both reuse the hot10 skeleton (watch n=4). Both pending are strict staleness candidates (7.1d / 93h). Gist write skipped (invalid token). State gist 7.89 MB. |
| 2026-11-13 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — 1 pending (Shymkent hot10 B, previously graded). Riyadh dust cleared by bot TTL sweep (`staleness_ttl_7d`, Nov 12 16:52Z). Auto-publish bypassed pending again: Tunis hot10 (Nov 12, same skeleton — watch n=5) + Oct monthly_climate_report (Nov 13, dashboard-approved). Shymkent strict staleness candidate (~118h); gist write skipped (invalid token). No proposal evidence updates. |
| 2026-11-14 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — 1 pending (Shymkent hot10 B, previously graded). No new drafts entered state at all since the Nov 13 monthly_climate_report (no auto-publishes either; hot10 watch stays n=5). Shymkent strict staleness candidate (~141h); gist write skipped (invalid token); TTL sweep due ~Nov 15 18:03Z. No proposal evidence updates. 5th consecutive no-fresh-draft cycle. |
| 2026-11-15 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — 1 pending (Shymkent hot10 B, previously graded). Zero intake since the Nov 13 monthly_climate_report (~57h; no auto-publishes; hot10 watch stays n=5). Shymkent strict staleness candidate (~165h); gist write skipped (invalid token); TTL sweep due ~18:03Z today. No proposal evidence updates. 6th consecutive no-fresh-draft cycle. |
| 2026-11-16 | 0 | — | — | — | — | **N/A** | — | No fresh drafts — queue empty. Shymkent hot10 cleared by bot TTL sweep Nov 15 18:56Z. Zero intake since Nov 13 06:15Z (~81h); selection holding 4–9 fire/absolute_extreme candidates as manual-only, 0 auto-eligible. No proposal evidence updates. 7th consecutive no-fresh-draft cycle. |
| 2026-11-17 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Saint Louis (Senegal) +39°C / Yakutsk −38°C `observed_metar_contrast` B — first of type in corpus. Clean exact-figure juxtaposition, Wodehouse-clean, no close; telegraphic slash/sign-prefix format. P_close +1. Ends 7-cycle no-fresh-draft run. No stale drafts (observed, ~2h old). Gist write not needed. |
| 2026-11-18 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Sarh (Chad) 40°C / Yakutsk −38°C `observed_metar_contrast` B. Readings-first order fixes Nov 17's inverted setup; colon-label data-card format, "airport" ×3. 3 more METAR pairs created+rejected between pulls (not graded); 4 skeletons in 5 drafts, Yakutsk cold anchor in all 5. 0/5 METAR pairs posted (4 `awc_source_window_elapsed`, today's `awc_current_source_unavailable`). P_close +1 (weak), P_event_sat +1, P5 archived. |
| 2026-11-19 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Nouakchott (Mauritania) 37°C / Yakutsk −35°C `observed_metar_contrast` B. Same colon-label card as Sarh — 3rd identical skeleton in a row; "Nouakchott/Oumtounsy" official-name slash. 1 carry-over (Sarh B, not re-graded). **First METAR pair posted** (Kununurra/Yakutsk, auto, 01:56Z; not graded — never pending at a pull). Yakutsk anchor 7/7, 3 in 22h. P_close +1 (weak), P_event_sat +1. No stale drafts. |
| 2026-11-20 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Shepherd Bay (Canada) −28.2°C / Tete (Mozambique) 40°C `observed_metar_contrast` B. First non-Yakutsk pair (Yakutsk 9/10); same colon-label card, 6 in a row; mixed precision gives a "68.2°C" gap. 1 carry-over (Sarh B, >48h). Kununurra/Yakutsk posted a 2nd time (07:10Z, ~29h after the first; 2/10 posted). San José/Yakutsk created+rejected between pulls (not graded). P_close +1 (weak), P_event_sat +1, new P_metar_card. |
| 2026-11-21 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Tete (Mozambique) 42°C / Magadan (Russia) −31°C `observed_metar_contrast` B. Card layout 7/7; whole-degree readings (Nov 20 mixed precision gone); "Magadan/Sokol" slash name (2nd). Tete warm half twice in ~23h. 1 carry-over (Sarh B, ~72h, strict stale). Shepherd Bay rejected `awc_source_window_elapsed`; no new posts (2/11). P_close +1 (weak), P_event_sat +1, P_metar_card +1. |
| 2026-11-22 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. 1 carry-over (Sarh B, ~96.5h, strict stale, 3rd cycle). Tete/Magadan rejected `awc_source_window_elapsed`; Teresina/Yakutsk created 32s later and auto-posted (3/12 posted; ungraded). It uses "Arpt" in place of "airport", the 3rd raw station-name form. Yakutsk on the feed 3× in ~66h. P_metar_card +1, P_event_sat +1 (both observational). |
| 2026-11-23 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. 1 carry-over (Sarh B, ~120.5h, strict stale, 4th cycle). Tambacounda/Yakutsk auto-posted 11:20Z (4/13 posted; ungraded): "Arpt" on a 2nd consecutive post, card 9/9, 72°C gap same as Teresina. Yakutsk 4/4 posts, ~40h after the last. P_metar_card +1, P_event_sat +1 (both observational). |
| 2026-11-24 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted, posted or rejected since the Nov 23 pull. 1 carry-over (Sarh B, ~144.5h, strict stale, 5th cycle). 3 METAR candidates killed before pending (Kayes/Yakutsk pair, critic `weak_signal`; 2 `observed_metar_gust`, critic + fact_check). Their bundles carry "Arpt" in the `airport` field, so the label comes from upstream. P_metar_card +1, P_event_sat +1 (both observational). P_close not archived (0 graded cycles since Nov 21). |
| 2026-11-26 | 1 | 0 | 0 | 1 | 0 | **0%** | ✗ | n=1 fresh: Charleston, SC `coastal_observed_report` C+ (first of the type). Leads with the 0.99 m MLLW gauge height; the 0.65 m residual comes second; "(MLLW)" in copy, "at that moment" padding, disclaimer close, metric-only on a US station. Autoship outcome `unknown`, no tweet_id. Sarh cleared by bot TTL (`staleness_ttl_7d`). Posted since Nov 24: Teresina/Yakutsk (exact pair repeat, ~101h after Nov 21) and the first `observed_metar_gust` (Ushuaia). No Nov 25 cycle on the branch. P_close +1, P_event_sat +1, P_metar_card +1 (obs.), new P_coastal_lead. |
| 2026-11-28 | 1 | 0 | 0 | 1 | 0 | **0%** | ✗ | n=1 fresh: The Battery, NY `coastal_observed_report` C+. Same shape as Charleston: 2.20 m MLLW gauge height leads, the 1.12 m residual second; "(MLLW)", "at that moment", "(~4 ft)" round-up of 3.7 ft, parenthetical disclaimer close. Held `automatic_text_over_200_scalars` (207 chars). Charleston carry-over still `publish_outcome: unknown` (~81.5h, strict stale). Posted since Nov 26: Baltimore coastal (datum lead, residual close), Magadan/Newman pair (card 12/12), Sørvágur gust (km/h now leads). No Nov 27 cycle on the branch. P_coastal_lead +1 (confirmed, 3/3 coastal texts), P_close +1, P_metar_card +1 (obs.). |
| 2026-11-30 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; everything new since Nov 28 auto-posted within ~90s (ungraded): Limnos gust (km/h lead, 2nd in a row), SF and Seattle coastal (both datum-first, both 0.50 m residual printed "0.5 m (2 ft)" for 1.6 ft; 5/5 coastal texts datum-first). 2 carry-overs, both strict stale: Charleston C+ (~105.5h, `publish_outcome: unknown`), Battery C+ (~86.5h). Valledupar/Yakutsk critic-killed; Yakutsk/Learmonth capped. No Nov 29 cycle on the branch. P_coastal_lead +1, P_metar_card +1, P_event_sat +1 (all observational). |
| 2026-12-02 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; the 2 new drafts auto-posted within ~90s (ungraded): Teresina/Yakutsk METAR pair (Nov 30 21:22Z; same pair as Nov 21 and Nov 26, 3rd post, ~117h after the 2nd; card 13/13, "Arpt" ×2) and Îles de la Madeleine gust (Dec 1; km/h lead 3/3, label opener 4/4). Los Angeles coastal killed at fact-check (datum-first, 6/6; checker objected to "0.6 m (2 ft)" for 0.563 m and to "MLLW" as an uncovered span). New type `satellite_precipitation_report` (Madagascar IMERG cell, 167 mm) killed at local precheck ×2; coordinates and "IMERG grid cell" in copy, watch only. 2 carry-overs, both strict stale: Charleston C+ (~153.5h, `publish_outcome: unknown`), Battery C+ (~134.5h). Gist write 403. P_event_sat +1 (13), P_metar_card +1 (11), P_coastal_lead +1 (4), all observational. No Dec 1 cycle on the branch. |
| 2026-12-03 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Yakutsk (Russia) −35°C / Newman (Australia) 36°C `observed_metar_contrast` B, caught 6s after drafting with auto-approve armed. Card 14/14, "Arpt" ×2, unspaced dash (2nd in a row). Same warm station and same 71°C gap as the Nov 28 Magadan/Newman post; passes both proposed P_event_sat keys. Seattle coastal killed at fact-check (uncovered spans "MLLW"/"NOAA", 2nd coastal kill in two days; "1.906 m" three-decimal gauge height, "0.55 m (2 ft)"; 7/7 coastal texts datum-first). Charleston cleared by bot TTL Dec 3 13:52Z, `publish_outcome: unknown` never reconciled. 1 carry-over: Battery C+ (~158.5h, strict stale, TTL ~Dec 4 00:35Z). Nothing posted between pulls. Gist write 403. P_metar_card +1 (12), P_event_sat +1 (14), P_close +1 (weak), P_coastal_lead +1 (5, obs.). |
| 2026-12-04 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; the 2 new drafts auto-posted within ~90s (ungraded): Port Elizabeth gust (Dec 4 08:44Z; km/h lead 4/4, label opener 5/5) and Mirny/Kalgoorlie METAR pair (Dec 4 10:19Z; card, "Arpt" ×2, slash name, unspaced dash 4/4; Russian Far East cold half 8/8 posted pairs, Australian warm half 4/8). Taloyoak/San Miguel pair critic-killed `weak_signal` at 63°C. 1 carry-over: Yakutsk/Newman B (~24h, not strict stale); its Dec 3 auto-publish failed `awc_http_502` and it is now manual, so the Dec 3 "almost certainly posted" note was wrong. Battery cleared by bot TTL Dec 4 08:42Z. Cyclone Bertrand rapid-intensification signal held at `evidence_contract` ×2 (`invalid_valid_time`, RFC-822 timestamp), no writer text. No coastal candidates. P_metar_card +1 (13), P_event_sat +1 (15, weak), both observational. |
| 2026-12-05 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; the 1 new draft auto-posted within ~90s (ungraded): Stanley gust (Dec 4 17:31Z; label opener 6/6, km/h lead 5/5, "Airport" capitalised, a 4th label form; 2nd gust post of Dec 4, six gust posts now 94/96/94/94/98/93 km/h). Nothing drafted since Dec 4 17:30Z. No pair text. 1 carry-over: Yakutsk/Newman B (~48h, strict stale; `not_sent` after `awc_http_502`, manual). Cyclone Bertrand held at `evidence_contract` 3 more times (5 total, advisories 003–005; RFC-822 timestamp), gone from the Dec 5 run; never reached the writer. Anchorage coastal capped (`global_cap=1`), no text. Two cold `absolute_extreme` candidates (scores 86, 88) held `type_has_no_automatic_arming_route`. Gist write 403. P_metar_card +1 (14), observational. |
| 2026-12-06 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; the 1 new draft auto-posted within ~90s (ungraded): Sarh/Mirny METAR pair (Dec 6 13:22Z; card, "Arpt" ×2, unspaced dash 5/5; 77°C, widest posted; Mirny cold half 2nd time in ~51h; Russian Far East cold half 9/9 posted pairs). Brazil IMERG rain cell (165 mm, 4 Dec) took the single writer slot four runs running and was killed each time (critic `weak_signal`, fact-check `rainfall_point_scope_required`, fact-check uncovered span "NASA IMERG"; one row rolled out of the log); 3 texts, coordinates written three ways incl. "-5.05°N, -56.85°W". Three pairs capped behind it, incl. Yakutsk/Newman again. 1 carry-over: Yakutsk/Newman B (~72h, strict stale 2nd cycle; `not_sent`, manual). Anomalies over the gate held `bundle_capture_too_large` (11 rows Dec 6); `absolute_extreme` 88/85/85 no arming route. No coastal or cyclone candidates. Gist write 403. P_metar_card +1 (15), P_event_sat +1 (16, weak), both observational; new P_sat_rain (2 cycles, 5 killed texts). |
| 2026-12-07 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted or posted since the Dec 6 pull (last post Sarh/Mirny, Dec 6 13:22Z). Five alert runs, two writer attempts, both The Battery `coastal_observed_report`, both killed at fact-check on uncovered span "NOAA" (4/4 coastal kills since Dec 2 carry it); datum lead 9/9, gauge height "0.95 m" then "1.219 m" four hours apart. No METAR pair promoted. **Arctic sea-ice record low (10.105M km² vs 10.415M, 2016; score 89) held at `evidence_contract` `missing_provenance` in both Dec 7 runs; first sea-ice candidate logged, no text.** 1 carry-over: Yakutsk/Newman B (~96h, strict stale 3rd cycle; `not_sent`, manual). Anomalies over the gate held `bundle_capture_too_large` (12 rows, now incl. Manitoba); `absolute_extreme` 86/85/83 no arming route. No cyclone or satellite-rain candidates. Gist API 403; state gist 7.58 MB. P_coastal_lead +1 (6), P_event_sat +1 (17, weak), both observational; P_metar_card and P_sat_rain not seen (no opportunity). |
| 2026-12-08 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; 3 new drafts auto-posted within ~90s (ungraded): Baltimore coastal (Dec 7 16:18Z; datum lead 10/10, "0.59 m above MLLW ... 0.64 m above the predicted tide", residual larger than the reading; posted with "NOAA" in copy after 4 kills on that span), Vestmannaeyjar gust (98 km/h, Dec 7 21:51Z), Iqaluit gust (104 km/h, Dec 8 02:02Z; first over 100; label opener 8/8). Lethbridge gust killed at local precheck `awc_gust_scope_missing` ("County Airport", 5th label form). No pair text; 4 pairs capped (`global_cap=1`), one per run. **Arctic sea-ice record low held a 3rd time (10.197M km² vs 10.423M, 2025; score 86; `missing_provenance`); Cyclone Bertrand held a 6th time, now category 4 (120 kt; RFC-822 timestamp).** 1 carry-over: Yakutsk/Newman B (~120h, strict stale 4th cycle; `not_sent`, manual). Anomalies over the gate held `bundle_capture_too_large` (13 rows); `absolute_extreme` 32 rows 83–86 no arming route; Lumber Rvr Sp record held `autoship_source_stale` (new reason). Gist API 403; state gist 7.68 MB. P_coastal_lead +1 (7), P_metar_card +1 (16), P_event_sat +1 (18, weak), all observational; P_sat_rain not seen (2nd cycle, no opportunity). |
| 2026-12-09 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; 1 new draft auto-posted within ~90s (ungraded): Narssarssuaq gust (94 km/h, Dec 8 23:36Z; label opener 9/9). **3 METAR pair texts killed at fact-check, 3/3 since Dec 8 17:12Z** (Teresina/Mirny 78°C, Mirny/Learmonth 79°C, Kayes/Mirny 75°C; all the card, "Arpt" ×2, Mirny cold half 3/3): checker returned `passed: true` but its quoted spans carried `\u0000` runs or `\u0087` for "°", so `invalid_claim_span` fired. Not a writing fault. 4 gust candidates held `awc_gust_bundle_changed` (new reason); San Luis/Ulan-Ude pair capped. 1 carry-over: Yakutsk/Newman B (~144h, strict stale 5th cycle; `not_sent`, manual; TTL ~Dec 10). Anomalies over the gate held `bundle_capture_too_large` (9 rows, 4th cycle); `absolute_extreme` up to 59 rows a run, no arming route; Lafayette monthly record `autoship_source_stale`; 34 dust/air-quality forecast rows `editorial_forecast_excluded`; `fire_footprint` failed ×2. No sea-ice, cyclone, coastal or satellite-rain candidates. Gist API 403; state gist 7.70 MB. P_metar_card +1 (17), P_event_sat +1 (19, weak), both observational; P_coastal_lead not seen (1st cycle), P_sat_rain not seen (3rd cycle), no opportunity for either. |
| 2026-12-10 | 1 | 0 | 1 | 0 | 0 | **0%** | ✗ | n=1 fresh: Macau `satellite_precipitation_report` B- ("Near Macau, Macao: NASA IMERG satellite estimates ~263 mm (~10.4 in) of water-equivalent precipitation in the 24 hours of 8 Dec UTC — one grid cell, not a city-wide total."). First satellite-rain text to reach pending after 5 killed; first with a place name, no coordinates. Six hedges on one figure, double tilde, restated scope as a disclaimer close, no scale for the number (bundle has no comparator). Held `automatic_text_over_200_scalars` at 203 scalars, manual. 2 drafts auto-posted within ~90s (ungraded): Yakutsk/Learmonth pair (Dec 10 03:03Z; 80°C, widest posted; card, "Arpt" ×2; first pair through fact-check since the 3 `invalid_claim_span` kills, so that fault is intermittent) and Shepherd Bay gust (Dec 10 08:19Z; 137 km/h, strongest of ten; **mph lead on a Canadian station**, first non-km/h lead since Nov 26; label opener 10/10). Macau also logged as a 3-day `precipitation_extreme` row (75 against 70, no arming route) in four runs. 1 carry-over: Yakutsk/Newman B (~168h, strict stale 6th cycle; TTL due ~15:05Z). `absolute_extreme` up to 95 rows a run, no arming route; Natchitoches anomaly `bundle_capture_too_large` (5th cycle); Eden record `autoship_source_stale`; Kaani cyclone forecast row excluded; `fire_footprint` failed every run. No sea-ice or coastal candidates. Gist API 403; state gist 7.85 MB. P_sat_rain +1 (3, first graded), P_close +1 (disclaimer), P_event_sat +1 (20, weak), P_metar_card +1 (18, obs.); P_coastal_lead not seen (2nd cycle, 1st graded, no opportunity). |
| 2026-12-11 | 2 | 0 | 2 | 0 | 0 | **0%** | ✗ | n=2 fresh, both `satellite_precipitation_report`, both B-: Tuen Mun, Hong Kong ("Near Tuen Mun, Hong Kong: NASA IMERG satellite estimates ~176 mm (~6.9 in) of water-equivalent precipitation in 24 hours on 9 Dec UTC — one grid cell, not a city-wide total."; the Macau sentence with the nouns changed, held `automatic_text_over_200_scalars` at 205) and Bolivia ("Bolivia (one IMERG grid cell, ~17°S/65°W): NASA satellite estimates ~159 mm (~6.3 in) water-equivalent precipitation in 24 hours on 9 Dec UTC."; cell-only bundle, scope once, no close, three tildes, 174 scalars). **Bolivia auto-send attempted Dec 11 02:37Z and failed: `publish_outcome: unknown`, no tweet_id, back to manual; `twitter_metrics` 403 Forbidden in the same run; first send after #906/#908/#909 reached main.** Nothing posted since Shepherd Bay (Dec 10 08:19Z). 1 carry-over: Macau B- (~45h, crosses 48h Dec 11 17:53Z). Yakutsk/Newman cleared by bot TTL (Dec 10 20:01Z). METAR pairs and gusts now held before the writer (`awc_format_spacing`, then `awc_*_reader_context_unavailable`; 6 nominations, 0 writer attempts). Coastal lead fix merged (#906), no coastal text yet. A second Hong Kong rain cell capped (`pending_type_cap=3`); `absolute_extreme` 83 rows, no arming route. State gist touched 8.01 MB. P_sat_rain +1 (4, 3 graded), P_close +1 (disclaimer), P_event_sat +1 (21: Macau and Tuen Mun, one region, consecutive days, one sentence shape); P_metar_card not seen (type held upstream); P_coastal_lead shipped, unconfirmed. |
| 2026-12-12 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted or posted since the Dec 11 pull (last post Shepherd Bay, Dec 10 08:19Z, ~55h). Four alert runs, two writer attempts, both Boston `coastal_observed_report`, both killed at the critic (`weak_signal`, 62 against 60): "Boston, MA gauge (NOAA preliminary): about 2 ft above the predicted tide at 15:42 UTC, 11 Dec." and the same sentence at 01:18 UTC, 12 Dec. **First coastal text since #906: difference lead, one amount, no gauge height, no "MLLW", 2/2; P_coastal_lead fix confirmed in text.** "about 2 ft" stands for 0.505 m and 0.523 m (1.66, 1.72 ft); "NOAA" passed fact-check both times. 3 carry-overs, all satellite_precipitation_report B-, all manual: Macau (~69h, strict stale 1st cycle), Tuen Mun (~43h, crosses 48h Dec 12 20:01Z), Bolivia (~36.5h, `publish_outcome: unknown` unreconciled; `twitter_metrics` clean again Dec 12 01:27Z). METAR pairs and gusts held before the writer in all four runs (5 nominations; 11 in 8 runs). Madagascar rain cell capped ×4 (`pending_type_cap=3`). Cyclone Bertrand held a 7th time (125 kt, +45 kt/24h; RFC-822 timestamp). `absolute_extreme` 73–84 rows a run and `precipitation_extreme` 13 a run, no arming route. Gist API 403; state gist touched 8.09 MB. P_event_sat +1 (22, weak, obs.); P_sat_rain not seen (1st cycle, type capped); P_metar_card not seen (2nd cycle, held upstream); P_close not counted. |
| 2026-12-13 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted, killed or posted since the Dec 12 pull (last post Shepherd Bay, Dec 10 08:19Z, ~79h). Five alert runs, **zero writer attempts** (Dec 12 had two). 3 carry-overs, all satellite_precipitation_report B-, all manual, **all now past 48h**: Macau (~93h, strict stale 2nd cycle), Tuen Mun (~67h, 1st), Bolivia (~60.5h, 1st; `publish_outcome: unknown` unreconciled, 3rd cycle). Peru rain cell (11 Dec, 81) capped ×4 (`pending_type_cap=3`) then aged out; the Madagascar cell aged out before it. `precipitation_extreme` 12 rows a run, all Hong Kong/Macau 3- and 7-day totals, and `absolute_extreme` 26–73 rows a run, no arming route. No METAR nominations (none promoted; the upstream hold not exercised), no coastal candidate, no Bertrand row. Anomaly `bundle_capture_too_large` ×3 (7th cycle). Gist API 403; state gist 8.13 MB. **P_metar_card archived** (3rd unseen cycle; parked upstream, not fixed). P_sat_rain not seen (2nd cycle, type capped); P_event_sat and P_close not counted (no text); P_coastal_lead no candidate. |
| 2026-12-14 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted or posted since the Dec 13 pull (last post Shepherd Bay, Dec 10 08:19Z, ~103h). Three alert runs, two writer attempts, both coastal, both killed pre-pending: Galveston (critic `weak_signal`, 62 against 60) and Charleston (fact-check, uncovered span "NOAA"). Both are the Boston sentence with the station swapped: "…gauge (NOAA preliminary): about 2 ft above the predicted tide at 06:18 UTC, 14 Dec." Difference lead 4/4 since #906, none posted. 3 carry-overs, all satellite_precipitation_report B-, all manual, all strict stale: Macau (~117h, 3rd cycle), Tuen Mun (~91h, 2nd), Bolivia (~84.5h, 2nd; `publish_outcome: unknown` unreconciled, 4th cycle). No rain cell nominated, so the cap was not exercised. `precipitation_extreme` 6 rows a run (Hong Kong/Macau 7-day totals) and `absolute_extreme` 33 cold rows a run, no arming route. Galveston and Panama City coastal capped (`global_cap=1`). No METAR nominations. P_sat_rain at three unseen cycles, kept active (fix unshipped, type has not written since Dec 11). Gist API 403; staleness reject skipped. `ROUTINE_BEACON` write 403. |
| 2026-12-15 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted or posted since the Dec 14 pull (last post Shepherd Bay, Dec 10 08:19Z, ~127h). Four alert runs, four writer attempts, all killed at the critic on `weak_signal`: Panama City coastal (64 against 60; "…about 2 ft above the predicted tide at 15:48 UTC, 14 Dec.") and one Peru rain cell three runs running (81 against 72): "150.9 mm of water-equivalent precipitation over one grid cell in Peru in 24 hours on 13 Dec UTC, NASA satellites estimate." That sentence is the #923 `observed_rainfall_compact_reference` returned verbatim: figure first, no tildes, no restated scope, no inches. Eight writer texts since Dec 11, none pending. 1 carry-over: Bolivia satellite_precipitation_report B- (~108.5h, strict stale 3rd cycle; `publish_outcome: unknown` unreconciled, 5th cycle). Macau and Tuen Mun rejected by the bot Dec 14 23:25Z (`rainfall_source_window_elapsed`, #923). Baltimore coastal capped ×2 behind Peru. METAR pairs and gusts nominated again, held before the writer. `absolute_extreme` 33–89 rows a run and `precipitation_extreme` 6 a run, no arming route. P_coastal_lead archived (3rd confirming text cycle); P_sat_rain addressed by #923 (1st confirming cycle); P_event_sat +1 (23, weak). Gist API 403. |
| 2026-12-16 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted or posted since the Dec 15 pull (last post Shepherd Bay, Dec 10 08:19Z, ~151h). Five alert runs, four writer attempts, all one Brazil rain cell (-28.55, -53.95; 14 Dec), all killed at the critic on `weak_signal` (81 against 72): "178.2 mm of water-equivalent precipitation over one grid cell in Brazil in 24 hours on 14 Dec UTC, NASA satellites estimate." The #923 reference sentence verbatim again, same text and bundle hash four times; unrounded figure, no inches. Fifth run: IMERG fetch failed (connection refused), no writer attempt, `partial_failure`. Twelve writer texts since Dec 11, none pending, 11 killed on `weak_signal`. 1 carry-over: Bolivia satellite_precipitation_report B- (~132.5h, strict stale 4th cycle; `publish_outcome: unknown` unreconciled, 6th cycle). #925 (0.9.109.205, rain cells behind other events for the writer slot) live from Dec 16 02:55Z, not exercised: nothing else was eligible. A second Brazil cell capped ×4 (`global_cap=1`). METAR pairs ×5 and gusts ×3 held before the writer. `absolute_extreme` 84–96 rows a run and `precipitation_extreme` 6 a run, no arming route. No coastal candidate. P_sat_rain 2nd confirming cycle (cell-only again); P_event_sat +1 (24, weak); P_close not counted. Gist API 403. |
| 2026-12-17 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted or posted since the Dec 16 pull (last post Shepherd Bay, Dec 10 08:19Z, ~175h). Six alert runs, four writer attempts, all one Bolivia rain cell (-17.25, -65.15; 15 Dec), all killed at the critic (81 against 72): "195.2 mm of water-equivalent precipitation over one grid cell in Bolivia in 24 hours on 15 Dec UTC, NASA satellites estimate." The #923 reference sentence verbatim a third event running, same text and bundle hash four times; verdict `missing_qualifier` once, `weak_signal` ×3 on the identical string. Same 0.1° cell as the pending Bolivia draft (9 Dec). First run: IMERG fetch failed again (HTTP 503 ×3), no writer attempt, `partial_failure`; last run: no cell offered. Sixteen writer texts since Dec 11, none pending, 15 killed at the critic. 1 carry-over: Bolivia satellite_precipitation_report B- (~156.5h, strict stale 5th cycle; `publish_outcome: unknown` unreconciled, 7th cycle; bot TTL ~Dec 18 02:35Z). #926 (0.9.109.206, INA river stages) live from Dec 17 15:01Z, not exercised; #925 still not exercised. `precipitation_extreme` 6 rows a run (Hong Kong 7-day ×5, Dar es Salaam 3-day) and `absolute_extreme` 86–91 rows a run falling to 5 when GHCN went `degraded` (Dec 17 05:41Z), no arming route. No METAR hold rows, no coastal or cyclone candidate. P_sat_rain 3rd confirming cycle (cell-only again); P_event_sat +1 (25, weak); P_close not counted. Gist API 403. `ROUTINE_BEACON` write 403. |
| 2026-12-18 | 0 | — | — | — | — | **N/A** | — | No fresh drafts; nothing drafted or posted since the Dec 17 pull (last post Shepherd Bay, Dec 10 08:19Z, ~199h). Six alert runs, one writer attempt: Anchorage coastal, killed at the critic on `weak_signal` (62 against 60): "Anchorage, AK gauge (NOAA preliminary): about 2 ft above the predicted tide at 02:00 UTC, 18 Dec." The #906 frame at a sixth gauge, difference first, "about 2 ft" for 0.521 m with no metric. No rain text, first cycle since Dec 11: IMERG fetch failed four runs in a row (HTTP 503 ×3, `partial_failure`), then served by the grid route twice with nothing promoted. Seventeen writer texts since Dec 11, none pending, 16 killed at the critic. 1 carry-over: Bolivia satellite_precipitation_report B- (~180.5h, strict stale 6th cycle; `publish_outcome: unknown` unreconciled, 8th cycle; **still pending past the 7-day TTL** expected ~Dec 18 02:35Z). Thirteen releases on main (0.9.109.207–.221, #927–#940); #927 (rotate past unchanged weak-signal rain rejections) and #932/#936/#939 (rain context) not exercised. Held before the writer: 29 Maine/Maritimes warm-anomaly rows (74–82 against 74, `bundle_capture_too_large`), Bethel and Topsfield monthly highs (`autoship_source_stale`), M7.1 east of Hokkaido (no arming route), METAR pairs and gusts on `awc_contrast_reader_context_unavailable`. GHCN `degraded`, 8–20 observations a run. P_coastal_lead stays archived (6/6); P_event_sat not counted (25, last Dec 17); P_sat_rain no text; P_close not counted. Gist API 403. `ROUTINE_BEACON` write 403. |
| 2026-12-19 | 0 | — | — | — | — | **N/A** | — | No fresh drafts, but the first post since Dec 10: Virginia Key coastal, drafted Dec 19 01:47Z and auto-posted 86s later (67 against 60), ending a ~209.5h gap: "Virginia Key, FL gauge (NOAA preliminary): about 3 ft above the predicted tide at 01:36 UTC, 19 Dec." Never pending at a pull, so not graded. First coastal text past the critic since #906 (1 of 8) and the first new-frame coastal on the timeline; 0.902 m, the largest difference of the eight. Six alert runs, two writer attempts; the other was Anchorage again, same event id as Dec 18 02:15Z, same sentence with a new clock ("about 2 ft… at 17:30 UTC, 18 Dec"; 0.645 m), critic `weak_signal` (64 against 60). No rain text, second cycle: IMERG served all six runs (grid ×4, OPeNDAP ×2), nothing promoted. Nineteen writer texts since Dec 11: 1 posted, 17 killed at the critic, 1 at fact-check, none pending. 1 carry-over: Bolivia satellite_precipitation_report B- (~204.5h, strict stale 7th cycle; `publish_outcome: unknown` unreconciled, 9th cycle; still pending past the 7-day TTL). One release (0.9.109.222, #941 Astor flood crossings), not exercised; #927 and #932/#936/#939 still not exercised. Held before the writer: 27 Maine/New Brunswick/Quebec warm-anomaly rows and 4 SNOTEL cold rows (`bundle_capture_too_large`), Bethel and Topsfield monthly highs and an Eden record low (`autoship_source_stale`), M7.1 east of Hokkaido (no arming route, five runs), METAR pair every run on `awc_contrast_reader_context_unavailable`. FIRMS HTTP 404 ×2 (`partial_failure` ×2). GHCN `degraded`, 10–20 observations a run. P_coastal_lead stays archived (8/8, now confirmed on the timeline); P_event_sat +1 (26, weak); P_sat_rain no text; P_close not counted. Gist API 403. `ROUTINE_BEACON` write 403. |
| 2026-12-20 | 0 | — | — | — | — | **N/A** | — | No fresh drafts and no writer text: six alert runs since the Dec 19 pull, `writer_attempted: 0` in all six, first cycle with no writer call since Dec 13. Nothing posted; last post Virginia Key (Dec 19 01:48Z, ~37h). 1 carry-over: Bolivia satellite_precipitation_report B- (~228.5h, strict stale 8th cycle; `publish_outcome: unknown` unreconciled, 10th cycle; still pending past the 7-day TTL). No release (0.9.109.222); #927, #932/#936/#939 and #941 still not exercised. Held before the writer: 96 cold `absolute_extreme` stations for 16–18 Dec, mostly Colorado SNOTEL, 83–91 against 78 (`type_has_no_automatic_arming_route`, 90–95 rows a run from Dec 20 04:49Z, when GHCN went from 20 to 5,281 observations a run; still `degraded`); three warm-anomaly rows (`bundle_capture_too_large`); Boston/Norton calendar high (`autoship_source_stale`); M5.8 quake under the score gate; METAR pair every run and gust in four (`awc_contrast_reader_context_unavailable`), tenth day. No rain text, third cycle: IMERG served five runs, nothing promoted, then HTTP 503 ×3. `ocean_sst_anomaly` failed 0/13 twice (`partial_failure` ×2). No proposal evidence: P_close, P_event_sat, P_sat_rain not counted; P_coastal_lead stays archived (no coastal text). Gist API 403. |
| 2026-12-21 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Four alert runs since the Dec 20 pull, one writer attempt: Seattle coastal, drafted Dec 21 05:27Z and auto-posted 92s later (62 against 60, critic PASS), ending a ~51.5h gap: "Seattle, WA gauge (NOAA preliminary): about 2 ft above the predicted tide at 05:18 UTC, 21 Dec." Never pending at a pull, so not graded. Ninth coastal text in the #906 frame, second on the timeline; 0.523 m. Same sentence the critic killed twice from Anchorage on Dec 18 (0.521 m, 62; 0.645 m, 64), and the same gauge and amount as the Nov 30 Seattle post. 1 carry-over: Bolivia satellite_precipitation_report B- (~252.5h, strict stale 9th cycle; `publish_outcome: unknown` unreconciled, 11th cycle; still pending past the 7-day TTL). No release (0.9.109.222); #927, #932/#936/#939 and #941 still not exercised. Held before the writer: 92–95 cold `absolute_extreme` rows a run for 17–19 Dec, Colorado SNOTEL, 83–91 against 78 (`type_has_no_automatic_arming_route`); one FIRMS row a run near Kigali (no arming route); NWS alerts (`editorial_forecast_excluded`); METAR pair and gusts every run (`awc_contrast_reader_context_unavailable`), eleventh day. No rain text, fourth cycle: IMERG served all four runs, nothing promoted. `ocean_sst_anomaly` failed 0/13 in all four runs (`partial_failure` ×4, six runs in a row). GHCN `degraded`. No gist write in the ~8h before the pull. No proposal evidence: P_close, P_event_sat, P_sat_rain not counted; P_coastal_lead stays archived (9/9). Gist API 403. `ROUTINE_BEACON` write 403. |
| 2026-12-22 | 0 | — | — | — | — | **N/A** | — | No fresh drafts and no writer text: six alert runs since the Dec 21 pull, `writer_attempted: 0` in all six. Nothing posted; last post Seattle (Dec 21 05:28Z, ~33.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~276.5h, strict stale 10th cycle; `publish_outcome: unknown` unreconciled, 12th cycle; still pending past the 7-day TTL). Five releases (0.9.109.224–.230): #944 holds tide-gauge residuals for manual review, so the next coastal text will be pending and gradeable (not exercised, no coastal candidate); #945, #946, #949, #950 add snowfall, NOAA record and flood story types, none drafted. Held before the writer: 42–93 cold `absolute_extreme` rows a run, Colorado SNOTEL, 83–91 against 78 (`type_has_no_automatic_arming_route`); Eden record low (`autoship_source_stale`); FIRMS rows near Juba and at 39.9S, 147.9E (no arming route); Arctic `sea_ice_record` (`missing_provenance`); NWS alerts (`editorial_forecast_excluded`). No rain text, fifth cycle: IMERG served four runs, nothing promoted, failed twice (HTTP 503, HTTP 401). `ocean_sst_anomaly` recovered 13/13, then failed 0/13 in the last two runs; four of six runs `partial_failure`. GHCN back to `success` from Dec 22 02:05Z. No proposal evidence: P_close, P_event_sat, P_sat_rain not counted; P_coastal_lead stays archived (no coastal text). Gist API 403. |
| 2026-12-23 | 0 | — | — | — | — | **N/A** | — | No fresh drafts and no writer text: six alert runs since the Dec 22 pull, `writer_attempted: 0` in all six, third cycle in four. Nothing posted; last post Seattle (Dec 21 05:28Z, ~58h). 1 carry-over: Bolivia satellite_precipitation_report B- (~300.5h, strict stale 11th cycle; `publish_outcome: unknown` unreconciled, 13th cycle; still pending past the 7-day TTL). First coastal candidate since #944 (Panama City, FL, 63 against 60) was stopped before the writer on `type_has_no_automatic_arming_route`: the hold produces no pending text, so the Dec 22 expectation of a gradeable coastal draft was wrong. Nine commits on main (0.9.109.231–.239, #951–#959: Asunción, sea ice, NOAA records, Newfoundland pressure, South Pacific cyclones, South African storms, Reno River, tornado reports), none drafted. Held before the writer: 7–49 cold `absolute_extreme` rows a run, Colorado plus Mauna Loa, 83–91 against 78; Podgorica 3-day rain (73 against 70), cyclone Zita rapid intensification (70 against 70) and FIRMS rows at 39.9S, 147.9E, Argentina, Central African Rep., Kigali, Sudan (all `type_has_no_automatic_arming_route`); Kenora record (`autoship_source_stale`); Stony Rapids anomaly (`bundle_capture_too_large`); NWS alerts (`editorial_forecast_excluded`). No rain text, sixth cycle: IMERG served five runs, no cell report promoted. `ocean_sst_anomaly` 0/13 once, then fallback 13/13 ×5; `coral_dhw` failed twice (schema drift); two of six runs `partial_failure`. No proposal evidence: P_close, P_event_sat, P_sat_rain not counted; P_coastal_lead stays archived (no coastal text). Gist API 403. `ROUTINE_BEACON` write 403. |
| 2026-12-24 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Six alert runs since the Dec 23 pull, one writer attempt in each, all on one event: the Argentina rain cell at (-30.75, -61.25) for 22 Dec (227.6 mm, 81 against 72). Critic-killed `missing_qualifier` ×5 on an identical text and bundle hash; the sixth stopped at safety (`google_http_503`). Text: "227.6 mm of water-equivalent precipitation in one grid cell in Argentina and at least 150 mm in 4 adjacent cells in 24h on 22 Dec UTC, NASA satellites estimate." Never pending, not graded. The #923 reference sentence with a new adjacent-cells clause (bundle now carries `nearby_qualified_cells`); no qualifier stack; still one-decimal mm, no inches, no place. Two more Argentina cells from the same storm held at `triage_cap` all six runs; #927 rotates past `weak_signal` repeats only. Nothing posted; last post Seattle (Dec 21 05:28Z, ~81.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~324.5h, strict stale 12th cycle; `publish_outcome: unknown` unreconciled, 14th cycle; still pending past the 7-day TTL). No commits on main since #959 (0.9.109.239). Held before the writer: coastal rows at four gauges (Panama City, Anchorage, The Battery, Baltimore; 62–66 against 60), Podgorica 3-day rain (74 against 70), cyclone Zita, FIRMS rows (Sudan, Dammam, Kigali, Christchurch), 7–8 cold `absolute_extreme` rows in three runs (all `type_has_no_automatic_arming_route`); Kenora, Verdi and Grand Canyon records (`autoship_source_stale`); NWS alerts and 22 CAMS dust/PM2.5 rows (`editorial_forecast_excluded`). `ocean_sst_anomaly` 0/13 once, then fallback 13/13 ×5; GHCN `degraded` (852 observations) in the three Dec 24 runs; one of six runs `partial_failure`. P_event_sat +1 (27, weak, observational). P_sat_rain not seen with text (4th confirming cycle, cell-only). P_close not counted. Gist API 403. `ROUTINE_BEACON` write 403. |
| 2026-12-25 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Six alert runs since the Dec 24 pull; one writer attempt in each of the first five, all on one event: the Mozambique rain cell at (-23.55, 33.45) for 23 Dec (174.6 mm, 81 against 72). Critic-killed five times on an identical text and bundle hash: `weak_signal` ×4, `missing_qualifier` ×1. Text: "174.6 mm of water-equivalent precipitation over one grid cell in Mozambique in 24 hours on 23 Dec UTC, NASA satellites estimate." Never pending, not graded. The #923 reference sentence verbatim; no adjacent-cells clause (bundle has no nearby facts); still one-decimal mm, no inches, no place. Two kill codes on identical input: the code is not stable, and the Dec 24 guess tying `missing_qualifier` to the adjacent-cells clause is withdrawn. #927 live, four `weak_signal` repeats, no rotation; probably no second eligible rain candidate. Fifth rain event, 22 attempts, none drafted. Nothing posted; last post Seattle (Dec 21 05:28Z, ~105.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~348.5h, strict stale 13th cycle; `publish_outcome: unknown` unreconciled, 15th cycle; still pending past the 7-day TTL). One commit on main: #960 (0.9.109.240, live in the 14:57Z run). Held before the writer: coastal rows at four gauges (The Battery, Baltimore, Anchorage, Seattle; 62–67 against 60), Podgorica multi-day rain (73 against 70), FIRMS rows (9.0N 19.9E, Kigali, Australia) (all `type_has_no_automatic_arming_route`); five records (`autoship_source_stale`); Central Brazil reganom, 80 against 76, stopped at the evidence contract (`missing_provenance`); six `anomaly` rows over the gate lost to `bundle_capture_too_large`; 18 CAMS dust/PM2.5 rows (`editorial_forecast_excluded`). GHCN `degraded` all six runs (852 observations Dec 24, 16–20 Dec 25); `ocean_sst_anomaly` on fallback five of six; one run `partial_failure` (`ocean_sst` timeout). P_event_sat +1 (28, weak, observational). P_sat_rain not seen with text (5th confirming cycle, cell-only). P_close not counted. Gist API 403. `ROUTINE_BEACON` write 403. |
| 2026-12-26 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Six alert runs since the Dec 25 pull; no writer attempt in the first five, one in the sixth: a new Argentina rain cell at (-26.05, -65.45) for 25 Dec (186 mm, 81 against 72), critic-killed `missing_qualifier`. Text: "186 mm of water-equivalent precipitation in one grid cell in Argentina and at least 150 mm in 3 adjacent cells in 24h on 25 Dec UTC, NASA satellites estimate." Never pending, not graded. The Dec 24 Argentina sentence with figure, neighbour count and date swapped; whole-number figure because the bundle value is 186.0; no inches, no place. Adjacent-cells sentence now 6/6 `missing_qualifier`; plain sentence 2/9 on Bolivia Dec 17 and Mozambique (verdict text still not kept). Two more Argentina cells from the same storm held at `triage_cap`. Sixth rain event, 23 attempts, none drafted. Nothing posted; last post Seattle (Dec 21 05:28Z, ~129.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~372.5h, strict stale 14th cycle; `publish_outcome: unknown` unreconciled, 16th cycle; still pending past the 7-day TTL). No commits on main since #960 (0.9.109.240). Held before the writer: 27 `anomaly` rows (74–80 against 74) and 22 cold `absolute_extreme` rows (83–88 against 78), all `bundle_capture_too_large` (6 rows on Dec 25; `absolute_extreme` was previously held on no arming route); four records and two record lows (`autoship_source_stale`); FIRMS rows in Australia, Central African Rep., Brazil (`type_has_no_automatic_arming_route`). No coastal, reganom, CAMS or METAR row this cycle. GHCN `degraded` all six runs; `ocean_sst_anomaly` on fallback five of six; no `partial_failure` run. P_event_sat not counted (one attempt, no repeat). P_sat_rain not seen with text (6th confirming cycle, cell-only). P_close not counted. Gist API 403. `ROUTINE_BEACON` write 403. |
| 2026-12-27 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Four alert runs since the Dec 26 pull (six on prior days); one writer attempt in each of the first three, all on the Dec 26 Argentina rain cell at (-26.05, -65.45) for 25 Dec (186 mm, 81 against 72), unchanged bundle hash. #963 (0.9.109.241, live from Dec 26 17:40Z) rewrote the adjacent-cells sentence: "Argentina: NASA satellites estimate 186 mm of water-equivalent precipitation in one grid cell and at least 150 mm in each of 3 adjacent cells in 24h on 25 Dec UTC." Critic-killed three times on an identical text hash: `missing_qualifier` ×1, `unnecessary_prose` ×2. Never pending, not graded. First `unnecessary_prose` on an adjacent-cells text; two codes on identical input again. #963's deferral (two fresh `missing_qualifier` rejections) was not reached. No attempt in the fourth run: IMERG promoted nothing (25 Dec frame apparently off the slate). Two more Argentina cells held at `triage_cap` in three runs. Sixth rain event, 26 attempts, none drafted. Nothing posted; last post Seattle (Dec 21 05:28Z, ~153.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~396.5h, strict stale 15th cycle; `publish_outcome: unknown` unreconciled, 17th cycle; still pending past the 7-day TTL). Held before the writer: 11 `anomaly` rows (74–80 against 74, Maine and the Maritimes), all `bundle_capture_too_large` (49 on Dec 26); Seattle coastal row (62 against 60) and four Australia FIRMS rows (no arming route); Verdi record low (`autoship_source_stale`); 19 CAMS dust and 8 PM2.5 rows (`editorial_forecast_excluded`). GHCN `degraded` all four runs; `ocean_sst_anomaly` on fallback two of four; two `partial_failure` runs (`fire_footprint` ×2, `ch4_milestone` ×1). State gist 9.28 MB. Gist API 403; beacon: see PR body. |
| 2026-12-28 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Six alert runs since the Dec 27 pull; one writer attempt in each of the first five, all on one Argentina storm for 26 Dec (two adjacent rain cells, both 81 against 72). Four attempts on the cell at (-29.05, -63.85), 154.8 mm, identical text and bundle hash: "Argentina: NASA satellites estimate 154.8 mm of water-equivalent precipitation in one grid cell and at least 150 mm in each of 2 adjacent cells in 24h on 26 Dec UTC." Critic-killed `unnecessary_prose` ×2, then `missing_qualifier` ×2. #963's deferral then fired for the first time (`negative_cache` at Dec 28 06:09Z, after four calls; the two `unnecessary_prose` kills did not count). The slot went to the neighbouring cell at (-29.15, -64.05), 161.5 mm, same sentence, killed `missing_qualifier`. Never pending, not graded. #963 sentence now 0/8 at the critic (`missing_qualifier` ×4, `unnecessary_prose` ×4). One-decimal mm back; no inches, no place. No attempt in the sixth run: no grid-cell rows in the rainfall nomination. Seventh rain event, 31 attempts, none drafted. Nothing posted; last post Seattle (Dec 21 05:28Z, ~177.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~420.5h, strict stale 16th cycle; `publish_outcome: unknown` unreconciled, 18th cycle; still pending past the 7-day TTL). No commits on main since #963 (0.9.109.241). Held before the writer: 221 cold `absolute_extreme` rows in the three Dec 28 runs (83–91 against 78), Salta 3-day rain (73 against 70, all six runs), Arctic `sea_ice_record` (83–87 against 60), Seattle and Battery coastal rows, 17 FIRMS rows (all `type_has_no_automatic_arming_route`); 37 `anomaly` rows lost to `bundle_capture_too_large` (11 on Dec 27); two records and a record low (`autoship_source_stale`); 38 CAMS dust and 7 PM2.5 rows (`editorial_forecast_excluded`). GHCN `degraded` all six runs; all six `partial_failure` (`fire_footprint` ×6, `ch4_milestone` ×1); `ocean_sst_anomaly` on fallback three of six. P_event_sat +1 (30, weak, observational). P_sat_rain not seen with text (8th confirming cycle, cell-only). P_close not counted. State gist 9.42 MB. Gist API 403; beacon: see PR body. |
| 2026-12-29 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Four alert runs since the Dec 28 pull; one writer attempt in each of the first three, all on one new Bolivia rain cell at (-17.85, -64.55) for 27 Dec (195.2 mm, 81 against 72), identical text and bundle hash: "Bolivia: NASA satellites estimate 195.2 mm of water-equivalent precipitation in one grid cell and at least 150 mm in each of 3 adjacent cells in 24h on 27 Dec UTC." Critic-killed `missing_qualifier` ×3. Never pending, not graded. #963's deferral did not fire on three same-code kills: the `writer_negative_cache` entry changed `epoch` between the first and second kill (0.9.109.242 → 0.9.109.244), so the count ran 1, 1, 2 (cause inferred). No attempt in the fourth run: the 27 Dec frame had expired (`rainfall_completed_window_expired`), no `negative_cache` row. #963 sentence now 0/11 at the critic (`missing_qualifier` ×7, `unnecessary_prose` ×4). One-decimal mm; no inches, no place. Eighth rain event, 34 attempts, none drafted. Nothing posted; last post Seattle (Dec 21 05:28Z, ~201.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~444.5h, strict stale 17th cycle; `publish_outcome: unknown` unreconciled, 19th cycle; still pending past the 7-day TTL). Main: #969, #970, #971 landed (0.9.109.244). Critic requested as `gemini-2.5-pro`, resolved as `gemini-3.8-flash` on every logged call (first noted this cycle). Held before the writer: 330 cold `absolute_extreme` rows (83–91 against 78), Arctic `sea_ice_record` (83 against 60), eight coastal rows (Boston, Battery, Seattle), 13 FIRMS rows (all `type_has_no_automatic_arming_route`); three `absolute_extreme` rows lost to `bundle_capture_too_large`; no over-gate `anomaly` row (37 lost on Dec 28); 15 NWS alerts (`editorial_forecast_excluded`). GHCN `degraded` all four runs; all four `partial_failure` (`fire_footprint` ×4). P_event_sat +1 (31, weak, observational). P_sat_rain not seen with text (9th confirming cycle, cell-only). P_close not counted. State gist 9.47 MB. Gist API 403; beacon: see PR body. |
| 2026-12-30 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Three alert runs since the Dec 29 pull (Dec 29 19:56Z, 22:11Z; Dec 30 06:05Z), no writer attempt in any: first cycle since Dec 23 with no text at all. The 28 Dec IMERG frame was served each run and promoted no cell; `writer_negative_cache` empty, #963 deferral untested. `automatic_selection` 0 potential types, 6/6/5 held (fire, coastal). Nothing posted; last post Seattle (Dec 21 05:28Z, ~225.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~468.5h, strict stale 18th cycle; `publish_outcome: unknown` unreconciled, 20th cycle; still pending past the 7-day TTL). Main: #972 landed (0.9.109.245). Funnel kills: `automatic_policy` 464, `score_gate` 20, `bundle_retention` 12. Held before the writer (floors, log capped at 100 rows a write): 261 cold `absolute_extreme` rows (83–89 against 78), four coastal rows (Seattle ×3, San Francisco), 13 FIRMS rows (all `type_has_no_automatic_arming_route`); Gann Valley calendar high (74 against 72) held `autoship_source_stale`; no over-gate `anomaly` row; one NWS alert (`editorial_forecast_excluded`). All three runs `success` (no `partial_failure`); GHCN `degraded` in two. P_event_sat not seen (stays 31, last Dec 29). P_sat_rain not seen, no text (nine confirming cycles stands). P_close not counted. State gist 9.54 MB. Gist API 403; beacon: see PR body. |
| 2026-12-31 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Four alert runs since the Dec 30 pull (Dec 30 15:59Z, 19:29Z, 22:00Z; Dec 31 06:05Z), no writer attempt in any: second cycle running with no text. The 29 Dec IMERG frame was served each run and promoted no cell; `writer_negative_cache` empty, #963 deferral untested. `automatic_selection` 0 potential types, 4/4/3/2 held (fire, coastal). Nothing posted; last post Seattle (Dec 21 05:28Z, ~249.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~492.5h, strict stale 19th cycle; `publish_outcome: unknown` unreconciled, 21st cycle; still pending past the 7-day TTL). Main unchanged at #972 (0.9.109.245). Funnel kills: `automatic_policy` 590, `score_gate` 28, `bundle_retention` 5, `automatic_source` 3, `editorial_scope` 3, `evidence_contract` 1. Held before the writer (floors, log capped at 100 rows a write): 352 cold `absolute_extreme` rows (83–91 against 78), six coastal rows (Seattle ×4, San Francisco ×2), seven FIRMS rows incl. near Kigali at 82 against 64 (all `type_has_no_automatic_arming_route`); three records held `autoship_source_stale`; Central Brazil reganom (79 against 76) stopped at `missing_provenance`; METAR pair held `awc_contrast_reader_context_unavailable` in every run; Pribilof NWS alert `editorial_forecast_excluded`. All four runs `success`; GHCN `degraded` in all four. P_event_sat not seen (stays 31, last Dec 29; 2nd unseen cycle). P_sat_rain not seen, no text (nine confirming cycles stands). P_close not counted. State gist 9.63 MB. Gist API 403; beacon: see PR body. |
| 2027-01-01 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Six alert runs since the Dec 31 pull (Dec 31 15:30Z, 16:19Z, 19:49Z; Jan 1 01:21Z, 11:30Z, 12:40Z); four writer attempts, all on one Sierra Nevada storm for 30 Dec (two adjacent US rain cells, both 81 against 72), none drafted. Three killed at the local fact check, `rainfall_country_required` (new code): the writer wrote "the US" and the check wants the bundle's "United States". Text: "168.6 mm of water-equivalent precipitation over one grid cell in the US in 24 hours on 30 Dec UTC — NASA satellites estimate." The one text that spelled the country out reached the critic and was killed `weak_signal`. Never pending, not graded. Four text hashes on two bundles: the writer no longer copies the reference, which prints "in United States" with no article (cause inferred). Decimal coordinates back on two texts, "(IMERG)" on one; one-decimal mm, no inches. #927 rotated to the neighbouring cell once after `weak_signal`; fact-check kills leave no deferral (`writer_negative_cache` empty); #963 deferral untested. Ninth rain event, 38 attempts, none drafted. Nothing posted; last post Seattle (Dec 21 05:28Z, ~273.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~516.5h, strict stale 20th cycle; `publish_outcome: unknown` unreconciled, 22nd cycle; still pending past the 7-day TTL). Main unchanged at #972 (0.9.109.245). Held before the writer (floors, log capped at 100 rows a write): 362 cold `absolute_extreme` rows (83–91 against 78), 144 `coral_bleaching` rows (48 regions ×3 runs, 73–88 against 72; first coral rows in the recent log), six coastal rows (Seattle ×5, Anchorage), 19 FIRMS rows (all `type_has_no_automatic_arming_route`); Hickerson Park record held `autoship_source_stale`; METAR pair and gusts held on reader context every run; 27 CAMS rows and one NWS alert `editorial_forecast_excluded`. Four of six runs `partial_failure`: `gpm_imerg` 503s at Dec 31 15:30Z (recovered next run); `ocean_sst` failed in all three Jan 1 runs, `schema drift: missing required field(s): 2027`. Monthly ENSO/NAO/AO ran, nothing promoted; PDO served last-good (2026-07-01). GHCN `degraded` in all six. P_event_sat +1 (32, weak, observational). P_rain_region filed (new, 1 cycle). P_sat_rain seen in its older form, weak (coordinates, product name; 5 cycles, stays addressed). P_close not counted. State gist 9.77 MB. Gist API 403; beacon: see PR body. |
| 2027-01-02 | 0 | — | — | — | — | **N/A** | — | No fresh drafts. Three runs with an alerts pass since the Jan 1 pull (Jan 1 19:50Z, 22:12Z; Jan 2 05:56Z); one writer attempt in each, all on one US rain cell at (37.05, -118.35) for 31 Dec (189.6 mm, 81 against 72), none drafted. All three killed at the local fact check, `rainfall_country_required`: "the US" where the check wants "United States", second cycle running (6 of 7 texts across Jan 1–2). Text: "189.6 mm of water-equivalent precipitation over one grid cell in the US in 24 hours on 31 Dec UTC, NASA satellites estimate." Two of three byte-identical; the third swaps the comma for an em dash. No coordinates, no "(IMERG)" this cycle. Never pending, not graded; no critic call at all. The neighbouring cell was held at `triage_cap` every run; no rotation and no deferral after a local fact-check kill (`writer_negative_cache` empty). Tenth rain event, 41 attempts, none drafted. Nothing posted; last post Seattle (Dec 21 05:28Z, ~297.5h). 1 carry-over: Bolivia satellite_precipitation_report B- (~540.5h, strict stale 21st cycle; `publish_outcome: unknown` unreconciled, 23rd cycle; still pending past the 7-day TTL). Main unchanged at #972 (0.9.109.245). Held before the writer (floors, log capped at 100 rows a write): 146 `coral_bleaching` rows (73–88 against 72), 111 cold `absolute_extreme` rows (83–91 against 78), six coastal rows (Los Angeles ×3, San Francisco ×2, Anchorage), Guayaquil `precipitation_extreme` ×3 (73 against 70), five FIRMS rows incl. near Kigali at 71 against 64 (all `type_has_no_automatic_arming_route`); Great Falls Climate record (76 against 72) held `autoship_source_stale`. All three runs `partial_failure` on `ocean_sst` (`schema drift: missing required field(s): 2027`), six consecutive runs. PDO last-good (2026-07-01). P_event_sat +1 (33, last Jan 2; weak, observational). P_rain_region +1 (2 cycles). P_sat_rain not seen (stays addressed). P_close not counted. State gist 9.82 MB. Gist API 403; beacon: see PR body. |

**Trend interpretation:**
The Apr 25 jump to 43% was real but came from a small cohort (7 drafts) and didn't sustain into Apr 27. The Apr 27 regression has named causes (Sonnet rewrite path, verb-list gap in opener regex, era-anchor over-deployment, political anchor curation error). All four have proposed fixes documented in `docs/DRAFT_CORPUS.md` Apr 27 implications section. Next data point: tomorrow's scheduled grader (fires 2026-04-27 06:00 UTC) on the Apr 26-27 cycle output under v2.5 + post-humor-lens fixes.

We've been in the 9-43% band for three cycles. Need to clear 50% sustained.

## Rejection events

Drafts that got rejected, with dates.

### 2027-01-02 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~540.5h, "9 Dec UTC"; 21st cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` fifteen and a half days past the 7-day
TTL. No bot rejections of pending drafts since the Jan 1 pull; three rain texts were killed before pending
(all at the local fact check).

### 2027-01-01 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~516.5h, "9 Dec UTC"; 20th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` fourteen and a half days past the 7-day
TTL. No bot rejections of pending drafts since the Dec 31 pull; four rain texts were killed before pending
(three at the local fact check, one at the critic).

### 2026-12-31 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~492.5h, "9 Dec UTC"; 19th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` thirteen and a half days past the 7-day
TTL. No bot rejections since the Dec 30 pull.

### 2026-12-30 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~468.5h, "9 Dec UTC"; 18th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` twelve and a half days past the 7-day TTL.
No bot rejections since the Dec 29 pull.

### 2026-12-29 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~444.5h, "9 Dec UTC"; 17th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` eleven and a half days past the 7-day TTL.
No bot rejections since the Dec 28 pull.

### 2026-12-28 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~420.5h, "9 Dec UTC"; 16th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` ten and a half days past the 7-day TTL.
No bot rejections since the Dec 27 pull.

### 2026-12-27 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~396.5h, "9 Dec UTC"; 15th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` nine and a half days past the 7-day TTL.
No bot rejections since the Dec 26 pull.

### 2026-12-26 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~372.5h, "9 Dec UTC"; 14th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` eight and a half days past the 7-day TTL.
No bot rejections since the Dec 25 pull.

### 2026-12-25 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~348.5h, "9 Dec UTC"; 13th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` seven and a half days past the 7-day TTL.
No bot rejections since the Dec 24 pull.

### 2026-12-24 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~324.5h, "9 Dec UTC"; 12th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` six and a half days past the 7-day TTL.
No bot rejections since the Dec 23 pull.

### 2026-12-23 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~300.5h, "9 Dec UTC"; 11th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` five and a half days past the 7-day TTL.
No bot rejections since the Dec 22 pull.

### 2026-12-22 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~276.5h, "9 Dec UTC"; 10th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` four and a half days past the 7-day TTL.
No bot rejections since the Dec 21 pull.

### 2026-12-21 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~252.5h, "9 Dec UTC"; 9th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` three and a half days past the 7-day TTL.
No bot rejections since the Dec 20 pull.

### 2026-12-20 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~228.5h, "9 Dec UTC"; 8th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` two and a half days past the 7-day TTL.
No bot rejections since the Dec 19 pull.

### 2026-12-19 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~204.5h, "9 Dec UTC"; 7th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. Still `pending` a day and a half past the 7-day TTL, nine
alert runs on. No bot rejections since the Dec 18 pull.

### 2026-12-18 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~180.5h, "9 Dec UTC"; 6th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own. The bot TTL expected at ~Dec 18 02:35Z did not clear it:
three alert runs later it is still `pending`. No bot rejections since the Dec 17 pull.

### 2026-12-17 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~156.5h, "9 Dec UTC"; 5th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown`, so it should be reconciled against the timeline before anyone
rejects it. Manual-only, will not post on its own; bot TTL ~Dec 18 02:35Z, before the next cycle. No bot
rejections since the Dec 16 pull.

### 2026-12-16 — Staleness bulk-reject: 1 strict candidate (Bolivia); write skipped

Bolivia `draft_20261211_023537_83` (~132.5h, "9 Dec UTC"; 4th cycle past the line) is the whole queue. Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). Its Dec 11 02:37Z
send is still `publish_outcome: unknown` (ledger: `create_rejected_unproven`), so it should be reconciled
against the timeline before anyone rejects it. Manual-only, will not post on its own; bot TTL ~Dec 18 02:35Z.
No bot rejections since the Dec 15 pull.

### 2026-12-15 — Bot rejected Macau and Tuen Mun (#923); 1 strict candidate left (Bolivia); write skipped

Macau `draft_20261209_175346_79` and Tuen Mun `draft_20261210_200159_82` were rejected by the bot at Dec 14
23:25:04Z, `rejected_reason: rainfall_source_window_elapsed`, in the first run on release 0.9.109.204 (#923).
Both had been strict candidates here since Dec 12 and Dec 13. Neither was ever sent.
Remaining: Bolivia `draft_20261211_023537_83` (~108.5h, "9 Dec UTC"; 3rd cycle past the line). #923 keeps it
pending because its Dec 11 02:37Z send is still `publish_outcome: unknown`. Write skipped: the gist API
returns 403 ("sessions are bound to their configured repositories"). It is manual-only and will not post on
its own; bot TTL ~Dec 18 02:35Z. Operator should check the timeline first, then reject or mark it posted.

### 2026-12-14 — Staleness bulk-reject: 3 strict candidates (whole queue); write skipped

Macau `draft_20261209_175346_79` (~117h, "8 Dec UTC"; 3rd cycle past the line), Tuen Mun
`draft_20261210_200159_82` (~91h, "9 Dec UTC"; 2nd cycle) and Bolivia `draft_20261211_023537_83` (~84.5h,
"9 Dec UTC"; 2nd cycle). Write skipped: the gist API returns 403 ("sessions are bound to their configured
repositories"). All three are manual-only, so none will post on its own; the bot's 7d TTL clears them
~Dec 16 17:53Z, ~Dec 17 20:01Z and ~Dec 18 02:35Z. Operator should reject them from the dashboard. Bolivia is
still `publish_outcome: unknown` from Dec 11 02:37Z; check the timeline before rejecting, in case it posted.
Nothing rejected since the Dec 13 pull.

### 2026-12-13 — Staleness bulk-reject: 3 strict candidates (whole queue); write skipped

Macau `draft_20261209_175346_79` (~93h, "8 Dec UTC"; 2nd cycle past the line), Tuen Mun
`draft_20261210_200159_82` (~67h, "9 Dec UTC"; 1st cycle) and Bolivia `draft_20261211_023537_83` (~60.5h,
"9 Dec UTC"; 1st cycle). Write skipped: the gist API returns 403 ("sessions are bound to their configured
repositories"). All three are manual-only, so none will post on its own; the bot's 7d TTL clears them
~Dec 16 17:53Z, ~Dec 17 20:01Z and ~Dec 18 02:35Z. Operator should reject them from the dashboard. Bolivia is
still `publish_outcome: unknown` from Dec 11 02:37Z; check the timeline before rejecting, in case it posted.
Nothing rejected since the Dec 12 pull.

### 2026-12-12 — Staleness bulk-reject: 1 strict candidate; write skipped

Macau `draft_20261209_175346_79` (~69h, "8 Dec UTC", created Dec 9 17:53Z; 1st cycle past the line). Write
skipped: the gist API returns 403 ("sessions are bound to their configured repositories"). It is manual-only
(`automatic_text_over_200_scalars`), so it will not post on its own; the bot's 7d TTL clears it ~Dec 16 17:53Z.
Operator should reject it from the dashboard. Tuen Mun `draft_20261210_200159_82` (~43h, "9 Dec UTC") crosses
48h at Dec 12 20:01Z, after this run. Bolivia `draft_20261211_023537_83` (~36.5h) is under the line and still
`publish_outcome: unknown`. Nothing rejected since the Dec 11 pull.

### 2026-12-11 — Staleness bulk-reject: 0 strict candidates; bot TTL cleared Yakutsk/Newman

Yakutsk/Newman `draft_20261203_150516_73` was rejected by the bot (`staleness_ttl_7d`, Dec 10 20:01Z) after
seven cycles flagged here. Macau `draft_20261209_175346_79` is ~45h old at this pull and reports "8 Dec UTC";
it crosses 48h at Dec 11 17:53Z, after this run, so it is flagged for the operator and not a candidate. Tuen
Mun (~19h) and Bolivia (~12.5h) are under the line. No gist write attempted. Not a rejection, logged here for
the record: Bolivia `draft_20261211_023537_83` failed to send at Dec 11 02:37Z with `publish_outcome: unknown`
and needs reconciling before any retry.

### 2026-12-10 — Staleness bulk-reject: 1 strict candidate; write skipped

Yakutsk/Newman `draft_20261203_150516_73` (~168h, "14:30 UTC, 3 Dec", created Dec 3 15:05Z; 7th cycle flagged,
6th past the line). Write skipped: the gist API returns 403 ("sessions are bound to their configured
repositories"). Still pending at gist HEAD 08:52Z; the bot's 7d TTL was due ~15:05Z, about when this pull ran.
Macau `draft_20261209_175346_79` is ~21h old and not a candidate; it reports "8 Dec UTC" and crosses 48h at
Dec 11 17:53Z. Nothing else rejected since the Dec 9 pull.

### 2026-12-09 — Staleness bulk-reject: 1 strict candidate; write skipped

Yakutsk/Newman `draft_20261203_150516_73` (~144h, "14:30 UTC, 3 Dec", created Dec 3 15:05Z; 6th cycle flagged,
5th past the line). Write skipped: `gh api -X PATCH gists/...` returns 403 ("Gist writes are not permitted
through this proxy"). It is `not_sent` and manual-only, so it will not post on its own; the bot's 7d TTL clears
it ~Dec 10 15:05Z. Operator should reject it from the dashboard. Nothing else rejected since the Dec 8 pull.

### 2026-12-08 — Staleness bulk-reject: 1 strict candidate; write skipped

Yakutsk/Newman `draft_20261203_150516_73` (~120h, "14:30 UTC, 3 Dec", created Dec 3 15:05Z; 5th cycle flagged,
4th past the line). Write skipped: `gh api gists/...` returns 403 ("sessions are bound to their configured
repositories"). It is `not_sent` and manual-only, so it will not post on its own; the bot's 7d TTL clears it
~Dec 10. Operator should reject it from the dashboard. Nothing else rejected since the Dec 7 pull.

### 2026-12-07 — Staleness bulk-reject: 1 strict candidate; write skipped

Yakutsk/Newman `draft_20261203_150516_73` (~96h, "14:30 UTC, 3 Dec", created Dec 3 15:05Z; 4th cycle flagged,
3rd past the line). Write skipped: `gh api gists/...` returns 403 ("sessions are bound to their configured
repositories"). It is `not_sent` and manual-only, so it will not post on its own; the bot's 7d TTL clears it
~Dec 10. Operator should reject it from the dashboard. Nothing else rejected since the Dec 6 pull.

### 2026-12-06 — Staleness bulk-reject: 1 strict candidate; write skipped

Yakutsk/Newman `draft_20261203_150516_73` (~72h, "14:30 UTC, 3 Dec", created Dec 3 15:05Z; 3rd cycle flagged,
2nd past the line). Write skipped: `gh api -X PATCH gists/...` returns 403 ("Gist writes are not permitted
through this proxy"). It is `not_sent` and manual-only, so it will not post on its own; the bot's 7d TTL clears
it ~Dec 10. Operator should reject it from the dashboard. Nothing else rejected since the Dec 5 pull.

### 2026-12-05 — Staleness bulk-reject: 1 strict candidate; write skipped

Yakutsk/Newman `draft_20261203_150516_73` (~48h, "14:30 UTC, 3 Dec", created Dec 3 15:05Z; 2nd cycle flagged,
1st past the line). Write skipped: `gh api gists/...` returns 403 ("sessions are bound to their configured
repositories"). It is `not_sent` after `awc_http_502` and manual-only, so it will not post on its own; the
bot's 7d TTL clears it ~Dec 10. Operator should reject it from the dashboard. Nothing else rejected since the
Dec 4 pull.

### 2026-12-04 — Staleness bulk-reject: 0 strict candidates

The only pending draft, Yakutsk/Newman `draft_20261203_150516_73`, is ~24h old ("14:30 UTC, 3 Dec"), under the
48h line. No write attempted. It is `not_sent` after `awc_http_502` and manual-only; it crosses 48h before the
next cycle and should be rejected from the dashboard. The Battery `draft_20261127_003535_68` was cleared by the
bot's 7d TTL at Dec 4 08:42Z (`rejected_reason: staleness_ttl_7d`).

### 2026-12-03 — Staleness bulk-reject: 1 strict candidate; write skipped

The Battery `draft_20261127_003535_68` (~158.5h, "00:24 UTC 27 Nov", 3rd cycle flagged). Write skipped:
`gh api gists/...` returns 403 ("sessions are bound to their configured repositories"). The bot's 7d TTL clears
it ~Dec 4 00:35Z. Charleston `draft_20261126_053109_66` was cleared by that TTL at Dec 3 13:52Z
(`rejected_reason: staleness_ttl_7d`), still `publish_outcome: unknown`. The fresh Yakutsk/Newman draft is
minutes old, not a candidate.

### 2026-12-02 — Staleness bulk-reject: 2 strict candidates; write skipped

Charleston `draft_20261126_053109_66` (~153.5h, "05:24 UTC 26 Nov", 3rd cycle flagged; `publish_outcome:
unknown`, check the timeline first) and The Battery `draft_20261127_003535_68` (~134.5h, "00:24 UTC 27 Nov",
2nd cycle flagged). Write skipped: `gh api gists/...` returns 403 ("sessions are bound to their configured
repositories"). Operator should reject both from the dashboard; otherwise the bot's 7d TTL clears them
~Dec 3 05:31Z and ~Dec 4 00:35Z.

### 2026-11-30 — Staleness bulk-reject: 2 strict candidates; write skipped

Charleston `draft_20261126_053109_66` (~105.5h, "05:24 UTC 26 Nov", 2nd cycle flagged; `publish_outcome:
unknown`, check the timeline first) and The Battery `draft_20261127_003535_68` (~86.5h, "00:24 UTC 27 Nov",
1st cycle over 48h). Write skipped: `gh api gists/...` returns 403 ("sessions are bound to their configured
repositories"). Operator should reject both from the dashboard.

### 2026-11-28 — Staleness bulk-reject: 1 strict candidate; write skipped

Charleston `draft_20261126_053109_66` (~81.5h, dated observation "05:24 UTC 26 Nov") crosses 48h. It also has
`publish_outcome: unknown` with no tweet_id, so the operator should check the timeline before rejecting. Write
skipped: `gh api gists/...` returns 403 ("sessions are bound to their configured repositories"). Battery
`draft_20261127_003535_68` (~38.5h) is under 48h; it crosses before the next cycle.

### 2026-11-26 — Staleness bulk-reject: 0 candidates

1 pending: Charleston `draft_20261126_053109_66` (~10h, under 48h). No gist write attempted. Sarh/Yakutsk
`draft_20261118_143656_56`, the strict candidate flagged Nov 20–24, was rejected by the bot's own sweep
(`staleness_ttl_7d`) between the Nov 24 and Nov 26 pulls. Charleston is not stale but has `publish_outcome:
unknown`; operator should reconcile it (check for a live tweet) before any retry or reject.

### 2026-11-24 — Staleness bulk-reject: 1 strict candidate (5th cycle); write skipped

Sarh/Yakutsk `draft_20261118_143656_56` is ~144.5h old with a dated observation ("14:00 UTC, 18 Nov"). Gist PATCH returned 403 ("Gist writes are not permitted through this proxy"); reject skipped. Operator should reject it via the dashboard. No other pending drafts.

### 2026-11-23 — Staleness bulk-reject: 1 strict candidate (4th cycle); write skipped

Sarh/Yakutsk `draft_20261118_143656_56` is ~120.5h old with a dated observation ("14:00 UTC, 18 Nov"). Gist PATCH returned 403 ("Gist writes are not permitted through this proxy"); reject skipped. Operator should reject it via the dashboard. No other pending drafts.

### 2026-11-22 — Staleness bulk-reject: 1 strict candidate (3rd cycle); write skipped

Sarh/Yakutsk `draft_20261118_143656_56` is ~96.5h old with a dated observation ("14:00 UTC, 18 Nov"). Gist PATCH returned 403 ("Gist writes are not permitted through this proxy"); reject skipped. Operator should reject it via the dashboard. The bot's sweep rejected Tete/Magadan `awc_source_window_elapsed` (Nov 21 19:16Z) but still hasn't cleared Sarh, the only METAR draft with `publish_outcome: not_sent`. No other pending drafts.

### 2026-11-21 — Staleness bulk-reject: 1 strict candidate (2nd cycle); write skipped

Sarh/Yakutsk `draft_20261118_143656_56` is ~72.5h old with a dated observation ("14:00 UTC, 18 Nov"). Gist PATCH returned 403 ("Gist writes are not permitted through this proxy"); reject skipped. Operator should reject it via the dashboard. The bot's sweep rejected Shepherd Bay/Tete `awc_source_window_elapsed` since the last pull but still hasn't cleared Sarh, the only METAR draft with `publish_outcome: not_sent`. Fresh Tete/Magadan (~2.5h) is not a candidate.

### 2026-11-20 — Staleness bulk-reject: 1 strict candidate; write skipped

Sarh/Yakutsk `draft_20261118_143656_56` is ~48.5h old with a dated observation ("14:00 UTC, 18 Nov"), so it's a strict candidate. Gist PATCH returned 403 ("Gist writes are not permitted through this proxy"), and the `gh` token is also invalid, so the reject was skipped. Operator should reject it via the dashboard. The bot's sweep rejected Nouakchott (Nov 19 20:36Z) and San José de Chiquitos (Nov 19 23:04Z) `awc_source_window_elapsed` but not Sarh, the only METAR draft with a failed publish attempt (`not_sent`). Fresh Shepherd Bay/Tete (~1.5h) is not a candidate.

### 2026-11-19 — Staleness bulk-reject: 0 candidates

2 pending: Sarh/Yakutsk `draft_20261118_143656_56` (~24h, dated observation, under 48h) and Nouakchott/Yakutsk `draft_20261119_125829_58` (~2h). Nothing to reject; no gist write attempted (`gh` token still invalid). Sarh crosses 48h ~2026-11-20 14:37Z if the bot's AWC window sweep doesn't clear it first.

### 2026-11-18 — Staleness bulk-reject: 0 candidates

1 pending (`draft_20261118_143656_56`, observed METAR pair, <1h old, no forecast date). Nothing to reject; no gist write attempted (`gh` token still invalid). Bot itself rejected 4 METAR pairs `awc_source_window_elapsed` since Nov 17 (Saint Louis, Neiva, Mount Isa, Kununurra).

### 2026-11-17 — Staleness bulk-reject: 0 candidates

1 pending (`draft_20261117_131754_52`, observed METAR pair, ~2h old, no forecast date). Nothing to reject; no gist write attempted (`gh` token still invalid — "The token in GH_TOKEN is invalid").

### 2026-11-16 — Staleness bulk-reject: 0 candidates (queue empty)

No pending drafts. Shymkent hot10 `draft_20261108_180324_55` was rejected by the bot's `staleness_ttl_7d` sweep at 2026-11-15 18:56Z. No gist write attempted (nothing to reject; `gh` token still invalid).

### 2026-11-15 — Staleness bulk-reject: 1 strict candidate; write skipped

Shymkent hot10 `draft_20261108_180324_55` (~165h, "Sunday" elapsed). Gist write skipped (`gh` token invalid — "Failed to log in to github.com using token (GH_TOKEN)"); bot's `staleness_ttl_7d` sweep should clear it ~2026-11-15 18:03Z.

### 2026-11-14 — Staleness bulk-reject: 1 strict candidate; write skipped

Shymkent hot10 `draft_20261108_180324_55` (~141h, "Sunday" elapsed). Gist write skipped (`gh` token invalid — "The token in GH_TOKEN is invalid"); operator should reject via dashboard, else bot's `staleness_ttl_7d` sweep clears it ~2026-11-15 18:03Z.

### 2026-11-13 — Staleness bulk-reject: 1 strict candidate; write skipped

Shymkent hot10 `draft_20261108_180324_55` (~118h, "Sunday" elapsed). Gist write skipped (`gh` token invalid — "Failed to log in to github.com using token (GH_TOKEN)"); operator should reject via dashboard. Riyadh dust_event `draft_20261105_121936_65` already rejected by the bot's own TTL sweep (`staleness_ttl_7d`, 2026-11-12 16:52Z).

### 2026-11-12 — Staleness bulk-reject: 2 strict candidates; write skipped

Riyadh dust_event `draft_20261105_121936_65` (~7.1d, "Thursday" elapsed) and Shymkent hot10 `draft_20261108_180324_55` (~93h, "Sunday" elapsed). Gist write skipped (`gh` token invalid — "Failed to log in to github.com using token (GH_TOKEN)"); operator should bulk-reject via dashboard.

### 2026-11-11 — Staleness bulk-reject: 2 strict candidates; write skipped

Riyadh dust_event `draft_20261105_121936_65` (~6.1d, "Thursday" elapsed) and Shymkent hot10 `draft_20261108_180324_55` (~69h, "Sunday" elapsed). Gist write skipped (`gh` token invalid); operator should bulk-reject via dashboard.

### 2026-11-10 — Staleness bulk-reject: 2 strict candidates; write skipped

Verkhoyansk hot10 (~6.5d) and Riyadh dust_event (~5.1d), forecast days elapsed. Shymkent (~45h) under threshold. Gist write blocked (invalid `gh` token / API path blocked); operator should bulk-reject via dashboard.

### 2026-11-06 — Staleness bulk-reject: 1 strict candidate; write skipped

Verkhoyansk hot10 (~109h, "Wednesday" forecast elapsed) is a strict candidate. Brazil fire (~132h) past-tense, not mechanical. Riyadh dust (~27h) under threshold. `gh auth` invalid / gist API blocked; operator should reject via dashboard.

### 2026-11-03 — Staleness bulk-reject: 0 strict candidates; write skipped

1 pending (Brazil fire, ~83.5h, past-tense, no forecast language). Not a strict candidate; operator may reject as low-value. Gist write not available (token invalid).

### 2026-11-02 — Staleness bulk-reject: 3 of 4 candidates; write skipped (token invalid / gist API blocked)

Riyadh dust_event (83.6h), Riyadh air_quality_hazard (76.7h), Urumqi dust_event (69.5h): all >48h with
elapsed Oct 30 forecast dates. Brazil MODIS fire (59.9h) is past-tense, not a mechanical candidate.
`gh auth` invalid; gist API returns 403. Operator should reject via dashboard.

### 2026-10-31 — Staleness check: no candidates; write path still blocked

Queue turned over (4 fresh drafts, oldest 35h). Nothing >48h, so no bulk-reject needed. `gh auth` token still invalid; gist writes would be skipped regardless.

### 2026-10-29 — Staleness bulk-reject: 15 of 15 candidates; write skipped (token invalid / gist API blocked)

Same 15 drafts as the Oct 28 event below (now 12–22 days old, all time-baked). `gh auth status`
reports an invalid token; gist PATCH not attempted beyond that check. Operator should bulk-reject via
the dashboard.

### 2026-10-28 — Staleness bulk-reject: 15 of 15 candidates; write skipped (token invalid / gist API blocked)

**Status:** All 15 pending drafts are 11–21 days old with time-baked content (forecasts for Oct 8,
"on Oct 7/9" readings, live NHC advisories, Guam "tonight"). All qualify for bulk-reject. `gh auth`
reports an invalid token and `gh api gists/...` returns 403 (sessions bound to the repo), so the PATCH
was skipped. Operator should bulk-reject all 15 via the dashboard. Draft ids: `draft_20261007_104813_49`
… `draft_20261009_202923_61` (13 generated) + `draft_trial_38966547699_manual_proposal`,
`draft_manual_nws_4ecc5e85a2a7b583bf77e834`.

### 2026-07-06 — Staleness bulk-reject: 2 strict candidates identified; write skipped (38th consecutive skip)

**Status:** 15 pending drafts reviewed — exact match to Jul 5's graded batch, no new drafts.
2 strict bulk-reject candidates identified: **[4] Basrah, Iraq `absolute_extreme`** (created
Jul4T06:55Z, ~56.2h old, "is forecast to hit 47°C (117°F) on July 4" — forecast date now 2 days
elapsed) and **[6] Al Başrah al Qadīmah, Iraq `absolute_extreme`** (created Jul4T10:16Z, ~52.8h
old, "forecast high of 47.4°C (117°F) on July 4" — same elapsed-forecast-date class). Both cross
48h **and** carry a forecast date that has already passed — the same Basra-area staleness class
flagged in the Jul 1–3 entries. **Write attempted and skipped:** `gh api -X PATCH gists/...`
requires the `gh` CLI, confirmed absent this session (`which gh` → command not found); no
gist-write tool is exposed via the GitHub MCP server tools loaded this session (repo/PR/issue
tools only, no gist scope). Per the hard constraints, logged rather than failing the cycle —
**38th consecutive skip** (May 13 → Jul 6). Operator should reject [4] and [6] via dashboard.
[15] Doha's forecast date (July 5) has also elapsed but sits at 25.2h — not yet a strict
candidate; watch for it crossing 48h at the next grading pull.

### 2026-07-05 — Staleness bulk-reject: 0 candidates; gh CLI absent (37th consecutive skip)

**Status:** 15 pending drafts reviewed (5 fresh, created 2026-07-05, oldest ~10h/newest
~15min at grading; 10 carry-overs from Jul 4, ~24h old). None cross 48h. The Doha
`absolute_extreme` draft forecasts "July 5" (today) — accurate, not stale. No bulk-reject
candidates by policy. Gist write not attempted (`gh api -X PATCH`) — `gh` CLI absent in
this remote execution environment, consistent with every cycle since May 13 (37th
consecutive skip). Per the hard constraints, this is logged and the cycle continues
rather than failing — operator should bulk-reject via dashboard if any of the 10 Jul-4
carry-overs are judged stale by the time this PR is reviewed.

### 2026-07-04 — Staleness bulk-reject: 0 candidates (all drafts same-day fresh); queue turnover noted separately

**Status:** 10 pending drafts reviewed, all created 2026-07-04 (oldest ~11h, newest
~15min at grading). None cross 48h; the two `absolute_extreme` drafts forecast "July 4"
(today) — accurate, not stale. No bulk-reject candidates by policy. Gist write not
attempted — nothing qualified. `gh` CLI absent, 36th consecutive skip (May 13 → Jul 4).

**Separately (not a staleness rejection, logging for the record):** all 20 drafts pending
as of Jul 3's grading — including the 4 drafts flagged as strict bulk-reject candidates
that cycle (Mediterranean SST, GMST marine_heatwave, Basrah 47.2°C, Al Baṣrah al Qadīmah
47°C) and 13 clean carry-overs — are absent from this pull. Whether this was the operator
acting on the repeated reject requests, a bulk-publish, or an automated TTL/other sweep is
not observable from the gist; see `docs/DRAFT_CORPUS.md` Jul 4 entry, Followup #1.

### 2026-07-03 — Staleness bulk-reject: 4 stale identified (2 promoted this cycle); gh CLI absent (35th consecutive skip)

**Status:** 20 pending drafts reviewed. 4 strict bulk-reject candidates (>48h old AND
real-time-baked or forecast-date-elapsed content):

| Draft ID | Created | Age | Staleness flag |
|---|---|---|---|
| `draft_20260628_040130_32` (Mediterranean SST) | 2026-06-28T04:01Z | ~131h | "running 3.54°C above its seasonal normal **today**" — flagged Jun 30/Jul 1/Jul 2, still unactioned (4th cycle) |
| `draft_20260628_171634_36` (GMST marine_heatwave) | 2026-06-28T17:16Z | ~118h | "**today's** reading is 20.961°C" — flagged Jul 1/Jul 2, still unactioned (3rd cycle) |
| `draft_20260630_213852_50` (Basrah, Iraq 47.2°C) | 2026-06-30T21:38Z | ~66h | Forecast was for June 30 (now 3 days elapsed); **newly crosses 48h this cycle** — was a "forecast-elapsed, not yet mechanically stale" observation on Jul 1/Jul 2, now a strict candidate |
| `draft_20260701_145246_52` (Al Baṣrah al Qadīmah 47°C) | 2026-07-01T14:52Z | ~48h | Forecast was for July 1 (now 2 days elapsed); **newly crosses 48h this cycle** |

**Near-stale, flagging proactively:** `draft_20260701_214913_55` (Basrah, Iraq 48°C forecast for
July 1, ~41h old) — forecast date elapsed 2 days ago, same as the two promoted above, but hasn't
yet crossed the 48h mechanical threshold. Will be a strict candidate next cycle; recommend the
operator reject it now rather than wait.

**Why skipped:** `gh` CLI not available in this remote execution environment — 35th consecutive
skip (May 13 → Jul 3). Operator must reject all 4 (5 including the near-stale one) via dashboard.
Two of today's four candidates ([11], [13]) are newly promoted from "forecast-date-elapsed but
under 48h" observations logged on Jul 1/Jul 2 — the mechanical clock has now caught up to what
was already true in substance. No other pending drafts contain "today"/"tonight"/forecast-for-today
language; the fresh Canadian Arctic fire pair and Typhoon Bavi are all under 20h old and clear.

### 2026-07-02 — Staleness bulk-reject: 2 stale identified; gh CLI absent (34th consecutive skip)

**Status:** 17 pending drafts reviewed. 2 stale candidates (same 2 as Jul 1, now older and still
unactioned):

| Draft ID | Created | Age | Staleness flag |
|---|---|---|---|
| `draft_20260628_040130_32` (Mediterranean SST) | 2026-06-28T04:01Z | ~107h | "running 3.54°C above its seasonal normal **today**" — flagged Jun 30, Jul 1, still unactioned (3rd cycle) |
| `draft_20260628_171634_36` (GMST marine_heatwave) | 2026-06-28T17:16Z | ~94h | "**today's** reading is 20.961°C" — flagged Jul 1, still unactioned (2nd cycle) |

Bulk-reject attempted via `gh api -X PATCH gists/...` — `gh` CLI not installed in this remote
execution environment. 34th consecutive skip (May 13 → Jul 2). Operator must reject both via
dashboard. Non-flagged but notable: [11]/[13]/[16] — all 3 `absolute_extreme` Basra-area drafts
now reference forecast dates that have elapsed (June 30, July 1, July 1) but none is yet 48h old
(~41h/~24h/~17h) — logged as a freshness observation in `docs/DRAFT_CORPUS.md`, not a bulk-reject
candidate under the mechanical age rule. [8] Rocky Mountains, Colorado fire crossed 48h (~65h) for
the first time this cycle but contains no explicit "today"/present-tense real-time language —
also logged as an observation, not a reject candidate. All other pending drafts use past-tense or
explicitly-dated framing with no "today"/"tonight"/forecast-for-today language.

### 2026-07-01 — Staleness bulk-reject: 2 stale identified; gh CLI absent (33rd consecutive skip)

**Status:** 14 pending drafts reviewed. 2 stale candidates:

| Draft ID | Created | Age | Staleness flag |
|---|---|---|---|
| `draft_20260628_040130_32` (Mediterranean SST) | 2026-06-28T04:01Z | ~83h | "running 3.54°C above its seasonal normal **today**" — flagged stale at Jun 30 grading (~59h), still unactioned |
| `draft_20260628_171634_36` (GMST marine_heatwave) | 2026-06-28T17:16Z | ~70h | "**today's** reading is 20.961°C" — was approaching 48h at Jun 30 grading (~46h), now over |

Bulk-reject attempted via `gh api -X PATCH gists/...` — `gh` CLI not installed in this remote
execution environment. 33rd consecutive skip (May 13 → Jul 1). Operator must reject both via
dashboard. Non-flagged drafts: [11] Basrah forecast (`draft_20260630_213852_50`) references a
forecast date (June 30) that has already elapsed but is only ~17h old — does not meet the
mechanical 48h threshold, logged as a freshness observation in `docs/DRAFT_CORPUS.md` rather
than a bulk-reject candidate. All other pending drafts use past-tense or explicitly-dated
framing with no "today"/"tonight"/forecast-for-today language.

### 2026-06-30 — Staleness bulk-reject: 1 stale identified; gh CLI absent (32nd consecutive skip)

**Status:** 10 pending drafts reviewed. 1 stale candidate: Mediterranean regional_sst_anomaly
(created 2026-06-28T04:01Z, ~59h old at grading time ~15:00 UTC Jun 30, contains "today"
language — staleness positive). Excluded from A-rate denominator. GMST marine_heatwave
(created 2026-06-28T17:16Z, ~45.7h old) contains "today's reading" — approaching 48h threshold;
operator should publish promptly. `gh` CLI absent in remote execution environment; 32nd
consecutive skip (May 13 → Jun 30). Mediterranean draft flagged for operator manual rejection
via dashboard.

### 2026-06-27 — Staleness bulk-reject: 0 candidates; gh CLI absent (13th consecutive skip)

**Status:** 2 pending drafts reviewed. Draft [1] (fire, created 2026-06-27T06:57Z, ~8h old at grading) contains "today" — real-time-baked. Well under the 48h policy threshold; not a staleness candidate. Will cross the threshold ~2026-06-28T06:57Z if unpublished. Draft [2] (precipitation_extreme, created 2026-06-27T10:17Z) uses past-tense framing ("received") — no real-time-baked content; clear. 0 drafts trigger the staleness policy. `gh` CLI absent in remote execution environment; 13th consecutive skip (May 13 → Jun 27).

### 2026-06-28 — Staleness bulk-reject: 0 candidates; gh CLI absent (30th consecutive skip)

**Status:** 7 pending drafts reviewed; 0 candidates. Carry-over [1] (fire, "today" baked, ~32h old) not yet at 48h threshold — crosses at ~Jun 29T07:00Z; operator should verify/reject if not published. Carry-over [2] (Amsterdam, no date-bake, ~29h) clear. Fresh [3] (Taiz, "June 27" baked, ~22h) not yet at 48h — crosses at ~Jun 29T17:00Z. All other fresh drafts <12h old. `gh` CLI absent — 30th consecutive skip (May 13 → Jun 28; Jun 27 run's "13th" was a tracking bug; authoritative count from Jun 26 = 29th + 1).

### 2026-06-26 — Staleness bulk-reject: 0 candidates; gh CLI absent (29th consecutive skip)

**Status:** 3 pending drafts reviewed (Amsterdam, Aktobe, Anchorage — all created
2026-06-26T04:00–07:59Z, < 48h old at grading time ~15:00 UTC). No real-time-baked language
("today"/"tonight"/"forecast") in any draft. **0 staleness candidates.** Operator note: all 3
Jun 26 drafts approach the 48h threshold ~Jun 28T04:00–07:59Z — post or reject before then.
`gh` CLI absent — 29th consecutive skip (May 13 → Jun 26).

### 2026-06-24 — Staleness bulk-reject: 0 qualifying candidates; gh CLI absent (27th consecutive skip)

**Status:** 2 pending drafts reviewed. Draft [1] (Randolph UT monthly_high, created
2026-06-24T07:46:05Z) — "June 20" is a historical record date, no real-time-baked
language. Not a staleness candidate. Draft [2] (Al Aḥmadī Kuwait air_quality_hazard,
created 2026-06-24T14:50:41Z) — contains "June 24." < 48h old at grading time; not a
staleness candidate yet. **Operator: Draft [2] crosses 48h threshold ~Jun 26T14:50 UTC
— post or reject before then.** Mediterranean SST (`draft_20260622_171200_17`, status=
approved) is ~46h old at grading time (~15:00 UTC), crossing 48h at ~Jun 24T17:12 UTC.
**Operator: post or reject Mediterranean SST within ~2h of this run.** `gh` CLI absent —
27th consecutive skip (May 13 → Jun 24).

### 2026-06-23 — Staleness bulk-reject: 0 pending drafts; gh CLI absent (26th consecutive skip)

**Status:** 0 pending drafts at runtime — bulk-reject policy not triggered. Mediterranean SST (`draft_20260622_171200_17`, created Jun 22T17:12Z, status=approved) contains "today" anchor; crosses the 48h staleness threshold at Jun 24T17:12Z. Policy applies to pending drafts — operator should post or reject before Jun 24T17:12Z. Columbus GA (`draft_20260622_170931_16`) and Cope Rch TX (`draft_20260622_193302_18`) are status=posted — not candidates. Chesnee SC (`draft_20260610_155509_26`, status=approved) references "June 6" as historical date — no real-time-baked language, not a candidate. `gh` CLI absent in remote execution environment — 26th consecutive skip (May 13 → Jun 23). No operator action needed before Jun 24T17:12Z.

### 2026-06-22 — Staleness bulk-reject: 0 candidates; queue empty; gh CLI absent (25th consecutive skip)

**Status:** 0 pending drafts — queue empty (4th consecutive day). Retroactive Barrow 7-day draft (rejected Jun 18T19:42Z, ~4h after creation) well under 48h threshold. `gh` CLI absent — 25th consecutive skip (May 13 → Jun 22). No operator action needed.

### 2026-06-21 — Staleness bulk-reject: 0 candidates; queue empty; gh CLI absent (24th consecutive skip)

**Status:** 0 pending drafts — queue empty. Last resolved drafts were the 3 Jun 18 precipitation_extreme entries, all operator-rejected (logged in Jun 19 rejection event). No pending drafts to evaluate for staleness. `gh` CLI absent in remote execution environment — 24th consecutive skip (May 13 → Jun 21). No operator action needed.

### 2026-06-19 — Staleness bulk-reject: 0 candidates; queue empty; gh CLI absent (23rd consecutive skip)

**Status:** 0 pending drafts — queue empty. All 3 Jun 18 precipitation_extreme drafts are now
status=rejected in gist: Barrow AK daily (71.2mm, Jun 18T04:14Z), Amsterdam 7-day (314.4mm,
Jun 18T12:02Z), Barrow AK 7-day (427.5mm, Jun 18T15:43Z — never graded). Rejections appear
operator-initiated (all < 24h old at time of rejection, TTL not reached). `gh` CLI absent in
remote execution environment — 23rd consecutive staleness skip (May 13 → Jun 19). No operator
action needed on staleness grounds; operator has already cleared the queue.

### 2026-06-18 — Staleness bulk-reject: 0 candidates; gh CLI absent (22nd consecutive skip)

**Status:** 2 pending drafts reviewed. Draft [1] (Barrow Alaska, created 2026-06-18T04:14Z,
10.8h old) references "June 16" as historical observation date — past-tense, no "today" or
forecast language. Draft [2] (Amsterdam, created 2026-06-18T12:02Z, 3.0h old) uses past-tense
"received" — no real-time-baked language. Neither qualifies under the staleness policy. `gh`
CLI absent in remote execution environment — 22nd consecutive skip (May 13 → Jun 18). No
operator action needed.

### 2026-06-16 — Staleness bulk-reject: 0 pending drafts; gh CLI absent (20th consecutive skip)

**Status:** 0 pending drafts — staleness policy not triggered. `gh` CLI absent in remote
execution environment; 20th consecutive skip (May 13 → Jun 16). No operator action needed.

### 2026-06-15 — Staleness bulk-reject: 0 pending drafts; gh CLI absent (19th consecutive skip)

**Status:** 0 pending drafts — staleness policy not triggered. One draft in "approved" status
(`draft_20260610_155509_26`, Chesnee SC monthly_low, created 2026-06-10T15:55Z, approved
2026-06-10T16:17Z) lacks `posted_at` and tweet_id — possible posting failure not related to
staleness policy. `gh` CLI absent in remote execution environment; 19th consecutive skip
(May 13 → Jun 15). No operator dashboard action needed on staleness grounds; operator should
verify whether Chesnee SC tweet was actually sent.

### 2026-06-14 — Staleness bulk-reject: 0 candidates; gh CLI absent (18th consecutive skip)

**Status:** 2 pending carry-over drafts reviewed. Draft [1] (Red Dog Mine monthly_low, created
Jun 13T08:03Z) ~31h old — under 48h threshold; "on June 9" is historical observation date. Draft
[2] (Riyadh dust_event, created Jun 13T08:05Z) ~31h old — "June 13" is historical measurement
date reference, consistent with prior corpus rulings. Neither draft triggers the staleness
policy. `gh` CLI absent; 18th consecutive skip (May 13 → Jun 14). No operator action needed.

### 2026-06-13 — Staleness bulk-reject: 0 candidates; gh CLI absent (17th consecutive skip)

**Status:** 2 pending drafts reviewed. Both created 2026-06-13T08:03-08:05Z (< 8h old at
grading) — well under the 48h threshold. Draft [2] (Riyadh dust_event) bakes "June 13"
in the text; not stale by policy (under threshold). Neither draft contains
"today/tonight/forecast" language beyond the date reference in draft [2]. 0 candidates.
`gh` CLI absent; 17th consecutive skip (May 13 → Jun 13). No operator action needed.

### 2026-06-12 — Staleness bulk-reject: 0 candidates; gh CLI absent (16th consecutive skip)

**Status:** 0 pending drafts — nothing to evaluate. Jun 7 Barrow draft is now status='posted'.
No real-time-baked language in queue (queue is empty). `gh` CLI absent in remote execution
environment; 16th consecutive skip (May 13 → Jun 12). No operator action needed.

### 2026-06-11 — Staleness bulk-reject: 0 candidates; gh CLI absent (15th consecutive skip)

**Status:** 0 pending drafts. Queue confirmed empty since Jun 9 run. No candidates. `gh` CLI
absent; 15th consecutive skip (May 13 → Jun 11). No operator action needed.

### 2026-06-10 — Staleness bulk-reject: 0 candidates; gh CLI absent (14th consecutive skip)

**Status:** 0 pending drafts. Queue empty (Barrow AK draft cleared Jun 9). No candidates.
`gh` CLI absent; 14th consecutive skip (May 13 → Jun 10). No operator action needed.

### 2026-06-09 — Staleness bulk-reject: 0 candidates; gh CLI absent (13th consecutive skip)

**Status:** 0 pending drafts — Barrow AK precipitation_extreme cleared between Jun 8 and Jun 9
(~59h old at clearing; under 48h threshold was missed in Jun 8 review; cleared by operator).
`gh` CLI absent; 13th consecutive skip (May 13 → Jun 9). No operator action needed.

### 2026-06-17 — Staleness bulk-reject: 0 pending drafts; gh CLI absent (21st consecutive skip)

**Status:** 0 pending drafts at runtime — staleness policy not triggered. Urumqi dust_event
(posted Jun 17T12:27Z, no "today/forecast" language) was already posted before routine ran.
`gh` CLI absent (21st consecutive skip, May 13 → Jun 17). No operator action needed.

### 2026-06-08 — Staleness bulk-reject: 0 candidates; gh CLI absent (12th consecutive skip)

**Status:** 1 pending draft reviewed. Draft [1] (Barrow Alaska precipitation_extreme,
created 2026-06-07T04:07:40Z) is ~35h old — under 48h threshold — and contains no
real-time-baked language (past-tense "received," no "today" or forecast anchors). Not
a staleness candidate. `gh` CLI absent in remote execution environment; 12th consecutive
skip (May 13 → Jun 8). No operator action needed.

### 2026-05-24 — Staleness bulk-reject: no qualifying candidates; gh CLI absent (8th consecutive skip)

**Status:** 13 pending drafts reviewed. None contain real-time-baked language ("today,"
"tonight," "forecast to hit today"). Chuuk/Bethel cite "May 9" as a historical observation
date (consistent with all prior staleness rulings). Coral DHW drafts use cumulative metric
language without date-baking. Snow extreme drafts ("fell over 3 days") similarly clear.
No drafts trigger the staleness policy. `gh` CLI not installed in managed remote execution
environment — 8th consecutive skip (May 13 through May 24). No operator dashboard action
needed on staleness grounds, but operator should verify that 9-day-old coral DHW values
(May 15 drafts) still reflect current NOAA CRW readings before publishing.

### 2026-05-23 — Staleness bulk-reject: not triggered (0 new candidates; 5 prior stale fire drafts cleared by operator on 2026-05-22)

**Why not triggered:** All 13 remaining drafts reviewed. No draft meets both criteria
(>48h AND real-time-baked language). DHW coral drafts use multi-week accumulation metrics
with no "today" or date-baked language; consistent with all prior rulings since 2026-05-15.
Snow drafts reference a completed event ("fell over 3 days") — historical framing, not
forecast-to-hit-today. Monthly-high and monthly-low drafts reference "May 9" as the
observation date of a record, not as "today." 0 candidates meet the threshold.

`gh` CLI unavailable in this remote execution environment (consistent with all cycles
since 2026-05-13). No write attempted; nothing to write.

Operator note: 5 stale fire drafts (Mali + Campeche + Mongolia + BC + Siberia) were
cleared on 2026-05-22 per BRIEFING.md — queue 18 → 13. No further operator action
required on staleness this cycle. Oldest remaining drafts are 8 coral DHW drafts from
2026-05-15 (~8 days old); verify DHW freshness before posting.

### 2026-05-22 — Staleness bulk-reject: skipped (gh CLI not found; 7th consecutive skip)

**Stale drafts identified (5):**

| Draft ID | Created | Age | Staleness flag |
|---|---|---|---|
| `draft_20260512_180320_159` | 2026-05-12T18:03Z | ~10 days | Present-tense "is radiating" — fire signal, almost certainly ended |
| `draft_20260512_212510_160` | 2026-05-12T21:25Z | ~10 days | Present-tense "is radiating" — same |
| `draft_20260513_103313_162` | 2026-05-13T10:33Z | ~9 days | Present-tense "is radiating" — same |
| `draft_20260514_211447_164` | 2026-05-14T21:14Z | ~8 days | Explicit "burning today" — directly date-baked |
| `draft_20260518_180600_112` | 2026-05-18T18:06Z | ~4 days | Explicit "detected in eastern Siberia today" — date-baked |

**Why skipped:** `gh` CLI not installed in this remote execution environment. Seventh
consecutive cycle (May 13 → May 22) where staleness bulk-reject has been attempted and
skipped. Operator must manually reject these 5 drafts via dashboard. **Additionally:**
the 8 coral bleaching drafts (IDs 135–142, created 2026-05-15) are now 7 days old — DHW
accumulation values may no longer reflect current reef stress. Not bulk-reject candidates
per policy (no "today" language; DHW is multi-week metric), but operator should verify
freshness before publishing.

### 2026-05-20 — Staleness bulk-reject: skipped (gh CLI unavailable); Draft 18 newly stale

**Why:** `draft_20260518_180600_112` (Siberia fire, "detected in eastern Siberia today",
created 2026-05-18T18:06Z) crosses the 48-hour threshold for the first time (~69h old at
grading). Explicit "today" language = staleness-positive. Added to operator reject list.
`draft_20260514_211447_164` (BC fire, "burning today") remains flagged from prior cycles
(7 days old). Fire drafts `draft_20260512_180320_159` (Mali), `draft_20260512_212510_160`
(Campeche), `draft_20260513_103313_162` (Mongolia) are ~180–192h old with present-tense
satellite detection framing — operator should reject all three via dashboard.
Bulk-reject attempted via `gh api -X PATCH` — `gh` CLI not installed in remote execution
environment. All 5 require operator dashboard action.

### 2026-05-19 — Staleness bulk-reject: skipped (gh CLI not found in cloud env)

**Why:** 1 draft identified for staleness rejection: `draft_20260514_211447_164` (BC fire,
"burning today" baked from 2026-05-14T21:14Z — 114 hours old at grading). Bulk-reject
attempted via `gh api -X PATCH gists/...` — `gh` command not found in managed remote
execution environment. Operator action required: reject `draft_20260514_211447_164` via
dashboard or direct Gist edit. Additional observation: 7 coral drafts (Drafts 7–13) are
4–7 days old with present-tense DHW accumulation claims ("has accumulated X°C-weeks") that
may no longer reflect current DHW values; they lack explicit "today" language and were not
bulk-rejected per policy, but operator should review for accuracy before posting.

### 2026-05-18 — Staleness bulk-reject: skipped (`gh` CLI unavailable)

**Why:** 4 fire drafts are > 48 hours old with real-time-baked content and should be
rejected. Stale candidates:

| Draft ID | Created | Age | Staleness flag |
|---|---|---|---|
| `draft_20260512_180320_159` | 2026-05-12T18:03Z | 141h | Present-tense "is radiating" — active fire signal, almost certainly ended |
| `draft_20260512_212510_160` | 2026-05-12T21:25Z | 138h | Present-tense "is radiating" — same |
| `draft_20260513_103313_162` | 2026-05-13T10:33Z | 124h | Present-tense "is radiating" — same |
| `draft_20260514_211447_164` | 2026-05-14T21:14Z | 90h | Explicit "burning today" — directly date-baked |

Bulk-reject attempted via `gh api -X PATCH` — `gh` CLI not installed in this execution
environment. Operator must manually reject these 4 drafts via the dashboard bulk-reject
API or individual reject buttons. Coral bleaching drafts (7–14, 82–84h old, created
2026-05-15) were evaluated but NOT flagged: DHW accumulation is a multi-week metric with
no "today" or "forecast" language; the general fact (reef system reached X°C-weeks) remains
valid. Temp-record drafts (Bethel Maine, Chuuk FSM) also not flagged: specific past dates
("hit 28°F on May 9") are historical records, not "forecast to hit today."

### 2026-05-17 — Staleness bulk-reject: skipped (gh CLI unavailable)

**Stale drafts identified (4):**
- `draft_20260512_180320_159` — Mali fire, "is radiating", created May 12 (~119h old)
- `draft_20260512_212510_160` — Campeche fire, "is radiating", created May 12 (~117h old)
- `draft_20260513_103313_162` — Mongolia fire, "is radiating", created May 13 (~102h old)
- `draft_20260514_211447_164` — BC fire, "burning today" (explicit date baked), created May 14 (~66h old)

**Why skipped:** `gh` CLI not installed in this remote execution environment. Gist write not
possible. Operator should bulk-reject these four fire drafts via the dashboard. The Chuuk and
Bethel drafts are NOT stale — they reference historical observation dates (May 9), not "today."
Coral bleaching drafts [7]-[14] are ~60-70h old but contain no real-time-baked date language.

### 2026-05-16 — Staleness bulk-reject: skipped (no qualifying drafts; gh CLI unavailable)

**Why:** 14 pending drafts reviewed. No draft meets both criteria (>48h AND real-time-baked
content). Draft [6] BC fire has "burning today" language but is only ~42 hours old at grading
time (created 2026-05-14T21:14Z). Drafts [1]-[4] are >48h old but use present-tense satellite
detection framing without "today/tonight/forecast" language — per the May 13 grading agent's
precedent, these do not trigger the staleness policy. Gist write skipped: `gh` CLI not available
in the remote execution environment. Operator should bulk-reject via dashboard if manual staleness
cleanup is desired on drafts [1]-[4] (Mali, Campeche, Chuuk, Mongolia, all May 12-13).

### 2026-05-15 — Staleness bulk-reject: not applicable + gist write blocked

**Why not applicable:** 14 pending drafts reviewed. Drafts 1-4 (carryovers, 2-3 days old) use present-tense satellite-detection framing with no "today"-baked content; Chuuk "May 9" is an observation date, not a "today" reference (same ruling as 2026-05-13 review). No draft qualifies under the "forecast-to-hit-today, dated references" criterion. **Gist write status:** `gh` CLI not available in this remote exec environment; `curl` to REST API returns 403 rate-limited. Staleness write would have been a no-op regardless.

### 2026-05-14 — Staleness bulk-reject: not needed; gh CLI unavailable

**Why:** 5 pending drafts; 0 are >48h old. Drafts [1]-[2] (fire, created 2026-05-12) are
the oldest at ~42-45h but contain only seasonal framing ("May sits at the tail of the dry
season"), not forecast-to-hit-today content — no staleness trigger. Drafts [3]-[5] all
<30h old. Staleness rejection criteria not met on any draft. Additionally, `gh` CLI is not
present in the grading environment (command not found); even if rejection were warranted,
the gist write path would need the git-based fallback or operator action via dashboard.
Operator note: staleness bulk-reject skipped — gh CLI unavailable; operator should
bulk-reject via dashboard if needed.

### 2026-05-13 — Staleness bulk-reject: not needed (no stale drafts)

**Why:** 4 pending drafts, all within 48 hours of creation (oldest: 2026-05-12T18:03Z,
~16 hours at time of grading). None contain real-time-baked content ("forecast to hit
today", "It is May 13", etc.) — fire drafts use present-tense satellite-detection framing
with no date baked in; Chuuk monthly_high references "May 9" as the observation date of
a record, not as "today." No staleness rejection triggered. Gist write not attempted.

### 2026-05-12 — Staleness bulk-reject: skipped (0 pending drafts)

**Why:** No pending drafts in queue; nothing to evaluate for staleness. Gist write not
attempted. Operator note resolved end-of-day 2026-05-12: both source degradations
(`ocean_sst` infinite redirects, `river_gauges` empty responses) are now fixed in PR #82
(User-Agent header + graceful degradation respectively). The four classes of writer/fact-
check kills that produced 0 drafts today are also addressed (PR #82 station-name regex,
PR #80 FRP bundle-side rounding, PR #76 length retry + KILL, PR #82 JSON-parse retry +
KILL). The texts and full grading commentary live in `docs/DRAFT_CORPUS.md`. This section
logs the rejection EVENT (when, why, count) so the operational history is traceable.

### 2026-04-26 — Bulk-reject 14 stale pending drafts

**Why:** All 14 drafts had real-time content baked into their text ("forecast to hit X today" / "set just last year in 2024" / "It is April 26"). Posted now they would read as wrong-day, past-tense, or confused. The window closed. Plus posting is paused until the resumption bar is cleared, so even fresh-baked versions of these wouldn't ship today. Rejected to clean the queue and give tomorrow's grader a clean baseline.

The 14 rejected drafts (preserved here for longitudinal comparison; full grading commentary in `docs/DRAFT_CORPUS.md`):

| Draft ID | Created | Type | Grade | Text |
|---|---|---|---|---|
| `draft_20260424_075424_119` | 2026-04-24 | fire | A- | New South Wales. A 327 MW fire today. The bushfire season here used to know when to quit. It's April. |
| `draft_20260424_154638_122` | 2026-04-24 | record | B+ | Kampung Baru Subang, Malaysia forecast to hit 94.1F today. The calendar date record from 1998 was 89.6F. Back then, Windows 98 was new. |
| `draft_20260424_190831_123` | 2026-04-24 | record | A- | Navi Mumbai is on pace for 106.7F today. That's 4.5F hotter than its record for this date, set just last year in 2024. |
| `draft_20260425_043325_124` | 2026-04-25 | record | B+ | Lucknow is forecast to hit 110.8F today. That beats its calendar record from 1999. Before Y2K was a real worry. |
| `draft_20260425_074401_125` | 2026-04-25 | record | B | Manchester forecast: 68.7F today. That beats the previous record for this date by nearly 3 degrees. The old mark of 66.0F was set in 2004, the year before YouTube. |
| `draft_20260425_184310_126` | 2026-04-25 | fire | A- | 404 MW of fire in Mali's Western Sahel. The land has been parched for months, and the HOT season has barely started. It's April. |
| `draft_20260425_184356_127` | 2026-04-25 | fire | C+ | A fire burning in Mali right now is radiating 404 MW of heat. The last rain fell there in October. That was 6 months ago. |
| `draft_20260426_222756_129` | 2026-04-26 | record | B+ | Petaling Jaya is forecast to hit 93.6F today. The record for this date was 89.2F — set in 2023, back when Hollywood writers were on strike. That gap is 4.4 degrees. |
| `draft_20260426_222959_130` | 2026-04-26 | fire | A- | Mali's Western Sahel is burning. A 291 MW fire is active in a landscape where the burning season typically peaks in January and ends by February. It is April 26. |
| `draft_20260426_223024_131` | 2026-04-26 | fire | B+ | 379 megawatts of heat radiating from the State of Mexico highlands right now. Satellite confidence: 95%. The summer monsoon that extinguishes these fires is still weeks away. |
| `draft_20260427_120825_132` | 2026-04-27 | record | C+ | Jacobabad is forecast to hit 114.1F today. The old record for this date was 112.1F. That record was set in 2022. It has only been the record since Elon Musk bought Twitter. |
| `draft_20260427_193214_134` | 2026-04-27 | monthly_high | B | Bukit Rahman Putra is forecast to hit 94.5F today. If it holds, that breaks an April record that has stood since 2016 — the year Pokémon GO had everyone walking outside. The new high: 94.5F. The old one: 93.7F. |
| `draft_20260427_230708_137` | 2026-04-27 | fire | B- | A 298 MW fire signature just appeared in central Mexico. Satellite confidence is 95 percent. The historical peak for fire activity in this region is still three weeks away. The rainy season does not typically begin until June. |
| `draft_20260427_230744_138` | 2026-04-27 | fire | B | Mexico State is radiating 258 MW of energy. 95% satellite confidence. The region's dry season doesn't break until late May. It is only April 27. |

**Notable:** four of these (NSW, Navi Mumbai, Mali Western Sahel "is burning", Mali "HOT season") were A- grades — they would have shipped if posting weren't paused AND if they were still timely. The pause + the staleness combine to disqualify even the strong drafts.

### 2026-04-26 — Bulk-reject 4 D-range fire drafts (earlier same day)

**Why:** humor-lens evaluation flagged banned-formula openers, stranded misdirection, and Wodehouse-rule violations. Detail in `docs/DRAFT_CORPUS.md` Apr 27 humor-lens section. Drafts:
- `draft_20260427_193501_136` — D- — "A wildfire burning in Mexico State is radiating 281 MW... pointed at the sky."
- `draft_20260427_193333_135` — D — "A wildfire in Mexico state is radiating 382 MW... commercial nuclear reactor outputs around 3,000 MW. This fire is running at roughly one-eighth of that — from a forest."
- `draft_20260427_120948_133` — D — "A single fire in central India is radiating 274 MW..."
- `draft_20260426_110808_128` — D — "A single wildfire in central India is pushing 297 MW of radiative power..."

### 2026-04-24 — Bulk-reject all 35 from Apr 24 corpus

**Why:** End of Apr 24 session, after the corpus grading exercise that established the eval baseline. All 35 drafts in queue were rejected to start fresh under voice engine v2 (which shipped same day). Texts preserved in `docs/DRAFT_CORPUS.md` Apr 24 section.

## How this file is used

- **Update after every grading cycle** — append a row to the A-rate table with that cycle's date, grade distribution, and notes.
- **Update after every bulk-reject event** — log the count, reason, and IDs (or a corpus reference) under the rejection events section.
- **Read before any posting decision** — has the trend cleared 50% sustained? If yes, resume. If no, the voice work continues.
- **Scheduled grader output** — the autonomous grading agent (next fires 2026-04-27 06:00 UTC) should append its own row to this table when it grades a fresh corpus cycle.
