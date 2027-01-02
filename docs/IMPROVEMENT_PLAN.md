# Voice Improvement Plan

Living plan for closing the gap between the bot's current voice quality and the **resumption bar** (majority A-grade rate per cycle). Refined daily by the autonomous grading agent (cron `0 15 * * *`), reviewed and implemented by the human operator.

> **Dec 10: 1 fresh draft, 0% A-rate (0 A / 1 B / 0 C; n=1).** Macau `satellite_precipitation_report`: "Near
> Macau, Macao: NASA IMERG satellite estimates ~263 mm (~10.4 in) of water-equivalent precipitation in the 24
> hours of 8 Dec UTC — one grid cell, not a city-wide total." B-. First satellite-rain text to reach pending
> (five killed before it) and the first with a place name; the coordinates are gone. Six hedges on one figure,
> two tildes, the scope said twice, a disclaimer close, and no scale for 263 mm. At 203 scalars it tripped
> `automatic_text_over_200_scalars` and is manual. Two drafts auto-posted: Yakutsk/Learmonth (80°C, widest
> posted, the card) and a Shepherd Bay gust that leads with mph on a Canadian station (137 km/h, strongest of
> ten). P_sat_rain +1 (3 cycles, first graded; fix rewritten around this text), P_close +1 (disclaimer),
> P_event_sat +1 (20, weak), P_metar_card +1 (18, observational). P_coastal_lead unseen (2nd cycle, 1st
> graded). Order unchanged; nothing archived or added. Dec 7–9 (0 fresh each) are in the ordering notes below.
>
> **Dec 6: 0 fresh drafts — 1 carry-over (Yakutsk/Newman B, ~72h, strict stale 2nd cycle; gist write 403).** One
> draft auto-posted: "Sarh Arpt, Chad: 37°C; Mirny Arpt, Russia: −40°C—a 77°C airport gap at 13:00 UTC, 6 Dec."
> (card, "Arpt" ×2, unspaced dash 5/5; Mirny cold half twice in ~51h; Russian Far East cold half 9/9 posted
> pairs). Before that, four runs in a row gave the one writer slot to the same Brazil IMERG rain cell (165 mm,
> 4 Dec) and it was killed each time; the three surviving texts print coordinates three ways, one of them wrong
> ("-5.05°N, -56.85°W"). Three METAR pairs were capped behind it, Yakutsk/Newman among them. Anomalies that
> cleared the score gate were held `bundle_capture_too_large` (infra, logged only). No coastal or cyclone
> candidates. P_metar_card +1 (15), P_event_sat +1 (16, weak), both observational. **New P_sat_rain** (2 cycles,
> 5 killed texts, observational). P_close not counted; P_coastal_lead unseen (3rd cycle). Order unchanged.
> Dec 5 (0 fresh; Stanley gust posted; Bertrand held ×5) is in the ordering notes below.
>
> **Dec 4: 0 fresh drafts — 1 carry-over (Yakutsk/Newman B, ~24h, not strict stale).** Its Dec 3 auto-publish
> failed (`awc_http_502` on the source reread) and it is now manual-only; the Dec 3 note that it had "almost
> certainly posted" was wrong. Two drafts auto-posted within ~90s: a Port Elizabeth gust (km/h lead 4/4, label
> opener 5/5) and Mirny/Kalgoorlie, "Mirny Arpt, Russia: −36°C; Kalgoorlie/Boulder Arpt, Australia: 39°C—a 75°C
> airport gap" (card, "Arpt" ×2, slash name, unspaced dash 4/4). New stations, same regions as the pending
> Yakutsk/Newman draft: Russian Far East cold half on 8/8 posted pairs. Taloyoak/San Miguel (63°C) critic-killed
> `weak_signal`. Battery cleared by bot TTL Dec 4 08:42Z. Cyclone Bertrand rapid-intensification signal held at
> `evidence_contract` ×2 on an RFC-822 timestamp (infra, logged only). No coastal candidates. P_metar_card +1
> (13), P_event_sat +1 (15, weak), both observational. P_close not counted; P_coastal_lead unseen (1st cycle).
> Order unchanged.
>
> **Dec 3: 1 fresh draft, 0% A-rate (0 A / 1 B / 0 C; n=1).** Yakutsk/Newman `observed_metar_contrast`: "Yakutsk
> Arpt, Russia: −35°C; Newman Arpt, Australia: 36°C—a 71°C airport gap at 14:30 UTC, 3 Dec." B, the card again
> (14/14, "Arpt" ×2, unspaced dash 2nd in a row). Caught 6s after drafting with auto-approve armed. Same warm
> station and same 71°C as the Nov 28 Magadan/Newman post, and it passes both proposed P_event_sat keys, so the
> card layout is what makes the two read alike. Seattle coastal killed at fact-check on uncovered spans
> "MLLW"/"NOAA" (2nd coastal kill in two days; "1.906 m" three-decimal gauge height; 7/7 datum-first). Charleston
> cleared by bot TTL Dec 3 13:52Z, `publish_outcome: unknown` never reconciled. Battery carry-over C+ ~158.5h,
> strict stale, TTL ~Dec 4 00:35Z; gist write 403. P_metar_card +1 (12), P_event_sat +1 (14), P_close +1 (weak),
> P_coastal_lead +1 (5, obs.). Order unchanged.
>
> **Dec 2: 0 fresh drafts — 2 carry-overs, both strict stale (Charleston C+ ~153.5h, `publish_outcome: unknown`;
> Battery C+ ~134.5h; gist write 403).** Two drafts auto-posted within ~90s: Teresina/Yakutsk (Nov 30 21:22Z), the
> same pair as Nov 21 and Nov 26, a 3rd post ~117h after the 2nd (card 13/13, "Arpt" ×2; Yakutsk 6/7 posted pairs),
> and an Îles de la Madeleine gust (km/h lead 3/3, label opener 4/4). Los Angeles coastal was killed at fact-check:
> datum-first again (6/6), and the checker objected to "0.6 m (2 ft)" for 0.563 m and to "MLLW" as an uncovered
> span. New type `satellite_precipitation_report` (Madagascar, 167 mm) killed at precheck ×2 with coordinates and
> "IMERG grid cell" in copy; watch only. P_event_sat +1 (13), P_metar_card +1 (11), P_coastal_lead +1 (4), all
> observational. P_close not counted. Order unchanged. No Dec 1 cycle on the branch.
>
> **Nov 30: 0 fresh drafts — 2 carry-overs, both strict stale (Charleston C+ ~105.5h, `publish_outcome: unknown`;
> Battery C+ ~86.5h; gist write 403).** Everything new since Nov 28 auto-posted within ~90s: Limnos gust (km/h
> leads, 2nd in a row), SF and Seattle coastal. Both coastal posts copy Baltimore's frame word-for-word, datum
> first ("2.22 m above MLLW"), residual last; 5/5 coastal texts datum-first. Both residuals are 0.50 m, printed
> "0.5 m (2 ft)" for 1.6 ft. Valledupar/Yakutsk critic-killed, Yakutsk/Learmonth capped. P_coastal_lead +1 (3),
> P_metar_card +1 (10), P_event_sat +1 (12), all observational. P_close not counted. Order unchanged. No Nov 29
> cycle on the branch.
>
> **Nov 28: 1 fresh draft, 0% A-rate (0 A / 0 B / 1 C; n=1).** The Battery, NY `coastal_observed_report`: "The
> Battery, NY: water level read 2.20 m (MLLW) at 00:24 UTC 27 Nov — 1.12 m (~4 ft) above the predicted tide at that
> moment (preliminary, NOAA)." C+, same shape as Charleston: datum reading first, residual second, "(MLLW)", "at that
> moment", "~4 ft" for 3.7 ft, parenthetical disclaimer close. Held `automatic_text_over_200_scalars`. Baltimore
> coastal posted Nov 27 (datum lead, but ends on the residual), so 3/3 coastal texts lead with the datum.
> Magadan/Newman pair posted (card 12/12, "Arpt" ×2); Sørvágur gust posted with km/h leading (gust unit fixed).
> Charleston still `publish_outcome: unknown`, ~81.5h, strict stale; gist write 403. P_coastal_lead +1 (confirmed),
> P_close +1, P_metar_card +1 (9). No Nov 27 cycle on the branch.
>
> **Nov 26: 1 fresh draft, 0% A-rate (0 A / 0 B / 1 C; n=1).** First `coastal_observed_report`: "Charleston, SC
> gauge read 0.99 m (MLLW) at 05:24 UTC 26 Nov — 0.65 m above the predicted tide at that moment, preliminary NOAA
> reading." C+: leads with the datum reading, not the residual; "(MLLW)" in copy; "at that moment" padding;
> disclaimer close; metric-only on a US station. Autoship outcome `unknown`, no tweet_id (operator to reconcile).
> Sarh cleared by bot TTL. Teresina/Yakutsk posted again ~101h after Nov 21 (exact pair repeat; Yakutsk 5/5 posts),
> so the 48h key doesn't cover it. First `observed_metar_gust` post (Ushuaia): label opener, slash name, knots lead.
> P_close +1, P_event_sat +1 (11), P_metar_card +1 (8), **new P_coastal_lead**. No Nov 25 cycle on the branch.
>
> **Nov 24: 0 fresh drafts — 1 carry-over (Sarh/Yakutsk B, ~144.5h, strict stale 5th cycle; gist write 403).**
> Nothing drafted, posted or rejected since Nov 23. 3 METAR candidates were killed before pending: Kayes/Yakutsk
> (critic `weak_signal`) and 2 of a new type, `observed_metar_gust`. Their bundles carry "Kayes Arpt", "Sandspit
> Arpt", "Shepherd Bay Arpt" in the `airport` field, so "Arpt" comes from the catalog, not the writer (Shepherd
> Bay was "airport" on Nov 20). P_metar_card +1 (7 cycles), P_event_sat +1 (10 cycles), both observational.
> P_close not archived: the rule counts graded cycles, and there has been none since Nov 21. Order unchanged.
>
> **Nov 23: 0 fresh drafts — 1 carry-over (Sarh/Yakutsk B, ~120.5h, strict stale 4th cycle; gist write 403).**
> The only new pair auto-posted before reaching pending: "Tambacounda Arpt, Senegal: 36°C; Yakutsk Arpt, Russia:
> −36°C — a 72°C airport gap at 11:00 UTC, 23 Nov." (ungraded; 4/13 posted). "Arpt" on 2 posts in a row, so it
> likely comes from the station-name field. Yakutsk 4/4 posts, ~40h after the last: the 48h key holds it, 24h
> doesn't. P_event_sat +1 (9 cycles), P_metar_card +1 (6 cycles), both observational. Order unchanged:
> P_close > P_event_sat > P_metar_card. P_close unseen 2 cycles (Nov 22–23); archives at 3.
>
> **Nov 22: 0 fresh drafts — 1 carry-over (Sarh/Yakutsk B, ~96.5h, strict stale 3rd cycle; gist write 403).**
> The only new pair auto-posted before reaching pending: "Teresina Arpt, Brazil: 39°C; Yakutsk Arpt, Russia:
> −33°C — a 72°C airport gap at 19:00 UTC, 21 Nov." (ungraded; 3/12 posted). "Arpt" is the 3rd raw station-name
> form. Yakutsk is on the feed 3× in ~66h, with posts >24h apart, so the 24h station key wouldn't catch it.
> P_event_sat +1 (8 cycles), P_metar_card +1 (5 cycles), both observational. Order unchanged:
> P_close > P_event_sat > P_metar_card.
>
> **Nov 21: 1 fresh draft, 0% A-rate (0 A / 1 B; n=1).** Tete/Magadan `observed_metar_contrast`:
> "Tete airport, Mozambique: 42°C; Magadan/Sokol airport, Russia: −31°C — a 73°C airport gap at 12:00 UTC,
> 21 Nov." 7th card in a row. Whole-degree readings (Nov 20's mixed precision didn't recur). "Magadan/Sokol"
> is the 2nd official-name slash. **Tete is the warm half twice in ~23h**, so repeat anchors aren't only
> Yakutsk. Sarh/Yakutsk now ~72h, strict staleness candidate for the 2nd cycle; gist write 403, reject skipped.
> P_close +1 (weak), P_event_sat +1 (7 cycles, warm-anchor subtype), P_metar_card +1 (4 cycles).
> Active list unchanged: P_close > P_event_sat > P_metar_card.
>
> **Nov 20: 1 fresh draft, 0% A-rate (0 A / 1 B; n=1).** Shepherd Bay/Tete `observed_metar_contrast`:
> "Shepherd Bay airport, Canada: −28.2°C; Tete airport, Mozambique: 40°C — a 68.2°C airport gap at 13:00 UTC,
> 20 Nov." First pair without Yakutsk (now 9/10), but it's the 6th colon-label card in a row, and mixed
> precision produces a "68.2°C" gap. **Kununurra/Yakutsk posted a second time** (07:10Z, ~29h after the first).
> Sarh/Yakutsk is >48h old, a strict staleness candidate; gist write 403, reject skipped. P_close +1 (weak),
> P_event_sat +1 (6 cycles). **New: P_metar_card** (card skeleton = B ceiling, 3 graded cycles).
> Active list: P_close > P_event_sat > P_metar_card.
>
> **Nov 19: 1 fresh draft, 0% A-rate (0 A / 1 B; n=1).** Nouakchott/Yakutsk `observed_metar_contrast`:
> "Nouakchott/Oumtounsy airport, Mauritania: 37°C; Yakutsk airport, Russia: −35°C — a 72°C airport gap at
> 12:30 UTC, 19 Nov." Same colon-label card as Sarh and the posted Kununurra pair — 3 identical skeletons in a
> row, so Nov 18's "not a template" call is reopened as a watch. **First METAR pair posted** (Kununurra/Yakutsk,
> auto, Nov 19 01:56Z; 1 of 7). Yakutsk anchor 7/7, 3 in 22h. P_close +1 (weak), P_event_sat +1 (5 cycles).
> Active list unchanged: P_close > P_event_sat.
>
> **Nov 18: 1 fresh draft, 0% A-rate (0 A / 1 B; n=1).** Sarh/Yakutsk `observed_metar_contrast`:
> "Sarh airport, Chad: 40°C; Yakutsk airport, Russia: −38°C — a 78°C airport gap at 14:00 UTC, 18 Nov."
> Readings-first fixes Nov 17's inverted order; still a data-card layout. 3 more METAR pairs were created and
> rejected between pulls (`awc_source_window_elapsed`) — 4 skeletons in 5 drafts, Yakutsk in all 5. **0/5 METAR
> pairs posted**; today's auto-publish failed `awc_current_source_unavailable`. P_close +1 (weak), P_event_sat +1,
> P5 archived. Active list: P_close > P_event_sat.
>
> **Nov 17: 1 fresh draft, 0% A-rate (0 A / 1 B; n=1).** First `observed_metar_contrast` in corpus:
> "77°C gap at 13:00 UTC 17 Nov: Saint Louis airport, Senegal +39°C / Yakutsk airport, Russia −38°C."
> Clean exact-figure juxtaposition, Wodehouse-clean, no close; telegraphic slash format (watch, n=1).
> P_close +1 cycle. Ends the 7-cycle no-fresh-draft run. **Retired 5 proposals** under the 3-graded-cycle
> rule now that 6 graded cycles have accrued since the Jul–Oct gap (Oct 28 – Nov 17): P_tier, P_nws, P9,
> P_compound (absence of opportunity — the signal types haven't recurred; re-activate on first reappearance)
> and P_dust (resolved: WHO anchor held Oct 28 / Oct 31 / Nov 6). Active list is now P_close > P_event_sat > P5.
>
> **Nov 16: 0 fresh drafts — queue empty (Shymkent cleared by TTL sweep Nov 15 18:56Z). No proposal
> evidence updates.** 7th consecutive no-fresh-draft cycle; zero intake since Nov 13 06:15Z (~81h).
> Selection is holding 4–9 fire/absolute_extreme candidates as manual-only; nothing auto-eligible.
>
> **Nov 15: 0 fresh drafts — 1 carry-over (Shymkent hot10 B; not re-graded). No proposal evidence
> updates.** 6th consecutive no-fresh-draft cycle; zero intake of any kind since Nov 13 06:15Z (~57h).
> Shymkent strict staleness candidate (~165h); gist write skipped (invalid token); TTL clears it ~18:03Z today.
>
> **Nov 14: 0 fresh drafts — 1 carry-over (Shymkent hot10 B; not re-graded). No proposal evidence
> updates.** 5th consecutive no-fresh-draft cycle. Nothing new entered state since the Nov 13 monthly
> report — no auto-publishes either, so hot10 watch holds at n=5. Shymkent strict staleness candidate
> (~141h); gist write skipped (invalid token); TTL clears it ~Nov 15.
>
> **Nov 12: 0 fresh drafts — 2 carry-overs (Riyadh dust B-, Shymkent hot10 B; not re-graded). No
> proposal evidence updates.** Queue is dry because auto-publish is on: 2 Ulan Bator hot10 drafts (Nov 9/10)
> posted without reaching pending, both on the same hot10 skeleton (watch n=4, not yet a proposal — ungraded).
> Both pending drafts strict staleness candidates; gist write skipped (invalid token). State gist 7.89 MB.
>
> **Nov 11: 0 fresh drafts — 2 carry-overs (Riyadh dust B-, Shymkent hot10 B; not re-graded);
> Verkhoyansk left the queue. No proposal evidence updates.** Both remaining drafts are strict staleness
> candidates; gist write skipped (invalid token). State gist logging size warnings (7.79 MB).
>
> **Nov 10: 0 fresh drafts — queue identical to Nov 9 (Verkhoyansk B, Riyadh B-, Shymkent B); no
> re-grading, no proposal evidence updates.** Verkhoyansk + Riyadh strict staleness candidates; Shymkent
> crosses 48h ~18:00Z today. Gist write skipped (invalid token).
>
> **Nov 9: 1 fresh draft (hot10 Shymkent, B) + 2 carry-overs (Verkhoyansk B, Riyadh B-; not
> re-graded). A-rate 0% (n=1).** Closeless data delivery again — P_close +1 cycle (hot10 0 positive of
> 2). Shymkent and Verkhoyansk share an identical template skeleton (n=2, watch only; no new
> proposal). Verkhoyansk and Riyadh are strict staleness candidates; gist write skipped.
>
> **Nov 6: 1 fresh draft (Riyadh dust_event, B-) + 2 carry-overs (Brazil fire B-, Verkhoyansk B; not
> re-graded). A-rate 0% (n=1).** WHO multiple stated (55×) — P_dust counter-evidence cycle 3. Strong
> peak/mean setup closed on a source disclaimer — P_close +1. P_event_sat +1 (4th Riyadh dust draft
> since Oct 28). Verkhoyansk is now a strict staleness candidate (109h); gist write skipped.
>
> **Nov 4: 1 fresh draft (hot10 Verkhoyansk, B) + Oct 31 Brazil fire carry-over (B-, not
> re-graded). A-rate 0% (n=1).** Clean exact-figure data, no close — P_close +1 cycle. Other
> proposals untested. Gist write skipped (invalid token).
>
> **Nov 3: 0 fresh drafts — 1 pending, Oct 31's Brazil fire (B-, already graded); no re-grading, no
> proposal evidence updates.** Nov 2's other 3 carry-overs left the queue (cause unconfirmed). Intake
> dry since Oct 31 03:28 UTC. Gist write skipped.
>
> **Nov 2: 0 fresh drafts — queue is an exact match to Oct 31's 4 graded drafts; no re-grading, no
> proposal evidence updates.** 3 strict staleness candidates now (Riyadh ×2, Urumqi; 69–84h, Oct 30
> forecasts elapsed); gist write blocked, skipped. Intake quiet since Oct 31 03:28 UTC.
>
> **Oct 31: 4 fresh drafts, 0% A-rate (0 A / 0 B / 3 B- / 1 C+).** Queue turned over; intake resumed
> Oct 30. P_close +1 cycle (0/4 positive; disclaimer close on Urumqi). P_dust counter-evidence
> cycle 2 (2/2 dust drafts carry WHO multiples). P_event_sat +1 (Riyadh ×2 same day). P4: tilde on
> an exact figure. No stale drafts (oldest 35h); gist write still blocked, skipped. No proposals retired
> (Jul–Oct gap makes the 3-cycle rule unreliable); no new proposals.
>
> **Oct 29: 0 fresh drafts — queue is an exact match to Oct 28's 15 graded drafts; no
> re-grading, no active-proposal evidence updates.** Nothing has reached pending since Oct 17.
> All 15 remain staleness bulk-reject candidates (12–22 days old); gist write still blocked
> (invalid `gh` token), skipped. Operator: bulk-reject via dashboard and check the suppression
> ledger / source health for the 12-day intake drought.
>
> **Oct 28: 15 fresh drafts, 0% A-rate (0 A / 2 B / 5 B- / 6 C+ / 2 D).** No documented cycles on
> `main` between Jul 6 and today. Findings: P_tier +5 instances (cyclone threshold/advisory
> jargon, VIIRS "top tier"); P_close 0 positive of 15; P_dust first partial counter-evidence
> (3 of 3 dust drafts carry WHO multiples); 2 new proposals (P_nws, P_event_sat). Staleness: all
> 15 are 11–21 days old; gist write blocked (invalid token / 403), skipped.
>
> **Nov 8: 0 fresh drafts — 2 pending are Verkhoyansk (B) and Riyadh (B-), both graded Nov 4/6.**
> No proposal evidence updates; last measured A-rate 0% (n=1, Nov 6). Both drafts are now strict
> staleness candidates (forecast days elapsed); gist write skipped (invalid `gh` token). Operator:
> reject both via dashboard; `main` still lacks `daily-plan-current` cycles.
>
> **Jul 6: 0 fresh drafts — queue is an exact match to Jul 5's 15 graded drafts (same
> `draft_id`s, scores, text); no re-grading performed, all grades stand at Jul 5's levels.**
> No active-proposal evidence updates: P_close (16 cycles), P_tier (7 cycles/10 instances),
> P_dust (9 cycles), P9/P_compound (not tested since Jul 4) all unchanged. **2 new strict
> staleness bulk-reject candidates:** Basrah and Al Başrah al Qadīmah `absolute_extreme`
> (both >48h old — 56.2h/52.8h — with a stated forecast date of July 4 now two days elapsed),
> same Basra-area class flagged Jul 1–3; write skipped (`gh` CLI absent, no gist-write tool
> available via the GitHub MCP server this session — 38th consecutive skip). Doha's forecast
> date (July 5) has also elapsed but sits under 48h — watch for it crossing the threshold next
> cycle. **Operator: `main` remains unmerged since 2026-06-08 — now 29 consecutive daily cycles
> (including the Jun 29 bar-clearing 80% cycle) live only on `daily-plan-current`.**
>
> **Jul 5: 15 pending (10 carry-overs from Jul 4 + 5 fresh), 20% A-rate (small-n, consistent
> with Jul 4's 20%/n=10).** 1 A-: **eastern Siberia fire** (556.1 MW, "doesn't just burn the
> surface — it thaws the ground beneath it" — 4th corpus confirmation the permafrost-carbon
> fire mechanic reliably clears P_close, joining Jun 25 Siberia + Jul 3 Canadian Arctic ×2).
> 1 B+: Johannesburg air_quality_hazard (10.9× WHO stated, richer causal chain than Jun 24's
> Al Aḥmadī — named season + source attribution — but P_close failing on an
> accumulation-not-consequence close). 1 B: **Doha, Qatar absolute_extreme — P_tier confirmed
> outside the Basra-area cluster for the first time** (same tier-jargon phrase on a city
> 1,500+ km from Basrah, proving the violation is bundle-field-tied, not location-tied);
> P_close positive with the sharpest close the signal type has produced ("closing off the
> evaporative cooling that makes extreme dry heat survivable"), still capped at B — P_tier's
> hard-ceiling behavior holds regardless of close quality. 1 B-: 3rd Urumqi dust_event draft —
> same station, 3rd distinct reading, near-verbatim repeat of the same resolution-form close
> for a 3rd time (new subtype: frozen mechanism, varying reading, distinct from the
> exact-duplicate-generation pattern). 1 C+: Phalodi, India dust_event (10th dust_event corpus
> draft, no WHO anchor, no named mechanic). **P_close 16th cycle** (2 positive, 3 failing).
> **P_tier 7th cycle / 10 instances / 1st cross-location confirmation** — now the strongest
> evidence yet that this is a structural bundle-field problem. **P_dust 9th cycle** (Phalodi +
> Urumqi; 11 of 11 dust_event instances still without a WHO anchor, while the sibling
> air_quality_hazard type keeps stating it unprompted — the cleanest existence-proof yet that
> the fix is achievable without new architecture). P9 and P_compound not tested this cycle (no
> precipitation_extreme or record-type draft among the 5 fresh). 0 stale drafts; 37th
> consecutive `gh` staleness skip. **Operator: `main` remains unmerged since 2026-06-08 — now
> 28 consecutive daily cycles (including the Jun 29 bar-clearing 80% cycle) live only on
> `daily-plan-current`.**
>
> **Jul 4: complete queue turnover — 10 pending, all fresh, 0 carry-overs, 20% A-rate
> (largest statistically-meaningful sample since Jun 29's bar-clearing n=5).** Every one
> of Jul 3's 20 pending drafts — including the 4 strict bulk-reject candidates and 13
> clean carry-overs — is gone from the queue; cause unconfirmed (bulk-reject, bulk-publish,
> or TTL/other sweep — operator should verify). 2 A-: **Typhoon Bavi**, the 2nd
> `cyclone_rapid_intensification` draft in corpus, avoids the P_tier tier-jargon violation
> that capped Jul 3's 1st instance at C+ and lands the type's first P_close-positive close
> ("storms... can intensify faster than forecasters or ships can react") — first
> counter-instance suggesting the two known traps aren't deterministic-per-bundle-field;
> **Loxahatchee FL** all_time_high ("the column runs free" overcomes a P_compound
> double-qualifier opener, same pattern as Jun 29's Prudhoe Bay). 2 B+: Island Pond VT
> all_time_high (P_compound + P_close failing/hedged) and **Antwerpen precip — a
> value-identical re-issue of the Jun 30 B+ draft under a new draft_id**, a new
> cross-day variant of the duplicate-generation pattern. 6 B: Barrow + Astana
> precipitation_extreme (**P9 reopened** — both repeat the archived opener-template +
> restate-math pattern on the very first reappearance, exactly as predicted when it was
> archived Jul 3; Astana's close is a new P_close low — a bare fact with no mechanism or
> consequence, stranding the batch's best joke: 358mm in a week vs. a ~300mm annual
> average); Basrah + Al Başrah al Qadīmah absolute_extreme (4th/5th Basra-area instances,
> both repeat the P_tier violation, both cap at B regardless of close quality — consistent
> with [11]/[16] precedent); Rocky Mountains CO fire (mid-latitude drought-mechanism-only
> class, same as Jun 30's Colorado B-). **P_close 15th cycle** (3 positive, 6 failing).
> **P_tier 6th cycle / 9 instances / still 4 signal types** (2 new absolute_extreme
> violations, 1 clean cyclone_rapid_intensification counter-instance). **P_compound 5th
> cycle** (2 instances, both all_time_high). **P9 reopened** after exactly 1 archived
> cycle. P_dust continues (Urumqi, 9th-ish dust_event draft, still no WHO anchor). No new
> proposals — duplicate-generation and the queue-turnover are logged as operational
> anomalies, not voice proposals, per the hard constraints. 0 stale drafts this cycle (all
> 10 same-day fresh); 36th consecutive `gh` staleness skip.
>
> **Jul 3: 20 pending, 3 fresh graded, 33% A-rate this cycle (small n; bar cleared Jun 29 still
> stands as the most recent above-bar cycle).** 17 of 20 pending are carry-overs from Jun 28–Jul 2,
> grades unchanged. 3 fresh: Canadian Arctic fire A- (792 MW, "reaches carbon the frozen ground
> has held for millennia" — 3rd P_close-positive carbon-release fire close, strongest execution
> yet); a near-duplicate Canadian Arctic fire B+ (same signal, drafted 68 seconds later, weaker
> "centuries"/"organic soil layers" close); Typhoon Bavi C+ (first `cyclone_rapid_intensification`
> in corpus — "the rapid-intensification threshold is 30 kt in 24 hours" is **P_tier's 4th signal
> type**, capping an otherwise-real ratio-as-punchline close; a raw JTWC source URL is appended to
> the tweet text itself, likely a bundle-leak bug flagged for the engineer, not folded into the
> grade). **P_close 14th cycle** (2 positive). **P_tier 5th cycle / 7th instance / 4 signal types**
> — now demonstrably the most *actively capping* proposal in back-to-back-to-back cycles even
> though P_close has more total cycles. **P9 archived this cycle** (3 consecutive fresh-draft
> cycles — Jul 1/Jul 2/Jul 3 — without a precipitation_extreme draft to test it against; the
> proposal itself remains strongly evidenced from its first 9 cycles and should still ship). No
> dust_event or record-type drafts this cycle — P_dust/P_compound/P5 unchanged. **Duplicate-signal
> generation confirmed a 3rd time across a 3rd signal type** (Ft Green all_time_high, Basrah
> absolute_extreme, now Canadian Arctic fire) — operational, not a voice proposal, flagged for the
> operator again. 2 stale carry-overs now at 4th/3rd consecutive cycles unactioned (Mediterranean
> SST, GMST marine_heatwave), plus [11]/[13] Basra-area `absolute_extreme` newly cross the 48h
> mechanical threshold on top of their already-elapsed forecast dates — 4 strict bulk-reject
> candidates this cycle, most in one cycle since the pattern started. 35th consecutive staleness
> skip. **Operational note, now urgent: `main` has not merged this branch since 2026-06-08 — 25
> consecutive daily cycles are stranded here, including the Jun 29 bar-clearing (80%) cycle a
> `main`-only view would never see. Recommend the operator merge soon.**
>
> **Jul 2: 17 pending, 3 fresh graded, 0% A-rate this cycle (bar cleared Jun 29 still stands as
> the most recent above-bar cycle).** 14 of 17 pending are carry-overs from Jun 28–Jul 1, grades
> unchanged. 3 fresh, all B-range or below, forming two duplicate-location clusters: Ft Green,
> Florida all_time_high B (102°F, June 28, "the lid lifts fast" — P_close borderline positive) and
> a second near-identical Ft Green draft one day later, all_time_high C+ (102°F, June 29, same
> 26yr/1°F margin, weaker "overcome that convective ceiling" close that restates the headline
> number); Basrah, Iraq absolute_extreme B (48°C forecast for July 1 — third Basra-area draft in 3
> days, same P_tier tier-jargon leak as Jul 1's two Basra drafts, strong named-absence close).
> **P_tier 4th cycle / 6th instance** (was promoted from A3 yesterday; today adds a 3rd near-verbatim
> Basra-area repeat of the exact phrase family). **P_compound 4th cycle** (both Ft Green drafts open
> with the archive-depth + margin double-qualifier, same pattern as Beaver Dams/Casper/Prudhoe Bay).
> **P_close 13th cycle** (1 positive: Basrah; 1 failing: 2nd Ft Green; 1 borderline: 1st Ft Green).
> No precipitation_extreme or dust_event drafts this cycle — P9/P_dust/P5 unchanged;
> **P_precip_floor archived** (3 consecutive fresh-draft cycles without a qualifying wet-climate
> thin-margin observation). 2 carry-overs still stale and unactioned for a 2nd–3rd consecutive cycle: Mediterranean
> SST and GMST marine_heatwave. **New operational observation:** all 3 `absolute_extreme` corpus
> drafts now cite forecast dates that have elapsed by grading time (none crosses the mechanical 48h
> threshold, but all 3 would misstate the date if posted) — recommend the operator pick at most one
> Basra-area draft to post and reject the other two. 34th consecutive staleness skip.
>
> **Jul 1: 14 pending, 4 fresh graded, 0% A-rate this cycle (bar cleared Jun 29 still stands as
> the most recent above-bar cycle).** 10 of 14 pending are carry-overs from Jun 28–30, grades
> unchanged. 4 fresh, all B-range or below: Basrah, Iraq absolute_extreme B (score 83, "offers
> no evaporative relief" P_close positive); Morrill Fire, Nebraska fire_footprint B (first of
> type; "the underlying sand can begin to shift" — best closer in the batch); Al Baṣrah al
> Qadīmah, Iraq absolute_extreme B- (same Basra metro area as the Jun-30 Basrah draft, 3 days
> later, softer close); Wadi Halfa, Sudan dust_event C+ (8th consecutive dust_event draft, no
> WHO anchor, best two-step mechanism yet). **New: P_tier promoted from A3 (awaiting-evidence,
> filed Jun 23) to active proposal** — 4 of today's 14 pending drafts across 3 signal types
> (`regional_sst_anomaly`, `absolute_extreme` ×2, `fire_footprint`) state an internal scoring-tier
> name verbatim ("the 47°C absolute-extreme threshold for the Northern Subtropical band," "the
> 250,000-hectare tier that marks a continent-scale footprint") instead of describing the world —
> a Wodehouse violation (citing methodology) distinct from the previously-named forms. P_close
> 12th cycle (2 positive: Basrah, Morrill Fire; 2 failing: Al Baṣrah, Wadi Halfa). P_dust 7th
> cycle (Wadi Halfa, 8th corpus draft, template convergence total). 2 carry-overs newly/still
> stale: Mediterranean SST (~83h, unactioned since Jun 30's flag) and GMST marine_heatwave
> (~70h, newly crossed 48h). **Operational note: `main` is stale since Jun 8 — this and the prior
> ~23 daily cycles (Jun 9–Jun 30) live only on the unmerged `daily-plan-current` branch.**
> Operator should merge soon. 33rd consecutive staleness skip.
>
> **Jun 30: 10 pending, 9 graded, 22% A-rate (bar cleared Jun 29 still stands).** 1 stale excl.: Mediterranean regional_sst_anomaly (~59h, "today" baked). 2 A-: GMST marine_heatwave A- (floor/ceiling inversion "already the floor of a new streak"); Prudhoe Bay all_time_high A- (score 92, 101°F at 70°N, latitude peer-comparison). 5 B: France reganom B+, Astana B+, Antwerpen B+, Amsterdam B, Colorado B-. 2 C+: Phalodi + Taiz dust_event (P_dust 5th+6th cycle, zero named mechanics, no WHO anchor). P9 9th cycle: 3/3 fresh precip drafts (Astana/Antwerpen/Colorado) show opener template + restate-math. P5: dust_event continues to deploy zero named mechanics (2nd cycle confirming gap category). regional_anomaly corpus debut: France reganom B+ (score 88, 6-city +8.4°C avg, 2.8σ — first reganom in corpus post-#349). P_compound: Prudhoe Bay shows archive+margin double-qualifier (3rd cycle). 22% A-rate reflects different signal mix vs. Jun 29 — fewer A-grade-prone signal types in queue. GMST marine_heatwave approaching 48h staleness (~45.7h at grading) — publish promptly. 32nd consecutive staleness skip.
>
> **Jun 29: 5 fresh drafts (80% A-rate — BAR CLEARED).** 1 Jun-28 carry-over (Mediterranean B+, grade stands). [2] marine_heatwave A- (floor/ceiling inversion; "already the floor of a new streak"; P_close positive). [3] France reganom B+ (pre-#349; "Across 6 sampled cities" buries lede; "hour by hour" Wodehouse mild; P_close failing). [4] Congo fire A- (first A-grade fire in two-bot corpus; ecosystem incongruity "something has broken the convective lid"; P_close positive). [5] Prudhoe Bay all_time_high A- (latitude peer-comparison 91°F at 70°N vs. northern Siberia rarely 80°F; P_compound 2nd cycle — archive+margin double-qualifier). [6] Amsterdam precipitation_extreme A- (declarative close "there is nowhere for the water to go"; P_close positive; P9 8th cycle; P_precip_floor 2nd cycle — 4.7% margin wet-climate). P_close 11th cycle: 3 positives, 1 failing, 1 n/a. New signal type in corpus: marine_heatwave. No Wodehouse violations (8th consecutive clean). `gh` CLI absent (31st consecutive skip).
>
> **Jun 28: 5 fresh drafts (0% A-rate).** 2 Jun-27 carry-overs not re-graded ([1] fire B+, [2] Amsterdam C+). [3] Taiz dust_event C+ (P_dust 4th cycle, no WHO anchor; P_close mechanism-only fail). [4] Mediterranean SST B+ (P_close borderline positive "nowhere fast to go"). [5] Astana precip B+ (51.1/3.9 mm implicit 13×, steppe closer; P9 7th cycle). [6] Beaver Dams all_time_high B+ (P_compound new — archive+margin double-qualifier; P_close implied fail). [7] Casper monthly_low B (P_compound 2nd obs; P_close implied fail). P_close 10th cycle; 3 failing, 1 borderline positive, 1 n/a. New proposal P_compound. `gh` CLI absent (30th consecutive skip).
>
> **Jun 26: 3 fresh drafts (0% A-rate).** All precipitation_extreme. Anchorage B (183.8 mm/3d,
> 22.5% margin, orographic stall mechanism, P_close mechanism-only failing). Amsterdam C+ (157.1
> mm, 4.73% margin, canal-capacity incongruity, P_close implied-consequence failing). Aktobe C+
> (150.8 mm, 0.53% margin, steppe-aridity + half-year ratio, P_close borderline). **Infrastructure
> alert:** all 3 cite "previous 3-day record of 150.0 mm" — detection threshold used as prior
> record (`previous_record_year: null`); operator must verify authentic station records before
> publishing as "record-breaking." P9 6th cycle: all 3 use opener template + restate-math. P_close
> 9th cycle: 2 failing + 1 borderline. `gh` CLI absent (29th consecutive skip).
>
> **Jun 25: 5 fresh drafts (0% A-rate).** P_close 8th cycle: 3 failing (Taiz dust_event ×2 + Michigan monthly_low), 2 positive (Siberia fire "burns deep" + Barrow "nearly twice that total"). P_dust 3rd cycle: both Taiz dust_event drafts lack WHO anchor; all 4 dust_event corpus drafts template-converged. P9 5th precipitation_extreme (Barrow, same opener template + restate-math). First companion-fire peer comparison in fire corpus. "Roughly"/"nearly" hedges cost Barrow A-; date-baking ("today"/"same day") costs Siberia A-. `gh` CLI absent (28th consecutive skip).
>
> **Jun 24: 2 fresh drafts (0% A-rate).** Randolph UT monthly_high (B+): ecosystem specificity "normally blunts" = P_close 7th cycle failing (implied-consequence form). Al Aḥmadī Kuwait air_quality_hazard (B): 10.1× WHO ratio stated (P_dust POSITIVE), closes on system resolution "by evening" = P_close 7th cycle failing (resolution-close subtype). First air_quality_hazard in corpus. Draft [2] "June 24" date-baked — stale by Jun 26T14:50. Mediterranean SST `draft_20260622_171200_17` crosses 48h at ~Jun 24T17:12 UTC — operator must post/reject within ~2h of this run. `gh` CLI absent (27th consecutive skip).
>
> **Jun 23: 3 fresh drafts (33% A-rate).** Cope Rch TX all_time_high (A-): "push extremes fast" = declarative-consequence, P_close positive evidence. Columbus GA all_time_high (B): 1°F margin, dual-mechanism. Mediterranean SST regional_sst_anomaly (B): comparative-implied close + unexplained NOAA 2.5°C threshold (A3 filed). P_close 6th cycle: Columbus + Mediterranean = failing; Cope Rch = positive. `gh` CLI absent (26th consecutive staleness skip). Mediterranean SST "today" anchor → staleness at Jun 24T17:12Z.
>
> **Jun 22: 0 pending; 1 retroactive grade.** Barrow 7-day precip (draft_20260618_154318_15, created Jun 18T15:43Z, flagged ungraded in Jun 19/21) graded A-. "Has nowhere to go" = first precipitation_extreme declarative-consequence close — P_close positive evidence (validates the fix, not a failing observation). Restate-math confirmed: P9 now 3 cycles (all 3 precipitation_extreme corpus drafts). Queue empty 4th consecutive day. `gh` CLI absent (25th consecutive staleness skip).
>
> **Jun 21: 0 fresh drafts; queue empty.** No new drafts since Jun 18T15:43Z (~2.5d gap). P_new archived (2nd time): 3 consecutive fresh-draft cycles without cold-record (Jun 15/17/18) meets the 3+ runbook threshold. No new evidence for P_close/P9/P_dust/P5. `gh` CLI absent (24th consecutive staleness skip).
>
> **Jun 19: 0 fresh drafts; queue empty.** All 3 Jun 18 precipitation_extreme drafts operator-rejected (Barrow daily B+, Amsterdam B, Barrow 7-day [ungraded, created Jun 18T15:43Z]). First operator rejection of a B+ graded draft. No proposal evidence updates this cycle.
>
> **Jun 18: 2 fresh drafts (both precipitation_extreme, both B-range).** P_close 5th cycle confirmed (Barrow "any of it" + Amsterdam "stack up faster than they drain" both implied-consequence closes). New proposal P9 added (precipitation_extreme opener template convergence + restate-math). No dust/coral/cold-record drafts this cycle. The *source-health* sentinel (0.9.12.0+, every 4h) is a separate system.

**The agent does NOT implement code changes.** It accumulates evidence, sharpens proposals, and reorders priorities. The human operator decides what to actually ship and when.

> **Structural update (2026-06-16 eng-review).** This doc tracks voice quality
> toward the `>50%`-A-rate resumption bar. The 2026-06-16 `/plan-eng-review` found
> that bar is *structurally* unreachable as wired: it is graded by the
> daily-plan routine (dead since 2026-05-26), posting is paused until it clears
> (peak ever 21%), and A-grade drafts go stale in the queue before they could lift
> it. The **Throughput Initiative** addresses the structural causes directly —
> **Phase B** decouples the ship gate (per-draft critic-PASS + freshness instead of
> the dead cycle-level grader) and **Phase A** adds the missing per-stage kill-rate
> / critic-pass-rate instrumentation so "is voice the bottleneck or is the
> architecture?" becomes measurable rather than assumed. See
> [/Users/andrewpuschel/Documents/Claude/theheat/docs/plans/2026-06-16-throughput-initiative-EXECUTION.md](/Users/andrewpuschel/Documents/Claude/theheat/docs/plans/2026-06-16-throughput-initiative-EXECUTION.md).
> The voice proposals below remain valid; they raise the A-rate at the source.

## Current state

| | |
|---|---|
| Bot commit | `0.9.81.0`+ per BRIEFING.md 2026-06-28 (reganom recency window + honesty-gating, PR #347; world-half eval-gating fix, PR #345; reganom writer-voice upgrade, PR #349. Prior: 0.9.67.0, R-02 NOAA HMS independent fire witness; 30-item audit backlog complete [S-01..S-35]; source-redundancy lane R-00..R-09; bot active since 2026-06-01) |
| Voice engine version | **two-bot + Attenborough/Economist voice + all-sources triage + evidence contract + diversity gate + automation dashboard** (Sonnet 4.6 writer prompt-cached + Gemini 2.5 Flash fact-checker [skips unknown kinds] + Gemini 2.5 Pro critic [assesses relative to available data]; all 23 sources on triage path via PR #150; evidence contract gates writer via 0.9.0.0; pending-type cap default 3 + per-type TTL sweep [fast 7d, coral/DHW 21d] via 0.9.6.0/0.9.16.0; `THEHEAT_TRIAGE_ENABLED=1` in CI; `THEHEAT_WRITER_SAMPLES=1` + `THEHEAT_CRITIC_REVISE_ENABLED=0` since 2026-07-14 (economics P0 paired flip; was 2/1 from 2026-06-13); reganom (`reanalysis_anomaly`) enabled `manual_only` since 2026-06-27 with 2-day recency + honesty-gating [PR #347]; routine beacon writes the `ROUTINE_BEACON` repo variable via `gh variable set` each cycle) |
| Last cycle A-rate | **N/A (0 fresh, Jan 2; 1 carry-over; three writer attempts on one US rain cell for 31 Dec, all killed at the local fact check, not graded).** Prior: N/A (0 fresh, Jan 1; 1 carry-over; four writer attempts on two adjacent US rain cells for 30 Dec, all killed, not graded). Prior: N/A (0 fresh, Dec 31; 1 carry-over; no writer attempt in four runs). Prior: N/A (0 fresh, Dec 30; 1 carry-over; no writer attempt in three runs). Prior: N/A (0 fresh, Dec 29; 1 carry-over; three writer attempts on one Bolivia rain cell for 27 Dec, all killed, not graded). Prior: N/A (0 fresh, Dec 28; 1 carry-over; five writer attempts on two adjacent Argentina rain cells for 26 Dec, all killed, not graded). Prior: N/A (0 fresh, Dec 27; 1 carry-over; three writer attempts on the Dec 26 Argentina rain cell, all killed, not graded). Prior: N/A (0 fresh, Dec 26; 1 carry-over; one writer attempt on a new Argentina rain cell, killed, not graded). Prior: N/A (0 fresh, Dec 25; 1 carry-over; five writer attempts on one Mozambique rain cell, all killed, not graded). Prior: N/A (0 fresh, Dec 24; 1 carry-over; six writer attempts on one Argentina rain cell, all killed, not graded). Prior: N/A (0 fresh, Dec 23; 1 carry-over; no writer text in six runs). Prior: N/A (0 fresh, Dec 22; 1 carry-over; no writer text in six runs). Prior: N/A (0 fresh, Dec 21; 1 carry-over; one coastal text auto-posted, not graded). Prior: N/A (0 fresh, Dec 20; 1 carry-over; no writer text in six runs). Prior: N/A (0 fresh, Dec 19; one coastal text auto-posted, not graded). Prior: N/A (0 fresh, Dec 18). Prior: N/A (0 fresh, Dec 17). Prior: N/A (0 fresh, Dec 16). Prior: N/A (0 fresh, Dec 15). Prior: N/A (0 fresh, Dec 14). Prior: N/A (0 fresh, Dec 13). Prior: N/A (0 fresh, Dec 12). Prior measured: **0% (0/2, Dec 11; Tuen Mun and Bolivia satellite_precipitation_report, both B-).** Prior: 0% (0/1, Dec 10; Macau satellite_precipitation_report B-). Prior: N/A (0 fresh, Dec 9). Prior: N/A (0 fresh, Dec 8). Prior: N/A (0 fresh, Dec 7). Prior: N/A (0 fresh, Dec 6). Prior: N/A (0 fresh, Dec 5). Prior: N/A (0 fresh, Dec 4). Prior measured: **0% (0/1, Dec 3; Yakutsk/Newman observed_metar_contrast B).** Prior: N/A (0 fresh, Dec 2). Prior: N/A (0 fresh, Nov 30). Prior measured: **0% (0/1, Nov 28; The Battery coastal_observed_report C+).** Prior: 0% (0/1, Nov 26; Charleston coastal_observed_report C+). Prior: N/A (0 fresh, Nov 24). Prior: N/A (0 fresh, Nov 22–23). Prior: **0% (0/1, Nov 21; Tete/Magadan observed_metar_contrast B).** Prior: 0% (0/1, Nov 20; Shepherd Bay/Tete observed_metar_contrast B). Prior: 0% (0/1, Nov 19; Nouakchott/Yakutsk observed_metar_contrast B). Prior: 0% (0/1, Nov 18; Sarh/Yakutsk observed_metar_contrast B). Prior: 0% (0/1, Nov 17; Saint Louis/Yakutsk observed_metar_contrast B). Prior: N/A (0 fresh, Nov 10–16). Prior measured: **0% (0/1, Nov 9; Shymkent hot10 B).** Prior: 0% (0/1, Nov 6; Riyadh dust B-). Prior: 0% (0/1, Nov 4; hot10 B). Prior: 0% (0/4, Oct 31). Prior: 0% (0/15, Oct 28). Prior measured: **— (0 fresh drafts, Jul 6).** Most recent measured: **20% (1/5 fresh, Jul 5)** — eastern Siberia fire A- (4th confirmation of the permafrost-carbon fire mechanic), 1 B+, 1 B, 1 B-, 1 C+. Prior: 20% (2/10, Jul 4); 33% (1/3, Jul 3); 0% (0/3, Jul 2); 0% (0/4, Jul 1); 22% (2/9 non-stale, Jun 30); 80% Jun 29 [BAR CLEARED]. |
| Resumption bar | majority A (>50%) sustained — **cleared Jun 29 (80%, n=5); Jun 30 returned 22%; Jul 1 0% (n=4); Jul 2 0% (n=3); Jul 3 33% (n=3); Jul 4 20% (n=10); Jul 5 20% (n=5); Jul 6 no fresh drafts to measure**. |
| Gap | **Not measured Jan 2 (0 fresh).** Not measured Jan 1 (0 fresh). Not measured Dec 31 (0 fresh). Not measured Dec 30 (0 fresh). Not measured Dec 29 (0 fresh). Not measured Dec 28 (0 fresh). Not measured Dec 27 (0 fresh). Not measured Dec 26 (0 fresh). Not measured Dec 25 (0 fresh). Not measured Dec 24 (0 fresh). Not measured Dec 23 (0 fresh). Not measured Dec 22 (0 fresh). Not measured Dec 21 (0 fresh). Not measured Dec 20 (0 fresh). Not measured Dec 19 (0 fresh). Not measured Dec 18 (0 fresh). Not measured Dec 17 (0 fresh). Not measured Dec 16 (0 fresh). Not measured Dec 15 (0 fresh). Not measured Dec 14 (0 fresh). Not measured Dec 13 (0 fresh). Not measured Dec 12 (0 fresh). Prior measured: **50 pp below bar (Dec 11, 0%, n=2).** Prior: 50 pp below bar (Dec 10, 0%, n=1). Not measured Dec 4–9 (0 fresh). Prior measured: **50 pp below bar (Dec 3, 0%, n=1).** Not measured Dec 2 or Nov 30 (0 fresh). Prior measured: **50 pp below bar (Nov 28, 0%, n=1).** Prior: 50 pp (Nov 26, 0%, n=1). Not measured Nov 22–24 (0 fresh). Prior measured: **50 pp below bar (Nov 21, 0%, n=1). Prior: Nov 20, 0%, n=1; Nov 19, 0%, n=1; Nov 18, 0%, n=1; Nov 17, 0%, n=1; Nov 9, 0%, n=1; no fresh drafts Nov 10–16; Nov 6, 0%, n=1; Nov 4, 0%, n=1; Oct 31, 0%, n=4; Oct 28 also 0%, n=15).** Prior: **30 pp below bar** (50% − 20%, most recent measured cycle Jul 5, n=5). No fresh measurement Jul 6. Seven cycles since the Jun 29 peak have ranged 0–33% depending on signal mix. P_tier and P_close remain the two most active-capping levers, both unchanged since Jul 5 (no fresh evidence Jul 6). |
| Posting | paused; operator decision pending — Jun 29 cleared bar (80%), Jun 30–Jul 5 all below, Jul 6 no fresh drafts. **Queue unchanged at 15 pending as of Jul 6** (exact match to Jul 5's graded batch) — zero new drafts entered between the Jul 5 and Jul 6 pulls. |
| Coverage | **638 cities × 180 countries** (was 613 × 179; +25 via PR #81) |
| Queue status | **Jan 2: 1 pending — Bolivia satellite_precipitation_report (B-, ~540.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 21st cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 23rd cycle; still pending fifteen and a half days past the 7-day TTL). Gist API 403. Three runs with an alerts pass, three writer attempts, all on one US rain cell at (37.05, -118.35) for 31 Dec (189.6 mm, 81 against 72), all killed at the local fact check `rainfall_country_required` ("the US" where the check wants "United States"; second cycle, 6 of 7 texts). Neighbouring cell held at `triage_cap` every run; no rotation or deferral after a local fact-check kill, `writer_negative_cache` empty. Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~297.5h). Main unchanged at #972 (0.9.109.245). Held `type_has_no_automatic_arming_route` (floors): 146 `coral_bleaching` rows (73–88 against 72), 111 cold `absolute_extreme` rows (83–91 against 78), six coastal rows (Los Angeles ×3, San Francisco ×2, Anchorage), Guayaquil `precipitation_extreme` ×3, five FIRMS rows. Great Falls Climate record held `autoship_source_stale`. All three runs `partial_failure`: `ocean_sst` has failed every run of 2027 (`schema drift: missing required field(s): 2027`, six runs). PDO served last-good (2026-07-01). GHCN `degraded` in all three. State gist 9.82 MB.** Prior: Jan 1: 1 pending — Bolivia satellite_precipitation_report (B-, ~516.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 20th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 22nd cycle; still pending fourteen and a half days past the 7-day TTL). Gist API 403. Six alert runs, four writer attempts, all on one Sierra Nevada storm for 30 Dec (two adjacent US rain cells, 168.6 and 172.5 mm, 81 against 72). Three killed at the local fact check `rainfall_country_required` ("the US" where the check wants "United States"), one at the critic `weak_signal`. `writer_negative_cache` empty, #963 deferral untested. Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~273.5h). Main unchanged at #972 (0.9.109.245). Held `type_has_no_automatic_arming_route` (floors): 362 cold `absolute_extreme` rows (83–91 against 78), 144 `coral_bleaching` rows (48 regions ×3 runs, 73–88 against 72), six coastal rows (Seattle ×5, Anchorage), 19 FIRMS rows. Hickerson Park record held `autoship_source_stale`; METAR pair and gusts held on reader context every run. Four of six runs `partial_failure`: `gpm_imerg` 503s once; `ocean_sst` failed in all three Jan 1 runs (`schema drift: missing required field(s): 2027`). PDO served last-good (2026-07-01). GHCN `degraded` in all six. State gist 9.77 MB. Prior: Dec 31: 1 pending — Bolivia satellite_precipitation_report (B-, ~492.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 19th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 21st cycle; still pending thirteen and a half days past the 7-day TTL). Gist API 403. Four alert runs, no writer attempt in any (second cycle with no text). The 29 Dec IMERG frame was served each run and promoted no cell; `writer_negative_cache` empty, #963 deferral untested. `automatic_selection`: 0 potential types, 4/4/3/2 held. Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~249.5h). Main unchanged at #972 (0.9.109.245). Held `type_has_no_automatic_arming_route` (floors): 352 cold `absolute_extreme` rows (83–91 against 78), six coastal rows (Seattle ×4, San Francisco ×2), seven FIRMS rows (near Kigali 82 against 64). Funnel: `automatic_policy` 590, `score_gate` 28, `bundle_retention` 5. Three records held `autoship_source_stale`; Central Brazil reganom stopped at `missing_provenance`; METAR pair held `awc_contrast_reader_context_unavailable` every run. All four runs `success`; GHCN `degraded` in all four. State gist 9.63 MB. Prior: Dec 30: 1 pending — Bolivia satellite_precipitation_report (B-, ~468.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 18th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 20th cycle; still pending twelve and a half days past the 7-day TTL). Gist API 403. Three alert runs, no writer attempt in any (first cycle with no text since Dec 23). The 28 Dec IMERG frame was served each run and promoted no cell; `writer_negative_cache` empty, #963 deferral untested. `automatic_selection`: 0 potential types, 6/6/5 held. Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~225.5h). Main: #972 (0.9.109.245). Held `type_has_no_automatic_arming_route` (floors): 261 cold `absolute_extreme` rows (83–89 against 78), four coastal rows (Seattle ×3, San Francisco), 13 FIRMS rows. Funnel: `automatic_policy` 464, `score_gate` 20, `bundle_retention` 12. Gann Valley calendar high held `autoship_source_stale`; no over-gate `anomaly` row. All three runs `success`; GHCN `degraded` in two. State gist 9.54 MB.** Prior: Dec 29: 1 pending — Bolivia satellite_precipitation_report (B-, ~444.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 17th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 19th cycle; still pending eleven and a half days past the 7-day TTL). Gist API 403. Four alert runs, three writer attempts, all on one new Bolivia rain cell at (-17.85, -64.55) for 27 Dec (195.2 mm, 81 against 72), unchanged text and bundle, critic `missing_qualifier` ×3. #963's deferral did not fire: the cache entry changed `epoch` between the first and second kill (0.9.109.242 → 0.9.109.244), counts 1, 1, 2. No attempt at Dec 29 12:21Z (27 Dec frame expired, `rainfall_completed_window_expired`). Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~201.5h). Main: #969, #970, #971 (0.9.109.244). Critic alias `gemini-2.5-pro` resolves to `gemini-3.8-flash` on every logged call. Held `type_has_no_automatic_arming_route`: 330 cold `absolute_extreme` rows (83–91 against 78), Arctic `sea_ice_record` (83 against 60), eight coastal rows, 13 FIRMS rows. Three `absolute_extreme` rows lost to `bundle_capture_too_large`; no over-gate `anomaly` row. 15 NWS alerts `editorial_forecast_excluded`. GHCN `degraded` and `partial_failure` in all four runs. State gist 9.47 MB. Prior: Dec 28: 1 pending — Bolivia satellite_precipitation_report (B-, ~420.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 16th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 18th cycle; still pending ten and a half days past the 7-day TTL). Gist API 403. Six alert runs, five writer attempts, all on one Argentina storm for 26 Dec: four on the cell at (-29.05, -63.85) (154.8 mm, 81 against 72), unchanged text and bundle, critic `unnecessary_prose` ×2 then `missing_qualifier` ×2; #963's deferral then held it at `negative_cache` (Dec 28 06:09Z, first firing) and the slot went to the neighbouring cell at (-29.15, -64.05) (161.5 mm), killed `missing_qualifier`. No attempt at Dec 28 11:57Z (no grid-cell rows in the rainfall nomination). Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~177.5h). No commits on main since #963 (0.9.109.241). Held `type_has_no_automatic_arming_route`: 221 cold `absolute_extreme` rows in the three Dec 28 runs (83–91 against 78), Salta 3-day rain (73 against 70), Arctic `sea_ice_record` (83–87 against 60), Seattle and Battery coastal rows, 17 FIRMS rows. Lost to `bundle_capture_too_large` after clearing the score gate: 37 `anomaly` rows (74–80 against 74; 11 on Dec 27). Two records and a record low held `autoship_source_stale`; 38 CAMS dust and 7 PM2.5 rows `editorial_forecast_excluded`. GHCN `degraded` and `partial_failure` in all six runs. State gist 9.42 MB.** Prior: Dec 27: 1 pending — Bolivia satellite_precipitation_report (B-, ~396.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 15th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 17th cycle; still pending nine and a half days past the 7-day TTL). Gist API 403. Four alert runs, three writer attempts (Dec 26 17:40Z, 23:37Z; Dec 27 05:32Z), all on the Dec 26 Argentina rain cell at (-26.05, -65.45) for 25 Dec (186 mm, 81 against 72), unchanged bundle: critic `missing_qualifier` ×1 and `unnecessary_prose` ×2 on one text hash, the #963 rewrite of the adjacent-cells sentence. No attempt at Dec 27 13:42Z (IMERG promoted nothing). Two more Argentina cells held at `triage_cap`. Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~153.5h). One commit on main (#963, 0.9.109.241). Lost to `bundle_capture_too_large` after clearing the score gate: 11 `anomaly` rows (74–80 against 74), down from 49. Held with no arming route: Seattle coastal row (62 against 60), four Australia FIRMS rows; Verdi record low `autoship_source_stale`; 27 CAMS dust/PM2.5 rows `editorial_forecast_excluded`. GHCN `degraded` all four runs; `ocean_sst_anomaly` on fallback two of four; two of four runs `partial_failure`. State gist 9.28 MB. Prior: **Dec 26: 1 pending — Bolivia satellite_precipitation_report (B-, ~372.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 14th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 16th cycle; still pending eight and a half days past the 7-day TTL). Gist API 403. Six alert runs, one writer attempt (Dec 26 14:52Z): a new Argentina rain cell at (-26.05, -65.45) for 25 Dec (186 mm, 81 against 72), critic `missing_qualifier`. Two more Argentina cells for the same day held at `triage_cap`. Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~129.5h). No commits on main since #960 (0.9.109.240). Lost to `bundle_capture_too_large` after clearing the score gate: 27 `anomaly` rows (74–80 against 74) and 22 cold `absolute_extreme` rows (83–88 against 78), up from 6 on Dec 25. Four records and two record lows held `autoship_source_stale`; FIRMS rows (Australia, Central African Rep., Brazil) with no arming route. No coastal, reganom, CAMS or METAR row. GHCN `degraded` all six runs; `ocean_sst_anomaly` on fallback five of six; no `partial_failure` run.** Prior: **Dec 25: 1 pending — Bolivia satellite_precipitation_report (B-, ~348.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 13th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 15th cycle; still pending seven and a half days past the 7-day TTL). Gist API 403. Six alert runs, five writer attempts, all on the Mozambique rain cell at (-23.55, 33.45) for 23 Dec (174.6 mm, 81 against 72): critic `weak_signal` ×4 and `missing_qualifier` ×1 on one text hash and one bundle hash. Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~105.5h). One commit on main (#960, 0.9.109.240). Held with no arming route: coastal rows at four gauges (62–67 against 60), Podgorica multi-day rain, FIRMS rows; five records (`autoship_source_stale`); Central Brazil reganom (80 against 76) stopped at the evidence contract; six `anomaly` rows over the gate lost to `bundle_capture_too_large`; 18 CAMS dust/PM2.5 rows (`editorial_forecast_excluded`). GHCN `degraded` all six runs; `ocean_sst_anomaly` on fallback five of six; one of six runs `partial_failure`.** Prior: **Dec 24: 1 pending — Bolivia satellite_precipitation_report (B-, ~324.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 12th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 14th cycle; still pending six and a half days past the 7-day TTL). Gist API 403. Six alert runs, six writer attempts, all on the Argentina rain cell at (-30.75, -61.25) for 22 Dec (227.6 mm, 81 against 72): critic `missing_qualifier` ×5 on one text hash, safety unavailable ×1. Nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~81.5h). Two more Argentina cells held at `triage_cap` every run. No commits on main since #959 (0.9.109.239). Held with no arming route: coastal rows at four gauges (62–66 against 60), Podgorica 3-day rain, cyclone Zita, FIRMS rows, 7–8 cold `absolute_extreme` rows in three runs; three records (`autoship_source_stale`); NWS alerts and 22 CAMS dust/PM2.5 rows (`editorial_forecast_excluded`). `ocean_sst_anomaly` on fallback five runs, failed once; GHCN `degraded` in the three Dec 24 runs; one of six runs `partial_failure`.** Prior: **Dec 23: 1 pending — Bolivia satellite_precipitation_report (B-, ~300.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 11th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 13th cycle; still pending five and a half days past the 7-day TTL). Gist API 403. Six alert runs, zero writer attempts, nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~58h). Nine commits on main (0.9.109.231–.239, #951–#959), new story types and source repairs, none drafted. First coastal candidate since #944 (Panama City, FL, 63 against 60) stopped before the writer on `type_has_no_automatic_arming_route`: no pending coastal text. Held: 7–49 cold `absolute_extreme` rows a run (83–91 against 78), Podgorica 3-day rain, cyclone Zita, FIRMS rows (all no arming route); Kenora record (`autoship_source_stale`); Stony Rapids anomaly (`bundle_capture_too_large`); NWS alerts (`editorial_forecast_excluded`). No rain text (IMERG served five runs, no cell report promoted); `ocean_sst_anomaly` on fallback five runs; `coral_dhw` failed twice; two of six runs `partial_failure`.** Prior: **Dec 22: 1 pending — Bolivia satellite_precipitation_report (B-, ~276.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 10th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 12th cycle; still pending four and a half days past the 7-day TTL). Gist API 403. Six alert runs, zero writer attempts, nothing drafted or posted; last post Seattle (Dec 21 05:28Z, ~33.5h). Five releases (0.9.109.224–.230): #944 holds tide-gauge residuals for manual review (next coastal text will be pending, not auto-posted; not exercised); #945, #946, #949, #950 add snowfall, NOAA record and flood story types, none drafted. Held: 42–93 cold `absolute_extreme` rows a run, Colorado SNOTEL, 83–91 against 78 (`type_has_no_automatic_arming_route`); Eden record low (`autoship_source_stale`); FIRMS rows near Juba and at 39.9S, 147.9E (no arming route); Arctic `sea_ice_record` (`missing_provenance`); NWS alerts (`editorial_forecast_excluded`). No rain text (IMERG served four runs, nothing promoted; HTTP 503 and HTTP 401 once each); `ocean_sst_anomaly` 0/13 in the last two runs; four of six runs `partial_failure`. No coastal candidate.** Prior: **Dec 21: 1 pending — Bolivia satellite_precipitation_report (B-, ~252.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 9th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 11th cycle; still pending three and a half days past the 7-day TTL). Gist API 403. Four alert runs, one writer attempt: Seattle coastal ("about 2 ft above the predicted tide at 05:18 UTC, 21 Dec"; 0.523 m, 62 against 60), drafted Dec 21 05:27Z and auto-posted 92s later, ending a ~51.5h gap; never pending at a pull, not graded. Same sentence the critic killed twice from Anchorage on Dec 18. No release (0.9.109.222); #927, #932, #936, #939 and #941 not exercised. Held: 92–95 cold `absolute_extreme` rows a run for 17–19 Dec, Colorado SNOTEL, 83–91 against 78 (`type_has_no_automatic_arming_route`); a FIRMS row a run near Kigali (no arming route); NWS alerts (`editorial_forecast_excluded`); a METAR pair and gusts every run (`awc_contrast_reader_context_unavailable`), eleventh day. No rain text (IMERG served four runs, nothing promoted); `ocean_sst_anomaly` failed 0/13 in all four runs (`partial_failure` ×4). No gist write in the ~8h before the pull.** Prior: **Dec 20: 1 pending — Bolivia satellite_precipitation_report (B-, ~228.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 8th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 10th cycle; still pending two and a half days past the 7-day TTL). Gist API 403. Six alert runs, zero writer attempts, nothing drafted or posted; last post Virginia Key (Dec 19 01:48Z, ~37h). No release (0.9.109.222); #927, #932, #936, #939 and #941 not exercised. Held: 96 cold `absolute_extreme` stations for 16–18 Dec, mostly Colorado SNOTEL, 83–91 against 78 (`type_has_no_automatic_arming_route`, 90–95 rows a run from Dec 20 04:49Z as GHCN went from 20 to 5,281 observations a run, still `degraded`); three warm-anomaly rows (`bundle_capture_too_large`); Boston/Norton calendar high (`autoship_source_stale`); M5.8 quake under the score gate; a METAR pair every run and a gust in four (`awc_contrast_reader_context_unavailable`). No rain text (IMERG served five runs, nothing promoted, then HTTP 503 ×3); `ocean_sst_anomaly` failed 0/13 twice (`partial_failure` ×2). No coastal or cyclone candidate.** Prior: **Dec 19: 1 pending — Bolivia satellite_precipitation_report (B-, ~204.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 7th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 9th cycle; still pending past the 7-day TTL, nine alert runs on). Gist API 403. First post since Dec 10: Virginia Key coastal ("about 3 ft above the predicted tide at 01:36 UTC, 19 Dec"; 0.902 m, 67 against 60), drafted Dec 19 01:47Z and auto-posted 86s later, ending a ~209.5h gap; never pending at a pull, not graded. Six alert runs, two writer attempts; the other was Anchorage a second time on one event id ("about 2 ft… at 17:30 UTC, 18 Dec", critic `weak_signal`, 64 against 60). No rain text (IMERG served all six runs, nothing promoted). Main moved to 0.9.109.222 (#941, Astor flood crossings), not exercised; #927 and the rain-context changes (#932, #936, #939) still not exercised. Held: 27 Maine/New Brunswick/Quebec warm-anomaly rows and 4 SNOTEL cold rows (`bundle_capture_too_large`), Bethel and Topsfield monthly highs and an Eden record low (`autoship_source_stale`), M7.1 east of Hokkaido (`type_has_no_automatic_arming_route`, five runs), a METAR pair every run (`awc_contrast_reader_context_unavailable`); FIRMS HTTP 404 ×2; GHCN `degraded` at 10–20 observations a run. No cyclone candidate.** Prior: **Dec 18: 1 pending — Bolivia satellite_precipitation_report (B-, ~180.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 6th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 8th cycle; still pending past the 7-day TTL expected ~Dec 18 02:35Z, three alert runs later). Gist API 403. Nothing drafted or posted since the Dec 17 pull; six alert runs, one writer attempt (Anchorage coastal, "about 2 ft above the predicted tide", critic `weak_signal`, 62 against 60); no rain text (IMERG fetch failed four runs in a row, HTTP 503 ×3, `partial_failure`; served by the grid route in the last two, nothing promoted); last post Shepherd Bay (Dec 10 08:19Z, ~199h). Main moved 0.9.109.207 to .221 (#927–#940); #927 and the rain-context changes (#932, #936, #939) not exercised. Held: 29 Maine/Maritimes warm-anomaly rows (`bundle_capture_too_large`), Bethel and Topsfield monthly highs and four Wisconsin daily highs (`autoship_source_stale`), M7.1 east of Hokkaido (`type_has_no_automatic_arming_route`), METAR pairs and gusts (`awc_contrast_reader_context_unavailable`); GHCN `degraded` at 8–20 observations a run. No cyclone candidate.** Prior: **Dec 17: 1 pending — Bolivia satellite_precipitation_report (B-, ~156.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 5th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 7th cycle; bot TTL ~Dec 18 02:35Z, before the next cycle). Gist API 403. Nothing drafted or posted since the Dec 16 pull; six alert runs, four writer attempts, all one Bolivia rain cell (-17.25, -65.15; 15 Dec, 195.2 mm; the same cell as the pending draft), all killed at the critic (81 against 72; `missing_qualifier` once, `weak_signal` ×3), the #923 reference sentence verbatim with identical text and bundle hashes; first run had no attempt (IMERG fetch failed again, HTTP 503 ×3, `partial_failure`), last run had no cell offered; last post Shepherd Bay (Dec 10 08:19Z, ~175h). #926 (0.9.109.206, INA river stages) live from Dec 17 15:01Z, not exercised; #925 not exercised. Held: 6 precipitation_extreme rows a run (Hong Kong 7-day ×5, Dar es Salaam 3-day) and 86–91 cold absolute_extreme rows a run, 5 a run after GHCN went `degraded` Dec 17 05:41Z (`type_has_no_automatic_arming_route`); 1–7 FIRMS fire rows a run; Deadman Hill record_low (`autoship_source_stale`). No METAR hold rows, no coastal or cyclone candidates.** Prior: **Dec 16: 1 pending — Bolivia satellite_precipitation_report (B-, ~132.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 4th cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 6th cycle; bot TTL ~Dec 18 02:35Z). Gist API 403. Nothing drafted or posted since the Dec 15 pull; five alert runs, four writer attempts, all one Brazil rain cell (-28.55, -53.95; 14 Dec, 178.2 mm), all killed at the critic (`weak_signal`, 81 against 72), the #923 reference sentence verbatim with identical text and bundle hashes; fifth run had no attempt (IMERG fetch failed, `partial_failure`); last post Shepherd Bay (Dec 10 08:19Z, ~151h). #925 (0.9.109.205) live from Dec 16 02:55Z, not exercised. Held: a second Brazil cell ×4 (`triage_cap`, `global_cap=1`); METAR pairs ×5 and gusts ×3 before the writer (`awc_*_reader_context_unavailable`); 6 precipitation_extreme rows a run (Pearl River estuary) and 84–96 cold absolute_extreme rows a run (`type_has_no_automatic_arming_route`); 8 then 1 FIRMS fire rows a run; Deadman Hill record_low (`autoship_source_stale`). No coastal or cyclone candidates.** Prior: **Dec 15: 1 pending — Bolivia satellite_precipitation_report (B-, ~108.5h, "9 Dec UTC", manual, STRICT STALENESS CANDIDATE 3rd cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 5th cycle; bot TTL ~Dec 18 02:35Z). Macau and Tuen Mun rejected by the bot Dec 14 23:25Z (`rainfall_source_window_elapsed`, #923, release 0.9.109.204). Gist API 403. Nothing drafted or posted since the Dec 14 pull; four alert runs, four writer attempts, all killed at the critic (`weak_signal`); last post Shepherd Bay (Dec 10 08:19Z, ~127h). Killed pre-pending with text: Panama City coastal (64 against 60) and one Peru rain cell ×3 (81 against 72), the #923 compact reference sentence returned verbatim each time. Held: Baltimore coastal ×2 (`triage_cap`, `global_cap=1`, behind Peru); METAR pairs ×4 and gusts ×2 before the writer (`awc_*_reader_context_unavailable`); 6 precipitation_extreme rows a run (Pearl River estuary) and 33–89 absolute_extreme rows a run (`type_has_no_automatic_arming_route`); 3–13 FIRMS fire rows a run; 20 dust/air-quality forecast rows (`editorial_forecast_excluded`). No cyclone candidates.** Prior: **Dec 14: 3 pending, unchanged since Dec 11, all satellite_precipitation_report B-, all manual, ALL THREE STRICT STALENESS CANDIDATES — Macau (~117h, "8 Dec UTC", 3rd cycle; bot TTL ~Dec 16 17:53Z), Tuen Mun (~91h, "9 Dec UTC", 2nd cycle), Bolivia (~84.5h, "9 Dec UTC", 2nd cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 4th cycle). Gist API 403, operator to reject. Nothing drafted or posted since the Dec 13 pull; three alert runs, two writer attempts; last post Shepherd Bay (Dec 10 08:19Z, ~103h). Killed pre-pending with text: Galveston coastal (critic `weak_signal`, 62 against 60) and Charleston coastal (fact-check, uncovered span "NOAA"), both leading with the tide difference. Held: Galveston and Panama City coastal (`triage_cap`, `global_cap=1`); 6 precipitation_extreme rows a run (Hong Kong/Macau 7-day totals) and 33 cold absolute_extreme rows a run (`type_has_no_automatic_arming_route`); 7 dust/air-quality forecast rows (`editorial_forecast_excluded`). No rain cell, METAR or cyclone candidates.** Prior: **Dec 13: 3 pending, unchanged since Dec 11, all satellite_precipitation_report B-, all manual, ALL THREE STRICT STALENESS CANDIDATES — Macau (~93h, "8 Dec UTC", 2nd cycle; bot TTL ~Dec 16 17:53Z), Tuen Mun (~67h, "9 Dec UTC", 1st cycle), Bolivia (~60.5h, "9 Dec UTC", 1st cycle; `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled 3rd cycle). Gist API 403, operator to reject. Nothing drafted, killed or posted since the Dec 12 pull; five alert runs, zero writer attempts; last post Shepherd Bay (Dec 10 08:19Z, ~79h). Held: Peru rain cell ×4 (`triage_cap`, `pending_type_cap=3`) then aged out, as Madagascar did; 12 precipitation_extreme rows a run (all Hong Kong/Macau multi-day totals) and 26–73 absolute_extreme rows a run (`type_has_no_automatic_arming_route`); anomaly `bundle_capture_too_large` ×3. No METAR, coastal or cyclone candidates.** Prior: **Dec 12: 3 pending, unchanged since Dec 11, all satellite_precipitation_report B-, all manual — Macau (~69h, STRICT STALENESS CANDIDATE 1st cycle, reports "8 Dec UTC"; gist API 403, operator to reject; bot 7d TTL ~Dec 16 17:53Z), Tuen Mun (~43h, crosses 48h Dec 12 20:01Z), Bolivia (~36.5h, `publish_outcome: unknown` from Dec 11 02:37Z, unreconciled; `twitter_metrics` clean again Dec 12 01:27Z). Nothing drafted or posted since the Dec 11 pull; last post Shepherd Bay (Dec 10 08:19Z, ~55h). Killed pre-pending with text: Boston coastal ×2 (critic `weak_signal`, 62 against 60), the first coastal texts since #906, both leading with the tide difference. Held: METAR pairs and gusts before the writer (`awc_contrast_reader_context_unavailable`, `awc_gust_reader_context_unavailable`; 5 nominations in 4 runs), Madagascar rain cell ×4 (`triage_cap`, `pending_type_cap=3`), Cyclone Bertrand 125 kt (`evidence_contract`, RFC-822 timestamp, 7th hold), 13 precipitation_extreme rows a run and 73–84 absolute_extreme rows a run (`type_has_no_automatic_arming_route`).** Prior: **Dec 11: 3 pending, all satellite_precipitation_report, all manual — Tuen Mun (B-, ~19h, held `automatic_text_over_200_scalars` at 205 scalars), Bolivia (B-, ~12.5h; auto-send attempted Dec 11 02:37Z and failed, `publish_outcome: unknown`, no tweet_id, "reconcile before another attempt"; `twitter_metrics` 403 in the same run) + Macau carry-over (B-, ~45h, crosses 48h Dec 11 17:53Z; operator to approve or reject). Yakutsk/Newman rejected by bot `staleness_ttl_7d` Dec 10 20:01Z. Nothing posted since Shepherd Bay (Dec 10 08:19Z). Nothing killed with text. Held: METAR pairs and gusts before the writer (`awc_format_spacing`, `awc_contrast_reader_context_unavailable`, `awc_gust_reader_context_unavailable`; 6 nominations in 4 runs), a second Hong Kong rain cell (`triage_cap`, `pending_type_cap=3`), 8 precipitation_extreme rows incl. Hong Kong 3-day and 83 absolute_extreme rows (`type_has_no_automatic_arming_route`), 4 FIRMS fire rows. Release 0.9.109.199/200 reached main Dec 10–11 (#906, #908, #909).** Prior: **Dec 10: 2 pending — Macau satellite_precipitation_report (B-, ~21h, not stale; held `automatic_text_over_200_scalars` at 203 scalars, `approval_mode: manual`; crosses 48h Dec 11 17:53Z, operator to approve or reject) + Yakutsk/Newman carry-over (B, ~168h, STRICT STALENESS CANDIDATE 6th cycle; gist API 403; bot 7d TTL due ~Dec 10 15:05Z). Auto-posted since Dec 9 (ungraded): Yakutsk/Learmonth pair (Dec 10 03:03Z), Shepherd Bay gust (Dec 10 08:19Z, mph lead). Nothing killed with text. Held: Macau 3-day `precipitation_extreme` row ×4 runs and up to 95 absolute_extreme rows a run, 83–88 (`type_has_no_automatic_arming_route`), Kayes/Yakutsk pair and Shepherd Bay gust (`triage_cap`, behind Macau), Natchitoches anomaly (`bundle_capture_too_large`), Eden record (`autoship_source_stale`), Kaani cyclone forecast row (`editorial_forecast_excluded`).** Prior: **Dec 9: 1 pending — Yakutsk/Newman carry-over (B, ~144h, STRICT STALENESS CANDIDATE 5th cycle; `not_sent` after `awc_http_502`, `approval_mode: manual`; gist API 403, operator to reject; bot 7d TTL ~Dec 10 15:05Z). Auto-posted since Dec 8 (ungraded): Narssarssuaq gust (Dec 8 23:36Z). Killed pre-pending with text: 3 METAR pairs at fact-check (Teresina/Mirny, Mirny/Learmonth, Kayes/Mirny; checker said `passed: true`, its quoted spans carried `\u0000`/`\u0087`, `invalid_claim_span`). Held: 4 gust candidates (`evidence_contract`, `awc_gust_bundle_changed`), San Luis/Ulan-Ude pair (`triage_cap`), 9 anomaly rows over the gate (`bundle_capture_too_large`), up to 59 absolute_extreme rows a run, 83–88 (`type_has_no_automatic_arming_route`), Lafayette monthly record (`autoship_source_stale`), 34 dust/air-quality forecast rows (`editorial_forecast_excluded`).** Prior: **Dec 8: 1 pending — Yakutsk/Newman carry-over (B, ~120h, STRICT STALENESS CANDIDATE 4th cycle; `not_sent` after `awc_http_502`, `approval_mode: manual`; gist API 403, operator to reject; bot 7d TTL ~Dec 10). Auto-posted since Dec 7 (ungraded): Baltimore coastal (Dec 7 16:18Z), Vestmannaeyjar gust (Dec 7 21:51Z), Iqaluit gust (Dec 8 02:02Z). Killed pre-pending: Lethbridge gust with text (local precheck `awc_gust_scope_missing`). Held: Arctic sea-ice record low, score 86 (`evidence_contract`, `missing_provenance`, 3rd hold), Cyclone Bertrand cat 4, score 75 (`evidence_contract`, RFC-822 timestamp, 6th hold), 4 METAR pairs (`triage_cap`), 13 anomaly rows over the gate (`bundle_capture_too_large`), 32 absolute_extreme rows 83–86 (`type_has_no_automatic_arming_route`), Lumber Rvr Sp record (`autoship_source_stale`).** Prior: **Dec 7: 1 pending — Yakutsk/Newman carry-over (B, ~96h, STRICT STALENESS CANDIDATE 3rd cycle; `not_sent` after `awc_http_502`, `approval_mode: manual`; gist API 403, operator to reject; bot 7d TTL ~Dec 10). Nothing drafted or posted since Dec 6 13:22Z. Killed pre-pending: The Battery coastal ×2 with text (fact-check, uncovered span "NOAA" both times). Held: Arctic sea-ice record low, score 89 (`evidence_contract`, `missing_provenance`, ×2), Baltimore coastal (`triage_cap`), 12 anomaly rows over the gate (`bundle_capture_too_large`), absolute_extreme 86/85/83 (`type_has_no_automatic_arming_route`). No METAR pair promoted.** Prior: **Dec 6: 1 pending — Yakutsk/Newman carry-over (B, ~72h, STRICT STALENESS CANDIDATE 2nd cycle; `not_sent` after `awc_http_502`, `approval_mode: manual`; gist write 403, operator to reject; bot 7d TTL ~Dec 10). Auto-posted since Dec 5: Sarh/Mirny pair (Dec 6 13:22Z). Killed pre-pending: Brazil IMERG rain cell ×3 with text (critic `weak_signal`, fact-check ×2), a 4th kill without a surviving row. Held: 3 METAR pairs and 2 Peru rain cells (`triage_cap`), anomalies over the gate (`bundle_capture_too_large`), absolute_extreme 88/85/85 (`type_has_no_automatic_arming_route`), 20 forecast dust/AQ rows (`editorial_scope`).** Prior: **Dec 5: 1 pending — Yakutsk/Newman carry-over (B, ~48h, STRICT STALENESS CANDIDATE; `not_sent` after `awc_http_502`, `approval_mode: manual`; gist write 403, operator to reject; bot 7d TTL ~Dec 10). Auto-posted since Dec 4: Stanley gust (Dec 4 17:31Z). Nothing drafted since Dec 4 17:30Z; nothing killed with text. Held: Cyclone Bertrand rapid intensification ×3 more (`evidence_contract`, 5 total; absent from the Dec 5 run), Anchorage coastal (`triage_cap`), 2 cold absolute_extreme (scores 86/88, `type_has_no_automatic_arming_route`).** Prior: **Dec 4: 1 pending — Yakutsk/Newman carry-over (B, ~24h, not strict stale; `not_sent` after `awc_http_502`, now `approval_mode: manual`; crosses 48h before the next cycle, operator to reject). The Battery rejected by bot `staleness_ttl_7d` Dec 4 08:42Z. Auto-posted since Dec 3: Port Elizabeth gust (Dec 4 08:44Z), Mirny/Kalgoorlie pair (Dec 4 10:19Z). Killed pre-pending: Taloyoak/San Miguel pair (critic `weak_signal`). Held: Cyclone Bertrand rapid intensification ×2 (`evidence_contract`, `invalid_valid_time`).** Prior: **Dec 3: 2 pending — Yakutsk/Newman observed_metar_contrast (B, seconds old, `approval_mode: auto`, auto-approve armed for 15:06Z; expect it posted) + The Battery carry-over (C+, ~158.5h, STRICT STALENESS CANDIDATE 3rd cycle, held `automatic_text_over_200_scalars`; gist write 403; bot 7d TTL clears it ~Dec 4 00:35Z). Charleston rejected by bot `staleness_ttl_7d` Dec 3 13:52Z, `publish_outcome: unknown` unreconciled. Nothing posted since Dec 1 12:19Z. Killed pre-pending: Seattle coastal (fact_check, uncovered spans).** Prior: **Dec 2: 2 pending, both STRICT STALENESS CANDIDATES — Charleston (C+, ~153.5h, 3rd cycle, `publish_outcome: unknown`; operator to check the timeline, then reject) and The Battery (C+, ~134.5h, 2nd cycle, held `automatic_text_over_200_scalars`). Gist write 403; bot 7d TTL would clear them ~Dec 3 / ~Dec 4. Auto-posted since Nov 30: Teresina/Yakutsk pair (Nov 30 21:22Z, 3rd post of that pair), Îles de la Madeleine gust (Dec 1 12:19Z). Killed pre-pending: Los Angeles coastal (fact_check), Madagascar satellite rain ×2 (precheck). Nothing rejected.** Prior: **Nov 30: 2 pending, both STRICT STALENESS CANDIDATES — Charleston (C+, ~105.5h, `publish_outcome: unknown`; operator to check the timeline, then reject) and The Battery (C+, ~86.5h, held `automatic_text_over_200_scalars`). Gist write 403. Auto-posted since Nov 28: Limnos gust (Nov 29 13:17Z), SF coastal (Nov 29 22:41Z), Seattle coastal (Nov 30 08:09Z). Nothing rejected.** Prior: **Nov 28: 2 pending — The Battery coastal_observed_report (C+, ~38.5h, held `automatic_text_over_200_scalars`; crosses 48h before next cycle) + Charleston carry-over (C+, ~81.5h, STRICT STALENESS CANDIDATE; `publish_outcome: unknown`, no tweet_id — operator to reconcile, then reject; gist write 403). Nothing rejected since Nov 26. Auto-posted: Baltimore coastal (Nov 27 13:49Z), Magadan/Newman METAR pair (Nov 28 07:43Z), Sørvágur gust (Nov 28 13:22Z).** Prior: **Nov 26: 1 pending — Charleston coastal_observed_report (C+, ~10h, not stale; autoship `publish_outcome: unknown`, no tweet_id — operator to reconcile). Sarh/Yakutsk rejected by bot `staleness_ttl_7d`. Auto-posted since Nov 24: Teresina/Yakutsk (Nov 26 00:19Z; 5 METAR pairs posted) and Ushuaia gust (Nov 26 13:52Z; first gust post).** Prior: **Nov 24: 1 pending — Sarh/Yakutsk carry-over (B, ~144.5h, STRICT STALENESS CANDIDATE 5th cycle; gist write 403, operator to reject). Nothing drafted, posted or rejected since Nov 23; 3 METAR candidates killed pre-pending (Kayes/Yakutsk critic, 2 metar_gust). Posted 4/13.** Prior: **Nov 23: 1 pending — Sarh/Yakutsk carry-over (B, ~120.5h, STRICT STALENESS CANDIDATE 4th cycle; gist write 403, operator to reject). Tambacounda/Yakutsk auto-posted Nov 23 11:20Z (4/13); nothing rejected between pulls.** Prior: **Nov 22: 1 pending — Sarh/Yakutsk carry-over (B, ~96.5h, STRICT STALENESS CANDIDATE 3rd cycle; gist write 403, operator to reject). Tete/Magadan rejected `awc_source_window_elapsed`; Teresina/Yakutsk auto-posted Nov 21 19:18Z (3/12).** Prior: **Nov 21: 2 pending — Tete/Magadan observed_metar_contrast (B, ~2.5h, held `automatic_text_over_200_scalars`) + Sarh/Yakutsk carry-over (B, ~72h, STRICT STALENESS CANDIDATE 2nd cycle; gist write 403, operator to reject). Shepherd Bay/Tete rejected `awc_source_window_elapsed`; no new posts (2/11).** Prior: **Nov 20: 2 pending — Shepherd Bay/Tete observed_metar_contrast (B, ~1.5h, held `automatic_text_over_200_scalars`) + Sarh/Yakutsk carry-over (B, ~48.5h, STRICT STALENESS CANDIDATE; gist write 403, operator to reject). Nouakchott and San José/Yakutsk rejected `awc_source_window_elapsed`; Kununurra/Yakutsk auto-posted a 2nd time 07:10Z.** Prior: **Nov 19: 2 pending — Nouakchott/Yakutsk observed_metar_contrast (B, ~2h, held `automatic_text_over_200_scalars`) + Sarh/Yakutsk carry-over (B, ~24h, still `not_sent` after Nov 18 `awc_current_source_unavailable`). Neither stale. Kununurra/Yakutsk auto-posted 01:56Z — first METAR pair on the timeline.** Prior: **Nov 18: 1 pending — Sarh/Yakutsk observed_metar_contrast (B, <1h old, not stale; `armed_auto` but publish attempt `not_sent`: `awc_current_source_unavailable`). Saint Louis/Yakutsk rejected `awc_source_window_elapsed`.** Prior: **Nov 17: 1 pending — Saint Louis/Yakutsk observed_metar_contrast (B, ~2h old, not stale; held from auto-publish by `automatic_text_over_200_scalars`).** Older entry: **15 pending as of Jul 6 grading, unchanged from Jul 5** (10 carry-overs from Jul 4: 2 A- [Typhoon Bavi, Loxahatchee FL], 2 B+ [Island Pond VT, Antwerpen], 6 B [Barrow, Astana, Basrah, Al Başrah al Qadīmah, Rocky Mountains CO fire, Urumqi Jul 4 reading]; 5 from Jul 5: 1 A- eastern Siberia fire, 1 B+ Johannesburg air_quality_hazard, 1 B Doha absolute_extreme, 1 B- Urumqi Jul 5 reading, 1 C+ Phalodi dust_event). **2 of the 15 ([4] Basrah, [6] Al Başrah al Qadīmah) are now strict staleness bulk-reject candidates** (>48h old, forecast date July 4 elapsed) — flagged for operator, write unavailable this session. Bot at 0.9.81.0+ (no newer BRIEFING.md handoff confirmed this cycle); reganom enabled post-PR #347 with writer-voice upgrade (PR #349); `THEHEAT_WRITER_SAMPLES=2` + `THEHEAT_CRITIC_REVISE_ENABLED=1` live. |

## Active proposals

Jan 2: **P_event_sat** (33 cycles, last Jan 2; counted, weak, observational) > **P_close** (last Dec 11; not
counted, no graded draft, 22nd cycle) > ~~P_sat_rain~~ (5 cycles, last Jan 1; addressed by #923; not seen)
> **P_rain_region** (2 cycles, last Jan 2). **Order unchanged. Nothing archived, nothing added.** Three
writer attempts, all on one US rain cell for 31 Dec, all three killed at the local fact check on
`rainfall_country_required`: "the US" again. P_rain_region goes to two cycles and six killed texts; the
repeat on a different daily frame and a different cell rules out a one-off. It stays fourth on count, but it
is the only proposal whose failure is currently stopping every text the writer produces, and it is the
cheapest to ship. If the operator takes one thing from this list, take that. P_event_sat is counted: one
cell held the slot on all three runs with an unchanged bundle, and nothing rotates or defers after a local
fact-check kill. P_sat_rain was not seen: no coordinates and no product name on any of the three texts, so
the Jan 1 sighting stays single and the status stays addressed. P_close is not archived on absence: no
graded draft since Dec 11. The `ocean_sst` failure is pipeline, logged in the corpus and Queue status only.

Jan 1: **P_event_sat** (32 cycles, last Jan 1; counted, weak, observational) > **P_close** (last Dec 11; not
counted, no graded draft, 21st cycle) > ~~P_sat_rain~~ (5 cycles, last Jan 1; addressed by #923; seen in its
older form, weak) > **P_rain_region** (new; 1 cycle, last Jan 1). **Order of the first three unchanged.
Nothing archived. One added: P_rain_region.** The writer was called four times, all on one Sierra Nevada
storm for 30 Dec, and three of the four texts died at the local fact check on `rainfall_country_required`:
"the US" where the check wants "United States". That is a writer-wording failure with a deterministic
cause and no existing proposal covers it, so it is filed at the bottom. P_event_sat is counted: one cell
held the slot on three of four attempts, and its unseen count resets, so the Dec 31 archive question does
not arise. P_sat_rain is counted once on its "was" half (decimal coordinates on two texts, "(IMERG)" on
one); there was no qualifier stack and every text was killed, so it stays addressed and stays below P_close.
A second sighting would reopen it. P_close is not archived on absence: no graded draft since Dec 11. The
`ocean_sst` failure on a missing `2027` field is pipeline, logged in the corpus and Queue status only.

Dec 31: **P_event_sat** (31 cycles, last Dec 29; not seen, 2nd unseen cycle) > **P_close** (last Dec 11; not
counted, no graded draft, 20th cycle) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; not seen,
no text). **Order unchanged. Nothing archived, nothing added.** No writer attempt in four runs, so no
proposal gained or lost evidence. P_event_sat is one unseen cycle from the 3-cycle archive rule. Both unseen
cycles had no writer call at all (no rain cell promoted from the 28 or 29 Dec frames), so the pattern was not
tested, and the #963 deferral that is meant to address it failed its one live test on Dec 29. If Jan 1 is
also quiet, hold it as active rather than archive on the count: absence without a writer attempt is not
evidence, the same reading already applied to P_close. P_close is not archived on absence: no graded draft
since Dec 11.

Dec 30: **P_event_sat** (31 cycles, last Dec 29; not seen, 1st unseen cycle) > **P_close** (last Dec 11; not
counted, no graded draft, 19th cycle) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; not seen,
no text). **Order unchanged. Nothing archived, nothing added.** No writer attempt in three runs, so no
proposal gained or lost evidence. P_event_sat's unseen count starts at one; it is observational, and a quiet
rain frame is not a fix, so read the count with that in mind. P_close is not archived on absence: no graded
draft since Dec 11. The three Dec 29 points on the #963 deferral stand untested.

Dec 29: **P_event_sat** (31 cycles, last Dec 29; counted, weak, observational) > **P_close** (last Dec 11; not
counted, no graded draft, 18th cycle) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; not seen on
a ninth cell-only cycle). **Order unchanged. Nothing archived, nothing added.** P_close is not archived on
absence: there has been no graded draft to show it or clear it since Dec 11. One Bolivia cell took three
`missing_qualifier` kills on an unchanged text and bundle and #963's deferral did not fire; its count appears
to have restarted when the release changed between the first and second kill. The #963 sentence is 0/11 at
the critic. P_event_sat is not marked addressed.

Dec 28: **P_event_sat** (30 cycles, last Dec 28; counted, weak, observational) > **P_close** (last Dec 11; not
counted, no graded draft, 17th cycle) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; not seen on
an eighth cell-only cycle). **Order unchanged. Nothing archived, nothing added.** P_close is not archived on
absence: there has been no graded draft to show it or clear it since Dec 11. #963's deferral fired for the
first time (Dec 28 06:09Z) after four kills of one text, and the slot then went to the adjacent cell of the
same storm, which was killed the same way. The #963 sentence is 0/8 at the critic. P_event_sat is not marked
addressed.

Dec 27: **P_event_sat** (29 cycles, last Dec 27; counted, weak, observational) > **P_close** (last Dec 11; not
counted, no graded draft, 16th cycle) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; not seen on
a seventh cell-only text). **Order unchanged. Nothing archived, nothing added.** P_close is not archived on
absence: there has been no graded draft to show it or clear it since Dec 11. #963 (0.9.109.241) landed between
pulls and touches P_event_sat's ground: it rewrites the adjacent-cells rain sentence and defers a retry after
two `missing_qualifier` kills of the same copy. The new sentence was killed three times on one bundle, once
`missing_qualifier` and twice `unnecessary_prose`, so the deferral was not reached. Not marked addressed.

Dec 26: **P_event_sat** (28 cycles, last Dec 25; not counted today, one attempt and no repeat) > **P_close**
(last Dec 11; not counted, no graded draft, 15th cycle) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by
#923; not seen on a sixth cell-only text). **Order unchanged. Nothing archived, nothing added.** P_close is
not archived on absence: there has been no graded draft to show it or clear it since Dec 11. The
`bundle_capture_too_large` losses (49 over-gate rows this cycle) are logged in the corpus and Queue status
only; a capture-size limit is pipeline, not a voice or prompt-language change, so it gets no proposal here.

Dec 25: **P_event_sat** (28 cycles, last Dec 25; counted, weak, observational) > **P_close** (last Dec 11; not
counted, no graded draft, 14th cycle) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; not seen on
a fifth cell-only text). **Order unchanged. Nothing archived, nothing added.** P_close is not archived on
absence: there has been no graded draft to show it or clear it since Dec 11.

Dec 24: **P_event_sat** (27 cycles, last Dec 24; counted, weak, observational) > **P_close** (last Dec 11; not
counted, no graded draft, 13th cycle) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; not seen on
a fourth cell-only text). **P_event_sat moves above P_close. Nothing archived, nothing added.** The reorder
is recency: P_event_sat has the higher count and is the only proposal seen in thirteen days. P_close is
not retired, since no draft has been graded in that time and it could not have been seen. The evidence is one
Argentina rain cell (227.6 mm, 22 Dec) taking the single writer slot on six consecutive runs with an
unchanged bundle, killed at the critic five times (`missing_qualifier`) and stopped at safety once, while two
cells ~160 km away in the same storm sat behind `triage_cap`. #927 rotates past `weak_signal` repeats; this
repeat had a different kill reason and was not rotated. The text is the #923 reference sentence with one
addition, "and at least 150 mm in 4 adjacent cells", built from new bundle facts. No qualifier stack, so
P_sat_rain stays addressed; its open items (one-decimal figure, no inches, named-place text unseen) are
unchanged. No new failure mode is filed: the adjacent-cells clause has been seen once, on a killed text.

Dec 23: **P_close** (last Dec 11; not counted, no graded draft, 12th cycle) > **P_event_sat** (26 cycles, last
Dec 19; not counted, no writer call) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; no rain text
a sixth cycle). **Order unchanged. Nothing archived, nothing added.** Six alert runs and not one writer
attempt again, so there is no text to count for or against any proposal, and nothing is retired on a cycle
where nothing could have been seen. One correction to the Dec 22 note below: #944 does not put coastal texts
in the queue. The first coastal candidate since it landed (Panama City, FL, 63 against 60) was stopped before
the writer on `type_has_no_automatic_arming_route`, so no text was written. The #906 frame and the
P_coastal_lead residue ("about N ft" with no metric, nine texts) will not reach this routine by that path; it
stays residue, graded only if the operator drafts one by hand. #951–#959 add or repair nine story sources
(Asunción, sea ice, NOAA records, Newfoundland pressure, South Pacific cyclones, South African storms, Reno
River, tornado reports). None produced a draft. No new failure mode is filed: the holds are gate and routing
behaviour, not voice, and are logged in the corpus only.

Dec 22: **P_close** (last Dec 11; not counted, no graded draft, 11th cycle) > **P_event_sat** (26 cycles, last
Dec 19; not counted, no writer call) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; no rain text
a fifth cycle). **Order unchanged. Nothing archived, nothing added.** Six alert runs and not one writer
attempt, so there is no text to count for or against any proposal. Nothing is retired either: a cycle with no
text is not one in which a proposal could have been seen. One upstream change bears on this plan: #944
(0.9.109.224) holds tide-gauge residuals for manual review. Coastal texts have posted twice since #906 without
passing through the queue (Virginia Key, Seattle); the next one should be pending at a pull. That is the first
chance to grade the #906 frame and to decide whether the P_coastal_lead residue ("about N ft" with no metric,
nine texts) is worth a proposal. Until then it stays residue. #945, #946, #949 and #950 add snowfall, NOAA
record and flood story types; none drafted this cycle, and their first texts should be read fresh against
P_close. Logged for the operator, not as proposals: 42–93 cold `absolute_extreme` rows a run with no route to
the writer; Bolivia still pending past its TTL with the Dec 11 send unreconciled.

Dec 20: **P_close** (last Dec 11; not counted, no graded draft, 9th cycle) > **P_event_sat** (26 cycles, last
Dec 19; not counted, no writer call) > ~~P_sat_rain~~ (4 cycles, last Dec 11; addressed by #923; no rain text
a third cycle). **Order unchanged. Nothing archived, nothing added.** Six alert runs and not one writer
attempt, so there is no text to count for or against any proposal and none to log as a voice observation.
Nothing is retired on this cycle either: the 3-cycle rule counts cycles in which a proposal could have been
seen, and a cycle with no text is not one. The Anchorage repeat logged yesterday under P_event_sat did not
recur (no coastal candidate reached the writer). Logged for the operator, not as proposals: the top of the
score table is 96 cold `absolute_extreme` stations (83–91 against 78) with no automatic route to the writer;
the account's only writing types since Dec 11 are coastal, satellite rain and METAR pairs, and none cleared
this cycle; Bolivia is still pending past its TTL with the Dec 11 send unreconciled.

Dec 19: **P_close** (last Dec 11; not counted, no graded draft, 8th cycle) > **P_event_sat** (26 cycles, last
Dec 19, weak: the Anchorage gauge took the writer slot twice on one event id, Dec 18 02:15Z and 17:44Z, one
sentence with the clock changed, critic `weak_signal` both times) > ~~P_sat_rain~~ (4 cycles, last Dec 11;
addressed by #923; no rain text a second cycle, this time with IMERG serving, so no fourth confirming cycle
and no counter-instance). **Order unchanged. Nothing archived, nothing added.** The account posted for the
first time since Dec 10: "Virginia Key, FL gauge (NOAA preliminary): about 3 ft above the predicted tide at
01:36 UTC, 19 Dec." Auto-approved 86 seconds after drafting, so it never sat in the queue and is not graded.
It leads with the difference, so **P_coastal_lead stays archived** (8/8 since #906; 9/9 with Seattle, Dec 21, the second on the timeline) and the gap in its archive
note is closed: the new frame is on the timeline. Its residue grows to eight texts: "about N ft" with no
metric, 0.505 to 0.902 m. Still residue, not a proposal. The one text that posted is the one where the whole
foot is near exact (2.96 ft), and there is still no graded coastal draft since #906 to hang a fix on. The
Anchorage repeat is counted under P_event_sat as weak evidence, not as a new proposal: it is the unchanged-text
retry that #927 handles for rain cells, appearing on a coastal gauge. If it recurs, the surgical version is to
extend #927's rotation to coastal `weak_signal` rejections on the same station and reporting day; one
occurrence does not carry that. Logged for the operator: 19 writer texts since Dec 11, one posted, 17 killed
at the critic; coastal is 1 for 8, kills at 62–64 and the pass at 67 against a score gate of 60; Bolivia is
still pending past its TTL with the Dec 11 send unreconciled; types that auto-approve give the A-rate no input.

Dec 18: **P_close** (last Dec 11; not counted, no graded draft, 7th cycle) > **P_event_sat** (25 cycles, last
Dec 17; not counted today: one writer text, one event, one run, no repeat) > ~~P_sat_rain~~ (4 cycles, last
Dec 11; addressed by #923; no rain text this cycle, so no fourth confirming cycle and no counter-instance).
**Order unchanged. Nothing archived, nothing added.** The one text was coastal: "Anchorage, AK gauge (NOAA
preliminary): about 2 ft above the predicted tide at 02:00 UTC, 18 Dec.", critic `weak_signal`. It leads with
the difference, so **P_coastal_lead stays archived** (6/6 since #906). Its logged residue grows by one: "about
2 ft" with no metric, here for 0.521 m at a gauge with one of the largest tidal ranges in the country. Still
residue, not a proposal: nothing coastal has reached pending since #906, so there is no graded text to hang a
fix on. P_event_sat is one cycle unobserved. That is the IMERG outage (four failed fetches, no cell offered),
not evidence about #927, which landed this cycle and is meant to stop the unchanged-text retry; it needs a rain
cell to show anything. P_sat_rain's archive condition is unchanged, but #932, #936 and #939 alter the rain
text's inputs, so the next rain draft should be read fresh, not against the #923 sentence. Logged for the
operator: no post since Dec 10 08:19Z (~199h); 17 of 17 writer texts since Dec 11 killed before pending, 16 at
the critic; Bolivia is still pending past its 7-day TTL with the Dec 11 send unreconciled.

Dec 17: **P_close** (last Dec 11; not counted, no graded draft, 6th cycle) > **P_event_sat** (25 cycles, last
Dec 17, weak: one Bolivia rain cell took the writer slot four runs in a row, same text hash, same bundle hash,
killed at the critic each time; the same cell's 9 Dec text is the one pending draft) > ~~P_sat_rain~~ (4
cycles, last Dec 11; addressed by #923, **3rd confirming cycle**, cell-only again). **Order unchanged. Nothing
archived, nothing added.** P_sat_rain has now been clean on three cell-only texts (Peru, Brazil, Bolivia) and
stays struck through, not archived: the condition set Dec 15 asks for one named-place text, and that branch of
the reference has not been printed. If the operator would rather archive on three clean cycles, the open items
in its Status line are what would be parked with it. P_close stays on the same terms: no graded cycle since
Dec 11, so nothing has tested it. No new failure mode is filed. The critic returning `missing_qualifier` and
then `weak_signal` for one unchanged string is gate behaviour on a code-built sentence, logged for the
operator, not a voice proposal. Also logged: no post since Dec 10 08:19Z (~175h); 16 of 16 writer texts since
Dec 11 killed before pending, 15 at the critic; the pending queue should be empty tomorrow (Bolivia TTL
~Dec 18 02:35Z).

Dec 16: **P_close** (last Dec 11; not counted, no graded draft, 5th cycle) > **P_event_sat** (24 cycles, last
Dec 16, weak: one Brazil rain cell took the writer slot four runs in a row, same text hash, same bundle hash,
same critic kill; a neighbouring cell capped behind it each time) > ~~P_sat_rain~~ (4 cycles, last Dec 11;
addressed by #923, **2nd confirming cycle**, cell-only again). **Order unchanged. Nothing archived, nothing
added.** P_sat_rain's archive condition (set Dec 15) is two more clean rain cycles, one of them
named-place. This is one of the two, cell-only; the named-place branch of the reference is still unseen. P_close stays on the same terms as
Dec 15: no graded cycle since Dec 11, so nothing has tested it. #925 (0.9.109.205) now ranks standalone rain
cells behind other eligible events for the writer slot. That is the Baltimore case from Dec 15 (a coastal
candidate capped behind a rain cell). It does not touch the retry case: when the cell is the only eligible
candidate it still takes the slot, and it did in all three runs on the new release. No new failure mode is
filed. The one voice-adjacent note is the unrounded figure ("178.2 mm", "150.9 mm"), which belongs to the
code-built reference and is recorded under P_sat_rain's open items, not as a proposal. Logged for the
operator: no post since Dec 10 08:19Z (~151h); 12 of 12 writer texts since Dec 11 killed before pending, 11
at the critic on `weak_signal`.

Dec 15: **P_close** (last Dec 11; not counted, no graded draft, 4th cycle) > **P_event_sat** (23 cycles, last
Dec 15, weak: one Peru rain cell took the writer slot three runs in a row, same sentence, same critic kill;
Baltimore coastal capped behind it twice) > ~~P_sat_rain~~ (4 cycles, last Dec 11; **addressed by #923**, 1st
confirming cycle). **Archived: P_coastal_lead** (shipped #906; third cycle of clean coastal text: Boston ×2,
Galveston and Charleston, Panama City; 5/5 lead with the difference). **Order of the remaining three
unchanged. Nothing added.** P_sat_rain is struck through, not archived. #923 gives the rain writer a finished
sentence built in code and the writer returned it unchanged, so the stack is gone by a different route than
the drafted prompt line: figure first, each qualifier once, no tildes, no restated scope. One cell-only text
is the whole confirmation. Hold it here until a named-place text is seen, since that branch of the reference
prints "{location}, {country}" and would bring back "Macau, Macao". P_close is past three cycles without a
count and stays: none of the four was a graded cycle, the same treatment it had Dec 4–9. No new failure mode
is filed. The two killed texts are supplied sentences, so there is no voice in them to fault, and what
happens to them at the critic is gate behaviour. Logged for the operator, not a proposal: no post since
Dec 10 08:19Z (~127h); 8 of 8 writer texts since Dec 11 killed before pending, 7 at the critic on
`weak_signal`; a text the critic has killed is retried unchanged on the next run.

Dec 14: **P_close** (last Dec 11; not counted, no graded draft, 3rd cycle) > **P_event_sat** (22 cycles, last
Dec 12; not counted: the two coastal texts are two gauges, not one event twice) > **P_sat_rain** (4 cycles, last
Dec 11; not seen, 3rd cycle). **Order unchanged. Nothing archived, nothing added.** P_sat_rain is at the
3-cycle line and is kept active; this is a deliberate exception and the operator can overrule it. The fix has
not shipped, the type has not written since Dec 11 (capped Dec 12–13, no cell nominated Dec 14), and its three
graded examples are the entire pending queue. Archiving it would read as "gone" when it has only been idle. It
is also the one entry here with a ready-to-ship line. If a fourth cycle passes with the three drafts cleared
(bot TTL Dec 16–18) and still no rain text, archive it as parked, the way P_metar_card was. ~~P_coastal_lead~~
(shipped #906): confirmed in text a 2nd cycle, Galveston and Charleston, 4/4 with Boston; none posted, all four
killed (critic ×3, fact-check ×1 on the word "NOAA" in the fixed sentence). No new failure mode: the coastal
line is a fixed report sentence and the kills are gate behaviour, not voice. Not a proposal, logged for the
operator: no post since Dec 10 08:19Z (~103h); all three pending drafts are past 48h.

Dec 13: **P_close** (last Dec 11; not counted, no graded draft, 2nd cycle) > **P_event_sat** (22 cycles, last
Dec 12; not counted, no writer text) > **P_sat_rain** (4 cycles, last Dec 11; not seen, 2nd cycle: the type is
still capped by its own three pending drafts). **Archived: P_metar_card** (18 cycles, last Dec 10; 3rd unseen
cycle). It is parked, not fixed: pairs and gusts were held before the writer Dec 11–12 and not nominated at
all today, so the card can't recur on types that don't draft. Re-activate on the first pair or gust text that
uses the label layout. ~~P_coastal_lead~~ (shipped #906, confirmed in text Dec 12): no coastal candidate today.
**Order of the remaining three unchanged.** Nothing added: zero writer attempts in five runs, so there is no
text to find a new failure mode in. If the rain cap holds through Dec 14, P_sat_rain reaches three unseen
cycles. It should stay active in that case: its three graded examples are the three drafts filling the cap,
and the fix is the one line on this list that is ready to ship. Not a proposal, logged for the operator: no
post since Dec 10 08:19Z, no writer run since Dec 12 01:27Z, and all three pending drafts are past 48h.

Dec 12: **P_close** (last Dec 11; not counted, no graded draft) > **P_event_sat** (22 cycles, last Dec 12,
weak: Boston took the writer slot twice in ~9.5 hours and wrote one sentence twice; Macau pending as a daily
cell and logged as a 7-day row; Madagascar cell capped four times) > **P_sat_rain** (4 cycles, last Dec 11; not
seen, 1st cycle: the type is capped by its own three pending drafts) > **P_metar_card** (18 cycles, last
Dec 10; not seen, 2nd cycle: pairs and gusts held before the writer in all four runs) > ~~P_coastal_lead~~
(shipped in #906; **confirmed in text Dec 12, 1st cycle:** both Boston texts lead with the difference from the
predicted tide, one amount, no gauge height, no "MLLW"; both killed at the critic, so not yet on the
timeline). **Order unchanged.** Nothing archived or added. P_metar_card reaches three unseen cycles on Dec 13
if the hold stands. The three are not absence of opportunity in the old sense (candidates are nominated every
run and stopped by design), so it will be archived then with a note that the card was parked upstream and not
fixed. Not a proposal, logged for the operator: the account has not posted since Dec 10 08:19Z, and each of
the four types that were posting is stopped at a different gate.

Dec 11: **P_close** (last Dec 11, graded: Tuen Mun repeats Macau's disclaimer close word for word; Bolivia
has no close) > **P_event_sat** (21 cycles, last Dec 11: Macau and Tuen Mun, one region on consecutive days,
pending together in one sentence shape; a second Hong Kong cell capped behind them) > **P_sat_rain** (4 cycles,
last Dec 11: 3 graded texts, all B-; named-place skeleton 2/2) > **P_metar_card** (18 cycles, last Dec 10; not
seen, 1st cycle: pairs and gusts are now held before the writer) > ~~P_coastal_lead~~ (shipped in #906, Dec 10;
no coastal text since, unconfirmed). **Re-ordered:** P_sat_rain moves from fifth to third. It has a quarter of
P_metar_card's cycle count, but it is the only type that produced text in the last two cycles, all three
pending drafts are its, and the two proposals around it have changed state: the airport types no longer reach
the writer, and the coastal fix is merged. Nothing archived or added. P_metar_card is not archived on one
unseen cycle; if the airport hold is permanent the operator can park it, since the card can't recur on a type
that doesn't draft. Not a proposal, logged for the operator: the first satellite-rain text short enough to
clear the 200-scalar hold (Bolivia, 174) was sent without review and the send failed with an unknown outcome.

Dec 10: **P_close** (last Dec 10, graded: Macau closes on "one grid cell, not a city-wide total", the
disclaimer subtype on a third type) > **P_event_sat** (20 cycles, last Dec 10, weak: Macau logged under two
types for one rain event; Shepherd Bay a candidate three times in 31h before it posted) > **P_metar_card** (18
cycles, last Dec 10: pair post and gust post on the card; gust led with mph once) > **P_coastal_lead** (7
cycles, last Dec 8; no coastal candidate, 2nd cycle unseen and the 1st graded one) > **P_sat_rain** (3 cycles,
last Dec 10: first graded text, B-). Order unchanged; nothing archived or added. P_sat_rain has the only graded
evidence of the week but a third of the cycle count of anything above it, so it stays fifth. Its fix was
rewritten today: the coordinate line is moot now that the bundle names a place, and the text that reached
pending shows what the writer adds on top of the required qualifiers. For implementation order it is the
cheapest line on the list, and trimming it also takes the text under the 200-scalar hold, which means the
type would then auto-post. That is the operator's call, not a reason to hold the fix.

Dec 9: **P_close** (last Dec 3; no graded draft today, not counted) > **P_event_sat** (19 cycles, last Dec 9,
weak: Mirny took the pair writer slot three runs in a row; all three killed, nothing posted) >
**P_metar_card** (17 cycles, last Dec 9: one gust post and three killed pair texts on the card) >
**P_coastal_lead** (7 cycles, last Dec 8; no coastal candidate, 1st cycle unseen) > **P_sat_rain** (2 cycles,
last Dec 6; no satellite-rain candidate, 3rd cycle unseen). Order unchanged; nothing archived or added. The
archive clock counts graded cycles and there were none, so P_sat_rain stays. Not a proposal, logged for the
operator: all three pair texts were killed at fact-check by the checker's own output. It returned
`passed: true`, but its quoted claim spans carried `\u0000` runs or `\u0087` in place of "°", and
`invalid_claim_span` fired. The pair type is 0/3 since Dec 8 17:12Z for a reason no prompt change reaches.

Dec 8: **P_close** (last Dec 3; no graded draft today, not counted) > **P_event_sat** (18 cycles, last Dec 8,
weak: Baltimore retried after a cap and posted; two Canadian gusts nine hours apart) > **P_metar_card** (16
cycles, last Dec 8: two gust posts and one killed gust text on the label card; no pair text) >
**P_coastal_lead** (7 cycles, last Dec 8: Baltimore posted on the datum lead with the residual larger than the
reading; 10/10) > **P_sat_rain** (2 cycles, last Dec 6; no satellite-rain candidate, 2nd cycle unseen). Order
unchanged; nothing archived or added. The archive clock counts graded cycles and there were none. Correction
to Dec 7: the coastal type is not blocked by "NOAA" in copy; Baltimore passed with it. Not proposals, logged
for the operator: the Arctic sea-ice record low (score 86, 3rd hold, null `source_leg`) and Cyclone Bertrand
at category 4 (6th hold, RFC-822 timestamp) never reached the writer.

Dec 7: **P_close** (last Dec 3; no graded draft today, not counted) > **P_event_sat** (17 cycles, last Dec 7,
weak: The Battery retried and killed on consecutive runs) > **P_metar_card** (15 cycles, last Dec 6; no pair or
gust text today, 1st cycle unseen) > **P_coastal_lead** (6 cycles, last Dec 7: two Battery texts on the datum
lead, both killed on "NOAA"; 9/9) > **P_sat_rain** (2 cycles, last Dec 6; no satellite-rain candidate today).
Order unchanged; nothing archived or added. P_coastal_lead has the freshest text evidence but a third of the
cycle count of the two above it, so it stays fourth. The archive clock counts graded cycles and there were
none. Not a proposal, logged for the operator: an Arctic sea-ice record low (score 89) was held at
`evidence_contract` for a null `source_leg` and never reached the writer.

Dec 6: **P_close** (last Dec 3; no graded draft today, not counted) > **P_event_sat** (16 cycles, last Dec 6,
weak: Mirny cold half twice in ~51h; Yakutsk/Newman back as a candidate while its Dec 3 draft is pending) >
**P_metar_card** (15 cycles, last Dec 6: Sarh/Mirny on the card, "Arpt" ×2, unspaced dash 5/5) >
**P_coastal_lead** (5 cycles, last Dec 3; no coastal candidate, 3rd cycle without a coastal text) >
**P_sat_rain** (new; 2 cycles, last Dec 6; 5 killed texts, none graded or posted). Order of the first four
unchanged; nothing archived. The archive clock counts graded cycles and there were none. Not proposals, logged
for the operator: the Brazil rain cell held the single writer slot for four runs, and `bundle_capture_too_large`
stopped every anomaly that cleared the score gate on Dec 6.

Dec 5: **P_close** (last Dec 3; no graded draft today, not counted) > **P_event_sat** (15 cycles, last Dec 4;
no pair text today, not counted) > **P_metar_card** (14 cycles, last Dec 5: Stanley gust, label opener 6/6,
"Airport" capitalised) > **P_coastal_lead** (5 cycles, last Dec 3; Anchorage capped before the writer, 2nd cycle
without a coastal text). Order unchanged; nothing archived or added. The archive clock counts graded cycles and
there were none. Not proposals, logged for the operator: Bertrand never reached the writer (5 `evidence_contract`
holds), and `absolute_extreme` has no arming route at scores of 86 and 88.

Dec 4: **P_close** (last Dec 3; no graded draft today, not counted) > **P_event_sat** (15 cycles, last Dec 4,
weak: Mirny/Kalgoorlie repeats the pending Yakutsk/Newman draft by region, not by station; both keys pass it) >
**P_metar_card** (13 cycles, last Dec 4: card on both new pair texts, "Arpt" ×2 each; gust label opener 5/5) >
**P_coastal_lead** (5 cycles, last Dec 3; no coastal candidate today, 1st cycle unseen). Order unchanged;
nothing archived or added. P_metar_card is the fix for everything seen today.

Dec 3: **P_close** (last Dec 3, weak: the graded METAR pair has no close) > **P_event_sat** (14 cycles, last
Dec 3: Yakutsk cold half again; Newman warm half twice in 5 days at the same 71°C; passes both proposed keys) >
**P_metar_card** (12 cycles, 5 graded, last Dec 3: card 14/14 with "Arpt" ×2, graded B) > **P_coastal_lead**
(5 cycles, last Dec 3: 7/7 coastal texts datum-first; 2nd fact-check kill on the "MLLW"/"NOAA" spans). Order
unchanged; nothing archived or added. For implementation order, P_coastal_lead and P_metar_card are the two
ready prompt-line fixes, and each covers a type that auto-posts.

Dec 2: **P_close** (last Nov 28; no graded draft today, not counted) > **P_event_sat** (13 cycles, last Dec 2:
Teresina/Yakutsk posted a 3rd time, ~117h after the 2nd; Yakutsk 6/7 posted pairs) > **P_metar_card** (11 cycles,
last Dec 2: card 13/13 with "Arpt" ×2; gust label opener 4/4) > **P_coastal_lead** (4 cycles, last Dec 2: 6/6
coastal texts datum-first; first fact-check kill, on "MLLW" and the m/ft pairing). Order unchanged; nothing
archived or added. Watch (not a proposal): `satellite_precipitation_report` puts coordinates and "IMERG grid cell"
in copy, n=2 killed texts from 1 event.

Nov 30: **P_close** (last Nov 28; no graded draft today, not counted) > **P_event_sat** (12 cycles, last Nov 30:
Valledupar/Yakutsk critic-killed ~92h after Yakutsk's 5th post) > **P_metar_card** (10 cycles, last Nov 30: Limnos
gust, label opener; gust km/h lead holds 2/2) > **P_coastal_lead** (3 cycles, last Nov 30: 5/5 coastal texts
datum-first). Order unchanged; nothing archived or added.

Nov 28: **P_close** (last Nov 28: parenthetical disclaimer close on Battery) > **P_event_sat** (11 cycles, last
Nov 26; unseen 1 cycle — the Magadan repeat at ~163h sits inside the proposed 2-per-7d cap) > **P_metar_card**
(9 cycles, last Nov 28: card 12/12; gust now leads with km/h, opener unchanged) > **P_coastal_lead** (2 cycles,
3/3 coastal texts, confirmed). Order unchanged; nothing archived or added.

Nov 26: **P_close** (last Nov 26: disclaimer close on Charleston, first graded cycle since Nov 21) > **P_event_sat**
(11 cycles, last Nov 26: Teresina/Yakutsk exact pair repeat at ~101h; Yakutsk 5/5 posts) > **P_metar_card**
(8 cycles, last Nov 26: card 11/11; first gust post keeps the label opener) > **P_coastal_lead** (new, 1 cycle).
Nothing archived; the three older proposals were all seen today.

Nov 24: unchanged — **P_close** (last Nov 21; not archived: 0 graded cycles since, and the 3-cycle rule counts
graded cycles per the Nov 16 note. The Nov 23 line "archives if unseen Nov 24" was wrong) > **P_event_sat**
(10 cycles, last Nov 24: Yakutsk drafted ~27h after its 4th post, critic-killed) > **P_metar_card** (7 cycles,
last Nov 24: "Arpt" confirmed in the bundle `airport` field; new `observed_metar_gust` type uses the same label
opener). Nothing archived.

Nov 23: unchanged — **P_close** (last Nov 21; unseen Nov 22–23, archives if unseen Nov 24) > **P_event_sat**
(9 cycles, last Nov 23: Yakutsk 4th post, ~40h gap) > **P_metar_card** (6 cycles, last Nov 23: "Arpt" on a 2nd
consecutive post). Nothing archived.

Nov 22: unchanged — **P_close** (last Nov 21; not tested, 0 graded) > **P_event_sat** (8 cycles, last
Nov 22: Yakutsk posted 3× in ~66h) > **P_metar_card** (5 cycles, last Nov 22: "Arpt" raw name on a posted
pair). Nothing archived.

Nov 21: unchanged — **P_close** (weak; last Nov 21) > **P_event_sat** (7 cycles, last Nov 21: Tete warm half
twice in ~23h) > **P_metar_card** (4 graded cycles, 7/7 drafts). Nothing archived; all three seen today.

Nov 20: **P_close** (weak again; last Nov 20) > **P_event_sat** (6 cycles, last Nov 20: Kununurra/Yakutsk
posted twice in ~29h) > **P_metar_card** (new; 3 graded cycles Nov 18–20, 6/6 METAR drafts on one card
layout, every graded instance B). Nothing archived: both older proposals were seen today.

Nov 19: unchanged — **P_close** (closeless again, weak; last Nov 19) > **P_event_sat** (5 cycles, last
Nov 19 — Yakutsk anchor 7/7, 3 pairs in 22h, one posted). No new proposal: the METAR card-skeleton
convergence (n=3) is a watch, and its fix is already in the Nov 18 corpus followups.

Nov 18: **P_close** (closeless every graded post-gap cycle; last Nov 18, weak) > **P_event_sat** (4 cycles,
last Nov 18 — Yakutsk anchor in 5/5 METAR pairs). P5 archived (no evidence since Jul 5; 7 graded cycles clean).
Two active proposals. Nov 17 telegraphic-skeleton watch closed: 4 skeletons in 5 METAR drafts, not a template.

Nov 17: re-ranked. 6 graded cycles since the Jul–Oct gap (Oct 28, Oct 31, Nov 4, Nov 6, Nov 9, Nov 17)
make the 3-cycle rule usable again. Archived (see Resolved): P_tier (last Oct 28; 5 graded cycles clean,
incl. Oct 31 Brazil fire), P_nws (last Oct 28), P9 and P_compound (last Jul 4; no precip or
record-type drafts since), P_dust (resolved — anchor held 3 cycles). Remaining order:
**P_close** (closeless in every graded post-gap cycle; last Nov 17) > **P_event_sat** (3 cycles, last
Nov 6) > **P5** (no fresh evidence since Jul 5; kept because the Nov hot10/dust drafts deploy no named
move either, but not formally logged — archive next graded cycle unless it's observed).

Nov 16: ordering unchanged — 7th consecutive no-fresh-draft cycle (Nov 10–16); queue empty.
No retirements: the 3-cycle rule counts graded cycles, and there have been none since Nov 9.

Nov 14: ordering unchanged — 5th consecutive no-fresh-draft cycle (Nov 10–14); no new drafts
of any status since Nov 13 06:15Z. hot10 watch unchanged at n=5.

Nov 13: ordering unchanged — 4th consecutive no-fresh-draft cycle (Nov 10–13); pending queue
starved by auto-publish, so no graded evidence to re-rank against. Ungraded watch: hot10 skeleton
convergence n=5 (Verkhoyansk, Shymkent, Ulan Bator ×2, Tunis), 3 auto-published.

Ordered by leverage. Priority as of Jul 6 (unchanged from Jul 5 — zero fresh drafts means no
new evidence to reorder against): **P_close** (16 cycles, last evidence Jul 5: 2 positive/3
failing) > **P_tier** (7 cycles/10 instances across 4 signal types, 1st cross-location
confirmation via Doha, Jul 5) > **P_dust** (9 cycles, last evidence Jul 5, 11 of 11
`dust_event` drafts still unconfirmed) > **P9** (reopened Jul 4, not tested Jul 5 or Jul 6 — no
`precipitation_extreme` draft in either cycle) > **P_compound** (5 cycles, not tested Jul 5 or
Jul 6 — no record-type draft in either cycle) > **P5** (dust_event gap ongoing, last evidence
Jul 5). Ordering carried forward verbatim from Jul 5's recency logic; nothing to re-rank
without fresh drafts.
Each entry tracks: observation count (cycles where the failure mode appeared), last seen,
proposed fix, expected impact, status.

### ~~P1~~ — Era anchors parked at 1-in-10 — **SHIPPED 2026-04-29 (awaiting empirical confirmation)**

**Observed (cumulative):** 3 of 3 records used era anchors on Apr 25, 5 of 5 on Apr 27, 3 of 3 on Apr 29 — three consecutive cycles at 100%. User direction same day: park era anchors at no more than 1-in-10 tweets. Prose-only de-emphasis was insufficient; structural gate was required.

**Cycles observed:** Apr 25, Apr 27, Apr 29 (3 cycles, 100% deployment each).
**Last seen:** Apr 29.

**Implemented in same-day commit (voice engine v3):**

1. `_era_anchor_should_fire(seed_key, rate=0.1)` — deterministic 1-in-10 gate, seeded by city+year+date. Same draft cycle reproducible; across many seeds fires at ~10%.
2. `_era_anchor_hint` rewritten: 90% of calls return explicit "parked, not your turn" steer-away message naming the 5 alternative specificity vehicles. 10% of calls return curated content framed as "your 1-in-10 turn."
3. **Addendum-mismatch bug fixed.** `generate_all_time_record_tweet` was using `category="all_time_record"` but addenda were keyed `all_time_high`/`all_time_low` — addenda had been dormant. Fixed to `category=f"all_time_{kind}"`. Same fix for monthly. Added missing `monthly_low`, `country_low`, `record_low` addenda.
4. **5 record-type per-category addenda rewritten** to use a shared 6-vehicle specificity menu (`_RECORD_SPECIFICITY_VEHICLES` constant). Era anchor is option 6, explicitly marked PARKED.
5. **SYSTEM_PROMPT #1 ("HISTORICAL WEIGHT") rewritten** to be vehicle-agnostic. Was era-anchor-evangelizing ("anchor the year to something human"); now lists all 6 specificity vehicles equally and notes era anchors are parked.
6. **3 new bad-examples added:** explicit-gap math ("That gap is 4.5 degrees"), restate-padding ("The new high: X. The old one: Y."), era-anchor-then-restate template.

**Tests:** 23 era_anchor tests pass (up from 18 — added 5 gate tests). Full suite 566 passing.

**Status:** SHIPPED to `generator.py` — but `generator.py` was retired 2026-05-04. The
1-in-10 deterministic gate no longer runs. The two-bot writer has `memory.used_era_anchors`
tracking but no equivalent hard gate. Empirical confirmation of the gate rate is no longer
possible on the current code path. Whether era anchors are over-deployed in two-bot output
cannot be assessed until record drafts reach the pending queue. Move to Resolved when
operator confirms era-anchor logic is either ported to writer_prompt.py or unnecessary.

### ~~P1~~ — Fix station-name normalization: fact_check kills on GHCN suffix labels — **SHIPPED 2026-05-12 (PR #82)**

**Observed:** 2026-05-12 — "Paddock Lake 4 Ne" (Wisconsin) and "Sioux City Ang" (Iowa)
both produce BUNDLE_FACT kills every run because `normalize_station_name()` strips the
direction/distance suffix before the writer sees the bundle, but the raw suffix survives
in bundle fields the fact-checker validates against. Pattern fires three times today on
the same station (once per alerts run). Also observed 2026-05-11 on Sioux City Ang.

**Cycles observed:** May 11, May 12 (2 grading cycles; 5+ individual fact-check kills).
**Last seen:** 2026-05-12.

**Resolution:** Root cause was inside `normalize_station_name` itself, not bundle-builder
plumbing. `_COOP_SUFFIX_RE` required adjacent digit+direction (`1SW`) and missed
space-separated (`4 NE`). Fixed with `\s*` between digit and direction. Plus new
`_MILITARY_SUFFIX_RE = r"\s+ANG$"` for the Air National Guard class (covers Sioux City
ANG). Two regression tests in `tests/test_ghcn.py` cover both failure modes.

**Status:** SHIPPED in PR #82 (`48ee110`). Awaiting empirical confirmation on the next
alerts run that BUNDLE_FACT kills on these stations stop firing.

### ~~P2~~ — Fix fire MW rounding: fact_check kills on decimal truncation — **SHIPPED 2026-05-12 (PR #80)**

**Observed:** 2026-05-11-12 — fact-checker kills fire drafts when writer rounds FRP
values: 480.34 → 480 (BUNDLE_FACT), 547.92 → 548 (BUNDLE_FACT), 301.55 → 301
(BUNDLE_FACT). The fact-checker requires exact numerical match. Also observed: a
fabricated Hoover Dam comparison killed as WORLD_KNOWLEDGE ("roughly what the Hoover Dam
generates" for a 301 MW fire; Hoover ≈ 2,080 MW — off by factor 7). Two separate issues.

**Cycles observed:** May 11, May 12 (2 cycles; multiple kills each).
**Last seen:** 2026-05-12.

**Correction (2026-05-12, post-Codex-review):** the prior version of this plan proposed
telling the writer to round FRP to one decimal and claimed "the fact-checker requires an
exact match within 0.5 MW." Codex's review caught the contradiction:
`src/two_bot/prompts/fact_check_prompt.py` line 9 says *"Verify exact match (number, unit,
date). Mismatches = failure."* — there is **no tolerance rule**. Telling the writer to
emit `480.3 MW` when the bundle carries `480.34` would still BUNDLE_FACT-kill. The fix
has to make the writer's number match the bundle's number exactly, or change the bundle,
or change the fact-checker. Pick one — don't paper over it with a tolerance claim that
the runtime doesn't honor.

**Proposed fix (a — rounding, REVISED):** Round at the **bundle builder**, not at the
writer. In `src/two_bot/intern.py:build_fire_bundle` (line 167), change
`"value": fire.frp` to `"value": round(fire.frp, 1)` (and the same in `raw_signal_dump`
at line 180). The bundle then carries `480.3` as the source of truth; the writer
naturally echoes `480.3 MW`; the fact-checker confirms exact match. No prompt rule
needed, no fact-checker mutation needed, no runtime tolerance bookkeeping. Add a
regression test in `tests/two_bot/test_intern.py` that asserts the FRP `value` field is
rounded to 1 decimal for representative inputs (480.34 → 480.3, 547.92 → 547.9,
301.55 → 301.5 or 301.6 per Python banker's rounding).

  **Why bundle-side rounding wins over the alternatives:**
  - **vs. writer-side rule:** Writer-side rules are fragile under model stochasticity
    (see #76's length-cap retry). The bundle is source-of-truth and never drifts.
  - **vs. fact-check tolerance:** Adding a `±0.5 MW` tolerance to the fact-check prompt
    would mutate runtime behavior, require new voice-regression validation, and
    introduce a soft-equality rule that downstream code may not honor identically. The
    bundle-side fix preserves the "exact match" doctrine cleanly.

**Proposed fix (b — fabrication, unchanged):** Add to the writer prompt's HARD RULES /
bad-examples list: "Do NOT compare fire FRP to a named power plant or dam unless the
comparison's exact MW is provided in the bundle. 'Roughly what [named plant] produces'
is hallucination territory. Observed failure modes: Hoover Dam at full capacity (~2,080
MW) applied to a 301 MW fire; Akosombo Dam at full capacity (~1,020 MW) applied to a
361 MW fire." (This is already partially landed in PR #74's "no self-supplied facility
MW" rule; verify the wording still covers FRP-specifically and tighten if it doesn't.)

**Expected impact:** Bundle-side rounding unlocks every fire draft that's currently
dying on float-precision mismatch. The fabrication rule (already largely in place via
#74) prevents the Hoover/Akosombo class entirely.

**Status:** SHIPPED in PR #80 (`4677869`). Bundle-side rounding in
`src/two_bot/intern.py:build_fire_bundle` — both `headline_metric.value` and
`raw_signal_dump.frp` use `round(fire.frp, 1)`. Five-case regression test in
`tests/two_bot/test_intern.py::test_build_fire_bundle_rounds_frp_to_one_decimal` covers
the three production failures (480.34, 547.92, 301.55) plus banker's-rounding edges.
The writer-prompt no-self-supplied-facility-MW rule landed in PR #74 and remains in
force. **Empirically confirmed: 2 graded cycles (May 13, May 14) with 6 fire drafts
total, all producing clean 1-decimal FRP values (309.6, 364.7, 307.6 MW), zero
BUNDLE_FACT rounding kills observed.**

### ~~P3~~ — Writer fire overcall: add seasonal/calendar context as a verifiable framing — **SHIPPED 2026-05-12 (PR #84)**

**Observed:** 2026-05-11-12 — writer kills fire drafts citing "no historical_context
available; no peer comparison confident enough to use; no verifiable seasonal or rarity
framing without archive data." Two Western Sahel fires (480 MW, 301 MW) and one Siberia
fire (548 MW) died on this basis. The writer knows seasonal context exists ("May fires
in Amur are seasonally plausible") but won't use it without verified archive data.
The old voice engine used seasonal deadpan as world knowledge without archive backing.

**Cycles observed:** May 11, May 12 (2 cycles; 3+ writer self-kills per cycle).
**Last seen:** 2026-05-12.
**Proposed fix:** Add to `src/two_bot/prompts/writer_prompt.py` fire framing section:
"Seasonal and calendar context is world knowledge — it does not require archive data.
'The burning season in [region] typically peaks in [month].' or 'Fire activity here
normally fades by [month]. It is [current month].' are always verifiable framings. Do
NOT self-kill a fire draft solely because no numeric historical comparison is available.
When the only context is seasonal, use it. That's enough."

**Expected impact:** Unlocks the class of fire drafts where seasonal deadpan is the
mechanic. Sahel and Siberia fires are consistently in this class. One paragraph addition;
no other changes needed.

**Resolution:** Two changes to `src/two_bot/prompts/writer_prompt.py`:
1. Removed the "[country]'s fire/storm/wet season peaks in [month]" bullet from the
   `historical_context=empty` "do NOT write" list. The HARD RULES `NO FABRICATED
   CONTEXT` rule (with its 95%+ confidence gate) still catches truly invented seasonal
   claims; the removed bullet over-banned well-established geography.
2. Added a "Seasonal context for fires is world knowledge" paragraph after the existing
   "Important: lack of historical_context does NOT automatically mean kill" guidance.
   Emphasizes integrating seasonal framing INSIDE the system clause (the wink-kicker
   rules still apply — no separate calendar-stamp closer).

The proposal's second example ("Fire activity here normally fades by [month]. It is
[current month].") was trimmed during implementation because the second sentence
matched the banned wink-kicker shape from line 80. Replaced with single-clause example
("the Sahel dry season runs December–March") and explicit guidance against the calendar
closer.

**Status:** SHIPPED in PR #84. **Empirically confirmed: 2 graded cycles (May 13, May 14)
with 6 fire drafts (Mali, Campeche, Mongolia x 2 cycles), all reaching pending with
seasonal framing deployed. Zero P3 self-kills observed across both cycles. Failure mode
closed in two-bot pipeline.**

### ~~P4~~ — Add Wodehouse rule to top of writer_prompt.py — **SHIPPED 2026-05-12 (PR #85)**

**Observed:** humor-lens evaluation (Apr 27 corpus) found Wodehouse-rule violations are
the single most predictive failure mode across all corpus cycles. Drafts that try too
hard graded D-/C+/B regardless of mechanics; drafts that don't try graded B+/A-
regardless. Apr 29 [2] Mexico City repeated the explicit-gap-math violation. Two
consecutive prior cycles with the same violation. **2026-05-12 update:** Andrew's
explicit voice direction on Mankato manual-editorial reject names the same pattern:
"defensive 'A record is a record' closer" — the two-bot Sonnet writer reproduces
Wodehouse violations. Evidence confirmed in new two-bot pipeline.

**Cycles observed:** Apr 24, Apr 25, Apr 27, Apr 29, May 12 (5 cycles; most consistent
failure mode in the corpus).
**Last seen:** 2026-05-12.
**Proposed fix (REDIRECTED to two-bot):** Add as rule #0 in
`src/two_bot/prompts/writer_prompt.py` before the structural rules:

> 0. **DON'T SOUND LIKE YOU'RE TRYING.** The data is already extraordinary; the voice
> is its straight man. The Wodehouse rule: trying too hard breaks the spell. Signals
> of effort: approximation when exact is available ("nearly 3 degrees" when it's 2.7F),
> restate-padding ("The new high: 94.5F. The old one: 93.7F." after the data was given),
> poetry-attempt closers ("pointed at the sky"), defensive justification ("a record is
> a record") — all show effort, all kill the tweet before it lands.

**Expected impact:** Highest-leverage prompt change in the proposal stack. Wodehouse
violations cluster across grades and pipelines. Eliminating them moves B drafts to
B+/A- without changing structure.

**Resolution:** New section `# THE WODEHOUSE RULE` added to
`src/two_bot/prompts/writer_prompt.py` directly before `# HARD RULES`. Names the
four effort-signal failure modes (approximation, restate-padding, poetry-attempt
closers, defensive justification) and ties them back to the Attenborough/Economist
voice anchor — "the data is already extraordinary; the voice is its straight man."
Bundled with two other quality moves in the same PR:
1. **FRP intensity tier** in `build_fire_bundle` (`frp_tier` + `frp_tier_floor_mw`
   in `current_facts`) so the writer can give readers a scale-word ("high-intensity"
   at 309 MW) instead of opaque raw megawatts.
2. **Category cooldown** via new `recent_categories` field on `MemorySlice`. 24h
   per-category dedup prevents the "two fires in a row" pacing failure Andrew
   flagged on 2026-05-12 when both pending drafts were Sahel-style fires.

**Status:** SHIPPED in PR #85 / PR #89. **Empirically confirmed (partially): 2 graded
cycles (May 13, May 14) with 9 two-bot drafts total — zero Wodehouse violations observed
in either cycle. Fire drafts arrive clean; no defensive closers, no explicit gap math,
no restate-padding. A-rate has not lifted yet; Wodehouse violations were not the current
bottleneck — named mechanics and category-specific convergence are.**

### P_close — Mechanism close defaults to implied consequence rather than declarative statement

**Observed:** 2026-06-07 — Barrow, Alaska precipitation_extreme, B+: "sheets across the
surface instead" — consequence implied by contrast ("instead"), not named. 2026-06-10 —
Chesnee, South Carolina monthly_low, B+ (status=approved): "threaten gardens well into
early summer" — frost implied, not stated. 2026-06-13 — Red Dog Mine, Alaska monthly_low,
C+: "tundra terrain offers no shelter from cold air pooling on clear nights" — mechanism
explanation only; no consequence named or implied (the coldest version: stops at mechanism
before reaching even the implied-consequence stage). Three consecutive fresh-draft cycles
from different signal categories (precipitation_extreme, monthly_low ×2), same gap to A-.

All three had correct mechanism identification (ecosystem specificity operating). The gap
is in the LANDING: the writer arrives at the physical mechanism but stops before naming
what the mechanism does. The corpus A-grade closers state the consequence flatly:
"persistence is what kills" (Madagascar), "nowhere to drain" (Costa Rica), "It is April"
(Mali). None defer to implication; none stop at mechanism.

**Nov 6 update:** Riyadh dust_event close = "CAMS model forecast, not station-measured" (disclaimer subtype, 0 positive; also Nov 4 Verkhoyansk hot10 ended on a source tag, no close) — +1 cycle beyond the count below.
**Cycles observed:** 11 active (Jun 7 pending; Jun 10 approved voice observation; Jun 13 Red Dog Mine;
Jun 15 retroactive; Jun 18 Barrow + Amsterdam; Jun 23 Columbus GA + Mediterranean SST failing,
Cope Rch TX positive; Jun 24 Randolph UT + Al Aḥmadī Kuwait both failing; Jun 25 Taiz ×2 +
Michigan monthly_low failing, Siberia fire + Barrow precip positive; Jun 26 Amsterdam
implied-consequence failing + Anchorage mechanism-only failing + Aktobe half-year ratio
borderline; Jun 28 — Taiz [3] mechanism-only failing, Mediterranean [4] "nowhere fast to go"
borderline positive, Beaver Dams [6] "blunt the afternoon peak" implied-consequence failing,
Casper [7] "what June air masses would otherwise deliver" implied-consequence failing;
Astana [5] steppe-closer = ecosystem-incongruity punchline, not traditional P_close;
Jun 29 — marine_heatwave [2] "floor of a new streak" positive, France reganom [3] "hour by hour" failing,
Congo fire [4] "convective lid" positive, Prudhoe Bay [5] latitude-peer n/a, Amsterdam [6] "nowhere for the water to go" positive).
Jun 15 retroactive: 5 A- drafts (Loxahatchee NWR, Beaver Dams, Kapingamarangi, Gilbert Islands,
Chesnee SC) each reached A- not A — consistent with P_close pattern (implied consequence or
mechanism-only close). Loxahatchee: "water levels are still dropping" implies drought, doesn't
name it. Beaver Dams: "stranding paddlers well into spring" implies low water, names the human
consequence (strong A- form, closest to A). Kapingamarangi/Gilbert Islands/Chesnee: similar
implied-consequence structure. Nauru (A): "no adjacent reef system to reseed it" — declarative
structural consequence, no hedge. Validates P_close gap: Nauru's direct form earns A; the A-
drafts stop one step short.
Jun 24: Randolph UT monthly_high B+ ("normally blunts the heat" = implied-consequence form; new
signal type confirms cross-category scope). Al Aḥmadī Kuwait air_quality_hazard B ("before sea
breezes suppress them by evening" = resolution-close subtype — close actively defuses the
violation by naming the system's natural recovery, not just implying consequence). P_close now
confirmed across 7 signal types: precipitation_extreme, monthly_low, coral, fire, all_time_high,
monthly_high, air_quality_hazard.
Jun 25: Siberia fire B+ ("burns deep" = declarative-consequence, peatland-carbon close, P_close
POSITIVE). Barrow AK B+ ("delivered nearly twice that total" = declarative annual-ratio, P_close
POSITIVE). Michigan monthly_low B ("cold air finds less land friction to slow it down" = mechanism-
only, failing). Taiz Jun 24 C+ ("pushing it into the terrain" = weakest mechanism close in corpus,
failing). Taiz Jun 25 B- ("push it upslope into the city basin" = transport mechanism, failing).
P_close now confirmed across 8 signal types (adding dust_event to the prior 7).
Jun 26: Amsterdam C+ ("not to absorb a month's rain in 72 hours" = implied-consequence, failing).
Anchorage B ("wring out moisture in compressed bursts" = mechanism-only, failing — weakest form).
Aktobe C+ ("three days here matched half a year's average" = declarative ratio, borderline — correct
form, setup too thin at 0.53% margin + "just edging" hedge). P_close now confirmed across 9 signal
types via Jun 26 (precipitation_extreme ×3 same cycle).
Jun 28: Mediterranean SST [4] B+ ("heat absorbed at the surface has nowhere fast to go" —
borderline positive; "fast" hedges slightly, compare Costa Rica A- "nowhere to drain"). Taiz
dust_event [3] C+ (mechanism-only, failing). Beaver Dams all_time_high [6] B+ ("little moisture
overhead to blunt the afternoon peak" = negation-of-blunter = implied, failing). Casper monthly_low
[7] B ("pushing lows well below what June air masses would otherwise deliver" = implied-consequence
framed as comparative, failing). Astana [5] steppe-incongruity close is not P_close territory.
P_close now confirmed across 10 signal types (adding regional_sst_anomaly via Mediterranean [4]).
Jun 29: marine_heatwave [2] A- ("a record set two years ago is already the floor of a new streak" =
declarative floor/ceiling reframe, POSITIVE). France reganom [3] B+ ("the heat debt compounds hour
by hour" = implied-consequence metaphor, failing). Congo fire [4] A- ("something has broken the
convective lid" = declarative physical consequence, POSITIVE). Prudhoe Bay [5] A- (latitude
peer-comparison close — not P_close territory; n/a). Amsterdam [6] A- ("there is nowhere for the
water to go" = declarative consequence, POSITIVE). P_close now confirmed across 11 signal types
(adding marine_heatwave [2] and regional_anomaly/reganom [3] via Jun 29).
Jul 1: Basrah, Iraq absolute_extreme [11] B ("offers no evaporative relief when the land is
already this hot" = declarative named-absence consequence, POSITIVE — first absolute_extreme
P_close observation). Morrill Fire, Nebraska fire_footprint [12] B ("the underlying sand can
begin to shift" = forward-looking declarative physical consequence, POSITIVE — first
fire_footprint P_close observation, close to Nauru-tier form). Al Baṣrah al Qadīmah, Iraq
absolute_extreme [13] B- ("recycles heat back into an already superheated air column" =
describes an ongoing state, not a forward consequence — mechanism-only, failing). Wadi Halfa,
Sudan dust_event [14] C+ ("dampens the column" = resolution/dispersal close, same subtype as
Al Aḥmadī Kuwait's "by evening" — failing). P_close now confirmed across 13 signal types
(adding absolute_extreme and fire_footprint via Jul 1).
Jul 2: Ft Green, Florida all_time_high [15] B ("the lid lifts fast" — names a physical event
[the heat cap failing] but stays metaphorical/abstract rather than a plain declarative
consequence, closer in kind to Congo fire's A- "broken convective lid" than to a mechanism-only
close — BORDERLINE positive). Basrah, Iraq absolute_extreme [16] B ("no terrain to break the
dry continental air mass that builds" = declarative named-absence consequence, same family as
[11]'s "no evaporative relief," POSITIVE). Ft Green, Florida all_time_high [17] C+ ("days that
beat 102°F have overcome that convective ceiling" — restates the headline number instead of
adding a consequence, confusing self-referential framing, FAILING). 3rd consecutive cycle with
both positive and failing instances in the same batch — the gap is stable, not closing on its own.
Jul 3: Canadian Arctic fire [18] A- ("reaches carbon the frozen ground has held for millennia" =
declarative carbon-release consequence, POSITIVE — 3rd instance of this specific fire mechanic
after Jun 25 Siberia "burns deep" and Jun 29 Congo fire's convective-lid close; strongest
execution of the three). Near-duplicate Canadian Arctic fire [19] B+ (same signal, "burns into
organic soil layers that took centuries to accumulate" = declarative, POSITIVE but weaker —
"centuries" vs. [18]'s "millennia," "organic soil layers" vs. [18]'s "carbon," which ties
directly to climate-feedback stakes). Typhoon Bavi [20] C+ — not P_close territory in the
positive sense: "Bavi crossed it by nearly double" is a ratio restatement, not a named
consequence, and the sentence it's built on is itself a P_tier violation (see P_tier). First
`cyclone_rapid_intensification` P_close observation: negative/n/a, not failing in the usual
implied-consequence sense — the draft simply never reaches for a consequence at all. P_close now
confirmed across 14 signal types (adding `fire` via [18]/[19]'s carbon-release form, which is
distinct from Jun 25's first fire P_close instance only in being the 2nd/3rd confirmation, not a
new type).
Jul 4: **First clean `cyclone_rapid_intensification` P_close-positive instance.** Typhoon Bavi's
2nd corpus draft ("storms that cross it in July can intensify faster than forecasters or ships
can react") names a genuine stakes-consequence, unlike Jul 3's ratio-only instance — the first
time this signal type reaches the positive form. Loxahatchee FL all_time_high A- ("the column
runs free" — declarative capping-mechanism failure, same family as Congo fire's "broken
convective lid"). Al Başrah al Qadīmah absolute_extreme B ("little maritime relief" —
named-absence form, positive, but capped at B by P_tier regardless — see P_tier). 3 positive
total. 6 failing: Island Pond VT ("can just as easily trap heat" — conditional/hedged, weaker
than mechanism-only); Barrow AK ("rain sheets across frozen ground rather than soaking in" —
mechanism-only, no stated downstream consequence, same gap as every prior Barrow instance);
Astana ("annual rainfall averages roughly 300 mm total" — a new low-water mark: a bare
comparative fact with no causal mechanism or consequence at all, the weakest close form observed
to date, while sitting on the batch's best unstated joke); Basrah absolute_extreme ("loads the
air before continental heat arrives" — mechanism-sequencing only); Rocky Mountains CO fire
("intensity scales fast" — vague velocity closer, same class as the mid-latitude fire ceiling);
Urumqi dust_event ("topographic containment does the rest" — resolution-form, same as prior
dust_event closes). P_close now confirmed across 14 signal types (unchanged — no new type this
cycle; `cyclone_rapid_intensification`'s positive instance is the 2nd confirmation of an
already-counted type, not a new one).
Jul 5: eastern Siberia fire A- ("doesn't just burn the surface — it thaws the ground beneath
it" = declarative physical consequence, POSITIVE — 4th corpus instance of the
permafrost-carbon fire mechanic, all 4 grading B+ or A-, the single most reliable A-grade
path for `fire` in the corpus). Doha, Qatar absolute_extreme ("closing off the evaporative
cooling that makes extreme dry heat survivable" = declarative survivability-mechanism
statement, POSITIVE — the sharpest `absolute_extreme` close yet, still capped at B by
P_tier). Johannesburg air_quality_hazard ("concentrating it through the day" = accumulation
trajectory, not a named consequence — FAILING, same resolution/trajectory subtype as Jun
24's Al Aḥmadī "by evening"). Phalodi dust_event ("wash the column clean" = resolution-form,
FAILING, same subtype as every prior dust_event close). Urumqi dust_event, 3rd instance
("the topography traps it" = resolution-form, FAILING, near-verbatim repeat of its own prior
two closes). P_close now confirmed across 14 signal types (unchanged — no new type this
cycle).
**Last seen:** Dec 11 (satellite_precipitation_report Tuen Mun closes on "— one grid cell, not a city-wide total", the same disclaimer close as Macau word for word, +1 graded cycle; so the caveat close is the type's template on named-place bundles, 2/2. Bolivia, same cycle, has no close and ends on the date: weak form, and the better of the two). Prior Dec 10 (satellite_precipitation_report Macau closes on "— one grid cell, not a city-wide total", disclaimer subtype, +1 graded cycle; third type to close on a caveat after the two coastal drafts; here the caveat also restates a scope the sentence has already given). Prior Dec 3 (observed_metar_contrast Yakutsk/Newman ends on the timestamp, no close; weak, +1 graded cycle; same as the four graded card instances Nov 18–21). Prior Nov 28 (coastal_observed_report Battery closes on "(preliminary, NOAA)" — parenthetical disclaimer, +1 graded cycle; posted Baltimore moves attribution to the front and ends on the residual, the first coastal text without the caveat close). Prior Nov 26 (coastal_observed_report Charleston closes on "preliminary NOAA reading" — disclaimer subtype, +1 graded cycle; 15th signal type). Prior Nov 21 (observed_metar_contrast Tete/Magadan ends on the gap — +1 cycle, weak; folded into P_metar_card). Prior Nov 20 (observed_metar_contrast Shepherd Bay/Tete ends on the gap — +1 cycle, weak; fix for this type folded into P_metar_card). Prior Nov 19 (observed_metar_contrast Nouakchott/Yakutsk ends on the gap — +1 cycle, weak, same caveat as Nov 18). Prior Nov 18 (observed_metar_contrast Sarh/Yakutsk ends on the gap, no close past it — +1 cycle, weak: for a pure juxtaposition the gap may be the right close; operator may want to exempt this type). Prior Nov 17 (observed_metar_contrast Saint Louis/Yakutsk closeless — ends on a source tag + URL, +1 cycle; Nov 9 Shymkent hot10 closeless, +1). Prior Nov 4 (hot10 Verkhoyansk closeless, +1 cycle). Prior Oct 31 (0 positive of 4; disclaimer close on Urumqi [3], none on the rest; cycle count +1). Prior Oct 28 (0 positive, 12 failing across 15 drafts: disclaimer closes [4]/[6]/[8], source-credit closes [2]/[3], no close on the rest). Cycle count +1.

**Proposed fix (PROMPT LANGUAGE — surgical):** Add to `src/two_bot/prompts/writer_prompt.py`
in the system-clause / second-sentence guidance section (near the "delete the system clause"
test already present from PR #85):

> When the second sentence closes on a mechanism, name the consequence directly — don't
> imply it, and don't stop at the mechanism. "Drain heat fast enough to frost gardens in
> June" beats "threaten gardens well into early summer." "Rain sheets across the surface"
> beats "sheets across the surface instead." "Cold pools here on clear nights, breaking
> June records" beats "tundra terrain offers no shelter from cold air pooling." The
> consequence lands in ≤5 words. Test: can you state it as a verb phrase (frost / flood /
> strand / kill / pool / fail)? If yes, do it. Mechanism without consequence is the C form;
> implied consequence is the B+ form; declarative consequence is the A form.

**Expected impact:** B+ → A- lift for ecosystem-specificity drafts where the mechanism is
correct but the close is soft. Jun 15 retroactive confirms: the gap is consistent across 5 A-
drafts from 4 signal types (precipitation_extreme, monthly_low, coral, fire-suppression).
The one A in the batch (Nauru) uses the declarative form directly.

**Status:** Drafted. Awaiting human implementation. Highest-leverage active proposal in this
plan: 16 cycles of evidence, 35+ drafts, same gap to A across every signal type it's been
observed in (precipitation_extreme, monthly_low, coral, fire, all_time_high, monthly_high,
air_quality_hazard, dust_event, regional_sst_anomaly, marine_heatwave, regional_anomaly,
absolute_extreme, fire_footprint, cyclone_rapid_intensification — 14 confirmed types). The
permafrost-carbon fire mechanic (4 instances, all B+/A-) is the clearest existence-proof in
the corpus that a declarative-consequence close reliably lifts a draft once the mechanism is
already sound.

### P_event_sat — same event produces multiple drafts across types and cycles

**Observed:** Oct 28 — Isaias ×3 ([5], [10], [11] across rapid_intensification and tier_crossing),
Shah Alam + Klang (identical ~152 µg/m³ forecast), Guam ×2 (identical text), Quetta/Arequipa
template twins. 7 of 15 drafts redundant with another in the queue.
**Cycles observed:** Oct 28, Oct 31, Nov 6, Nov 18, Nov 19, Nov 20, Nov 21, Nov 22, Nov 23, Nov 24, Nov 26, Nov 30, Dec 2, Dec 3, Dec 4, Dec 6, Dec 7, Dec 8, Dec 9, Dec 10, Dec 11, Dec 12, Dec 15, Dec 16, Dec 17, Dec 19, Dec 24, Dec 25, Dec 27, Dec 28, Dec 29, Jan 1, Jan 2 (33 cycles; Jan 2 = observational, killed, weak, nothing posted: the US rain cell at (37.05, -118.35) for 31 Dec [event `rain_report_imerg_cell_616_1270_2026-12-31`, 189.6 mm, 81 against 72] took the single writer slot on three consecutive runs [Jan 1 19:50Z, 22:12Z, Jan 2 05:56Z], unchanged bundle hash, two text hashes, killed `rainfall_country_required` ×3 at the local fact check; the neighbouring cell at (36.95, -118.35) was held at `triage_cap` each run; Jan 1 = observational, killed, weak, nothing posted: the US rain cell at (37.85, -120.15) for 30 Dec [event `rain_report_imerg_cell_598_1278_2026-12-30`, 168.6 mm, 81 against 72] took the single writer slot on three of four attempts [Dec 31 16:19Z, 19:49Z, Jan 1 11:30Z], unchanged bundle hash, three different texts, killed `rainfall_country_required`, `weak_signal`, `rainfall_country_required`; the fourth attempt [Jan 1 01:21Z] went to the neighbouring cell at (38.15, -119.85) of the same storm [event `rain_report_imerg_cell_601_1281_2026-12-30`, 172.5 mm], killed `rainfall_country_required`; Dec 29 = observational, killed, weak, nothing posted: the Bolivia rain cell at (-17.85, -64.55) for 27 Dec [event `rain_report_imerg_cell_1154_721_2026-12-27`, 195.2 mm, 81 against 72] took the single writer slot on three consecutive runs [Dec 28 18:55Z, 22:26Z, Dec 29 02:55Z], identical text hash and bundle hash, killed at the critic each time, `missing_qualifier` ×3; no deferral; Dec 28 = observational, killed, weak, nothing posted: the Argentina rain cell at (-29.05, -63.85) for 26 Dec [event `rain_report_imerg_cell_1161_609_2026-12-26`, 154.8 mm, 81 against 72] took the single writer slot on four consecutive runs [Dec 27 15:17Z, 18:03Z, 20:36Z, Dec 28 02:59Z], identical text hash and bundle hash, killed at the critic each time, `unnecessary_prose` ×2 then `missing_qualifier` ×2; #963 then held it at `negative_cache` and the fifth run [Dec 28 06:07Z] gave the slot to the adjacent cell at (-29.15, -64.05) [event `rain_report_imerg_cell_1159_608_2026-12-26`, 161.5 mm], same sentence, killed `missing_qualifier`; Dec 27 = observational, killed, weak, nothing posted: the Argentina rain cell at (-26.05, -65.45) for 25 Dec [event `rain_report_imerg_cell_1145_639_2026-12-25`, 186 mm, 81 against 72], first attempted Dec 26 14:52Z, took the single writer slot on three more runs [Dec 26 17:40Z, 23:37Z, Dec 27 05:32Z] on the same bundle hash; identical text hash on those three [the #963 sentence], killed at the critic each time, `missing_qualifier` ×1 and `unnecessary_prose` ×2; two more Argentina cells for the same day held at `triage_cap` in all three; Dec 25 = observational, killed, weak, nothing posted: the Mozambique rain cell at (-23.55, 33.45) for 23 Dec [event `rain_report_imerg_cell_2134_664_2026-12-23`, 174.6 mm, 81 against 72] took the single writer slot on five consecutive runs [Dec 24 15:39Z, 18:43Z, 21:15Z, Dec 25 03:00Z, 05:49Z], identical text hash and bundle hash each time, killed at the critic each time, `weak_signal` ×4 and `missing_qualifier` ×1; no second rain cell in the slate; Dec 24 = observational, killed, weak, nothing posted: the Argentina rain cell at (-30.75, -61.25) for 22 Dec [event `rain_report_imerg_cell_1187_592_2026-12-22`, 227.6 mm, 81 against 72] took the single writer slot on six consecutive runs [Dec 23 15:44Z, 18:59Z, 21:16Z, Dec 24 02:28Z, 05:55Z, 11:45Z], identical text hash and bundle hash on the five that reached the critic, `missing_qualifier` ×5, safety unavailable ×1; two more Argentina cells for the same day, ~160 km off, held at `triage_cap` in all six; Dec 19 = observational, killed, weak, nothing posted from it: the Anchorage, AK gauge [event `coastal_report_9455920_2026-12-18`] took the writer slot twice, Dec 18 02:15Z [0.521 m, 62 against 60] and 17:44Z [0.645 m, 64 against 60], and returned one sentence with the clock changed, "about 2 ft above the predicted tide", critic `weak_signal` both times; first coastal instance of the retry shape; Dec 17 = observational, killed, weak, nothing posted: the Bolivia rain cell at (-17.25, -65.15) for 15 Dec took the single writer slot on four consecutive runs [Dec 16 21:04Z, 23:03Z, Dec 17 05:43Z, 11:39Z], identical text hash and bundle hash each time, killed at the critic each time, `missing_qualifier` once then `weak_signal` ×3, 81 against 72; it is the same 0.1° cell as the pending Bolivia draft for 9 Dec; Dec 16 = observational, killed, weak, nothing posted: the Brazil rain cell at (-28.55, -53.95) for 14 Dec took the single writer slot on four consecutive runs [Dec 15 17:04Z, Dec 16 02:57Z, 03:43Z, 05:58Z], identical text hash and bundle hash each time, killed at the critic each time, `weak_signal`, 81 against 72; a second Brazil cell ~110 km away for the same day was capped behind it all four times; Dec 15 = observational, killed, weak, nothing posted: the Peru rain cell `rain_report_imerg_cell` at (-13.45, -70.55) for 13 Dec took the single writer slot on three consecutive runs [Dec 14 23:25Z, Dec 15 05:01Z, 10:06Z], returned the same sentence each time and was killed at the critic each time, `weak_signal`, 81 against 72; Baltimore coastal was capped behind it twice; same retry shape as Brazil, The Battery and Boston; Dec 12 = observational, weak, nothing posted: Boston `coastal_observed_report` took the single writer slot at Dec 11 15:48Z and Dec 12 01:27Z under two dated event ids and produced one sentence twice, clock aside, both killed at the critic; Macau is pending as a daily cell [8 Dec] and logged as a 7-day `precipitation_extreme` row in all four runs; a Madagascar cell was nominated and capped four times behind the three pending rain drafts; Dec 11 = graded, pending, not posted: Macau [8 Dec, 263 mm] and Tuen Mun [9 Dec, 176 mm] are two `satellite_precipitation_report` drafts from opposite shores of the Pearl River estuary on consecutive days, pending together and written in one sentence shape; a second Hong Kong cell for 9 Dec [`...pl0224...`] was capped behind them by `pending_type_cap=3` and Hong Kong's 3-day total is in the log as `precipitation_extreme`; four event ids for what a reader would take as one wet spell, so if both pending texts are approved the timeline carries the same sentence twice with the place and the figure swapped. Dec 10 = weak, nothing repeated on the timeline: the Macau rain of 8 Dec is in the log under two types, the pending 1-day `satellite_precipitation_report` and a 3-day `precipitation_extreme` row [score 75, no arming route] in four runs, so if that type is ever armed the same cell yields two texts; Shepherd Bay was a gust candidate three times in 31h [held Dec 9 01:51Z, capped 17:51Z, posted Dec 10 08:19Z]; Yakutsk returned as the cold half and Learmonth as the warm half ~25h after the killed Mirny/Learmonth text. Dec 9 = observational, killed, weak: Mirny took the pair writer slot on three consecutive runs [Dec 8 17:10Z with Teresina, Dec 9 01:49Z with Learmonth, 12:58Z with Kayes] and all three texts were killed at fact-check on a checker encoding fault, so nothing posted; had they passed, three Mirny pairs in 20 hours, each inside the proposed 24h anchor-station key; Teresina is in a pair text for the 4th time. Dec 8 = observational, weak: Baltimore `coastal_report_8574680_2026-12-07` was capped behind The Battery at 07:56Z, retried at 16:14Z and posted; Iqaluit [posted Dec 8 02:02Z] and Lethbridge [killed 10:53Z] put two Canadian airport gusts in the writer slot nine hours apart; of the four capped pairs, two carry Mirny and two carry Yakutsk, and Mirny/Newman reuses the warm half of the pending Dec 3 draft. Dec 7 = observational, killed, weak: The Battery `coastal_report_8518750_2026-12-07` took the writer slot on consecutive runs [03:50Z, 07:56Z] and was killed at fact-check both times, the second with Baltimore capped behind it; same retry shape as the Brazil rain cell. Nothing posted, so no station or region repeat in copy. Dec 6 = observational, posted, weak: Sarh/Mirny posted Dec 6 13:22Z, 77°C. Mirny is the cold half for the 2nd time in ~51h [Dec 4 10:19Z] and of two capped candidates in between [Teresina/Mirny, Mirny/Alice Springs]; the 2-per-7d station cap allows it and Mirny is now at the cap. Yakutsk/Newman returned as a new candidate Dec 6 10:40Z with its Dec 3 draft still pending; held by `triage_cap`, not by dedupe. Cold half Russian Far East on 9/9 posted pairs [Yakutsk ×6, Magadan, Mirny ×2]. Also one Brazil rain cell retried by the writer on four consecutive runs, killed each time, none pending. Dec 4 = observational, posted, weak: Mirny/Kalgoorlie posted Dec 4 10:19Z, 75°C. No station repeats, but Mirny is in the same republic as Yakutsk and Kalgoorlie the same state as Newman, and the Yakutsk/Newman draft did not post [`awc_http_502`, still pending]. Cold half is Russian Far East on 8/8 posted pairs [Yakutsk ×6, Magadan, Mirny]; warm half Australian on 4/8. The one off-pattern text, Taloyoak/San Miguel at 63°C, was critic-killed `weak_signal`. Dec 3 = graded draft, auto-approve armed: Yakutsk/Newman drafted 15:05Z after a `triage_cap` hold at 13:52Z. Yakutsk is the cold half of 7 of 8 pairs if it posts. Newman was the warm half of the Nov 28 Magadan/Newman post, same 71°C gap, ~127h earlier. Not an identical pair, and each station has one post inside 7 days [Yakutsk Nov 30, Newman Nov 28], so neither the pair key nor the 2-per-7d cap holds it. Correction: the three Teresina/Yakutsk gaps were 72/70/73°C, not 72/72/73. Dec 2 = observational, posted: Teresina/Yakutsk posted Nov 30 21:22Z, the 3rd post of that exact pair [Nov 21, Nov 26], ~117h after the 2nd; gaps 72/72/73°C. Yakutsk is the cold half of 6/7 posted pairs and of 3 capped candidates Dec 1–2 [Cook Isl/Penrhyn, Newman ×2]. The 7-day identical-pair key would have held the post; the 2-per-7d station cap would not, since only the Nov 26 post fell inside 7 days. Coastal: Los Angeles `9410660` was a candidate 3× in ~26h [2 capped, 1 fact-check-killed]. Nov 30 = observational, killed candidates: Valledupar/Yakutsk drafted Nov 29 20:31Z, ~92h after Teresina, critic `weak_signal`; Yakutsk/Learmonth `triage_cap` Nov 30. Yakutsk already had 2 posts in the prior 7 days [Nov 23, Nov 26], so the proposed 2-per-7d cap would have held it before the model ran. Nov 26 = observational, posted: Teresina/Yakutsk posted Nov 26 00:19Z, the same pair as Nov 21 19:18Z, ~101h apart; Yakutsk's 5th post, ~61h after Tambacounda. Both clear the 48h key. Yakutsk was also the cold half of 2 capped Nov 25 candidates [Tete, Cook Isl/Manihiki]. Coastal: Charleston `8665530` was a capped candidate Nov 25 before drafting Nov 26. Nov 24 = observational, killed candidate: Kayes/Yakutsk drafted 14:48Z, ~27h after the Tambacounda post; critic killed it `weak_signal`, so the repeat was caught at model cost rather than by a station key; Yakutsk 12/14 pair texts. Nov 23 = observational, posted draft: Tambacounda/Yakutsk at 11:20Z, ~40h after Teresina; Yakutsk is the cold half of 4/4 posts, intervals ~29h/~36h/~40h — all clear 24h, none clears 48h; Yakutsk 11/13 pairs. Senegal repeats as warm-half country [Saint Louis Nov 17]. Nov 22 = observational, posted draft: Yakutsk is the cold half of all 3 posted METAR pairs [Nov 19 01:56Z, Nov 20 07:10Z, Teresina Nov 21 19:18Z], ~29h and ~36h apart, so a 24h key misses them; Yakutsk 10/12. Nov 21 = warm-anchor subtype: Tete, Mozambique is the warm half of 2 pairs in ~23h [Shepherd Bay Nov 20 13:42Z, Magadan Nov 21 12:36Z]; Yakutsk 9/11. Nov 20 = the same airport pair, Kununurra/Yakutsk, auto-posted twice in ~29h [Nov 19 01:56Z, Nov 20 07:10Z]; the writer called the repeat material because the gap widened 69→73°C. Yakutsk 9/10 pairs; Shepherd Bay/Tete is the first without it. Nov 19 = Yakutsk now 7/7 pairs, 3 inside 22h [Sarh Nov 18 14:36Z, Kununurra Nov 19 01:55Z — posted, Nouakchott Nov 19 12:58Z]; the 24h anchor-station key would have held Nouakchott. Nov 18 = new subtype, fixed anchor station: Yakutsk is the cold half of 5/5 `observed_metar_contrast` pairs in ~25h [Saint Louis, Neiva, Mount Isa, Kununurra, Sarh] — distinct event_ids, so dedupe can't see it; Oct 31 = Riyadh dust_event + air_quality_hazard, same city/day; Nov 6 = 4th Riyadh dust draft since Oct 28, cross-day repeat).
**Last seen:** Jan 2. Jan 2: counted, weak. Three writer attempts in three runs, all one US rain cell for 31 Dec (see Cycles observed), all stopped at the local fact check with the same code. No rotation: #927 moves the slot after a critic kill and did not move it here, so the neighbouring cell sat at `triage_cap` three times. No deferral: `writer_negative_cache` empty at the pull, #963 counts `missing_qualifier` only. Two of the three calls returned a byte-identical text. Jan 1: counted, weak. Four writer attempts in six runs, all one Sierra Nevada storm for 30 Dec (see Cycles observed). #927 rotated once: after the `weak_signal` kill the next slot went to the neighbouring cell, and the slot after that went back to the first cell. The three local fact-check kills wrote no deferral (`writer_negative_cache` empty at the pull), so a text that fails a deterministic check can be retried every run until the frame expires. #963's deferral counts `missing_qualifier` only and was not exercised. Unseen count resets to zero. Dec 31: not seen, not counted (2nd unseen cycle). No writer attempt in four runs; the 29 Dec IMERG frame promoted no cell, so again no event held a slot and the deferral was not exercised. Dec 30: not seen, not counted (1st unseen cycle). No writer attempt in three runs; the 28 Dec IMERG frame promoted no cell, so no event held a slot and the deferral was not exercised. Dec 29: counted, weak. Three writer attempts in four runs, all one Bolivia rain cell for 27 Dec on an unchanged text and bundle (see Cycles observed), all `missing_qualifier`. This is the case #963 covers and its deferral did not fire: the `writer_negative_cache` entry for the event changed key and `epoch` between the first kill (0.9.109.242) and the second (0.9.109.244), so the per-epoch count ran 1, 1, 2 instead of 1, 2, hold. Cause inferred from the cache entries, not logged. The count reached two at Dec 29 02:57Z; the fourth run could not test it because the 27 Dec frame had expired (`rainfall_completed_window_expired`), and by that write the entry showed one kill again. Net effect of the deferral this cycle: none, three calls on one hash. Dec 28: counted, weak. Five writer attempts in six runs, all on one Argentina storm for 26 Dec (see Cycles observed). #963's deferral fired for the first time: the first cell was held at `negative_cache` at Dec 28 06:09Z once it had two `missing_qualifier` kills on unchanged inputs. That took four calls, because the first two kills were `unnecessary_prose` and did not count. The deferral is keyed to the event, so the slot went to the neighbouring cell, which `triage_cap` had held for four runs; it carried the same sentence and drew the same kill. Net effect of the deferral this cycle: zero calls saved, one extra cell attempted. No attempt in the sixth run (no grid-cell rows in the rainfall nomination; the deferral had expired at 08:39Z). Dec 27: counted, weak. Three writer attempts in four runs, all the Dec 26 Argentina rain cell on an unchanged bundle (see Cycles observed); four attempts on the event across two cycles. #963 was live for all three: its deferral needs two fresh `missing_qualifier` rejections of the same copy, and the new copy drew one `missing_qualifier` and two `unnecessary_prose`. The fourth run made no attempt because IMERG promoted nothing, not because anything deferred (inferred; `writer_negative_cache` is empty at the pull). Dec 26: not counted. One writer attempt in six runs (a new Argentina rain cell at (-26.05, -65.45) for 25 Dec, event `rain_report_imerg_cell_1145_639_2026-12-25`, 186 mm, killed `missing_qualifier` at Dec 26 14:54Z), so no repeat inside the cycle. It was drafted in the last run before the pull; a retry on an unchanged bundle would show Dec 27. Two more cells from the same storm were held at `triage_cap` (`global_cap=1`), which is the cap doing the same-event dedupe. Mozambique did not return (its frame left the slate). Dec 25: counted, weak. Five writer attempts in six runs, all one Mozambique rain cell on an unchanged bundle (see Cycles observed). #927 was live and four of the five kills were `weak_signal`, the case it covers; the cell came back anyway. Likely reading: #927 hands the slot to another eligible rain candidate and there was none (the only other IMERG row was the Podgorica multi-day total, no arming route). No `triage_cap` row was logged, so that is inferred, not shown. Dec 24: counted, weak. Six writer attempts in six runs, all one Argentina rain cell on an unchanged bundle (see Cycles observed). #927 was live and did not rotate past it: the kills were `missing_qualifier`, not `weak_signal`. Nothing else was eligible for the slot except the two capped Argentina cells. Dec 23: not counted. No writer attempt in six runs, so no repeat was possible. Dec 22: not counted. No writer attempt in six runs, so no repeat was possible. Dec 21: not counted. One writer text in four runs (Seattle coastal, posted), no retry of an event inside the cycle. Seattle repeats its own Nov 30 post in gauge and amount ("about 2 ft", 0.523 m against 0.5 m), 21 days apart on a new event id; outside the 24h/48h windows this proposal names, so logged in the corpus only. Dec 20: not counted. No writer attempt in six runs, so no repeat was possible; Anchorage did not return. Dec 19: counted, weak. Two writer texts in six runs, both coastal; Anchorage repeats its own Dec 18 02:15Z event with the same sentence and a new clock (see Cycles observed). Virginia Key is a new gauge and posted; not a repeat. No rain cell cleared, so #927 is still unexercised, and #927 does not cover coastal rejections. Dec 18: not counted. One writer text in six runs (Anchorage coastal), a new gauge, no repeat of an event, station or cell; no rain cell was offered (IMERG fetch failed four runs, nothing promoted in two). #927 (rotate past unchanged weak-signal rainfall rejections) landed on main this cycle and targets the retry shape; not exercised. Dec 14: not counted. Two coastal texts (Galveston, Charleston) are different gauges and neither repeats a prior draft. Log only: the Pearl River wet spell is still two pending daily cells plus six 7-day `precipitation_extreme` rows a run (3-day rows gone). Dec 13: not counted (no writer text in five runs). Log only: the Pearl River wet spell is two pending daily cells [Macau 8 Dec, Tuen Mun 9 Dec] plus twelve 3-day and 7-day `precipitation_extreme` rows a run across seven Hong Kong/Macau place names, Tuen Mun and Macau among them; a Peru cell [11 Dec] was nominated and capped four times.
**Proposed fix (PROMPT/CONFIG LANGUAGE — surgical):** Widen the per-event dedupe key so one named
storm / one metro-area forecast yields at most one pending draft regardless of signal subtype.
Nov 18 addendum: for METAR pairs, treat the anchor station as part of the dedupe key over a 24h window
(at most one pair per station per day), so the feed doesn't read as one tweet with the warm city swapped.
Nov 20 addendum: a wider gap on an already-posted pair is not a material update. In the writer/critic
novelty check, a repeat airport pair inside 48h is a duplicate whatever its gap.
Nov 21 addendum: the 24h station key applies to both stations in the pair, warm or cold (Tete repeated as
the warm half; the Nov 18 wording only names the anchor).
Nov 22 addendum: widen the per-station window from 24h to 48h, matching the Nov 20 pair rule. Yakutsk posted
three times in ~66h with each gap over 24h, so a 24h key would have passed all three.
Nov 26 addendum: 48h isn't enough either. Teresina/Yakutsk repeated at ~101h and Yakutsk's 5th post came at ~61h.
Use a 7-day key for an identical airport pair, and cap any one station at 2 posts per 7 days. Yakutsk is the
coldest METAR station in the feed most days this season, so without a cap it will anchor nearly every pair.
Dec 2 addendum: of the two Nov 26 rules, the identical-pair key is the one that matters first. It alone would
have stopped the Nov 30 Teresina/Yakutsk post. Consider 14 days for the pair key: the Nov 21 and Nov 30 posts are
9 days apart and read the same.
Dec 3 addendum: no change to the keys. Yakutsk/Newman passes both and still reads like the Nov 28 post
(same warm station, same 71°C). Tightening the station cap to catch it would starve the type; the sameness is
the card layout, so P_metar_card is the fix for this case.
Dec 4 addendum: still no change to the keys. Mirny/Kalgoorlie is a region-level repeat, which no station key
catches. The critic's `weak_signal` floor (kills at 63°C and 67°C, nothing under 69°C posted) is part of why
only Siberia-vs-tropics pairs get through in December. Note for the operator, not a proposal to move the floor.
Dec 6 addendum: when a pair is already pending (posted or not), the same pair should not come back as a new
candidate. Yakutsk/Newman did, three days on. Extend the identical-pair key to cover pending drafts as well
as posted ones.
Dec 11 addendum: for `satellite_precipitation_report`, treat cells in the same or adjacent named places on
consecutive UTC days as one event for the pending queue: keep the larger figure, hold the other. With
`pending_type_cap=3` a single wet spell can otherwise fill the type's whole allowance (it did: Macau, Tuen Mun,
and a second Hong Kong cell waiting).
Dec 15 addendum: no change to the keys. The retry case is now four events on three types (Brazil, The
Battery, Boston, Peru). Stated as novelty language for the pre-writer check, not a new mechanism: a candidate
whose event id and bundle are unchanged since a critic kill is not new, and should not take the writer slot
again. Peru's three attempts held Baltimore out twice.
Dec 16 addendum: #925 (0.9.109.205) covers the second half of that: a standalone rain cell now yields the
slot to any other eligible event. The first half is open. Brazil was retried four times with nothing else
eligible. Also, the Dec 11 adjacent-cell rule applies to cell-only bundles too: the two Brazil cells for
14 Dec are ~110 km apart and would have been two drafts of one storm had either passed.
Dec 17 addendum: the first half is still open. Bolivia was retried four times with nothing else eligible;
three events and eleven attempts now on the #923 sentence. One more case for the key: the same cell on two
days (Bolivia 9 Dec pending, 15 Dec drafted). Different events, correctly; had both reached pending they
would read as one tweet twice, a week apart, with only the figure changed.
Dec 24 addendum: the Dec 15 wording still stands and #927 covers half of it. A candidate whose event id and
bundle are unchanged since a critic kill is not new whatever the kill reason; Argentina was retried six times
on `missing_qualifier`. Four rain events and seventeen attempts now on the #923 sentence. The Dec 11
adjacent-cell rule would also have helped here: three Argentina cells for 22 Dec were in the slate each run,
and the bundle now counts neighbouring cells itself (`nearby_qualified_cells`), so the three are one story.
Dec 25 addendum: Mozambique is the case #927 was written for (`weak_signal`, unchanged bundle) and it was
retried five times. Rotation only helps when a second candidate exists. The Dec 15 wording covers this: hold
an event whose id and bundle hash are unchanged since a critic kill, whether or not anything else wants the
slot. An empty slot costs nothing; five identical calls cost five. Also: the critic returned two kill codes
for one text and one bundle (as on Dec 17), so a rule keyed on the kill code will behave by chance. Key on
the kill, not the reason. Five rain events and twenty-two attempts now on the #923 sentence.
Dec 26 addendum: nothing to add to the fix. Sixth rain event, twenty-three attempts. One observation for
whoever reads a critic response: the adjacent-cells sentence has drawn `missing_qualifier` 6/6 (Argentina
Dec 24 ×5, Argentina Dec 26 ×1) against 2/9 for the plain sentence (Bolivia Dec 17, Mozambique Dec 25). Small counts, unstable code; a lead, not
a finding.
Dec 29 addendum: a third limit. The deferral count does not appear to survive a release: three
`missing_qualifier` kills of one text hash and one bundle hash, split 1 and 2 across 0.9.109.242 and
0.9.109.244, and no hold. Suggested wording for the rule, nothing more: key the count on the text and bundle
hash alone, so a deploy that changes neither does not restart it. With the two Dec 28 points that makes
three: any kill code, adjacent cells of one frame, and across releases. Eighth rain event, thirty-four
attempts, the #963 sentence 0/11 (`missing_qualifier` ×7, `unnecessary_prose` ×4). Separately, for whoever
reads the kill codes: the critic call is requested as `gemini-2.5-pro` and resolved as `gemini-3.8-flash`.
Dec 28 addendum: the deferral now has one firing on record, and it shows two limits. First, the count is
per code: four kills of one text and one bundle were needed (`unnecessary_prose` ×2, `missing_qualifier` ×2)
where a count of kills on the unchanged hash would have stopped at two. Second, the key is the cell: with the
first cell parked, the adjacent cell of the same frame took the slot and the same sentence was killed again.
Suggested wording for the rule, nothing more: count critic kills of an unchanged text and bundle hash whatever
the code, and let a deferral on one cell cover the `nearby_qualified_cells` of the same frame. Seventh rain
event, thirty-one attempts, the #963 sentence 0/8 (`missing_qualifier` ×4, `unnecessary_prose` ×4).
Dec 27 addendum: #963 implements a narrow form of this for rain (defer after two fresh `missing_qualifier`
kills of the same copy and inputs). Its first cycle shows the gap the Dec 25 addendum named: one text, one
bundle, three kills, two codes (`missing_qualifier` ×1, `unnecessary_prose` ×2), so the per-reason count never
reached two and the third call was made anyway. Suggested wording change to the rule, nothing more: count
critic kills of an unchanged text and bundle hash, whatever the code. Sixth rain event, twenty-six attempts.
The Dec 26 lead (adjacent-cells sentence draws `missing_qualifier`) is weaker: the rewritten sentence drew it
once in three.
**Expected impact:** Queue clarity; removes ~half of the redundant drafts. Now that METAR pairs post
(Nov 19), it also keeps repeat-anchor tweets off the timeline.
**Status:** Drafted. Evidenced across 16 cycles; repeats are reaching the timeline (the same pair posted Nov 21, Nov 26 and Nov 30). Ready for operator review.

### ~~P_sat_rain~~ — satellite_precipitation_report stacks qualifiers on one figure (was: raw coordinates and the product name) — **ADDRESSED 2026-12-14 (PR #923, compact reference sentence; 3 confirming cycles, all cell-only; named-place text not yet seen)**

**Observed:** Dec 2, Madagascar (precheck-killed ×2): "a NASA IMERG satellite estimate puts one grid cell near
(-17.05°, 46.95°) at ~167 mm"; "Madagascar (inland, ~17°S/47°E): one IMERG satellite grid cell estimated ~167 mm
(6.6 in)". Dec 6, Brazil (critic-killed ×1, fact-check-killed ×2), one event across three runs: "in one grid
cell near (-5.05, -56.85) over the 24 hours of 4 Dec UTC"; "Brazil (near 5°S, 57°W): ~165 mm (6.5 in)
water-equivalent precipitation estimated in one IMERG satellite grid cell"; "Brazil (near -5.05°N, -56.85°W):
NASA IMERG satellite estimate put water-equivalent precipitation at ~165 mm". Five texts, five ways of writing
the location, one of them wrong (a negative latitude labelled north, a negative longitude labelled west).
Product name in copy on all five. "water-equivalent precipitation" on all three Brazil texts. The bundle gives
the writer a country, a coordinate pair and "One 0.1-degree grid cell", and the local check requires the point
scope to be stated, so some of this is forced. The coordinate form and the product-name repetition are not.
Dec 10, Macau (pending, graded B-), the first text to survive: "Near Macau, Macao: NASA IMERG satellite
estimates ~263 mm (~10.4 in) of water-equivalent precipitation in the 24 hours of 8 Dec UTC — one grid cell,
not a city-wide total." The bundle now carries a place name, so the coordinates are gone and the mis-signed
form can't recur on a text like this. What is left is the qualifier load: six hedges on one figure. The
writer's reasoning names five as required ("estimate, satellite, water-equivalent, one grid cell, UTC date").
The rest is its own: a tilde on each unit on top of "estimates", the scope said twice with the second half as
the close, the product name in the sentence, and the `location, country` label printed as "Macau, Macao". The
text came to 203 scalars with its link and was held `automatic_text_over_200_scalars`.
Dec 11, two more, both pending, both B-. Tuen Mun: "Near Tuen Mun, Hong Kong: NASA IMERG satellite estimates
~176 mm (~6.9 in) of water-equivalent precipitation in 24 hours on 9 Dec UTC — one grid cell, not a city-wide
total." The Macau sentence with the place, figure and date changed; 205 scalars, same hold. So on named-place
bundles the qualifier stack is a template, 2/2, not a one-off. Bolivia: "Bolivia (one IMERG grid cell,
~17°S/65°W): NASA satellite estimates ~159 mm (~6.3 in) water-equivalent precipitation in 24 hours on 9 Dec
UTC." The cell-only bundle (`map_region` and a coordinate pair, no place). Scope once, no restated-scope close,
coordinates as whole degrees with hemisphere letters and correct. Faults: three tildes, the scope parenthesis
ahead of the number, source credited twice ("IMERG", "NASA satellite"). 174 scalars, so it cleared the hold,
was auto-approved and sent at 02:37Z; the send failed with `publish_outcome: unknown`. The date phrase is
fixed upstream: "in 24 hours on 9 Dec UTC" on both, per 0.9.109.199.
**Cycles observed:** Dec 2, Dec 6, Dec 10, Dec 11, Jan 1 (5 cycles; Dec 2, Dec 6 and Jan 1 observational, Jan 1
weak and on the older coordinates/product-name form only; Dec 10 and Dec 11
graded; 8 texts from 5 events: 5 killed, 3 pending at B-; none confirmed posted).
**Last seen:** Jan 1 (weak, older form). Jan 2: **not seen, with text.** Three texts on one US cell for 31 Dec: no coordinates, no product name, no tilde, each qualifier once. The Jan 1 sighting stays single; status stays addressed. All three killed on the region name (see P_rain_region), so none reached the critic. One-decimal mm, no inches; cell-only bundle, named-place text still outstanding. Jan 1: **seen, with text, killed.** Four texts on two US cells for 30 Dec, none of them the reference sentence. Two carry decimal coordinates in parentheses ("in the US (38.15°N, 119.85°W)", "in the US (37.85°N, 120.15°W)"), one carries the product name ("NASA satellites (IMERG)"). Hemisphere letters correct, no sign error. No tilde, no restated scope, each qualifier once, so the qualifier stack itself did not return. All four also moved the attribution behind an em dash. The confirming run ends at nine cycles. Status stays addressed: one cycle, killed texts, and the departure from the reference has a likely outside trigger (see P_rain_region). Reopen on a second sighting. One-decimal mm, no inches; cell-only bundle again, so the named-place text is still outstanding. Dec 31: not seen, no text (no rain cell promoted; nine confirming cycles stands). Dec 30: not seen, no text (no rain cell promoted; nine confirming cycles stands). Dec 29: **not seen, with text; 9th confirming cycle.** Bolivia, one cell for 27 Dec, three runs, one text in the #963 sentence: "Bolivia: NASA satellites estimate 195.2 mm of water-equivalent precipitation in one grid cell and at least 150 mm in each of 3 adjacent cells in 24h on 27 Dec UTC." Each qualifier once, no tilde, no restated scope. 163 characters before the link; killed at the critic three times (`missing_qualifier` ×3). One-decimal mm, no inches; cell-only bundle a ninth cycle, so the named-place text is still outstanding. Dec 28: **not seen, with text; 8th confirming cycle.** Argentina, two adjacent cells for 26 Dec, five runs, two texts in the #963 sentence: "Argentina: NASA satellites estimate 154.8 mm of water-equivalent precipitation in one grid cell and at least 150 mm in each of 2 adjacent cells in 24h on 26 Dec UTC." and the same with "161.5 mm" and "3 adjacent cells". Each qualifier once, no tilde, no restated scope. 165 characters before the link; killed at the critic five times (`unnecessary_prose` ×2, `missing_qualifier` ×3). One-decimal mm is back (the Dec 26–27 whole number was the bundle value 186.0); no inches; cell-only bundle an eighth cycle, so the named-place text is still outstanding. Dec 27: **not seen, with text; 7th confirming cycle.** Argentina (the Dec 26 cell), three runs, one sentence: "Argentina: NASA satellites estimate 186 mm of water-equivalent precipitation in one grid cell and at least 150 mm in each of 3 adjacent cells in 24h on 25 Dec UTC." The #963 rewrite: country and attribution lead, "in each of" added. Each qualifier once, no tilde, no restated scope. 160 characters before the link; killed at the critic three times (`missing_qualifier` ×1, `unnecessary_prose` ×2). No inches as before; cell-only bundle a seventh time, so the named-place text is still outstanding. Dec 26: **not seen, with text; 6th confirming cycle.** Argentina, one run, one sentence: "186 mm of water-equivalent precipitation in one grid cell in Argentina and at least 150 mm in 3 adjacent cells in 24h on 25 Dec UTC, NASA satellites estimate." The Dec 24 sentence with figure, neighbour count and date swapped (`nearby_qualified_cells: 3`). Each qualifier once, no tilde, no restated scope. 158 characters before the link; killed at the critic once, `missing_qualifier`. Whole-number figure, but the bundle value is 186.0, so the one-decimal residue is untested; no inches as before. Cell-only bundle a sixth time, so the named-place text is still outstanding. Dec 25: **not seen, with text; 5th confirming cycle.** Mozambique, five runs, one sentence: "174.6 mm of water-equivalent precipitation over one grid cell in Mozambique in 24 hours on 23 Dec UTC, NASA satellites estimate." The #923 reference verbatim with figure, country and date swapped; no adjacent-cells clause, because this bundle has no nearby facts. Each qualifier once, no tilde, no restated scope. 128 characters before the link; killed at the critic five times (`weak_signal` ×4, `missing_qualifier` ×1 on identical input, so the Dec 24 reading that `missing_qualifier` pointed at the adjacent-cells clause is withdrawn). Cell-only bundle a fifth time, so the named-place text is still outstanding; one-decimal figure and no inches as before. Dec 24: **not seen, with text; 4th confirming cycle.** Argentina, six runs, one sentence: "227.6 mm of water-equivalent precipitation in one grid cell in Argentina and at least 150 mm in 4 adjacent cells in 24h on 22 Dec UTC, NASA satellites estimate." The reference plus a new adjacent-cells clause from new bundle facts (`nearby_qualified_cells: 4`, `nearby_minimum_mm: 150`); "24h" and "in one grid cell" are compressions to fit it. Each qualifier once, no tilde, no restated scope. 160 characters before the link; killed at the critic five times, `missing_qualifier` each time. Cell-only bundle a fourth time, so the named-place text is still outstanding; one-decimal figure and no inches as before. Dec 23: no rain text, sixth cycle; IMERG served five runs (633 readings each) and promoted only a 3-day Podgorica total, which had no arming route; no cell report. Not a confirming cycle. Dec 22: no rain text, fifth cycle; IMERG served four runs (633, 633, 74, 633 readings) and promoted nothing, failed twice (HTTP 503 ×3, then HTTP 401). Not a confirming cycle. Dec 21: no rain text, fourth cycle; IMERG served all four runs (633 readings each) and promoted nothing. Not a confirming cycle. Dec 20: no rain text, third cycle; IMERG served five runs (633 readings each) and promoted nothing, then failed (HTTP 503 ×3). Not a confirming cycle. Dec 19: no rain text, second cycle; IMERG served all six runs (grid route ×4, OPeNDAP ×2) and promoted nothing, so this is scores, not the outage. Not a confirming cycle. Dec 18: no rain text (IMERG outage); not a confirming cycle. #932, #936 and #939 landed and change the rain text's context inputs; read the next rain draft fresh. Dec 17: **not seen, with text; 3rd confirming cycle.** Bolivia, four runs, one sentence: "195.2 mm of water-equivalent precipitation over one grid cell in Bolivia in 24 hours on 15 Dec UTC, NASA satellites estimate." The same reference with figure, country and date changed; 157 scalars with the link; killed at the critic four times (`missing_qualifier` once, `weak_signal` ×3). Cell-only bundle a third time. Dec 16: **not seen, with text; 2nd confirming cycle.** Brazil, four runs, one sentence: "178.2 mm of water-equivalent precipitation over one grid cell in Brazil in 24 hours on 14 Dec UTC, NASA satellites estimate." The Peru sentence with figure, country and date changed; 156 scalars with the link; killed at the critic four times (`weak_signal`). Cell-only bundle again. Dec 15: **not seen, and this time there was text; 1st confirming cycle.** Peru, three runs, one sentence: "150.9 mm of water-equivalent precipitation over one grid cell in Peru in 24 hours on 13 Dec UTC, NASA satellites estimate." Figure first, no tilde, no label opener, no coordinates, scope once, source once at the end, no restated-scope close; 154 scalars with the link. It is the `observed_rainfall_compact_reference` that #923 builds in code, returned character for character, so the writer did not write it. All three killed at the critic (`weak_signal`, 81 against 72); not on the timeline. Dec 14: not seen (3rd cycle); **kept active as an exception to the 3-cycle rule.** No satellite-rain text and, for the first time since Dec 11, no cell nominated in any run, so the cap was not exercised. The fix is unshipped, the type has not written since Dec 11, and the three graded examples are still the whole pending queue. Archive as parked if a 4th cycle passes with the queue cleared and no rain text. Dec 13: not seen (2nd cycle). Zero writer attempts; a Peru cell (11 Dec, score 81) was capped in four runs and then aged out, as the Madagascar cell did. All three pending examples are now past 48h. Dec 12: not seen (1st cycle). No new text; the three pending drafts fill `pending_type_cap=3`, so a Madagascar cell was capped in all four runs. Absence of opportunity. Earlier gap: Dec 7, Dec 8, Dec 9, no satellite-rain candidate in the log (absence of opportunity; none was a graded cycle).
**Proposed fix (PROMPT LANGUAGE — surgical):** In the `satellite_precipitation_report` writer guidance:
> Lead with the amount. State each required qualifier once and only once: estimate, satellite,
> water-equivalent, one grid cell, UTC date. One approximation marker for the figure, not one per unit. Do not
> restate the scope as a closing clause. Name the source once, at the end. When the bundle names a place, use
> the place and skip the country if it is the same name. If the bundle gives only coordinates, write whole
> degrees with hemisphere letters and no sign ("near 5°S, 57°W"). Example shape: "About 263 mm (10.4 in) of
> water-equivalent precipitation in 24 hours at one satellite grid cell near Macau, 8 Dec UTC (NASA IMERG
> estimate)."
The example keeps all five required qualifiers and runs about 35 characters shorter than the Dec 10 text.
Dec 11 addendum: the shipped line says "Lead with one daily precipitation amount", and 3/3 pending texts lead
with a place label instead, so that instruction is not landing. Say it as a prohibition: do not open with
"Place, Country:" or a parenthesis; the first thing in the sentence is the figure. For cell-only bundles, put
the scope after the amount ("About 159 mm (6.3 in) ... at one satellite grid cell in Bolivia, near 17°S, 65°W")
and do not put a tilde on coordinates already rounded to whole degrees. The date wording needs nothing further.
Logged only, outside prompt language: the bundle has no comparator ("One completed day; no historical
comparator"), so the writer has nothing to scale the figure with and the sentence can't rise above a clean
report; the fact-checker has treated "NASA IMERG" as an uncovered span on some texts and passed it on this one.
**Expected impact:** Takes the type from a hedged card to a clean one, B- to B. Not an A lever: without a
comparator there is no second beat to write. Side effect to weigh before shipping: the shorter text clears the
200-scalar hold, and the type is `armed_auto` at score 81, so it would post without review. Dec 11: this
happened without the fix. Bolivia came in at 174 scalars and was sent unreviewed.
**Status:** ADDRESSED Dec 14 by #923 (release 0.9.109.204), not by the drafted line. The rain prompt now carries a code-built reference sentence with "Use or improve this body", and the optional inch line was changed to "Leave out the optional inch conversion if it pushes the complete post over its copy budget". Confirmed on one cell-only text Dec 15 (Peru, verbatim ×3). Open before archiving: (1) a named-place text. That branch of the reference reads "over one grid cell near {location}, {country}" and would print "near Macau, Macao"; the drafted line's "skip the country if it is the same name" still applies there. (2) The reference has no inch figure and the writer added none with 46 scalars to spare, so US readers get millimetres only (same on Brazil, 44 to spare). (2b) Dec 16: the reference prints the bundle figure to one decimal ("178.2 mm", "150.9 mm"); the Dec 10–11 drafts rounded to whole millimetres, and a tenth of a millimetre is more than a single-cell satellite estimate supports. Whole millimetres in the reference would fix it. (3) The expected-impact note stands: a clean report with no comparator. The critic has now said `weak_signal` to it seven times (Peru ×3, Brazil ×4). Archive after two more clean rain cycles, one of them named-place. Dec 16: one of the two seen (Brazil, cell-only); the named-place one is outstanding. Dec 17: a second cell-only cycle (Bolivia, 43 scalars spare, no inches, "195.2 mm"); both clean cycles are in, the named-place text is the only condition left. Critic count on the reference: eleven kills (Peru ×3, Brazil ×4, Bolivia ×4), ten `weak_signal` and one `missing_qualifier` on a sentence that states every qualifier in the bundle. Prior status: Drafted (new Dec 6, rewritten Dec 10, addendum Dec 11). n=8 texts, 3 graded, all B-. Lowest cycle
count on the active list and the only type drafting as of Dec 11. Ready for operator review as a single prompt
line. Decide the auto-post question first: Bolivia showed that a text under 200 scalars goes out unreviewed.

### P_rain_region — rain-cell writer abbreviates the region name and fails the local country check

**Observed:** Jan 1 — two adjacent US rain cells for 30 Dec, four writer attempts, three killed at the local
fact check with `rainfall_country_required` before any model saw them: "168.6 mm of water-equivalent
precipitation over one grid cell in the US in 24 hours on 30 Dec UTC — NASA satellites estimate."; the same
with "in the US (37.85°N, 120.15°W)"; and "172.5 mm ... in the US (38.15°N, 119.85°W)". The check
(`rainfall_observed.claim_failures`) looks for the bundle's region name as a whole phrase, here "United
States". The fourth text wrote "in the United States", passed, and was killed at the critic (`weak_signal`).
The code-built reference for a grid cell prints `map_region` straight: "over one grid cell in United States".
No article. Dec 15–29 the writer stayed on the reference for every rain text (Peru, Brazil, Bolivia, Mozambique,
Argentina, none of which need an article); on the first region that does, it rewrote the phrase four times
out of four and abbreviated on three. The bundle also carries `country: "US"` next to
`map_region: United States`. Cause inferred from the texts; writer reasoning is not kept.
**Cycles observed:** Jan 1, Jan 2 (2 cycles; both observational; 6 of 7 texts, 3 cells, 2 daily frames [30 Dec,
31 Dec]; none pending. Jan 2 = one cell at (37.05, -118.35), 189.6 mm for 31 Dec, three attempts, 3 of 3:
"189.6 mm of water-equivalent precipitation over one grid cell in the US in 24 hours on 31 Dec UTC, NASA
satellites estimate." twice on one text hash, then the same with an em dash before the attribution).
**Last seen:** Jan 2. Jan 2: counted. The abbreviation repeated on a new frame and a new cell with nothing
else changed in the text: no coordinates, no "(IMERG)", reference comma kept on two of three. So the extras
seen Jan 1 were incidental and "the US" is the stable behaviour. The one Jan 1 text that wrote "the United
States" looks like the exception, not the rule.
**Proposed fix (PROMPT LANGUAGE — surgical):** Two lines, either one would have saved the three calls.
(1) In the `satellite_precipitation_report` writer guidance, next to "Use or improve this body":
> Write the region name exactly as it appears in `map_region`. Do not abbreviate it (no "US", "UK", "UAE",
> "DRC"). You may add "the" in front of it.
(2) In the reference sentence wording, print the article for regions that take one ("in the United States",
"in the United Kingdom", "in the Philippines"), so the writer has nothing to repair. Once it starts repairing
it also adds coordinates and the product name (see P_sat_rain, Jan 1).
Not proposed: loosening the check. It is doing its job.
Logged only, outside prompt language: a local fact-check kill leaves no deferral, so the same cell came back
two runs later and failed the same way; and the US is the one region where an inch figure would be read, and
none of the four texts has one.
**Expected impact:** Removes a deterministic kill on every rain cell in a region whose name takes an article
or has a common abbreviation. Not an A lever and not a posting lever on its own: the one text that passed the
check was killed `weak_signal`, as the reference has been on most attempts since Dec 15. It saves writer
calls and puts the type back on the reference wording.
**Status:** Drafted (new Jan 1). n=6 killed texts, 2 cycles (Jan 2: 3 of 3). Every rain text since Jan 1
has been a US cell and all but one died here, so no rain text reaches review until this ships or the storm
leaves the US. Ready for operator review as one prompt line;
the reference-wording half is the cleaner fix.

### ~~P6~~ — Fire template convergence — **SHIPPED 2026-05-12 (PR #85)**

**Observed:** 2026-05-13 first graded two-bot cycle — all 3 fire drafts (Mali,
Campeche, Mongolia) used the identical sentence-1 structure: *"A fire in
[location] is radiating X MW of heat, detected by satellite at N% confidence."*
The writer defaults to the most-stated form when the bundle is signal_kind=fire
without historical_context, and the prompt's existing fire exemplar (#4) further
reinforces the template. The 24h category cooldown shipped in PR #85 catches
this across cron runs but not within a single cycle.

**Cycles observed:** May 13 (1 cycle; 3 of 3 fire drafts identical sentence-1).
**Last seen:** 2026-05-13.

**Resolution:** New paragraph in `writer_prompt.py` IF-historical_context-IS-EMPTY
section directly after the FRP intensity tier paragraph. Names 4 alternative
sentence-1 forms (lead-with-location, lead-with-seasonal-frame, lead-with-tier-word,
lead-with-stakes-or-scale-anchor) with full example tweets for each. Closes by
banning the default opener when `recent_categories` already contains "fire" within
24h, and tells the writer to ask whether the bundle is actually extraordinary
enough to ship if no alternative form works.

**Status:** SHIPPED in PR #85 second commit. Empirical test: next cron run that
produces 2+ fire drafts in the same cycle — do they show structural variety?

### ~~Chuuk ceiling — "expository → punch"~~ — **SHIPPED 2026-05-12 (PR #85)**

**Observed:** 2026-05-13 grader noted that the Chuuk monthly_high draft was the
ceiling at B (not A-). Clean data, 76-year record, °C+°F, specific date — but
second sentence was "expository (Pacific warm pool context) rather than a
punch." The system clause described the geography without paying off the data.

**Cycles observed:** May 13 (1 cycle; identified as ceiling-class).
**Last seen:** 2026-05-13.

**Resolution:** Augmented THE SIGNATURE MOVE section's bullet-2 with the
expository-vs-punch distinction. Explicit B-vs-A example pair using the Chuuk
case ("Chuuk sits in the Pacific warm pool" → expository B; "Chuuk anchors the
Pacific warm pool — the engine of the global atmosphere; small May reading
shifts here propagate downstream" → punch A). New "delete the system clause"
test: if removing your second sentence leaves the reader thinking "so what?",
load-bearing. If it leaves them thinking "oh, fair enough", expository.

**Status:** SHIPPED in PR #85 second commit. Empirical test: next graded cycle —
do system clauses do work (consequence/contrast/causal/rate) rather than just
describing geography?

## Awaiting evidence

These need more cycles before promotion to active proposals or retirement.

### A1 — Era_anchors prune impact (Apr 26) — superseded by architecture change

43 politically-charged entries removed from `data/era_anchors.json` on 2026-04-26. The
Apr 27 cycle had one political-anchor draft (Jacobabad / Elon Musk). Whether the prune
eliminated leakage was the watch condition — but this is now moot because generator.py
(which used era_anchors.json) is dead since 2026-05-04. The two-bot writer has its own
`memory.used_era_anchors` tracking. Watch for: era anchor quality in two-bot record
drafts once they reach pending. If any politically-charged anchor appears, that's a
separate curation path to investigate in the two-bot writer.

### A2 — Two-bot writer sample-size baseline (replaces v2.5 sample-size question)

**Updated 2026-05-19:** Two-bot baseline now measurable across two graded cycles (May 13:
0/4 = 0%; May 19: 3/14 = 21%). Cumulative: 3 A / 18 drafts = 17% A-rate on first two-bot
graded drafts. First A-grades are coral_bleaching (3 of 3 A-grades came from new category
on 2026-05-19). Fire and monthly_high categories have not yet produced an A-grade in the
two-bot era. Voice engine history (v2: 43%; v2.5: 9%) remains reference only — pipeline
dead.

**Updated 2026-05-25:** Five consecutive graded cycles (May 20, 22, 23, 24, 25) produced
0 fresh drafts. Queue static since 2026-05-18T15:52Z (~7 days). Two-bot A-rate baseline
unchanged: May 13 0/4 = 0%; May 19 3/14 = 21%; cumulative 3A / 18 = 17%. The 0.9.0.0
release (2026-05-22) wired all 23 sources through the evidence contract for the first time
— `stage="evidence_contract"` suppression kills are now possible on every signal type and
are unverified empirically. A non-trivial kill count here would explain queue stagnation
without invoking seasonal quiet. Next measurement when queue resumes.

**Watch for:** whether fire category closes the gap between the May-13 0% and the coral
batch's A-grade-producing range. Whether Wodehouse violations re-emerge as more categories
are added. Whether the new critic stage (Gemini 2.5 Pro, PR #120) is contributing to or
suppressing A-grade candidates before they reach pending.

~~### A3 — Mediterranean SST threshold calibration gap (P_dust analog)~~ → **Promoted 2026-07-01 — see Active proposals, P_tier**

Filed Jun 23 on a single Mediterranean SST instance ("exceeds the 2.5°C tier threshold..."), with
an explicit promotion condition ("if 2+ cycles observed"). 2026-07-01 cleared that bar in one
cycle: 3 fresh instances across `absolute_extreme` (×2) and `fire_footprint`, plus the
already-graded Mediterranean SST carry-over. Broader than originally scoped — not just NOAA CRW
SST tiers but any internal scoring-tier/threshold label leaking into copy across at least 3
signal types. Full current writeup, evidence, and proposed fix now live under **P_tier** in
Active proposals above.

## Resolved (archive)

History of fixes that landed or became obsolete — added when a failure mode either held
for 3+ cycles without appearing, or when the target code was retired.

### [Archived 2026-12-15] P_coastal_lead — coastal_observed_report leads with the datum reading, not the residual (shipped #906)

Archived as fixed: shipped Dec 10 (#906), last seen Dec 8, and three cycles of coastal text since without it (Dec 12 Boston ×2, Dec 14 Galveston and Charleston, Dec 15 Panama City). 5/5 lead with the difference from the predicted tide, one amount, no gauge height, no "MLLW". Confirmed in writer text only: none of the five posted (critic `weak_signal` ×4 at 62–64 against 60, fact-check ×1 on the word "NOAA"), so the last coastal post on the timeline is still the old frame (Baltimore, Dec 7). Dec 19: **confirmed on the timeline.** Virginia Key, FL posted Dec 19 01:48Z ("about 3 ft above the predicted tide at 01:36 UTC, 19 Dec"; 0.902 m, 67 against 60, critic pass), the first new-frame coastal post; a second Anchorage text (0.645 m, critic `weak_signal`) leads the same way, 8/8. Residue now eight texts, 0.505 to 0.902 m, no metric on any. Dec 18: Anchorage, AK (critic `weak_signal`, 62 against 60) leads with the difference too, 6/6; "about 2 ft" for 0.521 m. Residue, logged and not a proposal: all five print "about 2 ft" with no metric beside it, for differences of 0.505 to 0.631 m (1.66 to 2.07 ft). Re-activate if a coastal text leads with the gauge height or prints the datum code. Full prior entry preserved below.

<details><summary>Prior entry</summary>

#### P_coastal_lead — coastal_observed_report leads with the datum reading, not the residual

**Observed:** Nov 26, Charleston, SC (C+): "Charleston, SC gauge read 0.99 m (MLLW) at 05:24 UTC 26 Nov — 0.65 m
above the predicted tide at that moment, preliminary NOAA reading." The first number is gauge height above a
low-tide datum, which readers can't calibrate and which was low water for Charleston. The anomaly (0.65 m over
predicted) comes second. "(MLLW)" is a datum code in copy. "at that moment" restates the time. The close is a
source caveat. Metric-only, though the bundle carries `difference_ft_rounded: 2` for a US station.
Nov 28, The Battery, NY (C+): "The Battery, NY: water level read 2.20 m (MLLW) at 00:24 UTC 27 Nov — 1.12 m (~4 ft)
above the predicted tide at that moment (preliminary, NOAA)." Same order, same datum code, same "at that moment",
disclaimer close in parentheses. Feet now appear, second and rounded: "~4 ft" for 3.7 ft. 207 chars, held by
`automatic_text_over_200_scalars`. Baltimore (posted Nov 27, not graded): "Baltimore, MD gauge (NOAA preliminary):
1.31 m above MLLW at 13:36 UTC, 27 Nov — 1.06 m (3 ft) above the predicted tide." Datum lead again, but it ends on
the residual. It rounds 3.5 ft down to 3 while Battery rounds 3.7 up to ~4.
**Cycles observed:** 7 (Nov 26, Nov 28 graded; Nov 30, Dec 2, Dec 3, Dec 7, Dec 8 observational); 10/10 coastal texts lead with the datum reading.
Dec 8: Baltimore, posted Dec 7 16:18Z: "Baltimore, MD gauge (NOAA preliminary): 0.59 m above MLLW at 16:06 UTC,
7 Dec — 0.64 m (2 ft) above the predicted tide." Same frame. The predicted tide was below datum (−0.056 m), so
the residual is larger than the reading it follows. With the datum first the two numbers look out of order;
with the residual first the datum reading would not need to be there. It passed fact-check with "NOAA" in the
same position that drew four uncovered-span kills, so that kill is intermittent.
Dec 7: The Battery, killed at fact-check twice before pending: "The Battery, NY gauge (NOAA preliminary): 0.95 m
above MLLW at 03:42 UTC, 7 Dec — 0.62 m (2 ft) above the predicted tide." (03:50Z) and "...1.219 m above MLLW at
07:48 UTC, 7 Dec — 0.63 m (2 ft) above the predicted tide." (07:56Z). Same frame. "NOAA" is the uncovered span on
both; the first verdict was `passed: true`, the second also failed "0.63 m" while agreeing it matches the
bundle's 0.629. Gauge height is two decimals on one run and the raw three on the next. Residuals are two
decimals and "2 ft" is correct here (2.03, 2.06 ft).
Dec 3: Seattle, killed at fact-check before pending: "Seattle, WA gauge (NOAA preliminary): 1.906 m above MLLW
at 13:42 UTC, 3 Dec — 0.55 m (2 ft) above the predicted tide." Same frame. Killed on uncovered spans "NOAA" and
"MLLW" while the checker's own verdict was `passed: true`. Gauge height now carries three decimals (raw
`observed_m`); residual is two decimals (0.547 → "0.55 m") but still paired with "2 ft" for 1.8 ft.
Dec 2: Los Angeles, killed at fact-check before pending: "Los Angeles, CA gauge (NOAA preliminary): 2.04 m above
MLLW at 13:42 UTC, 2 Dec — 0.6 m (2 ft) above the predicted tide." Same frame. The checker objected to "0.6 m"
beside "2 ft" (bundle 0.563 m, 1.85 ft) and listed "MLLW" and "NOAA" as uncovered spans, so the datum code and
the rounding now cost drafts as well as readability.
Nov 30: SF and Seattle posted in Baltimore's exact frame: "San Francisco, CA gauge (NOAA preliminary): 2.22 m above
MLLW at 22:30 UTC, 29 Nov — 0.5 m (2 ft) above the predicted tide." 3/3 posts share it, so the posted form is a
template now, not drift. Metric first on US stations every time.
**Last seen:** Dec 8. Dec 15: **not seen, with text; 3rd confirming cycle; archived.** Panama City (Dec 14 15:58Z): "Panama City, FL gauge (NOAA preliminary): about 2 ft above the predicted tide at 15:48 UTC, 14 Dec." Difference lead 5/5 since #906; killed at the critic (`weak_signal`, 64 against 60). Dec 14: **not seen, with text; 2nd confirming cycle.** Galveston (Dec 14 03:48Z) and Charleston (06:25Z): "Charleston, SC gauge (NOAA preliminary): about 2 ft above the predicted tide at 06:18 UTC, 14 Dec." Difference lead 4/4 since #906. Neither posted: Galveston killed at the critic (`weak_signal`, 62 against 60), Charleston at fact-check (uncovered span "NOAA"). One more text cycle closes this out. Dec 13: no coastal candidate; nothing to check. Dec 12: **not seen, and this time there was text.** Two Boston texts (Dec 11 15:50Z, Dec 12 01:28Z): "Boston, MA gauge (NOAA preliminary): about 2 ft above the predicted tide at 15:42 UTC, 11 Dec." Difference lead 2/2, one amount, no gauge height, no "MLLW", 94 characters. Datum lead 10/10 before #906, 0/2 after. Both killed at the critic (`weak_signal`, score 62 against 60), so the fix is confirmed in writer text and not yet on the timeline; 1st confirming cycle. Dec 11: no coastal text (12 stations read in each of four runs, none promoted); 3rd cycle unseen, and the fix is now in main, so the next coastal text is the test. Dec 9: no coastal candidate in the log (1st cycle unseen; absence of opportunity, not a fix). Dec 10: no coastal candidate (2nd cycle unseen and the 1st graded one; same caveat, so it does not start the archive clock on its own). Earlier gap: Dec 4: no coastal candidate in the log (1st cycle unseen; absence of opportunity, not a fix). Dec 5: Anchorage, AK candidate capped at triage (`global_cap=1`) before the writer, no text (2nd cycle unseen, same caveat). Dec 6: no coastal candidate in the log (3rd cycle unseen, same caveat; none of the three was a graded cycle, so not archived).
**Proposed fix (PROMPT LANGUAGE — surgical):** In the `coastal_observed_report` writer guidance:
> Lead with the residual: how far the water ran above the predicted tide. For US stations give feet first, then
> metres ("2 ft (0.65 m)"). Leave out the absolute gauge height and the datum name; the source link carries
> them. State the time once. Attribution, if any, in ≤4 words ("Preliminary NOAA gauge data."), not as the
> sentence's tail clause.
Example shape: "Charleston, SC: water ran 2 ft (0.65 m) above the predicted tide at 05:24 UTC. Preliminary NOAA
gauge data."
Nov 28 addendum: give feet to one decimal from `difference_m` ("3.7 ft (1.12 m)"), no tilde. The bundle's
`difference_ft_rounded` gives "~4 ft" for 3.7 and "3 ft" for 3.5, which reads inconsistent across posts. Battery
in this shape is ~110 chars, under the 200-scalar hold.
Nov 30 addendum: the rounding matters most at the floor. SF and Seattle both posted a 0.50 m residual as
"0.5 m (2 ft)"; it is 1.6 ft. One decimal gives "1.6 ft (0.5 m)".
Dec 2 addendum: give metres to two decimals as the bundle has them ("1.8 ft (0.56 m)"), so both figures trace to
`difference_m` and the fact-checker has nothing to reconcile. Dropping "MLLW" removes the uncovered span.
**Expected impact:** C+ → B on an `armed_auto` type that can reach the timeline unreviewed. Same claims, fewer
scalars. Stays inside the bundle's claim scope (no cause, flood or record claim).
Dec 3 addendum: "NOAA" is also an uncovered span. In the proposed shape the attribution is its own short
sentence ("Preliminary NOAA gauge data."); if the span rule still trips on it, let the source link carry the
attribution and drop the word. Never print the raw three-decimal `observed_m`; the fix removes that number anyway.
**Status:** SHIPPED Dec 10 (#906, release 0.9.109.199). **Confirmed in text Dec 12 (2/2 Boston texts, 1st cycle); archive after two more clean coastal cycles.** Residue from the same two texts, logged and not a proposal: "about 2 ft" stands for 0.505 m and 0.523 m (1.66 and 1.72 ft). The writer line allows `difference_m` or `difference_ft_rounded` with "about", and the writer took the rounded foot both times with no metric beside it. If that holds on the next few texts, the surgical version is one clause: give `difference_m` and put the foot figure in parentheses. The coastal writer line now reads: lead with how far the gauge read above the predicted tide, one amount (`difference_m` in metres, or `difference_ft_rounded` in feet with "about"), no absolute gauge height, no MLLW label, one sentence. That covers the lead order and the datum code. Not taken up: feet first on US stations and feet to one decimal; the shipped line still allows the whole-foot rounding that printed 1.6 ft as "2 ft" (Nov 30 addendum), now with "about". Confirm on the first three coastal texts, then archive. Before shipping: Confirmed (10/10 coastal texts, 2 graded C+, 4 posted, 4 fact-check-killed). The type is `armed_auto`. LA (Dec 2), Seattle (Dec 3) and The Battery (twice, Dec 7) were killed with "NOAA" as an uncovered span; Baltimore posted Dec 7 16:18Z with the same wording. The Dec 7 note that the type "does not get past the checker" was wrong: the span kill is intermittent (4 of the last 5). The case for the fix is the lead order, most visibly when the residual exceeds the reading.

</details>

### [Archived 2026-12-13] P_metar_card — observed_metar_contrast locked to a colon-label data card (B ceiling)

Archived under the 3-cycle rule: last seen Dec 10; not seen Dec 11, Dec 12 or Dec 13. **Parked upstream, not fixed.** No pair or gust text has been written since Dec 10: nominations were held before the writer Dec 11–12 (`awc_format_spacing`, then `awc_contrast_reader_context_unavailable` / `awc_gust_reader_context_unavailable`; eleven in eight runs) and there were none on Dec 13. The proposed prompt lines were never implemented; 18 cycles, 5 graded, all B. Re-activate on the first `observed_metar_contrast` or `observed_metar_gust` text that uses the label layout, and carry the drafted fix over as written. Full prior entry preserved below.

<details><summary>Prior entry</summary>

#### P_metar_card — observed_metar_contrast locked to a colon-label data card (B ceiling)

**Observed:** Every METAR pair since Nov 18 uses one layout: "A airport, Country: X°C; B airport, Country:
Y°C — a Z°C airport gap at HH:MM UTC, DD Mon." That's 6/6 (Sarh, Kununurra ×2 [posted], Nouakchott,
San José de Chiquitos, Shepherd Bay/Tete), and 7/7 with Tete/Magadan (Nov 21). Graded instances: B, B, B, B. It's Wodehouse-clean and has no
violations, but it reads as a field dump. "airport" ×3, the "airport gap" noun stack and nothing past the
gap hold it at B. Nov 20 adds mixed precision: −28.2°C vs 40°C gives a "68.2°C gap", which reads as
computed. The only other form on record is Mount Isa (Nov 18, not graded): "logged … while … hit … a 74°C
gap at the same hour". It reads as a sentence and carries the same facts.
**Cycles observed:** Nov 18, Nov 19, Nov 20, Nov 21, Nov 22, Nov 23, Nov 24, Nov 26, Nov 28, Nov 30, Dec 2, Dec 3, Dec 4, Dec 5, Dec 6, Dec 8, Dec 9, Dec 10 (18 cycles: 5 graded [Nov 18–21, Dec 3] + Nov 22–24, 26, 28, 30, Dec 2, Dec 4, Dec 5, Dec 6, Dec 8, Dec 9, Dec 10 observational; Dec 10: Yakutsk/Learmonth posted on the card at 80°C, the widest pair yet, with "Arpt" ×2 and the unspaced dash; Shepherd Bay gust posted with the label opener [10/10] and an mph lead, "an 85 mph (137 km/h) gust", on a Canadian station, the first non-km/h lead since Ushuaia's knots on Nov 26, and the 137 km/h reading got the same sentence as the 93;
11 drafts incl. 6 posted, plus 1 critic-killed pair text Nov 24; +2 posted Nov 28, +1 posted gust Nov 30, +1 posted pair and +1 posted gust Dec 2). Dec 9 (one posted gust, three killed pairs): "Narssarssuaq airport, Greenland: a 94 km/h (59 mph) gust reported at 23:20 UTC, 8 Dec." Label opener and no close, 9/9 gust posts. Pair texts killed at fact-check (checker encoding fault, not the copy): "Teresina Arpt, Brazil: 38°C; Mirny Arpt, Russia: −40°C—a 78°C airport gap at 17:00 UTC, 8 Dec."; "Mirny Arpt, Russia: −41°C; Learmonth Arpt, Australia: 38°C—a 79°C airport gap at 01:30 UTC, 9 Dec."; "Kayes Arpt, Mali: 35°C; Mirny Arpt, Russia: −40°C—a 75°C airport gap at 12:30 UTC, 9 Dec." Same card, "Arpt" ×2, unspaced dash; the three differ by the warm station and five characters, and the 79°C gap, the widest on record here, gets the same sentence as the 71. Dec 8 (two posted gusts, one killed): "Vestmannaeyjar airport, Iceland: a 98 km/h (61 mph) gust reported at 21:10 UTC, 7 Dec." and "Iqaluit airport, Canada: a 104 km/h (64 mph) gust reported at 01:00 UTC, 8 Dec." Label opener and no close, 8/8 gust posts; km/h lead 7/7. 104 is the first over 100 (the eight read 94, 96, 94, 94, 98, 93, 98, 104) and it gets the same sentence as the 93. Killed at local precheck (`awc_gust_scope_missing`): "Lethbridge County Airport, Canada: a 94 km/h (59 mph) gust reported at 10:05 UTC, 8 Dec." Same card; "County Airport" expanded from the bundle's "Cnty Arpt", a 5th label form. No pair text: four pairs capped, one per run. Dec 6 (posted pair, 13:22Z): "Sarh Arpt, Chad: 37°C; Mirny Arpt, Russia: −40°C—a 77°C airport gap at 13:00 UTC, 6 Dec." Card, "Arpt" ×2, unspaced dash 5/5 since Nov 30. Widest posted gap of the run (71, 73, 75, 77) in the same sentence as the narrowest. No gust text. Dec 5 (posted gust, Dec 4 17:31Z): "Stanley Airport, Falkland Islands: a 93 km/h (58 mph) gust reported at 16:50 UTC, 4 Dec." Label opener and no close, 6/6 gust posts; km/h lead 5/5. "Airport" capitalised, a 4th label form after "airport", "Arpt" and slash names. Second gust post of the day after Port Elizabeth; the six read 94, 96, 94, 94, 98, 93 km/h. No pair text this cycle. Dec 4 (posted): "Mirny Arpt, Russia: −36°C; Kalgoorlie/Boulder Arpt, Australia: 39°C—a 75°C airport gap at 10:00 UTC, 4 Dec." Card, "Arpt" ×2, 4th posted slash name, unspaced dash 4/4 since Nov 30. Critic-killed Taloyoak/San Miguel/Papalon text is the same card. Gust: "Port Elizabeth airport, South Africa: a 98 km/h (61 mph) gust reported at 08:00 UTC, 4 Dec." Label opener and no close, 5/5 gust posts, which now read 94, 96, 94, 94, 98 km/h. Dec 3 (graded B): "Yakutsk Arpt, Russia: −35°C; Newman Arpt, Australia: 36°C—a 71°C airport gap at 14:30 UTC, 3 Dec." (card 14/14, "Arpt" ×2, unspaced dash 2/2 since Nov 30; beside the Nov 28 Magadan/Newman post it differs by one place name and two readings). Dec 2: "Teresina Arpt, Brazil: 38°C; Yakutsk Arpt, Russia: −35°C—a 73°C airport gap at 21:00 UTC, 30 Nov." (card 13/13, "Arpt" ×2, dash now unspaced against the minus sign). Gust: "Îles de la Madeleine airport, Canada: a 94 km/h (59 mph) gust reported at 12:00 UTC, 1 Dec." km/h leads (3/3); label opener and no close (4/4 gust posts); same figure as Limnos, so two consecutive gust posts differ only in place and clock. Nov 30: "Limnos Island airport, Greece: a 94 km/h (59 mph) gust reported at 12:50 UTC, 29 Nov." km/h leads (2/2 since Sørvágur); no slash, no "Arpt"; label opener and no close (3/3 gust posts). Critic-killed Valledupar/Yakutsk pair carries "Arpt" ×2 in its label. Nov 28: "Magadan/Sokol Arpt, Russia: −31°C; Newman Arpt,
Australia: 40°C — a 71°C airport gap at 07:30 UTC, 28 Nov." (card 12/12, "Arpt" ×2, slash name). Gust: "Sørvágur/Vágar airport,
Faroe Islands: a 96 km/h (60 mph) gust reported at 12:50 UTC, 28 Nov." km/h now leads and knots are gone (Nov 26
addendum met); label opener and slash name remain. Nov 26: Teresina/Yakutsk posted on the card with
"Arpt" ×2 (11/11). First `observed_metar_gust` post: "Ushuaia/Malvinas airport, Argentina: a 51-kt (94 km/h) gust
reported at 13:00 UTC, 26 Nov." Same label opener, 3rd slash name, knots as the lead unit, no close. It says
"airport", though the same run's Punta Arenas candidate is labelled "Arpt". Main has #891 (gust airport labels)
since Nov 24; no visible effect on pair copy yet. Nov 24: "Kayes Arpt … Yakutsk Arpt … a 67°C airport
gap" (card 10/10). The bundle `airport` field itself reads "Kayes Arpt", "Sandspit Arpt", "Shepherd Bay Arpt"
(Shepherd Bay was "airport" on Nov 20), so the label changed upstream. New `observed_metar_gust` type (2 killed
candidates) opens the same way, "Sandspit Arpt, Canada: a gust of …", and prints "(METAR SPECI)". Nov 23: "Tambacounda Arpt … Yakutsk Arpt … a 72°C airport gap", the 2nd "Arpt" post
in a row (4 raw-name instances: slash ×2, "Arpt" ×2). Every pair before Nov 21 19:17Z wrote "airport", so the
label likely changed upstream. Nov 22 adds a 3rd raw station-name form on a posted pair: "Teresina Arpt … Yakutsk Arpt …
a 72°C airport gap", which mixes "Arpt" and "airport" in one sentence. Nov 21 adds
a 2nd official-name slash ("Magadan/Sokol", after Nov 19's "Nouakchott/Oumtounsy"); readings were whole
degrees, so the mixed-precision issue was one instance.
**Last seen:** Dec 10. Dec 12: not seen (2nd cycle). Five more pair/gust nominations in four runs, all held before the writer (`awc_contrast_reader_context_unavailable` every run, `awc_gust_reader_context_unavailable` at Dec 12 10:59Z); eleven in eight runs since the hold began. A third unseen cycle on Dec 13 archives this as parked upstream, not fixed. Dec 11: not seen (1st cycle), and not for lack of candidates: six pair/gust nominations in four runs were held before the writer on `awc_format_spacing` (Dec 10 19:57Z) and then `awc_contrast_reader_context_unavailable` / `awc_gust_reader_context_unavailable` (all three Dec 11 runs). Release 0.9.109.200 holds bare airport comparisons and single gust readings before routine and automatic-only drafting, so the card has no route to the timeline while that stands. Earlier gap: Dec 7, no pair or gust text (no METAR pair promoted in five runs); absence of opportunity, not a fix.
**Proposed fix (PROMPT LANGUAGE — surgical):** In the `observed_metar_contrast` writer guidance:
> Write the pair as one sentence, not a labelled list. Name each place once, as a place ("Tete,
> Mozambique"); say "airport" at most once, or let the source URL carry it. Round both readings to whole
> degrees before stating the gap. Example shape: "At 13:00 UTC it was −28°C at Shepherd Bay in Canada's
> Arctic and 40°C at Tete, Mozambique. Same hour, 68°C apart."
The "Same hour, N°C apart." restate is the period-and-restate move that P_close is after for this type.
Keep it to ≤5 words, with no adjective.
**Expected impact:** B → B+/A- on a type that is now auto-posting (2 of 10 so far). Low risk: same facts,
same fact-check claims, fewer scalars. It may also help with `automatic_text_over_200_scalars` holds
(unverified).
Nov 22 addendum: never print a station-database abbreviation ("Arpt", "Intl", slash-joined official names)
in copy. Use the place name.
Nov 23 addendum: since "Arpt" now appears on every post, check whether the station-name field passed to
the writer changed around Nov 21. If so, strip the suffix there; the prompt line stays as a backstop.
Nov 24 addendum: confirmed, the "Arpt" is in the catalog `airport` field. Normalise it there. Apply the
same writer lines to `observed_metar_gust`: no "Place, Country:" label opener, and no report-type codes
("METAR SPECI") in copy.
~~Nov 26 addendum: for gusts, lead with km/h (mph) like the other wind copy; knots belong in the source, not
the headline.~~ Met upstream (Sørvágur Nov 28, Limnos Nov 29); dropped Nov 30.
Dec 3 addendum: if the card survives, at least space the dash ("36°C — a"); "36°C—a" sits badly next to
the minus sign. The one-sentence form has no dash, which settles it.
Dec 5 addendum: the gust line needs its own example, since six posts now differ only in place, clock and a
few km/h. Example shape: "A 93 km/h (58 mph) gust at Stanley in the Falkland Islands, 16:50 UTC." Place as a
place, lower-case or no "airport", figure first.
**Status:** Drafted (Nov 20; 15 cycles as of Dec 6, 5 graded B, 15 posted incl. 6 gusts). Gust lead-unit item fixed upstream and dropped; one mph lead on a Canadian station Dec 10 (Shepherd Bay), 1 of 10, logged and not re-opened. Remaining: one-sentence pair form, no "Arpt", no label opener on gusts. Awaiting operator review. Dec 11: both airport types are held upstream of the writer as of 0.9.109.200. The fix is moot while the hold stands and still applies to the explicit manual airport route; park or archive at the operator's call, or by the 3-cycle rule if nothing drafts.

</details>

### [Archived 2026-11-18] P5 — Name humor moves as available tools in writer_prompt.py

Archived under the 3-graded-cycle rule: last logged evidence Jul 5; not observed across 7 graded post-gap cycles (Oct 28 – Nov 18). Nov 18 Sarh/Yakutsk deploys deadpan juxtaposition, which the type's skeleton supplies by itself. Re-activate if drafts converge on one over-named move again. Full prior entry preserved below.

<details><summary>Prior entry</summary>

#### P5 — Name humor moves as available tools in writer_prompt.py

**Observed:** Apr 25-27 corpus — SYSTEM_PROMPT named only a subset of available moves;
Gemini converged on the most-explicit ones (era anchors). Unnamed mechanics (idiom-flip,
accelerating-warming, ecosystem specificity) appeared inconsistently. In the two-bot
context, the Sonnet writer also defaults to the most-stated patterns unless the full
palette is named.

**Cycles observed:** Apr 25, Apr 27, May 13, May 19 (4 cycles; era anchor over-deployment
+ mechanic convergence in v2 era; no named mechanics in fire drafts in two-bot era).
**Last seen:** Jun 28 (weak: steppe ecosystem-incongruity in Astana [5] deployed organically —
third-sentence "Astana sits in the driest interior of the Eurasian steppe" is a named
ecosystem-specificity move used without explicit prompting. Taiz dust_event [3] and Casper [7]
showed no named humor moves beyond mechanism. Same pattern as Jun 25/26/27: geographic categories
self-select their mechanics naturally; dust_event and monthly_low do not.
Prior Jun 26 note: Anchorage B chose orographic-stall mechanism as system clause organically;
Aktobe C+ deployed half-year aridity ratio as close naturally. All 3 precipitation_extreme;
all 3 used system-clause specificity without prompting. No named humor move beyond mechanism/ratio.
Prior Jun 25 note: Siberia fire B+ deployed peatland carbon + companion-fire peer comparison;
Barrow B+ used annual-precipitation ratio. Michigan monthly_low B and Taiz dust_event ×2 showed
no named humor moves. Same pattern across cycles: fire/precip categories self-select mechanics;
dust_event/monthly_low categories do not.
Jun 29: Full mechanic variety across 5 fresh drafts — floor/ceiling inversion (marine_heatwave),
ecosystem incongruity (Congo fire), latitude peer-comparison (Prudhoe Bay), declarative ecosystem
specificity (Amsterdam). Not one draft needed explicit P5 prompting; mechanics deployed organically.
3rd consecutive graded cycle where all deployed mechanics appeared without explicit naming.
Jun 30: 2 dust_event drafts (Phalodi + Taiz) graded C+ — both deploy zero named humor mechanics. Mechanism-only second sentences, no period-and-restate, no idiom-flip, no comic triple. 2nd consecutive dust_event cycle without a named mechanic across all corpus drafts in this category. Precipitation drafts (Astana/Antwerpen/Colorado) also show no named moves beyond mechanism-as-system-clause. Pattern confirmed: dust_event is the current gap category for P5; precipitation_extreme continues self-selecting mechanism without named humor moves.
Negative evidence accumulating: 5 consecutive fresh-draft cycles (Jun 7 / Jun 25-26 / Jun 27 / Jun 29 / Jun 30) show precipitation/fire named mechanics deploying naturally. P5 urgency split: fire/precip/record — organically deploying, low urgency; dust_event/monthly_low — confirmed gap, higher urgency.
Jul 1: Mixed. Basrah [11] and Morrill Fire [12] both deploy real named-absence / causal-chain
mechanics organically (no explicit prompting needed) — consistent with the "extreme-heat and
fire-adjacent categories self-select" pattern. Wadi Halfa [14] dust_event again shows zero named
humor mechanic despite a genuinely sophisticated two-step physical chain — 3rd consecutive
dust_event cycle confirming the gap is category-specific, not writer-capability-limited (the
writer clearly CAN build layered mechanisms; it just doesn't reach for a landing move in this
category). Al Baṣrah al Qadīmah [13] similarly no named mechanic beyond mechanism description.
Jul 3: Canadian Arctic fire [18]/[19] both deploy the carbon-release mechanic organically (no
explicit prompting) — 3rd fire draft pair confirming fire self-selects mechanics naturally.
Typhoon Bavi [20], the corpus's first `cyclone_rapid_intensification` draft, shows the ratio move
("crossed it by nearly double") but built on top of a P_tier violation rather than a clean named
mechanic — inconclusive as P5 evidence either way (the move is present, but not cleanly, so it's
not a strong data point for "categories with a threshold field self-select cleanly").
**Last seen:** Jul 3 (fire self-selecting for a 3rd consecutive fire cycle; dust_event still the
confirmed gap category as of its last appearance Jul 1; no dust_event drafts this cycle to retest).
Jul 4: Mixed, consistent with the established split. Extreme-heat/absolute_extreme self-select
mechanics organically again (Loxahatchee's convection-stall contrast, Basrah/Al Başrah's
named-absence forms). Urumqi dust_event again shows no named mechanic beyond mechanism
description — 4th consecutive dust_event cycle confirming the gap. Typhoon Bavi's 2nd draft
deploys a clean stakes-consequence move without explicit prompting (see P_close) — another data
point that categories with strong physical stakes self-select even on their 2nd corpus instance.
**Last seen:** Jul 4 (dust_event gap now 4 consecutive confirming cycles: Jun 30, Jul 1, and no
dust_event Jul 2/Jul 3, then Jul 4).
Jul 5: Urumqi dust_event (3rd corpus instance of this station) again shows zero named humor
mechanic beyond mechanism/topography description — 5th cycle confirming the dust_event gap.
Phalodi dust_event, same cycle, also zero named mechanic. Meanwhile eastern Siberia fire
self-selects the permafrost-carbon mechanic cleanly (4th consecutive fire cycle confirming
organic self-selection, no explicit prompting) and Johannesburg air_quality_hazard again
builds a real causal chain unprompted (named season + source attribution — 2nd consecutive
air_quality_hazard cycle confirming this type self-selects like fire/absolute_extreme, unlike
its dust_event sibling). The fire/absolute_extreme/air_quality_hazard vs. dust_event split
continues to sharpen with each cycle.
**Last seen:** Jul 5 (dust_event gap now 5 consecutive confirming cycles: Jun 30, Jul 1, Jul 4,
Jul 5, plus Jun 28; fire self-selection streak now 4 cycles; air_quality_hazard self-selection
streak now 2 cycles).
**Proposed fix (REDIRECTED to two-bot):** Add a "Voice moves available" section to
`src/two_bot/prompts/writer_prompt.py` after the hard rules. List: comic triple
(period-stop), idiom-flip (Steven Wright), understatement closer (British dry),
period-and-restate (Anchorage move), deadpan delivery, accelerating-warming, era anchor,
ecosystem-specific specificity. Conclude: *"None of these are mandatory. When the number
alone is striking, deliver the data plainly. Forced humor breaks the spell."*

**Expected impact:** Richer move palette → more variety across drafts → less convergence
on the easy default. Note: coral drafts in the May 19 cycle produced named-move variants
without explicit prompting (contrast-reveal, expectation-reversal, understatement closer)
— the coral writer prompt may already be doing the work. Verify whether `writer_prompt.py`
has a coral-specific named-moves section before implementing.

**Status:** Drafted. Target updated from dead generator.py SYSTEM_PROMPT to
`src/two_bot/prompts/writer_prompt.py`. Awaiting human implementation. Jun 15 retroactive
extends evidence to fire/hot10/dust categories; coral/record categories may not need it.

~~### P7 — Coral opener formula convergence~~ → **[Resolved 2026-06-15 — see Resolved section]**

~~### P8 — Snow/extreme record: ratio-as-punchline unused~~ → **[Resolved 2026-06-17 — see Resolved section]**

</details>

### [Archived 2026-11-17] P_dust — Dust_event drafts lack calibrating comparison anchor

Resolved: WHO-multiple anchor present in every dust_event draft for 3 consecutive dust cycles (Oct 28 ×3, Oct 31 ×2, Nov 6 ×1) after 11 of 11 without through Jul 5. Unconfirmed whether a fix shipped in the Jul–Oct gap. Re-activate if an unanchored dust_event draft appears.

<details><summary>Full proposal text at archiving</summary>

**Observed:** 2026-06-13 — Riyadh, Saudi Arabia dust_event (2,083 μg/m³, score 75)
reached pending with no comparison anchor. 2,083 μg/m³ is ≈ 139× the WHO PM2.5 daily
guideline (15 μg/m³) and ≈ 46× the WHO PM10 guideline (45 μg/m³) — an extraordinary
number that lands flat because the reference is unstated. Draft also includes aerosol
optical depth (0.61) the reader cannot calibrate. Second sentence ends on dispersal
("before heat-driven turbulence disperses it") — resolution of the mechanism, not
consequence. "Model-estimated" qualifier correctly flags source uncertainty; the WHO
multiple is always available as world knowledge regardless.

**Cycles observed:** Jun 13, Jun 17, Jun 25, Jun 28 (4 cycles; Jun 13 = Riyadh 2,083 μg/m³; Jun 17 =
Urumqi 2,260 μg/m³; Jun 25 = Taiz Jun 24 2,271 μg/m³ C+ + Taiz Jun 25 2,135 μg/m³ B- — all 4
corpus drafts through Jun 25 lack WHO calibration anchor; Jun 28 = Taiz [3] 728 μg/m³ C+ — 5th
dust_event corpus draft, no WHO anchor stated [728 ≈ 16× WHO PM10 limit, unstated], mechanism-only
P_close fail, 5th consecutive dust_event with identical opener structure). Jun 15 retroactive confirmed
the reference-frame gap is binding; WHO multiple transforms the grade from B/B- to A-.
**Template convergence confirmed:** all 5 dust_event corpus drafts share identical opener
structure ("[City]: model-estimated dust daily maximum of X µg/m³ on [date] — aerosol optical
depth at Y.") and AOD-only metric. Jun 24's Al Aḥmadī Kuwait (air_quality_hazard) stated the
WHO multiple (10.1×) — confirming the gap is specific to the dust_event signal type, not the
PM signal path generally.
**Last seen:** Jun 28. Taiz [3] C+ ("model-estimated dust daily maximum of 728 μg/m³ on June 27 —
aerosol optical depth at 0.77. Taiz sits at the southwest corner of the Arabian Peninsula where the
summer monsoon low pulls Red Sea and Arabian dust inland through the Tihama coastal plain" —
mechanism-only close, no WHO anchor, 728 ≈ 16× WHO PM10 limit unstated). Urumqi "traps it"
close remains the best dust_event close form; ceiling B- only because the WHO anchor is absent.

**Proposed fix (PROMPT LANGUAGE — surgical):** Add to `src/two_bot/prompts/writer_prompt.py`
dust_event / air_quality framing section:

> For `dust_event` or `air_quality` signals, the WHO PM2.5 daily guideline (15 μg/m³) is
> always available as world knowledge — it requires no archive data. State the multiple.
> "Riyadh: 2,083 μg/m³ on June 13 — 139× the WHO daily limit" is the natural form. Do NOT
> include aerosol optical depth as a standalone metric unless you state what it means to a
> lay reader (>0.4 = hazy-to-hazardous; >1.0 = extreme). The second sentence should land
> a consequence, not describe dispersal — describing how dust clears is anti-climactic.
> Note: if the signal is model-estimated and no historical comparison is available, the WHO
> multiple IS the comparison. Use it.

**Expected impact:** Transforms dust_event drafts from opaque-number reports into
calibrated-violation framing. The WHO multiple is derivable from any bundle value — no
archive needed. One paragraph addition; no architectural change. Also applies to air_quality
(PM2.5/dust) signal type from the @extremetemps coverage lane. Verify whether
`writer_prompt.py` already has an air_quality framing section before adding a new paragraph.

Jun 30: Phalodi, India dust_event C+ + Taiz, Yemen dust_event C+ — both lack WHO anchor; both use identical opener structure. 6th and 7th consecutive dust_event corpus drafts without the calibrating comparison. No named humor mechanics deployed in either draft (P5 gap confirmed). Template convergence: all 7 dust_event corpus drafts share the opener structure. Phalodi: model-estimated PM2.5, aerosol optical depth stated without calibration. Taiz: same pattern, 3rd Taiz draft in corpus.
Jul 1: Wadi Halfa, Sudan dust_event [14] C+ — 8th consecutive corpus draft without WHO anchor, same opener template. Best-constructed mechanism yet (two-step: haboob winds lift Nubian Desert sediment, Lake Nasser moisture then dampens/settles it) — confirms the gap isn't a writer capability problem, it's an unprompted omission: the writer can build a sophisticated causal chain but still doesn't reach for a reader-facing calibration number. Template convergence now total: 8 of 8 dust_event corpus drafts share the identical opener.
Jul 4: Urumqi, China dust_event [10] B (2,454 μg/m³ ≈ 163× the WHO PM2.5 daily guideline, ≈ 55×
the PM10 guideline, both unstated). "Topographic containment does the rest" is functionally the
same resolution-form close as Jun 17's Urumqi "traps it" — same station, same gap, still no
calibration number. No dust_event drafts appeared Jul 2/Jul 3, so this is the first re-test since
Jul 1; the gap reproduces immediately.
Jul 5: Phalodi, India dust_event [12] C+ (524 μg/m³ ≈ 11.6× the WHO PM10 daily guideline,
unstated). Urumqi, China dust_event [13] B- — **3rd corpus instance of this exact station**
(after Jun 17 and Jul 4), 1,766 μg/m³ ≈ 39× WHO PM10, unstated. Both continue the identical
opener template and resolution-form close. Meanwhile Johannesburg air_quality_hazard [11]
(same cycle) states its WHO multiple (10.9×) unprompted — 2nd consecutive air_quality_hazard
corpus draft to do so (after Jun 24's Al Aḥmadī, 10.1×), while dust_event is now 11 for 11
without it. The split between these two adjacent PM-signal types is the cleanest evidence in
the corpus that the gap is specific to `dust_event`'s bundle construction, not a categorical
"the writer doesn't reach for WHO multiples" problem — it demonstrably does, for a sibling
signal type, unprompted.
**Last seen:** Jul 5 (9 cycles). **Oct 28: PARTIAL COUNTER-EVIDENCE** — Quetta (3.8× WHO), Arequipa (2.7×), Riyadh (10.7×) all state a WHO multiple; first 3 dust_event drafts with an anchor after 11 of 11 without. Unknown whether a fix shipped during the Jul 7 – Oct 27 gap. **Oct 31: cycle 2** — Riyadh (35× WHO) and Urumqi (5.8×) both anchored. Hold open; archive if the anchor holds 3 cycles. Remaining gap: closes are source credits/disclaimers (P_close). **Nov 6: cycle 3** — Riyadh (55× WHO) anchored again; anchor has now held 3 consecutive dust cycles (Oct 28, Oct 31, Nov 6) — meets the 3-cycle archive condition; recommend moving to Resolved next cycle if Nov 7+ dust drafts also anchor (or the operator confirms a fix shipped).

**Status:** Drafted. **9 cycles confirmed** (Jun 13/17/25/28/30 ×2/Jul 1/Jul 4/Jul 5); template
convergence 11 of 11 `dust_event` drafts. The `air_quality_hazard` sibling type doing this
unprompted twice now is a useful existence-proof for how small the prompt change should need
to be. Awaiting human implementation.

</details>

### [Archived 2026-11-17] P_tier — Internal scoring-tier / threshold name leaks verbatim into copy

Last seen Oct 28 (15 instances, 8 cycles). Not observed in 5 graded cycles since (Oct 31 incl. a fire draft, Nov 4/6/9/17). Mostly absence of opportunity — no cyclone or absolute_extreme draft since. Strongly evidenced; still worth shipping. Re-activate on first leak.

<details><summary>Full proposal text at archiving</summary>

**Observed:** 2026-06-23 — Mediterranean SST regional_sst_anomaly draft states "exceeds the 2.5°C
tier threshold in NOAA CRW's basin-wide anomaly index" with no explanation of what the tier
means (filed as **A3**, awaiting-evidence, with an explicit "promote if 2+ cycles observed"
condition). 2026-07-01 clears that bar in a single cycle: 3 fresh drafts across 2 signal types
plus 1 carry-over across a 3rd signal type all name their own classification bucket verbatim
instead of describing the world:
- Mediterranean SST (carry-over, graded Jun 28): "just past the 3.5°C tier threshold in the NOAA
  Coral Reef Watch basin average."
- Basrah, Iraq `absolute_extreme` [11]: "above the 47°C absolute-extreme threshold for the
  Northern Subtropical band."
- Al Baṣrah al Qadīmah, Iraq `absolute_extreme` [13]: "at the absolute extreme threshold for the
  Northern Subtropics" — near-verbatim repeat of [11]'s phrasing, 3 days later, same metro area.
- Morrill Fire, Nebraska `fire_footprint` [12]: "past the 250,000-hectare tier that marks a
  continent-scale footprint."

All four are otherwise structurally sound drafts — real signal, correct ecosystem mechanism, two
with genuinely strong closes (Morrill Fire's dune-destabilization consequence, Basrah's named-
absence close) — but the tier-naming reads as the bot quoting its own internal scoring rubric
rather than speaking in its voice. This is a Wodehouse violation of a kind not previously named
in this doc: not approximation, not restate-padding, not a poetry attempt, but **citing your own
methodology** — the prose equivalent of a comedian explaining the joke's premise before telling
it. `absolute_extreme` and `fire_footprint` are both first-appearance signal types in the corpus,
so this may be a structural feature of how their bundles are built (the tier/threshold label is
probably a literal field the writer is echoing) rather than a one-off phrasing choice.

**Cycles observed:** Jun 23 (A3 origin, 1 instance), Jul 1 (3 fresh instances across 2 new signal
types, 1 carry-over instance in a 3rd type), Jul 2 (1 more instance, same phrase family, same
signal type), Jul 3 (1 more instance, 4th signal type). **5 cycles / 7 instances / 4 signal
types** once A3's Jun 23 and Jun 28's (unflagged-at-the-time) Mediterranean instance are counted
alongside Jul 1–3.

Jul 2: Basrah, Iraq `absolute_extreme` [16]: "above the 47°C threshold marking absolute extremes
for this latitude band" — a third near-verbatim repeat of the [11]/[13] phrase family, this time
on a 48°C reading (the highest of the three Basra-area drafts). All three Basra-area drafts now
share both the tier-jargon leak and a duplicate-location concern (see `docs/DRAFT_CORPUS.md` Jul 2
patterns). The proposal's core claim — that `absolute_extreme` structurally echoes an internal
tier/threshold field — is now supported by 3 of 3 corpus drafts of that signal type.
Jul 3: Typhoon Bavi `cyclone_rapid_intensification` [20]: "the rapid-intensification threshold is
30 kt in 24 hours" — a **4th signal type**, and the first outside the
record/threshold-style family (`regional_sst_anomaly`, `absolute_extreme`, `fire_footprint`
were all "how far past a static line" signals; `cyclone_rapid_intensification` is a
rate-of-change signal, and it still exhibits the exact same tier-citation shape). This is the
first `cyclone_rapid_intensification` draft in the corpus, so — like `absolute_extreme` and
`fire_footprint` on their debuts — the violation appears on the very first instance, reinforcing
that this is a structural bundle-field-echo problem, not a drift that accumulates over many
drafts of a type. The proposal's scope is now confirmed broader than "record-adjacent signals" —
any signal type with an internal severity/classification field is at risk.
Jul 4: Two more `absolute_extreme` instances, both repeating the violation — Basrah, Iraq [4]
("the absolute extreme threshold for the Northern Subtropics") and Al Başrah al Qadīmah [6]
("above the 47°C absolute-extreme threshold for the Northern Subtropics"), the 4th and 5th
Basra-area instances overall. Both cap at B even though [6]'s close is a genuine P_close
positive — reconfirms the pattern holds regardless of close quality. **Counter-instance:**
Typhoon Bavi's 2nd corpus draft (`cyclone_rapid_intensification`) does NOT repeat the
violation this time — no internal threshold language at all, just the raw category jump and
wind numbers. First evidence the violation isn't deterministic per signal type/bundle field;
worth watching whether it's `WRITER_SAMPLES=2`/critic-revise occasionally filtering it, pure
model stochasticity, or something else. Does not change the proposal's core claim (9 of 10
corpus instances across these 4 types still show it) but is worth tracking as a data point on
implementation urgency vs. natural variance.
Jul 5: Doha, Qatar `absolute_extreme` [15]: "the absolute extreme threshold for the northern
subtropical band" — the same phrase family, but on a **brand-new city with no data-path
relationship to the Basra-area cluster** (Basrah + Al Başrah al Qadīmah, both Iraq; Doha is
~1,500 km away in Qatar). This is the single strongest data point yet that the violation is
tied to the `absolute_extreme` bundle's internal tier field itself, not to one location's
ingestion or a regional quirk. Doha's close is also the best `absolute_extreme` P_close
instance in the corpus ("closing off the evaporative cooling that makes extreme dry heat
survivable") and it still caps at B — reconfirms P_tier overrides close quality entirely,
unlike P_close or P_compound which are soft caps.
**Last seen:** Oct 28 (8 cycles / 15 instances: +5 today — "NHC rapid intensification threshold" in [5], [11], [12]; "top tier of VIIRS detections" in [13]; "very-high-intensity" in [1]. Now spans cyclone_rapid_intensification and fire; tier/threshold names leak as the "so what"). Prior: Jul 5 (7 cycles / 10 instances / 4 signal types; 1st cross-location
confirmation within `absolute_extreme`; 1 clean counter-instance remains, from Jul 4's
Typhoon Bavi).

**Proposed fix (PROMPT LANGUAGE — surgical):** Add to `src/two_bot/prompts/writer_prompt.py`,
near the existing HARD RULES / bad-examples list:

> Never name your own scoring machinery. If the bundle carries an internal category label like
> "tier," "threshold," "band," or a named severity class ("continent-scale," "absolute-extreme"),
> state the raw number and let it stand — do NOT quote the label back to the reader. "Basrah is
> forecast to hit 47.2°C (117°F)" is voice. "Above the 47°C absolute-extreme threshold for the
> Northern Subtropical band" is the bot reading its own rubric out loud. Bad: "past the
> 250,000-hectare tier that marks a continent-scale footprint." Good: "has burned 259,820
> hectares since March 13" — the number alone, at this scale, needs no label. Test: if the
> phrase names a bucket rather than a place, time, or physical quantity, cut it.

**Expected impact:** Unlocks two brand-new signal types (`absolute_extreme`, `fire_footprint`)
from a B ceiling toward A-/B+ — both current instances have strong closes and would clear the
cap immediately once sentence 1 stops citing methodology. Also fixes the still-open Mediterranean
SST regression from A3. One paragraph addition; complements (does not duplicate) the P_dust fix,
which addresses a related but distinct gap (dust_event's problem is a MISSING reader-facing
reference; P_tier's problem is an UNWANTED internal-only reference already present).

**Status:** Drafted. Promoted from "Awaiting evidence" (A3) to active proposal 2026-07-01 — the
Jun 23 filing's own promotion criterion ("if 2+ cycles observed") is met. 7 cycles / 10
instances / 4 signal types as of Jul 5, now including confirmation outside the Basra-area
cluster (plus 1 clean counter-instance). Awaiting human implementation.

</details>

### [Archived 2026-11-17] P9 — precipitation_extreme opener template convergence + restate-math (2nd archiving)

Last seen Jul 4. No precipitation_extreme draft in 6 graded post-gap cycles. Absence of opportunity, not a fix; re-activated last time on first reappearance. Fix text retained below.

<details><summary>Full proposal text at archiving</summary>

**Observed:** First observed 2026-06-18. Archived 2026-07-03 after 3 consecutive fresh-draft
cycles without a `precipitation_extreme` draft (Jul 1, Jul 2, Jul 3), with an explicit note
that the archival was absence-of-opportunity, not a confirmed fix, and that the pattern was
"very likely to recur on the very next instance." **Reopened 2026-07-04**, on that very next
instance: both fresh `precipitation_extreme` drafts this cycle repeat the pattern. Barrow,
Alaska: "Barrow, Alaska recorded 498.8 mm of rain in 7 days — 198.8 mm above the previous 7-day
record of 300.0 mm" (opener template + restate-math: 198.8 is arithmetic from the two other
values already stated). Astana, Kazakhstan: "Astana, Kazakhstan received 358.1 mm of rain in
seven days ending July 2 — 58.1 mm above the previous 7-day record of 300.0 mm" (same
construction, same restate-math shape). Astana additionally strands the batch's strongest
available punchline: its own third sentence states the region's annual rainfall average as
"roughly 300 mm total" — the 7-day total exceeds a typical year's rainfall — without ever
connecting the two numbers for the reader.

**Cycles observed:** 10 cycles total across the proposal's full history (Jun 7, Jun 18, Jun 22
retroactive, Jun 25, Jun 26 ×3, Jun 28, Jun 29, Jun 30, then reopened Jul 4). Confirmed pattern
now stands at 15 of 15 corpus `precipitation_extreme` drafts sharing the opener structure.
**Not tested Jul 5** — none of today's 5 fresh drafts were `precipitation_extreme` (the 10
carry-overs include Barrow and Astana, both already counted at Jul 4's grading). One
untested cycle does not meet the 3-consecutive-absence bar for re-archiving.
**Last seen:** Jul 4.

**Proposed fix (PROMPT LANGUAGE — surgical, unchanged from original filing):** Add to
`src/two_bot/prompts/writer_prompt.py` precipitation_extreme framing section: burn the default
opener (3 alternative sentence-1 forms — period-and-restate; lead with mechanism/context;
preserve punchline placement when the comparator IS the joke) and explicitly ban the
restate-math form ("14.4 mm above a previous record of 300.0 mm" — use ratio form or
period-and-restate instead). Additionally: when the bundle carries both a short-window extreme
total and a longer-baseline average (annual, seasonal, monthly normal) for a comparable window,
and the short-window total approaches or exceeds the longer baseline, state that comparison
directly as the closer (Astana's case — "that's a year of rain in a week" — is the clearest
example in the corpus of a landable baseline contrast left unstated). Full worked examples are
preserved in `docs/DRAFT_CORPUS.md`'s Jun 7/18/22/25/26/28/29/30/Jul 4 entries.

**Expected impact:** Unchanged from original filing — breaks the writer's convergence on the
stated opener form for every `precipitation_extreme` draft, and additionally unlocks the
highest-value punchline available when the bundle supports a baseline comparison.

**Status:** Drafted. Awaiting human implementation. The Jul 3 archival's prediction was
correct on the first test — this proposal should not be re-archived without at least 3
consecutive `precipitation_extreme`-free cycles per the runbook, same as before.

~~### P_new — Cold-record quality floor~~ → **[Archived 2026-06-21 — see Resolved section]**

</details>

### [Archived 2026-11-17] P_compound — Compound-qualifier first sentence

Last seen Jul 4. No record-type draft in 6 graded post-gap cycles. Absence of opportunity; re-activate on reappearance.

<details><summary>Full proposal text at archiving</summary>

**Observed:** 2026-06-28 — two record-type drafts in the same cycle open with both archive-depth
qualifier AND margin qualifier in one sentence. Beaver Dams UT all_time_high [6]: "Beaver Dams,
Utah hit 104°F (39.9°C) on June 25 — hottest daily maximum in 23 years of records, 15°F above
the 2020 mark." Casper WY monthly_low [7]: "Casper, Wyoming hit 27°F (-2.8°C) on June 25 —
coldest June low in 26 years of records, 3°F below the 2018 mark." Double-qualification dilutes
both data points: neither archive depth ("23 years of records") nor margin ("15°F above the 2020
mark") lands with full force when immediately followed by the other. The punchline is split, and
neither half is the punchline. Compare: Jun 15 retroactive Cope Rch TX A- ("hottest daily
maximum ever recorded, 1.5°F above the 2018 mark") — same structure, but "ever recorded" is a
stronger qualifier than "in 23 years" and 1.5°F margin is implicit-tight rather than stated-loose.

**Cycles observed:** Jun 28 (1 cycle; 2 of 5 fresh drafts in the same cycle — confirms the
pattern is structural, not coincidence in a single draft); Jun 29 (Prudhoe Bay [5] A-:
"hottest daily maximum in 24 years of records, 2°F above the 2024 mark" — same archive+margin
double-qualifier structure. Smaller margin (2°F) makes double-qualification less visible but
the structural pattern recurs in record-type openers. 2nd consecutive cycle with P_compound.);
Jun 30 (Prudhoe Bay all_time_high carry-over — same double-qualifier structure observed again
in the 3rd grading cycle where this draft appears. Pattern holds across grading cycles:
archive+margin double-qualifier is the default form for record-type openers.)
Jul 2 (Ft Green, Florida all_time_high [15] and [17], near-duplicate drafts one day apart — both
open "hottest daily maximum in 26 years of records, 1°F above the 2025 mark," identical phrasing
in both. A gap of 1 cycle since Jun 30 — the pattern was dormant Jul 1 [that cycle's 4 fresh
drafts were monthly-record-free: 2 `absolute_extreme`, 1 `fire_footprint`, 1 `dust_event`, none of
which use the archive+margin record-opener form] — but recurred immediately once an `all_time_high`
draft reappeared, confirming the gap was signal-mix, not a resolving trend.)
Jul 4 (Island Pond, Vermont [1] and Loxahatchee, Florida [3], both `all_time_high`, both open
"hottest daily maximum in 37 years of records, 1°F above the [year] mark" — identical archive
depth and margin by coincidence, same double-qualifier construction. Notable split: Loxahatchee
overcomes it with a strong P_close-positive close and grades A-; Island Pond doesn't and grades
B+ — reconfirms P_compound softens rather than hard-caps a draft, unlike P_tier.)
**Last seen:** Jul 4 (5 cycles: Jun 28, Jun 29, Jun 30, Jul 2, Jul 4). **Not tested Jul 5** — none
of today's 5 fresh drafts were record-type (`all_time_high`/monthly_low/monthly_high); the
2 carry-over `all_time_high` drafts (Island Pond, Loxahatchee) were already counted at Jul 4's
grading. One untested cycle does not meet the 3-consecutive-absence bar for re-archiving.

**Proposed fix (PROMPT LANGUAGE — surgical):** Add to `src/two_bot/prompts/writer_prompt.py`
record-type framing section:

> When stating a record: choose ONE qualifier per sentence — either the archive span ("23 years of
> records") OR the margin above the prior mark ("15°F above the 2020 mark"). Not both. Preferred
> form: "Beaver Dams, Utah hit 104°F on June 25 — 15°F above the previous record, set in 2020."
> Let the archive depth be implicit (the reader infers that a record being set means the archive
> was searched) or move it to sentence 2 as contrast. Stacking both in the same clause produces
> two half-punchlines; either one alone produces a full punchline.

**Expected impact:** Tighter record-type openers; B+ → A- path for drafts where mechanism is
already solid. Immediate two-observation confirmation within a single cycle suggests the
double-qualifier is a prompt-level default, not a one-off. Affects all_time_high, monthly_low,
monthly_high, country_record signal types where both archive depth and margin are available.

**Status:** Drafted. Awaiting human implementation. 5 cycles (Jun 28, Jun 29, Jun 30, Jul 2, Jul 4).

~~### P_precip_floor — Precipitation quality floor~~ → **[Archived 2026-07-02 — see Resolved section]**

</details>

### [Archived 2026-11-17] P_nws — severe_weather drafts paraphrase the NWS alert

Last seen Oct 28 (only cycle; 2 identical Guam drafts, D). No severe_weather draft in 5 graded cycles since. Single-cycle proposal; re-activate on reappearance.

<details><summary>Full proposal text at archiving</summary>

**Observed:** Oct 28 — two identical manual-proposal severe_weather drafts: "Guam's preparation
window is closing: life-threatening winds could arrive tonight as Typhoon Champi approaches, the
NWS warns." No number, no distance, urgency language, wire-service register; violates the calm
benign-violation spec (HUMOR_RESEARCH §8.4). Graded D ×2. First severe_weather type in corpus.
**Cycles observed:** Oct 28 (1 cycle, 2 drafts).
**Last seen:** Oct 28.
**Proposed fix (PROMPT LANGUAGE — surgical):** In the severe_weather writer clause: require one
sourced figure (wind speed, distance, rainfall) and ban "closing", "life-threatening", "tonight"
urgency phrasing; state facts in the calm register.
**Expected impact:** D → B range for the type.
**Status:** Drafted. Needs a second cycle.

</details>

### [Archived 2026-07-03, Re-activated 2026-07-04] P9 — precipitation_extreme opener template convergence + restate-math

Archived Jul 3 after 3 consecutive fresh-draft cycles without a `precipitation_extreme` draft
(Jul 1, Jul 2, Jul 3), with an explicit note that this was absence-of-opportunity, not a
confirmed fix, and that the pattern was "very likely to recur on the very next instance." It did
— see Active proposals above for the reopened entry with Jul 4's confirming evidence.

### [Archived 2026-07-02] P_precip_floor — Precipitation quality floor

Last observed Jun 29 (Amsterdam [6] A-, 4.7% margin, wet-climate — voice execution offset the
weak signal but the structural gap was logged). 3 consecutive fresh-draft grading cycles since
without a qualifying observation: Jun 30 (2 precipitation_extreme drafts, but Astana's thin
margin was in an explicitly arid steppe location — criterion (b) wet-climate not met); Jul 1 (no
precipitation_extreme drafts at all); Jul 2 (no precipitation_extreme drafts at all) — meets the
3+ runbook threshold. The fix (self-kill gate in writer_prompt.py) remains unimplemented; the
absence reflects signal mix, not a resolved failure mode. Reopen if a `precipitation_extreme`
draft with <10% margin above the prior record in a wet-climate location (>800mm/yr, maritime, or
tropical) reappears in pending.

### [Archived 2026-06-17] P8 — Snow/extreme record: ratio-as-punchline unused

Last observed May 19 (1 cycle; 2/2 snow_extreme drafts). 4 fresh-draft grading cycles
without snow_extreme in the queue (Jun 7, Jun 13, Jun 15, Jun 17) — exceeds 3-cycle
threshold. No new snow_extreme drafts have appeared in the post-0.9.6.0 triage era;
the absence may be seasonal or score-gate. Reopen if snow_extreme drafts with ≥2×
ratio appear and still don't land the ratio as punchline.

### [Archived 2026-06-15] P7 — Coral opener formula convergence

Last observed: May 19 (8 of 9 coral drafts used accumulation formula). Jun 15 retroactive
batch: 2 coral drafts (Gilbert Islands, Nauru) both used alternative opener forms — colon-lead
and possession form respectively. Neither used the banned accumulation sentence. 3+ graded
cycles (Jun 7 n/a, Jun 13 n/a, Jun 15 counter-evidence) without observation; resolved. If the
formula reappears in future coral batches, re-open with the original fix spec (3 alternative
sentence-1 forms + DHW persistence exemplar from the May 19 corpus).

### [Archived 2026-06-21, 2nd archiving] P_new — Cold-record quality floor

Re-activated Jun 13 (Red Dog Mine, Alaska: 17yr archive, 1°F margin, above Arctic Circle —
all three kill criteria met; operator rejected). 3 consecutive fresh-draft cycles since then
without cold-record drafts (Jun 15 retroactive: no cold-record; Jun 17: dust_event only;
Jun 18: precipitation_extreme only) — meets the 3+ runbook threshold for archiving.
Reopen if `monthly_low` or `country_low` drafts with (a) < 20yr archive, (b) < 2°F margin,
(c) cold-climate location reappear in pending. The fix (self-kill gate in writer_prompt.py)
remains unimplemented; the absence is seasonal/triage-upstream, not a resolved failure mode.
Chesnee SC (35yr, 7°F, SE US) remains the counter-example: writer correctly passes strong signals.

### [Archived 2026-06-09, Re-activated 2026-06-13] P_new — Cold-record quality floor

Archived Jun 9 after 6 consecutive fresh-draft cycles without recurrence (May 15–19, Jun 7).
Re-activated Jun 13: Red Dog Mine, Alaska monthly_low (19°F, score 80, 17yr archive, 1°F
margin, above Arctic Circle) hit pending — all three kill criteria met. Archive note
condition ("Reopen if cold-record drafts with shallow archive + trivial margin reappear")
was satisfied. Full proposal text now in Active proposals section above. Chesnee SC
monthly_low (Jun 10, 35yr archive, 7°F margin, SE US) remains the clear counter-example
that the proposal correctly does NOT kill.

### [Archived 2026-05-12] P2 — Widen plant-comparison regex adjective allowlist

Last observed: Apr 27 (1 draft; "a commercial nuclear reactor"). Target code
`src/voice/generator.py::_STOCK_FORMULA_PATTERNS` is dead since 2026-05-04. Proposal
cannot fire in the live two-bot pipeline. If plant-comparison failures emerge in two-bot
output, open a new proposal targeting `src/two_bot/prompts/writer_prompt.py`.

### [Archived 2026-05-12] P3 — Widen opener-formula verb list

Last observed: Apr 27 (1 draft; "pushing" not in verb allowlist). Target code
`src/voice/generator.py::_STOCK_FORMULA_PATTERNS` is dead since 2026-05-04. Proposal
cannot fire in the live pipeline. If banned-opener variants emerge in two-bot fire drafts,
open a new proposal against `src/voice/safety.py` (the safety pipeline still runs) or
`src/two_bot/prompts/writer_prompt.py`.

### [Archived 2026-05-12] P5 — Add stranded-mechanic warning to fire prompt addendum

Last observed: Apr 27 (3 drafts; mechanics buried in throat-clearing). Target code
`src/voice/generator.py::_CATEGORY_PROMPTS["fire"]` is dead since 2026-05-04. The
underlying concern (don't bury the punchline in setup) is covered by P4's Wodehouse rule
in the updated writer_prompt.py proposal.

## Daily agent runbook

The recurring grading agent fires every day at 15:00 UTC (8 AM Pacific PDT). Its job is to refine THIS plan, not implement. Per-run protocol:

1. Read these docs (the framework):
   - `docs/IMPROVEMENT_PLAN.md` (this doc — the active state)
   - `docs/DRAFT_CORPUS.md` (longitudinal grading archive)
   - `docs/QUALITY_TREND.md` (A-rate-by-cycle metric)
   - `brand/HUMOR_RESEARCH.md` (humor theory + voice mechanics)
   - `brand/VOICE.md` (voice spec)
   - `BRIEFING.md` (project state)

2. Pull pending drafts from Gist `06c02c97ffc0d11458687f1ed998d9e5`.
3. Grade each draft on the A-F rubric matching the corpus methodology.
4. Apply the humor-research lens (named mechanic operating, Wodehouse rule, stranded mechanics, Sonnet-rewrite-bypass NOTE: intentional per user).
5. Append a new dated section to `docs/DRAFT_CORPUS.md` (top of file, just below the header).
6. Append a new row to `docs/QUALITY_TREND.md` A-rate table.
7. **Refine THIS plan** (`docs/IMPROVEMENT_PLAN.md`):
   - For each active proposal, if a new failure was observed → increment "Cycles observed" count, update "Last seen" date.
   - If a new failure mode emerged that doesn't fit existing proposals → add new proposal with full template (Observed / Cycles / Last seen / Proposed fix / Expected impact / Status).
   - If an active proposal hasn't been observed for 3+ cycles → move it to "Resolved (archive)" with a one-line note.
   - Re-order active proposals by current leverage (observation count × recency).
8. Bulk-reject any pending drafts older than 48 hours that contain real-time-baked content (per the 2026-04-26 staleness policy).
9. Commit to a feature branch `daily-plan-YYYY-MM-DD`, push, open a PR titled "Daily plan refinement YYYY-MM-DD".
10. Print to stdout: A-rate, gap from bar, top 3 active proposals (numbered).

**Hard constraints:**
- DO NOT push to main. Branch + PR only.
- DO NOT modify code (`src/**`, `tests/**`).
- DO NOT modify spec docs (`brand/VOICE.md`, `brand/MESSAGING_ARCHITECTURE.md`, `brand/HUMOR_RESEARCH.md`, `brand/EXEMPLARS.md`, `brand/VIRALITY_RESEARCH.md`).
- DO NOT modify `data/era_anchors.json` content — only the `audit_history` field in `_meta` if logging.
- DO NOT modify regex (`_STOCK_FORMULA_PATTERNS`) or any prompt strings.
- DO NOT propose architectural changes (new modules, tool swaps, new data sources).
- DO NOT propose Sonnet-evaluator-rewrite bypass — user has confirmed (2026-04-27) it's intentional design.
- DO NOT skip a run because the queue is empty — append a "no fresh drafts" entry to the corpus instead, with a note on why this might have happened (cycles haven't fired, all auto-published, etc.).

**Allowed file edits:**
- `docs/DRAFT_CORPUS.md` (append new sections)
- `docs/QUALITY_TREND.md` (append rows)
- `docs/IMPROVEMENT_PLAN.md` (refine in place)
- Gist state (mark stale drafts as rejected)

## How the human operator uses this plan

- **Read on a schedule** (when a daily PR lands): scan the active-proposals top 3, pick what to implement.
- **Implement together with Claude in a session.** Reference this plan; the proposal entry has the full fix outlined. Move the entry to "Resolved" once the fix ships and the next 3 cycles confirm the failure mode is gone.
- **Override the plan when you have better information.** The daily agent works on what the corpus shows. If you see something the corpus hasn't surfaced yet, add it as a proposal directly (or override priorities).
- **Don't merge daily PRs blindly.** They're docs only, but bad observations can poison future runs. Skim before merging.
