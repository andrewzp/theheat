# @theheat Draft Corpus — Voice Learning Archive

Running inventory of pending drafts, each preserved with its full text,
grade, and commentary. Purpose: build a longitudinal record of what
Gemini produces under the current system prompt so we can see voice
patterns, template traps, and quality drift over time.

Each draft is recorded even when rejected. The corpus IS the learning
material — specific wording, specific failure modes, specific framings
that worked. Re-read this before any voice-engine intervention.

Add new dated sections at the top. Oldest stays at the bottom.

## 2027-01-02 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Jan 2 10:11Z, `_state_rev` 4225,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–Jan 1: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~540.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 16 gist revisions read (Jan 1 13:33Z to Jan 2 10:11Z).

**Why there's nothing fresh:** three runs with an alerts pass since the Jan 1 pull (Jan 1 19:50Z [`both`],
22:12Z; Jan 2 05:56Z). One writer attempt in each, `drafted: 0` in all three. All three attempts were on one
cell: (37.05, -118.35), eastern Sierra Nevada, California, 189.6 mm for 31 Dec, 81 against 72. All three were
stopped by the local fact check. None reached a model reviewer, none reached pending, none is graded. Nothing
posted: the last post is still Seattle (Dec 21 05:28Z), ~297.5h back. No alerts run between 05:56Z and the
pull, nine hours; yesterday had two in that window.

No commit on main since #972. All three runs are on it (0.9.109.245, `9f806b3`).

The killed texts (links dropped), in order:
- Jan 1 19:53Z, fact check `rainfall_country_required`: "189.6 mm of water-equivalent precipitation over one
  grid cell in the US in 24 hours on 31 Dec UTC, NASA satellites estimate."
- Jan 1 22:14Z, same bundle hash, same text hash, same kill.
- Jan 2 05:58Z, same bundle hash, fact check `rainfall_country_required`: "189.6 mm of water-equivalent
  precipitation over one grid cell in the US in 24 hours on 31 Dec UTC — NASA satellites estimate."

What these show:
- **Second cycle, same word.** "the US" against a check that wants "United States": 3 of 3 today, 6 of 7
  across the two cycles, three cells, two daily frames. The bundle is unchanged in kind: `map_region: United
  States`, `country: "US"`.
- **Two of three are byte-identical.** Same text hash at 19:53Z and 22:14Z. The third differs by one mark:
  the comma before the attribution became an em dash.
- **Closer to the reference than yesterday.** No coordinates, no "(IMERG)". Two of three keep the reference's
  comma. The only departures are "the US" and, once, the dash. So yesterday's extras were not a trend; the
  article repair is.
- **One cell, three runs, no rotation.** The neighbouring cell (36.95, -118.35) was held at `triage_cap`
  (`global_cap=1`) every run and never got the slot. #927 rotates after a critic kill; nothing rotates after
  a local fact-check kill, and `writer_negative_cache` is empty at the pull. A deterministic failure is
  retried at full writer cost until the frame expires.
- Still one-decimal mm and no inches on a US cell.
- No critic or fact-check model call this cycle: every text died at the local precheck. Writer ran as
  `claude-sonnet-4-6` (three calls); newsworthiness requested as `gemini-2.5-flash`, resolved as
  `gemini-3.5-flash-lite`.

What the runs saw and did not write:
- Suppression rows read since the pull, by stage: `automatic_policy` 271, `score_gate` 18, `editorial_scope`
  4, `triage_cap` 3, `fact_check` 3, `automatic_source` 1. The log keeps 100 rows per write, so these are
  floors (run funnels report `automatic_policy` 165, 165, 113).
- `coral_bleaching`: 48–49 regions in each of the three runs, 146 rows, 52 distinct regions (73–88 against
  72; Northern and Southern Line Islands, Panama Pacific East and West, Phoenix Islands at 88), held
  `type_has_no_automatic_arming_route`. Second cycle.
- Cold `absolute_extreme`: at least 111 rows (83–91 against 78; Dillon, Monte Vista, Fraser, Blue Mesa Lake,
  Crested Butte, Antero Reservoir among them), held `type_has_no_automatic_arming_route`. Fewer than
  yesterday's 362 because coral now fills most of the 100-row window.
- Coastal: Los Angeles, CA in all three runs, San Francisco, CA in two, Anchorage, AK in one (62–63 against
  60), held `type_has_no_automatic_arming_route`.
- `precipitation_extreme`: Guayaquil, Ecuador in all three runs (73 against 70), held
  `type_has_no_automatic_arming_route`. First over-gate city rain row in the recent log.
- `fire`: five FIRMS rows with no arming route (near Kigali, Rwanda at 71 against 64; Australia and Ghana at
  the gate). Eight more one point under it.
- `record`: Great Falls Climate over the gate (76 against 72), held `autoship_source_stale`. One under (70).
- `anomaly`: one row a point under the gate (73 against 74; 10.0°C below the monthly normal).
- NWS alerts: Pribilof Islands twice, Yukon Delta Coast and San Bernardino, CA once each,
  `editorial_forecast_excluded`.
- `river_flood`: six gauge rows 0.1 to 0.4 ft over flood stage, all under the gate (50–51 against 62).
- `fire_footprint`: the Colorado (41,279 ha) and Oregon (27,142 ha) complexes again, 60 against 72.
- `automatic_selection`: 2 potential types, 53–54 held, in each run (yesterday 0 potential).
- No reganom row, no sea-ice row, no METAR hold row in the rows read.
- Run status: three of three `partial_failure`, all on `ocean_sst` (`schema drift: missing required
  field(s): 2027`). That is six consecutive runs, every run of 2027. PDO `degraded` in the two Jan 1 runs,
  last-good from 2026-07-01. GHCN and GDACS `degraded` in all three. FIRMS served via MODIS_NRT at 05:56Z.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** twenty-second cycle with nothing to grade. The writer was called three times on one
cell and wrote "the US" three times. Same deterministic kill as yesterday, now six texts. The bot has not
posted in twelve days.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~540.5h (created Dec 11 02:35Z), reports "9 Dec UTC", over three weeks back. Strict
  stale, 21st cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  23rd cycle. Still `pending` fifteen and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: counted, weak, observational.** One cell held the writer slot on three of three runs with
   an unchanged bundle and, twice, an unchanged text. 33 cycles, last Jan 2.
2. **P_rain_region: counted, second cycle.** 3 of 3 texts. Cumulative 6 killed texts, 3 cells, 2 frames. The
   repeat answers yesterday's watch item: it is not a one-off.
3. **P_sat_rain (addressed): not seen.** No coordinates, no product name, no qualifier stack. Yesterday's
   sighting stays a single one; status stays addressed.
4. **P_close: not counted** (22nd cycle without a graded draft).
5. **P_coastal_lead (archived): no coastal text.** Six coastal rows, held before the writer. 9/9 stands.
6. No era-anchor, political-anchor, banned-opener, plant-comparison or stranded-mechanic observations. No
   Wodehouse count on killed texts. No A-grade mechanic to log.

### Followups
- Operator: P_rain_region is now the one thing between the writer and a model review on US rain cells. Six
  writer calls spent on it in two days. The reference-wording half (print "in the United States") is the
  smaller change.
- Operator: `ocean_sst` has failed all six runs of 2027 on a missing `2027` field. Every run this year is
  `partial_failure`.
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: twelve days without a post. 146 coral rows, 111 cold rows, six coastal rows, Guayaquil rain and
  five fire rows cleared their gates and were held `type_has_no_automatic_arming_route`. If these holds are
  intended, nothing to do.
- Operator: PDO still serving a July value. Logged only.
- Operator: state gist is 9.82 MB at the pull (peak 9.85 MB at Jan 2 06:00Z), 16 `state_size` warnings since
  the Jan 1 pull.
- Watch tomorrow: whether a 1 Jan frame promotes a US cell and whether the count reaches a third cycle.

## 2027-01-01 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Jan 1 13:33Z, `_state_rev` 4210,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–31: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~516.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 26 gist revisions read (Dec 31 15:30Z to Jan 1 13:33Z).

**Why there's nothing fresh:** six alert runs since the Dec 31 pull (Dec 31 15:30Z, 16:19Z, 19:49Z; Jan 1
01:21Z, 11:30Z, 12:40Z). Four writer attempts, one per run from 16:19Z to 11:30Z, `drafted: 0` in all six.
All four attempts were on one storm: two rain cells in the Sierra Nevada, California, for 30 Dec, both 81
against 72. Three were stopped by the local fact check, one by the critic. None reached pending, none is
graded. Nothing posted: the last post is still Seattle (Dec 21 05:28Z), ~273.5h back.

No commit on main since #972. All six runs are on it (0.9.109.245, `9f806b3`).

The killed texts (links dropped), in order:
- Dec 31 16:19Z, cell (37.85, -120.15), 168.6 mm, fact check `rainfall_country_required`: "168.6 mm of
  water-equivalent precipitation over one grid cell in the US in 24 hours on 30 Dec UTC — NASA satellites
  estimate."
- Dec 31 19:49Z, same cell, same bundle hash, critic `weak_signal`: "168.6 mm of water-equivalent
  precipitation estimated over one grid cell in the United States in 24 hours on 30 Dec UTC — NASA satellites
  (IMERG)."
- Jan 1 01:21Z, neighbouring cell (38.15, -119.85), 172.5 mm, fact check `rainfall_country_required`: "172.5 mm
  of water-equivalent precipitation over one grid cell in the US (38.15°N, 119.85°W) in 24 hours on 30 Dec UTC
  — NASA satellites estimate."
- Jan 1 11:30Z, first cell again, same bundle hash, fact check `rainfall_country_required`: "168.6 mm of
  water-equivalent precipitation over one grid cell in the US (37.85°N, 120.15°W) in 24 hours on 30 Dec UTC —
  NASA satellites estimate."

What these show:
- **New kill code, same cause three times.** The local check (`rainfall_observed.claim_failures`) wants the
  bundle's region name in the text as written: "United States". The writer wrote "the US" on three of four
  texts and was stopped before any model saw it. The one text that spelled it out passed the check and went
  to the critic.
- **The writer stopped copying the reference.** Dec 15–29 the rain text was the code-built reference verbatim
  or near it. All four today differ from it and from each other (four text hashes, two bundles). The reference
  for this bundle reads "over one grid cell in United States": no article, because it prints `map_region`
  straight. The likely reading is that the writer repaired the grammar and abbreviated while it was there.
  Inferred from the texts; the writer's reasoning is not kept. The bundle also carries `country: "US"`.
- **Coordinates and product name are back.** Decimal coordinates in parentheses on two texts, "(IMERG)" on
  one. Hemisphere letters are right this time. Both are the pre-#923 habits. No tildes, no restated scope,
  each qualifier once.
- **Em dash before the attribution on all four.** The reference uses a comma. Minor.
- First rain cell in the US. Still one-decimal mm, no inches, on the one country where inches would be read.
- #927 rotation worked once: after the `weak_signal` kill the 01:21Z slot went to the neighbouring cell. The
  11:30Z slot went back to the first cell. Local fact-check kills leave no deferral: `writer_negative_cache`
  is empty at the pull. #963's deferral counts `missing_qualifier` only, so it was not tested.
- Two cells held at `triage_cap` (`global_cap=1`) in each writer run, eight rows. The 12:40Z run served the
  same 30 Dec frame and promoted nothing; no reason in the rows read.
- Critic requested as `gemini-2.5-pro`, resolved as `gemini-3.8-flash` (three logged calls). Fact check and
  newsworthiness resolve as `gemini-3.5-flash-lite`.

What the runs saw and did not write:
- Suppression rows read since the pull, by stage: `automatic_policy` 531, `editorial_scope` 28, `score_gate`
  26, `triage_cap` 8, `fact_check` 3, `automatic_source` 2, `bundle_retention` 1, `critic` 1. The log keeps 100
  rows per write, so these are floors.
- Cold `absolute_extreme`: at least 362 rows, all six runs (83–91 against 78; Antero Reservoir, Gunnison, Monte
  Vista, Blue Mesa Lake, Scofield Dam among them), held `type_has_no_automatic_arming_route`.
- `coral_bleaching`: 48 regions in each of the three Jan 1 runs, 144 rows (73–88 against 72; Northern and
  Southern Line Islands, Panama Pacific, Phoenix Islands at 88), held `type_has_no_automatic_arming_route`.
  First coral rows in the recent log; the source came up with the new month.
- Coastal: Seattle, WA in five runs and Anchorage, AK in one (62–63 against 60), held
  `type_has_no_automatic_arming_route`.
- `fire`: 19 FIRMS rows with no arming route (64–66 against 64; South Sudan, near Cape Town, South Africa,
  Brazil, Australia). Six more one or two points under the gate.
- METAR: one pair and two or three gusts nominated in every run, held
  `awc_contrast_reader_context_unavailable` and `awc_gust_reader_context_unavailable`.
- `record`: Hickerson Park over the gate twice (74–75 against 72), held `autoship_source_stale`. Three under.
- `anomaly`: Andover #2 at the gate (74 against 74), lost to `bundle_capture_too_large`. Three under it.
- CAMS: 24 dust rows and three PM2.5 rows (71–78 against 66–68), `editorial_forecast_excluded`. One NWS alert
  (Eastern Sierra Slopes of Inyo County), same exclusion.
- `river_flood`: 12 gauge rows 0.3 to 1.3 ft over flood stage, all under the gate (51–54 against 62).
- `fire_footprint`: the Colorado (41,279 ha) and Oregon (27,142 ha) complexes again, 60 against 72.
- Monthly sources ran on the 1st. ENSO, NAO and AO `success`, nothing promoted. PDO `degraded`, served
  last-good from 2026-07-01.
- No reganom row, no sea-ice row.
- Run status: four of six `partial_failure`. Dec 31 15:30Z: `gpm_imerg` failed (three HTTP 503s on the 30 Dec
  file; recovered at 16:19Z). All three Jan 1 runs: `ocean_sst` failed, `schema drift: missing required
  field(s): 2027`. It was `success` in all three Dec 31 runs, so this started with the year. GHCN `degraded`
  in all six; GDACS `degraded` in all six; CO2 served last-good (Dec 28) at 01:21Z.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** twenty-first cycle with nothing to grade, but the writer was called again after two
silent cycles and lost three of four attempts to one word. "the US" fails a check that wants "United
States". The bot has not posted in eleven days.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~516.5h (created Dec 11 02:35Z), reports "9 Dec UTC", over three weeks back. Strict
  stale, 20th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  22nd cycle. Still `pending` fourteen and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: counted, weak, observational.** One cell held the writer slot on three of four attempts
   and one storm held all four. 32 cycles, last Jan 1. The unseen count resets; the archive question from
   Dec 31 is moot.
2. **P_rain_region (new): "the US" against a check that wants "United States".** Three deterministic kills on
   two cells. Filed in the plan.
3. **P_sat_rain (addressed): seen in its older form, weak.** Coordinates on two texts and the product name on
   one, all killed. No qualifier stack. The nine-cycle confirming run ends; status stays addressed pending a
   second sighting. The named-place text is still outstanding.
4. **P_close: not counted** (21st cycle without a graded draft).
5. **P_coastal_lead (archived): no coastal text.** Six coastal rows, held before the writer. 9/9 stands.
6. No era-anchor, political-anchor, banned-opener, plant-comparison or stranded-mechanic observations. No
   Wodehouse count on killed texts. No A-grade mechanic to log.

### Followups
- Operator: `ocean_sst` has failed every run of 2027 on a missing `2027` field. Looks like a year rollover in
  the schema check. Three runs marked `partial_failure` so far.
- Operator: the rain reference prints "in United States" for US cells. Either the reference gets the article
  or the writer is told to keep the region name as given; see P_rain_region. Until then a US rain cell is
  likely to die at the local check.
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: eleven days without a post. 362 cold rows, 144 coral rows, Seattle coastal and 19 fire rows
  cleared their gates and were held `type_has_no_automatic_arming_route`; METAR pair and gusts held on reader
  context every run. If these holds are intended, nothing to do.
- Operator: PDO has served a July value since at least this cycle's runs. Logged only.
- Operator: state gist is 9.77 MB at the pull (peak 9.77 MB at Jan 1 11:38Z), 25 `state_size` warnings.
- Watch tomorrow: whether a 31 Dec frame promotes a US cell again and whether the writer repeats "the US".

## 2026-12-31 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 31 07:54Z, `_state_rev` 4186,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–30: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~492.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 18 gist revisions read (Dec 30 15:59Z to Dec 31 07:54Z).

**Why there's nothing fresh:** four alert runs since the Dec 30 pull (Dec 30 15:59Z, 19:29Z, 22:00Z; Dec 31
06:05Z). `writer_attempted: 0`, `drafted: 0` in all four. No text of any kind, second cycle running.
`automatic_selection` reported 0 potential types each run (4, 4, 3 and 2 candidates, all held: fire and
`coastal_observed_report`). Nothing posted: the last post is still Seattle (Dec 21 05:28Z), ~249.5h back.

No commit on main since #972. All four runs are on it (0.9.109.245, `9f806b3`).

Yesterday's watch item: the 29 Dec IMERG frame was served in all four runs (633 city readings, one grid
download each) and promoted nothing. No grid-cell row in the suppressions read, no writer call, so the #963
deferral was not tested. `writer_negative_cache` is empty at the pull.

What the runs saw and did not write:
- Funnel kills across the four runs: `automatic_policy` 590, `score_gate` 28, `bundle_retention` 5,
  `automatic_source` 3, `editorial_scope` 3, `evidence_contract` 1. The suppression log keeps 100 rows per
  write, so the row counts below are floors.
- Cold `absolute_extreme`: at least 352 rows (83–91 against 78; Alamosa, Antero Reservoir, Aspen, Berthoud
  Summit, Black Mesa among them), held `type_has_no_automatic_arming_route`. One more (Clayton Springs, 85)
  lost to `bundle_capture_too_large`.
- Coastal: Seattle, WA in all four runs and San Francisco, CA in the first two (62–64 against 60), six rows,
  held `type_has_no_automatic_arming_route`.
- `fire`: seven FIRMS rows with no arming route. Near Kigali scored 82 against 64 at 06:05Z, the highest fire
  score in the recent log; Australia (70) and an unnamed point at 26.4N, 95.0E (64) in the three Dec 30 runs.
  Nine Central African Republic rows one point under the gate (63 against 64). FIRMS served via MODIS_NRT at
  06:05Z.
- `regional_anomaly`: "6 sampled cities in Central Brazil", 79 against 76, stopped at the evidence contract at
  06:05Z: `missing_provenance (raw_signal_dump)`. Same stop as the Dec 22 and Dec 25 reganom rows.
- METAR: one pair nominated in every run, held `awc_contrast_reader_context_unavailable`. No gust nominated.
- `record`: three rows over the gate (Quebec/Jean Lesage, Ste-Foy, Topsfield 2; 72–74 against 72), held
  `autoship_source_stale`. One under it (69).
- `anomaly`: Great Falls at the gate (74 against 74), lost to `bundle_capture_too_large`. Six more under it
  (71–73).
- `fire_footprint`: one Colorado complex (41,279 ha) and the Oregon one again (27,142 ha), both 60 against
  72. Source `degraded` at 06:05Z, skipped as already run in the other three.
- `river_flood`: eight gauge rows 0.4 to 1.9 ft over flood stage, all under the gate (51–55 against 62).
- NWS alerts: Pribilof Islands, three runs, `editorial_forecast_excluded`.
- No CAMS, no rain cell, no sea-ice row (Mondays only).
- All four runs `success`. GHCN `degraded` in all four (3 of 4 diff dates). GDACS `degraded` in all four
  (limited GeoRSS product, 0 selected). SST anomaly `degraded` twice (fallback recovered every sample).

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** twentieth cycle in a row with nothing to grade, and the second with no writer call.
The bot has not posted in ten days. Every candidate over a gate stopped before the writer: no arming route
(cold extremes, coastal, fire), stale source (records), missing provenance (reganom), reader context (METAR
pair). None of these is a voice problem and none is in this plan's scope.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~492.5h (created Dec 11 02:35Z), reports "9 Dec UTC", over three weeks back. Strict
  stale, 19th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  21st cycle. Still `pending` thirteen and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: not seen, not counted.** No writer attempt, so nothing held a slot twice. Stays at 31
   cycles, last Dec 29. Second unseen cycle. Both quiet cycles had no rain cell to promote; nothing changed
   in the code path. A third would meet the archive rule on the count alone; see the plan note.
2. **P_sat_rain (addressed): not seen, no text.** Nine confirming cycles stands. The named-place text is
   still outstanding.
3. **P_close: not counted** (20th cycle without a graded draft).
4. **P_coastal_lead (archived): no coastal text.** Six coastal rows, held before the writer. 9/9 stands.
5. No era-anchor, political-anchor, banned-opener, plant-comparison, Wodehouse or stranded-mechanic
   observations: there is no text to observe. No A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: ten days without a post. Coastal (Seattle, San Francisco), the Kigali fire at 82 and 352 cold
  rows all cleared their gates and were held `type_has_no_automatic_arming_route`; the METAR pair is held on
  reader context in every run. If these holds are intended, nothing to do.
- Operator: the Central Brazil reganom row is the third to stop at `missing_provenance (raw_signal_dump)`
  (Dec 22, Dec 25, Dec 31). Logged only.
- Operator: the three Dec 29 points on the #963 deferral and the critic alias stand untested: no writer or
  critic call this cycle.
- Operator: state gist is 9.63 MB at the pull (peak 9.66 MB at Dec 30 22:08Z), "approaching gist inline
  cliff" on every write.
- Watch tomorrow: monthly sources run on the 1st (ENSO, NAO, AO, PDO). Whether a 30 Dec IMERG frame promotes
  a cell, and whether P_event_sat goes a third cycle unseen.

## 2026-12-30 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 30 09:52Z, `_state_rev` 4168,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–29: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~468.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 15 gist revisions read (Dec 29 19:56Z to Dec 30 09:52Z).

**Why there's nothing fresh:** three alert runs since the Dec 29 pull (Dec 29 19:56Z, 22:11Z; Dec 30 06:05Z).
`writer_attempted: 0`, `drafted: 0` in all three. No text of any kind this cycle, the first such cycle since
Dec 23. `automatic_selection` reported 0 potential types each run (6, 6 and 5 candidates, all held: fire and
`coastal_observed_report`). Nothing posted: the last post is still Seattle (Dec 21 05:28Z), ~225.5h back.

One commit on main since #971: #972 (72-hour JMA snowfall record recovery). All three runs are on it
(0.9.109.245, `9f806b3`). No text from the story type it touches.

Yesterday's watch item: the 28 Dec IMERG frame was served in all three runs (633 city readings, one grid
download each) and promoted nothing. No grid-cell row in the suppressions read, no writer call, so the
deferral was not tested. `writer_negative_cache` is empty at the pull.

What the runs saw and did not write:
- Funnel kills across the three runs: `automatic_policy` 464, `score_gate` 20, `bundle_retention` 12,
  `editorial_scope` 1, `automatic_source` 1. The suppression log keeps 100 rows per write, so the row counts
  below are floors.
- Cold `absolute_extreme`: at least 261 rows (83–89 against 78; Taylor Park, Collbran, Manassa, Monte Vista,
  Lizard Head Pass, Slumgullion among them), held `type_has_no_automatic_arming_route`. One more (Waverly, 88)
  lost to `bundle_capture_too_large` in the rows read; twelve by the funnel count.
- Coastal: Seattle, WA in all three runs (63–65 against 60) and San Francisco, CA at 06:05Z (63), four rows,
  held `type_has_no_automatic_arming_route`.
- `fire`: 13 FIRMS rows with no arming route (64–70 against 64; Brazil, near Kigali, and an unnamed point at
  28.1N, 98.5E). Eight more one point under the gate (63 against 64). FIRMS served via MODIS_NRT at 06:05Z.
- `fire_footprint`: one Oregon complex (27,142 ha), 60 against 72, twice. The source ran `degraded` here; it `failed` in all four Dec 29
  runs.
- `anomaly`: none over the gate (73 and 72 against 74).
- `record`: Gann Valley calendar high, 74 against 72, held `autoship_source_stale` at 06:05Z.
- `river_flood`: six gauge rows 0.5 to 1.9 ft over flood stage, all under the gate (51–55 against 62).
- NWS alerts: one row (Thompson Pass), `editorial_forecast_excluded`.
- No CAMS, no reganom, no rain cell, no sea-ice row (Mondays only).
- All three runs `success`, after four `partial_failure` runs on Dec 29. GHCN
  `degraded` in the first two (2 of 4 diff dates), clean at 06:05Z (3 of 4). GDACS `degraded` in all three
  (limited GeoRSS product, 0 selected).

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** nineteenth cycle in a row with nothing to grade, and the first since Dec 23 with no
writer call at all. The only type that has reached the writer since Dec 21 is the rain cell, and the 28 Dec
frame did not produce one. Everything over a gate was held before the writer for want of an arming route.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~468.5h (created Dec 11 02:35Z), reports "9 Dec UTC", three weeks back. Strict
  stale, 18th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  twentieth cycle. Still `pending` twelve and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: not seen, not counted.** No writer attempt, so nothing held a slot twice. Stays at 31
   cycles, last Dec 29. First unseen cycle since Dec 26; this says the rain frame was quiet, not that
   anything changed.
2. **P_sat_rain (addressed): not seen, no text.** No tenth confirming cycle; nine stands. The named-place
   text is still outstanding.
3. **P_close: not counted** (19th cycle without a graded draft).
4. **P_coastal_lead (archived): no coastal text.** Four coastal rows, held before the writer. 9/9 stands.
5. No era-anchor, political-anchor, banned-opener, plant-comparison, Wodehouse or stranded-mechanic
   observations: there is no text to observe. No A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: Seattle and San Francisco coastal rows cleared the gate and were held
  `type_has_no_automatic_arming_route`. Seattle posted from this type on Dec 21. If the hold is intended,
  nothing to do; if not, it is one reason the timeline has been silent nine days.
- Operator: the three Dec 29 points on the #963 deferral (any kill code, adjacent cells, across releases)
  stand untested. So does the critic alias (`gemini-2.5-pro` resolving to `gemini-3.8-flash`): no critic
  call this cycle to check it against.
- Operator: state gist is 9.54 MB at the pull (peak 9.57 MB at Dec 29 22:13Z; 9.47 MB on Dec 29),
  "approaching gist inline cliff" on every write.
- Watch tomorrow: whether a 29 Dec IMERG frame promotes a cell, and if so whether the sentence and the kill
  are the same under 0.9.109.245.

## 2026-12-29 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 29 13:56Z, `_state_rev` 4153,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–28: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~444.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 18 gist revisions read (Dec 28 18:55Z to Dec 29 13:56Z).

**Why there's nothing fresh:** four alert runs since the Dec 28 pull (Dec 28 18:55Z, 22:26Z; Dec 29 02:55Z,
12:21Z). One writer attempt in each of the first three, none in the fourth, `drafted: 0` four times. All
three went to one new Bolivia rain cell at (-17.85, -64.55) for 27 Dec
(`rain_report_imerg_cell_1154_721_2026-12-27`, 195.2 mm, 81 against 72), same text hash and bundle hash each
time, killed at the critic each time. Nothing posted: the last post is still Seattle (Dec 21 05:28Z),
~201.5h back.

Three commits on main since #963: #969 (collector state read recovery), #970 (Asunción 1983 flood-mark
qualifier), #971 (snowfall record flags). Runtime 0.9.109.242 at Dec 28 18:55Z, 0.9.109.244 in the other
three runs. No text from the story types they touch (those flags are off in the runtime inventory).

The text:

> Bolivia: NASA satellites estimate 195.2 mm of water-equivalent precipitation in one grid cell and at least 150 mm in each of 3 adjacent cells in 24h on 27 Dec UTC.

Killed, never pending, so not graded. Notes:
- The #963 sentence again, figure, neighbour count and date swapped. 163 characters before the link. Each
  qualifier once: estimate, satellite, water-equivalent, one grid cell, UTC date. No tilde, no restated
  scope, no disclaimer close. One-decimal mm, no inches, no place below the country.
- Kill code `missing_qualifier` three times (Dec 28 18:57Z, 22:34Z; Dec 29 02:57Z). One code this cycle. The
  #963 sentence is now 0/11 at the critic over four texts: `missing_qualifier` ×7, `unnecessary_prose` ×4.
- **Three same-code kills of one text and one bundle, and #963's deferral did not fire.** The first kill sat
  under one `writer_negative_cache` key (`epoch` 6b9a5e13…), the second and third under another (`epoch`
  2f1f314a…). The change falls between the 18:55Z run (0.9.109.242) and the 22:26Z run (0.9.109.244), so the
  deploy appears to have restarted the count: 1, then 1, then 2. Read from the cache entries; the cause is
  inferred, not logged. Two `missing_qualifier` kills in the new epoch were reached only at 02:57Z, and the
  fourth run never tested them (next point).
- No attempt at 12:21Z, and not because anything deferred. Grid discovery was held
  (`rainfall_grid_frame_unqualified`, `rainfall_completed_window_expired`), the nomination was city rows only
  (633 `rainfall_outside_automatic_range`), no `negative_cache` suppression row. The 27 Dec frame aged out.
  At that write the cache entry shows one kill (02:57Z), not two.
- The Dec 28 watch items: a 27 Dec frame did promote a cell (this one, seven qualifying cells in one tile).
  The first Argentina cell did not come back; its frame was replaced.
- "195.2 mm" is the same figure as the Dec 17 Bolivia text (15 Dec frame). Coincidence of two cells; noted
  so nobody reads it as a duplicate.
- The verdict is still a length and a hash (`response_chars` 352, 367, 360).
- New in the log, not seen in earlier pulls because nobody looked: the critic is requested as
  `gemini-2.5-pro` and resolved as `gemini-3.8-flash` on every call in the 40 revisions read (Dec 27–29).
  Fact-check `gemini-2.5-flash` resolves to `gemini-3.5-flash-lite`. So the judge returning two codes for
  one input (Dec 17, Dec 25, Dec 27, Dec 28) is a flash model, not the pro model the plan header names. A
  fact for the operator; no proposal.

What the runs saw and did not write:
- Cold `absolute_extreme`: 330 rows across the four runs (83–91 against 78; Alamosa, Aspen, Berthoud Summit,
  Bryce Canyon among them), held `type_has_no_automatic_arming_route`. Three more (Collbran, Ellicott, Monte
  Vista, 86–87) lost to `bundle_capture_too_large` at 12:21Z.
- `anomaly`: none over the gate this cycle (two rows at 71–72 against 74). 37 over-gate rows were lost to
  `bundle_capture_too_large` on Dec 28.
- `sea_ice_record`: Arctic, 83 against 60, in the two Dec 28 runs, held `type_has_no_automatic_arming_route`.
- Coastal: Boston, MA, The Battery, NY and Seattle, WA (62–69 against 60), eight rows, no arming route.
- `fire`: 13 FIRMS rows with no arming route (64–70 against 64; Australia, Chad, Ghana, and two unnamed
  points). 15 more under the gate (60–63) at 22:26Z, when FIRMS was served via NOAA HMS. `fire_footprint`
  failed in all four runs ("no eligible current incident report").
- NWS alerts: 15 rows (Sierra Nevada, Tahoe, Yosemite, Thompson Pass), all `editorial_forecast_excluded`.
- `river_flood`: eight gauge rows 0.6 to 2.2 ft over flood stage, all under the gate (52–56 against 62).
  One `record_low` under the gate (69 against 72).
- No CAMS, no reganom, no multi-day rain row this cycle.
- All four runs `partial_failure` (`fire_footprint` each time). GHCN `degraded` in all four.
  `ocean_sst_anomaly` on fallback once. Greenland and Antarctic ice mass served last-good (2026-09-30) in the
  two Dec 28 runs. `automatic_selection` `degraded` at 12:21Z (0 potential types, 4 held).

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** eighteenth cycle in a row with nothing to grade. One Bolivia cell, one sentence, three
identical kills, and the #963 deferral missed all three because a deploy landed between the first and the
second. Thirty-four writer attempts on eight rain events, nothing drafted since Dec 11.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~444.5h (created Dec 11 02:35Z), reports "9 Dec UTC", twenty days back. Strict
  stale, 17th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  nineteenth cycle. Still `pending` eleven and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: counted, weak, observational (31 cycles).** One cell held the writer slot three runs on an
   unchanged bundle and text, one kill code. This is the exact case #963 was written for and it went through
   three times. Nothing reached the queue or the timeline.
2. **P_sat_rain (addressed): not seen, with text; 9th confirming cycle, cell-only again.** One text, same
   discipline. No qualifier stack. Residue: one-decimal mm, no inches. The named-place text is still
   outstanding.
3. **P_close: not counted** (18th cycle without a graded draft). The killed text closes on the UTC date.
4. **P_coastal_lead (archived): no coastal text.** Eight coastal rows, held before the writer. 9/9 stands.
5. No era-anchor, political-anchor, banned-opener, plant-comparison or stranded-mechanic observations.
   Wodehouse note, minor, as Dec 28: "195.2 mm" is tenth-of-a-millimetre precision on a figure the same
   sentence calls an estimate. No graded text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: the #963 sentence is 0/11 at the critic. Its deferral count appears to reset when the release
  changes (three kills, counts 1/1/2). Wording-level point for whoever next touches the rule: a count keyed
  to the text and bundle hash should survive a deploy that changes neither. Logged against P_event_sat with
  the two Dec 28 points (count any kill code; cover adjacent cells). No new proposal.
- Operator: the critic alias `gemini-2.5-pro` resolves to `gemini-3.8-flash`. If that is not intended, it is
  the first thing to check before reading anything into the kill codes.
- Operator: one retained critic response would still settle what the critic wants from this sentence. The
  log keeps the text, the bundle, the code, and the response length and hash, not the response.
- Operator: state gist is 9.47 MB at the pull (peak 9.53 MB at Dec 29 02:57Z; 9.42 MB on Dec 28),
  "approaching gist inline cliff" on every write.
- Watch tomorrow: whether a 28 Dec IMERG frame promotes a cell, and whether a second `missing_qualifier`
  kill inside one release then defers it.

## 2026-12-28 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 28 12:24Z, `_state_rev` 4135,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–27: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~420.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 26 gist revisions read (Dec 27 14:27Z to Dec 28 12:24Z).

**Why there's nothing fresh:** six alert runs since the Dec 27 pull (Dec 27 15:17Z, 18:03Z, 20:36Z; Dec 28
02:59Z, 06:07Z, 11:57Z). One writer attempt in each of the first five, none in the sixth, `drafted: 0` six
times. All five went to one storm: two Argentina rain cells for 26 Dec, both 81 against 72. The first four
went to the cell at (-29.05, -63.85) (`rain_report_imerg_cell_1161_609_2026-12-26`, 154.8 mm), same text hash
and bundle hash each time. The fifth went to its neighbour at (-29.15, -64.05)
(`rain_report_imerg_cell_1159_608_2026-12-26`, 161.5 mm). All five were killed at the critic. Nothing posted:
the last post is still Seattle (Dec 21 05:28Z), ~177.5h back.

No commits on main since #963 (0.9.109.241).

The two texts:

> Argentina: NASA satellites estimate 154.8 mm of water-equivalent precipitation in one grid cell and at least
> 150 mm in each of 2 adjacent cells in 24h on 26 Dec UTC.

> Argentina: NASA satellites estimate 161.5 mm of water-equivalent precipitation in one grid cell and at least
> 150 mm in each of 3 adjacent cells in 24h on 26 Dec UTC.

Killed, never pending, so not graded. Notes:
- Both are the #963 sentence with figure and neighbour count swapped. 165 characters before the link. Each
  qualifier once: estimate, satellite, water-equivalent, one grid cell, UTC date. No tilde, no restated scope,
  no disclaimer close.
- The one-decimal figure is back ("154.8 mm", "161.5 mm"). Dec 26–27's "186 mm" was the bundle value 186.0,
  not a rounding rule. Still no inches, no place below the country.
- Kill codes on the first cell, in order: `unnecessary_prose` (Dec 27 15:19Z), `unnecessary_prose` (18:06Z),
  `missing_qualifier` (20:39Z), `missing_qualifier` (Dec 28 03:03Z). One text, one bundle, two codes again.
  The second cell drew `missing_qualifier` (06:10Z). The #963 sentence is now 0/8 at the critic over three
  texts: `missing_qualifier` ×4, `unnecessary_prose` ×4.
- **#963's deferral fired for the first time.** At 06:09Z the first cell was held at `negative_cache`
  ("mandatory rainfall copy rejection (missing_qualifier) x2; unchanged inputs; reconsider after
  2026-12-28T08:39Z"). It took four writer calls to get there, because the two `unnecessary_prose` kills did
  not count. A count of kills on an unchanged text and bundle, whatever the code, would have deferred after
  the second (18:06Z) and saved two calls.
- The deferral is per event. Once the first cell was held, the slot went to the neighbouring cell, which had
  sat at `triage_cap` (`global_cap=1`) in the four earlier runs. Same storm, same sentence, same kill. So the
  deferral moved the slot one cell over and bought nothing: the critic is rejecting the sentence, not the
  cell. `writer_negative_cache` at the pull holds both cells, one `missing_qualifier` kill each (the first
  cell's entry restarted at one after the deferral).
- No attempt at 11:57Z. The first cell's deferral had expired (08:39Z), so that is not why. The rainfall
  nomination in that run has no grid-cell section (counts schema v1, city rows only, all 633
  `rainfall_outside_automatic_range`; v2 with two grid rows in the five earlier runs). Read from the trace,
  cause not shown.
- The verdict is still a length and a hash (`response_chars` 363, 345, 388, 337, 341).

What the runs saw and did not write:
- Rain: IMERG served all six runs (633 readings, 26 Dec frame). Salta, Argentina 3-day rain
  (`precipitation_extreme`, 73 against 70) held `type_has_no_automatic_arming_route` in all six.
- Cold `absolute_extreme`: 221 rows across the three Dec 28 runs (83–91 against 78; Durango, Monte Vista,
  Lake City, Eagle Nest among them), held `type_has_no_automatic_arming_route`. They arrived when GHCN went
  from 16–19 observations a run to 4,891 at Dec 28 02:59Z. One more (Slidell, 88) lost to
  `bundle_capture_too_large`.
- `anomaly`: 37 rows at or over the gate stopped at `bundle_capture_too_large` across the six runs (74–80
  against 74; Fredericton Intl A, Gray, Topsfield, Bethel, Millinocket). 11 on Dec 27. About twenty-four more
  under the gate (70–73).
- `sea_ice_record`: Arctic, 83–87 against 60, in the three Dec 28 runs (Monday source), held
  `type_has_no_automatic_arming_route`. On Dec 22 it stopped earlier, at `missing_provenance`.
- Coastal: Seattle, WA and The Battery, NY (62–63 against 60), no arming route, one run each.
- `fire`: 17 FIRMS rows with no arming route (64–80 against 64; Australia, South Sudan, Central African Rep.,
  Brazil, Kigali). FIRMS `degraded` in four of six runs. `fire_footprint` failed in all six ("no eligible
  current incident report").
- Records: Garden Corners and Peshtigo (73–74 against 72) and a Verdi record low (73), held
  `autoship_source_stale`.
- CAMS in two runs: 38 dust rows (71–78 against 66) and 7 PM2.5 rows (74–78 against 68), plus five NWS
  alerts, all `editorial_forecast_excluded`.
- `river_flood`: gauge rows 0.1 to 2.5 ft over flood stage, all under the gate.
- All six runs `partial_failure` (`fire_footprint` each time; `ch4_milestone` connection reset at 15:17Z).
  GHCN `degraded` in all six. `ocean_sst_anomaly` on fallback in three. Greenland and Antarctic ice mass
  served last-good (2026-09-30) in the three Dec 28 runs.

Runtime 0.9.109.241 in all six runs. No draft from the #945–#960 story types.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** seventeenth cycle in a row with nothing to grade. The #963 deferral worked as written
and changed nothing: it parked one cell after four kills and the next cell of the same storm drew the same
kill with the same sentence. Thirty-one writer attempts on seven rain events, nothing drafted since Dec 11.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~420.5h (created Dec 11 02:35Z), reports "9 Dec UTC", nineteen days back. Strict
  stale, 16th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  eighteenth cycle. Still `pending` ten and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: counted, weak, observational (30 cycles).** One cell held the writer slot four runs on an
   unchanged bundle and text. When the deferral released the slot it went to the adjacent cell of the same
   storm, which is the same event by any reader's count. `triage_cap` had been doing that dedupe for four
   runs; the deferral undid it. Nothing reached the queue or the timeline.
2. **P_sat_rain (addressed): not seen, with text; 8th confirming cycle, cell-only again.** Two texts, same
   discipline. No qualifier stack. Residue: one-decimal mm, no inches. The named-place text is still
   outstanding.
3. **P_close: not counted** (17th cycle without a graded draft). Both killed texts close on the UTC date.
4. **P_coastal_lead (archived): no coastal text.** Two coastal rows, held before the writer. 9/9 stands.
5. No era-anchor, political-anchor, banned-opener, plant-comparison or stranded-mechanic observations.
   Wodehouse note, minor: "154.8 mm" and "161.5 mm" are tenth-of-a-millimetre precision on a satellite
   estimate that the same sentence calls an estimate. No graded text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: the #963 sentence is 0/8 at the critic, codes split four and four. The deferral now demonstrably
  fires, but only on the `missing_qualifier` count, and only for the one cell. Two wording-level points for
  whoever next touches the rule: count kills on an unchanged text and bundle whatever the code, and treat
  adjacent cells of one frame as the same copy. Logged against P_event_sat; no new proposal.
- Operator: one retained critic response would still settle what the critic wants from this sentence. The
  log keeps the text, the bundle, the code, and the response length and hash, not the response.
- Operator: `bundle_capture_too_large` took 37 over-gate `anomaly` rows this cycle (11 on Dec 27, 49 on
  Dec 26). Pipeline state; no proposal.
- Operator: state gist is 9.42 MB (9.28 MB on Dec 27), "approaching gist inline cliff" on every write.
- Watch tomorrow: whether a 27 Dec IMERG frame promotes a cell, and whether the first cell comes back now
  that its deferral has expired.

## 2026-12-27 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 27 14:27Z, `_state_rev` 4112,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–26: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~396.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 26 gist revisions read (Dec 26 14:52Z to Dec 27 14:27Z).

**Why there's nothing fresh:** four alert runs since the Dec 26 pull (Dec 26 17:40Z, 23:37Z; Dec 27 05:32Z,
13:42Z), down from six. One writer attempt in each of the first three, none in the fourth, `drafted: 0` four
times. All three attempts went to yesterday's Argentina rain cell at (-26.05, -65.45) for 25 Dec
(`rain_report_imerg_cell_1145_639_2026-12-25`, 186 mm, 81 against 72), on the same bundle hash as the Dec 26
14:54Z kill. All three were killed at the critic. Nothing posted: the last post is still Seattle (Dec 21
05:28Z), ~153.5h back.

One commit on main: #963 (0.9.109.241, merged Dec 26 16:40Z, live from the 17:40Z run). It rewrites the
adjacent-cells sentence and defers a further writer attempt after two fresh `missing_qualifier` rejections of
the same copy and inputs. All three of today's texts are the new sentence.

The text, once (identical hash in all three runs):

> Argentina: NASA satellites estimate 186 mm of water-equivalent precipitation in one grid cell and at least
> 150 mm in each of 3 adjacent cells in 24h on 25 Dec UTC.

Killed, never pending, so not graded. Read against the Dec 26 sentence it replaces:
- Country first, attribution moved from the tail to the front, "in 3 adjacent cells" now "in each of 3
  adjacent cells". The last change answers one of the two candidates named here on Dec 26 (whether "at least
  150 mm" read as a total across the neighbours). The attribution now governs both figures from the front,
  which answers the other.
- 160 characters before the link, two more than the old form. Still "186 mm" (bundle value 186.0), still no
  inches, no place below the country. Each qualifier once: estimate, satellite, water-equivalent, one grid
  cell, UTC date. No tilde, no restated scope, no disclaimer close.
- Kill codes: `missing_qualifier` at Dec 26 17:41Z, then `unnecessary_prose` at 23:39Z and Dec 27 05:34Z.
  Same text hash, same bundle hash, two codes. The six-for-six run of `missing_qualifier` on the old
  adjacent-cells sentence does not carry over cleanly: the new sentence is 1/3 `missing_qualifier`, 2/3
  `unnecessary_prose`. This is the first `unnecessary_prose` on any adjacent-cells text. The critic is asking
  for more qualification and less prose of one 160-character sentence, on identical input. The Dec 26 lead
  (the clause draws `missing_qualifier`) is weaker for it, and the Dec 25 reading stands: the code is not a
  stable signal. The verdict is still a length and a hash (`response_chars` 344, 360, 332).
- #963's deferral did not visibly fire. It counts fresh `missing_qualifier` rejections of the same copy; the
  new copy drew one, then two `unnecessary_prose`, so the count never reached two. `writer_negative_cache`
  is empty in the state at the pull. The fourth run made no attempt because IMERG promoted nothing (633
  readings, 0 promoted; no `triage_cap` rows either), which reads as the 25 Dec frame leaving the slate, not
  as the deferral. Inferred from the absence of rows, not shown.
- The two other Argentina cells for 25 Dec, (-25.85, -65.95) and (-25.85, -66.05), were held at `triage_cap`
  (`global_cap=1`) in the first three runs, as on Dec 26.

What the runs saw and did not write:
- Rain: IMERG served all four runs (633 readings; 3 promoted in the first three, 0 at 13:42Z).
- Coastal: Seattle, WA again (`coastal_report_9447130_2026-12-26`, 62 against 60), held
  `type_has_no_automatic_arming_route` at 17:41Z and 23:39Z.
- `anomaly`: 11 rows at or over the gate stopped at `bundle_retention`, `bundle_capture_too_large` (74–80
  against 74; Red Pines 80, Fredericton Intl A, Bethel and Millinocket 78, Millbrook 77). 49 on Dec 26. The
  warm spell has moved to Maine and the Maritimes (24–25 Dec). About forty more rows under the gate, warm
  and cold. No `absolute_extreme` row this cycle, over or under.
- `record_low`: Verdi (73 against 72), held `autoship_source_stale`. Two records and two record lows under
  the gate.
- `fire`: FIRMS rows in Australia with no arming route (65–72 against 64, four rows); four more under the
  gate. FIRMS `degraded` at 13:42Z (served via MODIS_NRT). `fire_footprint` failed twice (Dec 27 05:32Z,
  13:42Z): "no eligible current incident report".
- CAMS is back after a day's absence: 19 dust rows (71–78 against 66) and 8 PM2.5 rows (74–78 against 68),
  all `editorial_forecast_excluded`.
- METAR: one contrast nomination at 17:40Z, three gust and one contrast at 23:37Z, held for reader context.
- `river_flood`: gauge rows 0.0 to 2.6 ft over flood stage, all under the gate.
- GHCN `degraded` in all four runs. `ocean_sst_anomaly` on fallback in two of four. Two of four runs
  `partial_failure` (`fire_footprint` both; `ch4_milestone` connection reset at 13:42Z).

Runtime 0.9.109.241 in all four runs. No draft from the #945–#960 story types.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** sixteenth cycle in a row with nothing to grade. #963 shipped the same day as the Dec 26
notes and changed the adjacent-cells sentence; the critic killed the new sentence three times on identical
input with two different codes, the second of them new for this sentence. The route is now at twenty-six
writer attempts on six rain events with nothing drafted since Dec 11.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~396.5h (created Dec 11 02:35Z), reports "9 Dec UTC", eighteen days back. Strict
  stale, 15th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  seventeenth cycle. Still `pending` nine and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: counted, weak, observational (29 cycles).** The Dec 26 watch item resolved: the Argentina
   25 Dec cell did hold the slot on an unchanged bundle, three more runs, four attempts in all. The text
   changed once (the #963 rewrite) and then repeated twice. Same-storm multiples were held to one by
   `triage_cap` again. Nothing reached the queue or the timeline.
2. **P_sat_rain (addressed): not seen, with text; 7th confirming cycle, cell-only again.** New sentence
   order, same discipline. No qualifier stack. Residue: no inches. The named-place text is still outstanding.
3. **P_close: not counted** (16th cycle without a graded draft). The killed text closes on its UTC date.
4. **P_coastal_lead (archived): no coastal text.** One coastal row (Seattle), held before the writer. 9/9
   stands.
5. No era-anchor, political-anchor, banned-opener, plant-comparison or stranded-mechanic observations. No
   Wodehouse note: "186 mm" is the bundle's figure. No graded text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: the #963 sentence was killed 3/3, twice as `unnecessary_prose`. Two codes on one text and one
  bundle again. The deferral added in #963 is keyed on `missing_qualifier`, so the two `unnecessary_prose`
  kills did not count toward it. This is the Dec 25 point restated with a fresh case: key on the kill, not
  the reason. Logged against P_event_sat; no new proposal.
- Operator: one retained critic response would still settle what the critic wants from this sentence. The
  log keeps the length and hash only.
- Operator: `bundle_capture_too_large` took 11 over-gate `anomaly` rows this cycle (49 on Dec 26, 6 on
  Dec 25). Pipeline state; no proposal.
- Operator: state gist is 9.28 MB, "approaching gist inline cliff" on every write.
- Watch tomorrow: whether a 26 Dec IMERG frame promotes a cell, and which code the new sentence draws on a
  different bundle.

## 2026-12-26 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 26 14:55Z, `_state_rev` 4090,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–25: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~372.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 29 gist revisions read (Dec 25 14:57Z to Dec 26 14:55Z).

**Why there's nothing fresh:** six alert runs since the Dec 25 pull (Dec 25 15:39Z, 18:42Z, 21:17Z; Dec 26
02:38Z, 05:42Z, 14:52Z). `writer_attempted: 0` in the first five, one attempt in the sixth, `drafted: 0` six
times. The Mozambique cell did not come back: its 23 Dec frame had already left the slate at the Dec 25
14:57Z run. The one attempt went to a new Argentina rain cell at (-26.05, -65.45) for 25 Dec
(`rain_report_imerg_cell_1145_639_2026-12-25`, 186 mm, 81 against 72) and was killed at the critic,
`missing_qualifier`. Nothing posted: the last post is still Seattle (Dec 21 05:28Z), ~129.5h back.

The text, once:

> 186 mm of water-equivalent precipitation in one grid cell in Argentina and at least 150 mm in 3 adjacent
> cells in 24h on 25 Dec UTC, NASA satellites estimate.

Killed, never pending, so not graded. Read against the #923 reference sentence (Bolivia, Dec 17):
- It is the Dec 24 Argentina sentence with the figure, the neighbour count and the date swapped. Same
  adjacent-cells clause, same "24h" and "in one grid cell" compressions. The bundle carries
  `nearby_qualified_cells: 3` and `nearby_minimum_mm: 150`, so the clause follows the bundle again: present
  on Dec 24 and today, absent on Dec 25 when the facts were absent.
- "186 mm", no decimal. The bundle value is 186.0, so this is a whole-number reading, not evidence the
  one-decimal habit is gone. Still no inches, no place below the country. 158 characters before the link.
- Each qualifier once: estimate, satellite, water-equivalent, one grid cell, UTC date. No tilde, no restated
  scope, no disclaimer close.
- Kill code `missing_qualifier`, as on all five Dec 24 Argentina kills. Tally by sentence shape:
  adjacent-cells sentence 6/6 `missing_qualifier`; plain sentence (Bolivia Dec 17, Mozambique Dec 25) 2/9
  `missing_qualifier`, 7/9 `weak_signal`. Dec 25 withdrew the reading that the code tracks the clause because
  the plain sentence drew it too. It still does, but the clause sentence has never drawn anything else. Six
  for six is worth one look by the operator; it is not established. The verdict is still a length and a hash
  (`response_chars=362`), so the critic's stated reason cannot be read from the log.
- Two more Argentina cells for 25 Dec, (-25.85, -65.95) and (-25.85, -66.05), both 81 against 72, held at
  `triage_cap` (`global_cap=1`) in the same run. They sit ~55–65 km west of the drafted cell, five and six
  cells over, so they are not the "3 adjacent cells" the sentence counts (the bundle's `nearby_scope` is
  directly neighbouring cells). Same storm, three rows, one slot: the cap did the dedupe, as on Dec 24.

What the runs saw and did not write:
- Rain: IMERG served all six runs (633 readings; 0 promoted in the first five, 3 at 14:52Z). No
  `precipitation_extreme` row: Podgorica is gone.
- Coastal: no row logged this cycle. First cycle since Dec 23 with no tide-gauge hold.
- `anomaly`: 27 rows at or over the gate stopped at `bundle_retention`, `bundle_capture_too_large` (74–80
  against 74; Topsfield 2 at 80, Des Moines and Necedah at 78, Quincy Rgnl 77). Six on Dec 25. A warm spell
  across the US Midwest and Northeast (+8 to +11C on the under-gate rows), and every row that cleared the
  score gate was lost to capture size before the writer. About fifty more under the gate, warm and cold.
- `absolute_extreme`: 22 cold rows (Snowslide Canyon 88, Webster Flat 86, Summit Meadow, Gardner Peak,
  Forestdale Creek, Bristlecone Trail; 83–88 against 78) also stopped at `bundle_capture_too_large`. Until
  Dec 24 this type was held on `type_has_no_automatic_arming_route`; the stop has moved a stage earlier.
- `record`: Champaign Urbana Willard (75), Stillwater (75, twice), Garden Corners (74), against 72, held
  `autoship_source_stale`. `record_low`: Gutz Peak (75), Vacarro Spring (75), same hold. Ten more under the
  gate.
- `fire`: FIRMS rows with no arming route: Australia (64–67 against 64, ten rows), Central African Rep. (66,
  69), Brazil (64). Five under the gate. FIRMS served via MODIS_NRT at 05:42Z. `fire_footprint`: the
  Colorado complex (41,279 ha), under the gate again.
- `river_flood`: six gauge rows, 0.8 to 2.4 ft over flood stage, all under the gate.
- No reganom row, no CAMS dust/PM2.5 row, no METAR nomination in the suppression log this cycle.
- GHCN `degraded` in all six runs. `ocean_sst_anomaly` on fallback in five of six, clean at 05:42Z. No
  `partial_failure` run: all six `success`.

No commits on main since #960. Runtime 0.9.109.240 in all six runs. No draft from the #945–#960 story types.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** fifteenth cycle in a row with nothing to grade. One writer attempt in six runs, a
third Argentina-shaped rain sentence, one critic kill. The adjacent-cells sentence is now six for six on
`missing_qualifier`. The larger loss this cycle is upstream: 49 rows that cleared their score gates (27 warm
anomalies, 22 cold extremes) never reached the writer because the bundle was too large to capture.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~372.5h (created Dec 11 02:35Z), reports "9 Dec UTC", seventeen days back. Strict
  stale, 14th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  sixteenth cycle. Still `pending` eight and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: not counted.** One writer attempt in six runs, so no repeat inside the cycle. The event was
   drafted in the last run before the pull; whether it is retried on an unchanged bundle will show tomorrow.
   Same-storm multiples (three Argentina cells) were held to one by `triage_cap`. Sixth rain event on the
   #923 sentence, twenty-three attempts, none drafted.
2. **P_sat_rain (addressed): not seen, with text; 6th confirming cycle, cell-only again.** The Dec 24
   variant. No qualifier stack. Residue: no inches. The named-place text is still outstanding.
3. **P_close: not counted** (15th cycle without a graded draft). The killed text closes on its attribution.
4. **P_coastal_lead (archived): no coastal text, no coastal row.** 9/9 stands.
5. No era-anchor, political-anchor, banned-opener, plant-comparison or stranded-mechanic observations. No
   Wodehouse note today: "186 mm" is the bundle's figure. No graded text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: `bundle_capture_too_large` took 49 over-gate rows this cycle, up from 6. It now stops
  `absolute_extreme` as well as `anomaly`. These are the record-adjacent temperature types the voice work was
  built on, and none has reached the writer in weeks. Logged as pipeline state; no proposal (not a
  voice/prompt change).
- Operator: the rain route is at twenty-three writer and critic calls on six events with nothing shipped
  since Dec 11. Every adjacent-cells sentence (6/6) has drawn `missing_qualifier`. One retained critic
  response on that sentence would say what qualifier it wants; the candidates are the scope of "adjacent"
  (the bundle's `nearby_scope` says "same map tile and daily satellite frame") and whether "at least 150 mm"
  reads as a second estimate without its own attribution.
- Watch tomorrow: whether the Argentina 25 Dec cell holds the slot again on an unchanged bundle.

## 2026-12-25 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 25 15:03Z, `_state_rev` 4065,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–24: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~348.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 29 gist revisions read (Dec 24 11:45Z to Dec 25 15:03Z).

**Why there's nothing fresh:** six alert runs since the Dec 24 pull (Dec 24 15:39Z, 18:43Z, 21:15Z; Dec 25
03:00Z, 05:49Z, 14:57Z). One writer attempt in each of the first five, none in the sixth, `drafted: 0` six
times. All five attempts went to one event: the Mozambique rain cell at (-23.55, 33.45) for 23 Dec
(`rain_report_imerg_cell_2134_664_2026-12-23`, 174.6 mm, 81 against 72). All five were killed at the critic on
an identical text hash and bundle hash: `weak_signal`, `weak_signal`, `missing_qualifier`, `weak_signal`,
`weak_signal`. Nothing posted: the last post is still Seattle (Dec 21 05:28Z), ~105.5h back.

The text, five times:

> 174.6 mm of water-equivalent precipitation over one grid cell in Mozambique in 24 hours on 23 Dec UTC, NASA
> satellites estimate.

Killed, never pending, so not graded. Read against the #923 reference sentence (Bolivia, Dec 17):
- It is the reference sentence with the figure, country and date swapped. Word for word otherwise. Fifth
  event on this sentence (Peru, Brazil, Bolivia, Argentina, Mozambique), twenty-two attempts, none drafted.
- No adjacent-cells clause. The Mozambique bundle carries no `nearby_qualified_cells` facts, so the Dec 24
  clause was the writer using what it was given, not a new habit. "over one grid cell" and "24 hours" are
  back.
- Still "174.6 mm" to a tenth, no inches, no place below the country. 128 characters before the link.
- Each qualifier once: estimate, satellite, water-equivalent, one grid cell, UTC date. No tilde, no restated
  scope, no disclaimer close.
- The critic gave two different kill reasons for one text hash on one bundle hash: `weak_signal` four times,
  `missing_qualifier` once (21:21Z). Bolivia on Dec 17 did the same (one `missing_qualifier`, then three
  `weak_signal`). So the reason code is not stable on identical input. That retires the Dec 24 guess that
  `missing_qualifier` was about the adjacent-cells clause: this text has no such clause and drew the same
  code. The verdict text is still not kept (only a length and hash), and three different response hashes
  sit behind the four `weak_signal` kills.
- #927 was live and four of the five kills were `weak_signal`, the case it covers. The cell still came back
  each run. IMERG promoted two rows per run; the other looks to be the Podgorica multi-day total, which has
  no arming route, so there was probably no second eligible rain candidate to rotate to. That is an
  inference from the row counts: no `triage_cap` row was logged this cycle.

What the runs saw and did not write:
- Rain: IMERG served all six runs (633 readings; 2 promoted in the first five, 0 at 14:57Z, when the 23 Dec
  cell was gone). `precipitation_extreme`: Podgorica, Montenegro, 73 against 70,
  `type_has_no_automatic_arming_route`, five runs.
- Coastal (`storm_surge` rows), `type_has_no_automatic_arming_route`: The Battery, NY (66, 63, 62, 63),
  Baltimore, MD (67, 66, 65, 62), Anchorage, AK (63), Seattle, WA (63), against 60. Ten held rows, four
  gauges, no text.
- `regional_anomaly`: Central Brazil (6 sampled cities, +7.15C mean, z 3.1, three days), 80 against 76,
  stopped at the evidence contract at Dec 25 03:02Z: `missing_provenance (raw_signal_dump)`. First reganom
  row logged here in months. It cleared the score gate and never reached the writer.
- `anomaly`: six rows at or over the gate stopped at `bundle_retention`, `bundle_capture_too_large`: Gann
  Valley (74) on Dec 24; Grampian (75), Tygart Dam ×2 (77), Denmark Wwtp (76), Markesan Wwtp (74) at 14:57Z,
  against 74. Fourteen more under the gate (+8.2 to +10.5C and one −8.4C, 70–73 against 74).
- `record`: Grand Canyon E Entrance (72), Denmark Wwtp (72), Peshtigo (73), Steuben (72), Boulder Rearing
  Stn (74), against 72, held `autoship_source_stale`; two under the gate (68, 67). `record_low`: two under
  the gate (62, 69).
- `fire`: FIRMS rows with no arming route: a point at 9.0N, 19.9E (68 against 64, three runs), near Kigali
  (74, 68, 68), Australia ×3 (64–67). Four under the gate (62, 62, 62, 63). FIRMS served via MODIS_NRT at
  05:49Z. `fire_footprint`: the Colorado complex (41,279 ha), 60 against 72.
- `river_flood`: one gauge 0.8 ft over flood stage, 52 against 62.
- Air quality ran at 14:57Z: 13 `dust_event` rows (In Salah 75, the rest 71, against 66) and 5
  `air_quality_hazard` rows (74 against 68), all `editorial_forecast_excluded`. CAMS forecasts, out of scope
  by design.
- METAR: 1–3 profiles a run, nothing promoted. The 14:57Z run nominated one pair and one gust and held both
  (`awc_contrast_reader_context_unavailable`, `awc_gust_reader_context_unavailable`).
- GHCN `degraded` in all six runs: 852 observations in the three Dec 24 runs, 16–20 in the three Dec 25 runs.
  `ocean_sst_anomaly` on fallback in five of six, clean at 03:00Z. `ocean_sst` timed out at 21:15Z (the one
  `partial_failure` run). NWS alerts: 0 observed in every run.

One commit on main: #960 (Dec 25 14:34Z, lightning casualty reports from SAnews). Runtime 0.9.109.240 in the
14:57Z run, .239 in the five before. No draft from it or from the #945–#959 story types.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** fourteenth cycle in a row with nothing to grade. Five writer attempts, one Mozambique
rain cell, the reference sentence verbatim, five critic kills. Two different kill codes on identical input
says the code is noise at this margin, and four `weak_signal` repeats under #927 says rotation does nothing
when there is no second candidate.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~348.5h (created Dec 11 02:35Z), reports "9 Dec UTC", sixteen days back. Strict
  stale, 13th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  fifteenth cycle. Still `pending` seven and a half days past the 7-day TTL, `updated_at` unchanged.

### Patterns
1. **P_event_sat: counted, weak (28 cycles).** Observational, killed, nothing posted. One event took the
   single writer slot on five consecutive runs with an unchanged bundle. Fifth rain event in this shape,
   twenty-two attempts. Four of the five repeats were `weak_signal` with #927 live.
2. **P_sat_rain (addressed): not seen, with text; 5th confirming cycle, cell-only again.** The reference
   sentence exactly. Residue unchanged: tenth-of-a-millimetre figure, no inches. The named-place text is
   still outstanding.
3. **P_close: not counted** (14th cycle without a graded draft). The killed text closes on its attribution.
4. **P_coastal_lead (archived): no coastal text.** 9/9 stands. Four gauges held before the writer.
5. No era-anchor, political-anchor, banned-opener, plant-comparison or stranded-mechanic observations. Same
   Wodehouse note as Dec 24: "174.6 mm" claims a precision a single-cell estimate does not have. No graded
   text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: the rain route has now spent twenty-two writer and critic calls on five events and shipped
  nothing since Dec 11. The same sentence passed the critic then and fails it now. The critic's response is
  hashed, not kept; one retained response would say whether it wants a qualifier or just more signal.
- Operator: the repeat still holds the slot when nothing else is eligible. #927 needs a second candidate; a
  hold on an unchanged event id and bundle after any critic kill does not.
- Operator: Central Brazil reganom (80 against 76) failed the evidence contract on `raw_signal_dump`
  provenance; six `anomaly` rows over the gate failed `bundle_capture_too_large`. Both are candidates that
  scored in and were lost to packaging, not to editorial judgment.
- Operator: GHCN `degraded` for six more runs and down to 16–20 observations on Dec 25; `ocean_sst_anomaly` on
  fallback in five of six.
- Operator: state gist is 9.17 MB, "approaching gist inline cliff" on every write.
- Routine: gist API 403 and `ROUTINE_BEACON` 403 again (session bound to the repository; Actions variables
  not reachable). The beacon is not updated by this run; a stale beacon does not mean the routine missed a
  cycle.

## 2026-12-24 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 24 11:50Z, `_state_rev` 4041,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–23: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~324.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 25 gist revisions read (Dec 23 15:44Z to Dec 24 11:50Z).

**Why there's nothing fresh:** six alert runs since the Dec 23 pull (Dec 23 15:44Z, 18:59Z, 21:16Z; Dec 24
02:28Z, 05:55Z, 11:45Z), one writer attempt in each, `drafted: 0` six times. All six attempts went to one
event: the Argentina rain cell at (-30.75, -61.25) for 22 Dec (`rain_report_imerg_cell_1187_592_2026-12-22`,
227.6 mm, 81 against 72). Five were killed at the critic, `missing_qualifier` each time, identical text hash
and bundle hash. The sixth (21:16Z) stopped at the safety check (`safety_unavailable: google_http_503`) before
the critic saw it. Nothing posted: the last post is still Seattle (Dec 21 05:28Z), ~81.5h back.

The text, five times:

> 227.6 mm of water-equivalent precipitation in one grid cell in Argentina and at least 150 mm in 4 adjacent
> cells in 24h on 22 Dec UTC, NASA satellites estimate.

First rain text since Dec 17. Killed, never pending, so not graded. Read against the #923 reference sentence
(Bolivia, Dec 17: "195.2 mm of water-equivalent precipitation over one grid cell in Bolivia in 24 hours on
15 Dec UTC, NASA satellites estimate."):
- New clause: "and at least 150 mm in 4 adjacent cells". The bundle now carries `nearby_qualified_cells: 4`
  and `nearby_minimum_mm: 150`. First rain text with any sense of extent. It is the nearest thing to a second
  beat this type has had, and it is delivered as a second measurement inside the first sentence, two figures
  and two cell counts before the reader gets a date.
- "24h" for "24 hours", "in one grid cell" for "over one grid cell". Compression to fit the clause.
- Still "227.6 mm" to a tenth, still no inches, still no place below the country. 160 characters before the
  link.
- Each qualifier once: estimate, satellite, water-equivalent, one grid cell, UTC date. No tilde, no restated
  scope, no disclaimer close. The Dec 10–11 stack is not here.
- The critic said `missing_qualifier` 5/5. On the three earlier events it said `missing_qualifier` once and
  `weak_signal` the rest (Peru, Brazil, Bolivia). The verdict text is not kept, so which qualifier it wants
  is not known. The one new thing in the sentence is the adjacent-cell clause, which carries no "estimate" or
  "water-equivalent" of its own; that is a guess, logged as one.

What the runs saw and did not write:
- Rain: IMERG served all six runs (633 readings, 4 promoted, 2 through triage). Two more Argentina cells for
  22 Dec, (-29.75, -60.05) and (-29.65, -59.75), ~160 km from the drafted one, held at `triage_cap`
  (`global_cap=1`) in every run, twelve rows. Same storm, same day. #927 rotates past unchanged
  `weak_signal` rain rejections; these were `missing_qualifier`, so the same cell came back six times and the
  other two never got the slot.
- `precipitation_extreme`: Podgorica, Montenegro, 74 against 70, `type_has_no_automatic_arming_route`, all
  six runs.
- Coastal (`storm_surge` rows), `type_has_no_automatic_arming_route`, every run: Panama City, FL (63, 62),
  Anchorage, AK (62, 65, 63), The Battery, NY (62), Baltimore, MD (64, 66), against 60. Eight held rows, four
  gauges, no text. Confirms the Dec 23 correction: the hold stops the candidate before the writer.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 7, 8, 7 rows in the three Dec 23 runs, none in the
  three Dec 24 runs, when the GHCN read dropped to 852 observations (`degraded`, 0 bundles).
- `cyclone_rapid_intensification`: Zita, 70 against 70, no arming route, two runs.
- `fire`: FIRMS rows with no arming route: Sudan (64 against 64, three runs), near Dammam (67), near Kigali
  (68), near Christchurch (74). Under the gate: Kigali (61), Australia ×2 (62). FIRMS served via MODIS_NRT
  fallback in the last two runs. `fire_footprint`: the Colorado complex (41,279 ha), 60 against 72.
- `record`: Kenora (72), Verdi (74) and Grand Canyon E Entrance (72), against 72, held
  `autoship_source_stale`; two more under the score gate (65, 64). `anomaly`: seven warm rows one to four
  points under the gate (+8.0 to +10.0C, 70–73 against 74).
- `severe_weather`: 7, 2, 1 NWS alerts in three runs, `editorial_forecast_excluded`. Working as designed.
- Air quality ran in the 11:45Z run: 14 `dust_event` rows (Riyadh 75, the rest 71, against 66) and 8
  `air_quality_hazard` rows (Lahore and Faisalabad 78, six at 74, against 68), all
  `editorial_forecast_excluded`. CAMS forecasts, out of scope by design.
- `ocean_sst_anomaly`: 0 of 13 at 15:44Z (the one `partial_failure` run), then 13/13 on fallback in the other
  five (`degraded`). `water_levels`: one station withheld at 11:45Z.
- METAR: no pair or gust row in any of the six runs.

No commits on main since #959 (Dec 23 06:04Z). Runtime 0.9.109.239 in all six runs. The story types added in
#945–#959 have still not produced a draft.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** thirteenth cycle in a row with nothing to grade. The writer did run, six times, on one
Argentina rain cell, and the critic killed the same sentence five times while two neighbouring cells from the
same storm waited behind the cap. The sentence itself is the #923 reference with a new adjacent-cells clause.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~324.5h (created Dec 11 02:35Z), reports "9 Dec UTC", fifteen days back. Strict
  stale, 12th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  fourteenth cycle. Still `pending` six and a half days past the 7-day TTL, `updated_at` unchanged,
  thirty-seven alert runs since the TTL passed.

### Patterns
1. **P_event_sat: counted, weak (27 cycles).** Observational, killed, nothing posted. One event took the
   single writer slot on six consecutive runs with an unchanged bundle. Fourth rain event in this shape
   (Peru, Brazil, Bolivia, Argentina), seventeen attempts. First where the repeat kill is `missing_qualifier`,
   which #927 does not rotate past.
2. **P_sat_rain (addressed): not seen, with text; 4th confirming cycle, cell-only again.** No qualifier
   stack. Residue unchanged: tenth-of-a-millimetre figure, no inches. The named-place text is still
   outstanding. New input: the adjacent-cells facts, which the writer used on first sight.
3. **P_close: not counted** (13th cycle without a graded draft). The killed text closes on its attribution,
   not a disclaimer.
4. **P_coastal_lead (archived): no coastal text.** 9/9 stands. Four gauges held before the writer.
5. No era-anchor, political-anchor, banned-opener, plant-comparison or stranded-mechanic observations. One
   Wodehouse note on the killed text: "227.6 mm" claims a precision a single-cell estimate does not have.
   No graded text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: the Argentina cell was retried six times on an unchanged bundle. #927 covers `weak_signal`
  repeats only; a `missing_qualifier` repeat holds the slot the same way. Worth reading one critic response
  to see which qualifier it is asking for: if it is the adjacent-cells clause, every rain text built on the
  new facts will die the same way.
- Operator: `ocean_sst_anomaly` has run on fallback in ten of the last twelve runs and failed the other two; GHCN is
  `degraded` at 852 observations since Dec 24 02:28Z.
- Operator: state gist is 9.01 MB, "approaching gist inline cliff" on every write.
- Routine: gist write 403 and `ROUTINE_BEACON` write 403 again (session bound to the repository; Actions
  variables not reachable). The beacon is not updated by this run; a stale beacon does not mean the routine
  missed a cycle.

## 2026-12-23 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 23 14:23Z, `_state_rev` 4018,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–22: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~300.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 26 gist revisions read (Dec 22 16:39Z to Dec 23 14:23Z).

**Why there's nothing fresh:** six alert runs since the Dec 22 pull (Dec 22 16:39Z, 19:18Z, 21:25Z; Dec 23
02:11Z, 05:51Z, 14:19Z) and no writer attempt in any of them. `writer_attempted: 0`, `drafted: 0` six times.
Nothing posted: the last post is still Seattle (Dec 21 05:28Z), ~58h back. Third cycle in four with no writer
text at all. No text, so no voice observation.

What the runs saw and did not write:
- `coastal_observed_report`: Panama City, FL, 63 against 60, in the 14:19Z run. Stopped before the writer on
  `type_has_no_automatic_arming_route`. First coastal candidate since #944, and it corrects the Dec 22 note:
  the #944 hold does not park a text in the queue, it stops the candidate before any text is written. So
  there is still no coastal draft to grade, and on this path there will not be one.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 48, 48, 49 rows a run, then 8, 7, 7 once the GHCN
  read dropped from 4,372 to 3,695 observations (Dec 23 02:11Z on). All cold, 83–91 against 78, for 18–19 Dec.
  Colorado again (Lake City, Lake George, Monte Vista, Crested Butte, Dillon), plus Mauna Loa. Nineteen runs
  in a row with no route to the writer.
- `precipitation_extreme`: Podgorica, Montenegro, 3-day total, 73 against 70, no arming route, five runs. The
  one row IMERG promoted each time it ran.
- `cyclone_rapid_intensification`: Zita (JTWC 08P), 70 against 70, no arming route, 14:19Z run.
- `fire`: FIRMS rows with no arming route every run but one: four cells at 39.9S, 147.9E (65–71 against 64,
  three runs), Central African Rep. and 8.8N, 19.4E (64), two in Argentina (70), near Kigali (64), Sudan (64).
  Three more two points under the gate (near Atlanta, Argentina ×2). `fire_footprint`: a Colorado complex
  (41,279 ha), 60 against 72.
- `record`: Kenora, 72 against 72, held `autoship_source_stale`; two more under the score gate (65, 64).
  `anomaly`: Stony Rapids, 76 against 74, held `bundle_capture_too_large`; eight warm rows one to four points
  under the gate (+8.0 to +10.4C).
- `severe_weather`: 4–7 NWS alerts a run, `editorial_forecast_excluded`. Working as designed.
- Rain: IMERG served five runs (633 readings each), no cell report promoted; no IMERG row in the 14:19Z run.
  Sixth cycle without a rain text.
- `ocean_sst_anomaly`: 0 of 13 at 16:39Z, then 13/13 on fallback in the other five runs (`degraded`).
  `coral_dhw` failed twice (16:39Z, 19:18Z; schema drift on the regional source). Those two runs closed
  `partial_failure`; the last four closed `success`.
- METAR: no pair or gust row in any of the six runs.

Nine commits on main in the window, runtime 0.9.109.231 to .239:
- #951 Asunción gauge handling; #952 sea-ice record comparison; #953 NOAA station-record recovery; #954
  Newfoundland pressure stories and charts; #955 South Pacific cyclone comparisons; #956 South African storm
  discovery; #957 Reno River flooding; #958 Asunción river highs; #959 observed tornado reports and a
  timeline. New story types and source repairs. None produced a draft this cycle. Read the first text from
  each fresh.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** twelfth cycle in a row with nothing to grade, and the second running with no text of
any kind. The one thing learned is about the queue, not the voice: the Panama City coastal candidate was
stopped before the writer, so #944 will not deliver coastal texts to this routine the way the Dec 22 entry
expected.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~300.5h (created Dec 11 02:35Z), reports "9 Dec UTC", fourteen days back. Strict
  stale, 11th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  thirteenth cycle. Still `pending` five and a half days past the 7-day TTL, `updated_at` unchanged,
  thirty-one alert runs since the TTL passed.

### Patterns
1. **P_coastal_lead (archived): no coastal text.** 9/9 stands. The candidate that appeared (Panama City) never
   reached the writer. The residue ("about N ft", no metric) stays ungraded.
2. **P_event_sat: not counted.** No writer call in six runs, so no repeat was possible.
3. **P_close: not counted** (12th cycle without a graded draft). **P_sat_rain:** no rain text, sixth cycle;
   not a confirming cycle and not a counter-instance.
4. No era-anchor, political-anchor, banned-opener, plant-comparison, Wodehouse or stranded-mechanic
   observations. No text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: coastal candidates are now held with `type_has_no_automatic_arming_route` and no text. If the
  intent of #944 was a pending draft for review, that is not what the Panama City row did.
- Operator: `coral_dhw` failed twice on a schema-drift contract check (Dec 22 16:39Z, 19:18Z);
  `ocean_sst_anomaly` has run on fallback for five runs.

## 2026-12-22 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 22 12:04Z, `_state_rev` 3995,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–21: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~276.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 25 gist revisions read (Dec 21 16:10Z to Dec 22 12:04Z).

**Why there's nothing fresh:** six alert runs since the Dec 21 pull (Dec 21 16:10Z, 17:51Z, 21:03Z; Dec 22
02:05Z, 08:46Z, 11:26Z) and no writer attempt in any of them. `writer_attempted: 0`, `drafted: 0` six times.
Nothing posted: the last post is still Seattle (Dec 21 05:28Z), ~33.5h back. Second cycle in three with no
writer text at all. No text, so no voice observation.

What the runs saw and did not write:
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 93, 91, 91 rows a run, then 42, 49, 49 once GHCN
  came back `success` (Dec 22 02:05Z on). All cold, 83–91 against 78, Taylor Park and Park Cone on top. Same
  Colorado high-country set, thirteen runs in a row with no route to the writer.
- `record_low`: Eden, 74 against 72, held `autoship_source_stale` in four runs. `record`: two rows under the
  score gate in the 21:03Z run (69 and 63 against 72; one "beat prior record by 1.3C").
- `fire`: one FIRMS row a run with no arming route (near Juba, 68 against 64), then two (39.9S, 147.9E, 64
  against 64) once FIRMS fell back to VIIRS_NOAA20_NRT on Dec 22. Three more a run one or two points under
  the gate (Sydney, Juba, Cape Town). `fire_footprint`: the Oregon complex (38,029 ha), 60 against 72.
- `severe_weather`: 1–3 NWS alerts a run, `editorial_forecast_excluded`. Working as designed.
- `sea_ice_record`: Arctic, 81 against 60, held at the evidence contract (`missing_provenance`), three runs.
- Rain: IMERG served four runs (633, 633, 74, 633 readings), nothing promoted; failed twice (HTTP 503 ×3 at
  17:51Z, HTTP 401 at 21:03Z). Fifth cycle without a rain text.
- `ocean_sst_anomaly`: recovered at 16:10Z (13/13) after six failed runs, ran on fallback for two (12 and 13
  regions), clean at 02:05Z, then 0 of 13 again at 08:46Z and 11:26Z. Four of six runs closed
  `partial_failure` (IMERG ×2, SST ×2).
- Coastal: no candidate in the log. METAR: no pair or gust row in the three Dec 22 runs. The three Dec 21
  runs filled the 100-row suppression log with `absolute_extreme`, so those cannot be read either way.
- GHCN: `degraded` for three runs (4,516 observations), `success` from Dec 22 02:05Z (4,021–4,372).

Five releases on main in the window, runtime 0.9.109.222 to .230:
- #944 (.224): tide-gauge residuals are held for manual review, no longer auto-posted; fresh temperature
  record leads get a bounded archive check. This is the answer to the Dec 21 note that coastal texts at 62–64
  against 60 were passing or dying on the critic. It also means the next coastal text should sit in the queue
  where this routine can grade it. Not exercised: no coastal candidate since it landed.
- #945 (.225) Japanese snowfall records; #946 (.226) NOAA record preparation keeps station coverage; #949
  (.229) Seattle snowfall and Asuncion flood stories with graphics; #950 (.230) Brazil flood stories and
  charts. New story types, none produced a draft this cycle. Read the first text from each fresh.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** eleventh cycle in a row with nothing to grade, and this one has no text of any kind.
The change that matters for this log is #944: coastal texts now wait for a human, so the frame that has
posted twice ungraded will next arrive as a pending draft.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~276.5h (created Dec 11 02:35Z), reports "9 Dec UTC", thirteen days back. Strict
  stale, 10th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled,
  twelfth cycle. Still `pending` four and a half days past the 7-day TTL, `updated_at` unchanged, twenty-five
  alert runs since the TTL passed.

### Patterns
1. **P_coastal_lead (archived): no coastal text.** 9/9 stands. #944 moves coastal to manual, so the residue
   ("about N ft", no metric) can be graded on the next one.
2. **P_event_sat: not counted.** No writer call in six runs, so no repeat was possible.
3. **P_close: not counted** (11th cycle without a graded draft). **P_sat_rain:** no rain text, fifth cycle;
   not a confirming cycle and not a counter-instance.
4. No era-anchor, political-anchor, banned-opener, plant-comparison, Wodehouse or stranded-mechanic
   observations. No text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: `ocean_sst_anomaly` is flapping: 13/13, fallback ×2, 13/13, then 0 of 13 twice (Dec 22 08:46Z,
  11:26Z).
- Operator: IMERG failed twice on the 20 Dec file (HTTP 503, then HTTP 401 on the city fetch). The 401 is new
  and may be a credential matter, not an outage.
- Operator: 42–93 cold `absolute_extreme` rows a run (83–91 against 78) held on
  `type_has_no_automatic_arming_route`, thirteen runs running. They also fill the 100-row suppression log on
  a busy run and push every other hold out of it.
- Operator: state gist is 8.81 MB (8.70 MB yesterday), "approaching gist inline cliff" on every write.
- Infra: gist API 403 (sessions bound to the repo). No staleness write; Bolivia should not be rejected
  before its send is reconciled in any case. `ROUTINE_BEACON` write: see the PR body.

## 2026-12-21 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 21 07:13Z, `_state_rev` 3972,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–20: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~252.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 24 gist revisions read (Dec 20 14:25Z to Dec 21 07:13Z).

**Why there's nothing fresh:** four alert runs since the Dec 20 pull (Dec 20 17:19Z, 19:58Z, 23:26Z; Dec 21
05:23Z), one writer attempt, and it posted before any pull could see it:

> Seattle, WA gauge (NOAA preliminary): about 2 ft above the predicted tide at 05:18 UTC, 21 Dec.

Drafted Dec 21 05:27:04Z, auto-posted 05:28:36Z (92s), `publish_outcome: confirmed`. 62 against 60; critic
PASS (`focus: single`, `consequence: none`). Never pending at a pull, so not graded. Ends a ~51.5h gap since
Virginia Key (Dec 19 01:48Z). The gist has not been written since 07:13Z, so no alert run in the ~9.5h before
this pull.

Voice observation only (ungraded):
- The #906 frame again: gauge label, source and quality in the parenthesis, the difference first, one
  amount, the clock. 0.523 m written "about 2 ft", no metric. Ninth coastal text in the frame, second on the
  timeline. Pure data delivery; no mechanic, no close, nothing trying.
- It is the Anchorage sentence. Anchorage Dec 18 (0.521 m, 62 against 60) and Dec 18 17:30Z (0.645 m, 64
  against 60) produced "about 2 ft above the predicted tide" and were killed `weak_signal`. Seattle at 0.523 m
  and 62 against 60 passes. Same score, amounts 2 mm apart, opposite critic verdicts. The copy
  did not change between a kill and a post; the critic did.
- The writer's own reasoning notes the overlap with the feed: "Same gauge, same magnitude (0.5 m / 2 ft above
  predicted tide) as the 30 Nov Seattle tweet already shipped; however, that is a different event date." So
  the timeline now has Seattle at 2 ft twice in three weeks (Nov 30 in the old datum-first frame, Dec 21 in the
  new one). Two feet over prediction at Seattle is evidently not rare; the score sits two points over the
  floor both times.

What the runs saw and did not write:
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 94, 95, 92, 92 rows a run, all cold, 83–91
  against 78, the same Colorado high-country set as Dec 20 (Park Cone and Taylor Park 91; Middle Fork Camp 90;
  Crested Butte, Nast Lake 89). Dates have moved on a day: 17 Dec ×50, 18 Dec ×41, 19 Dec ×1 in the last run.
  Seven runs in a row at the top of the score table with no route to the writer.
- `fire`: one FIRMS row a run with no arming route (near Kigali, 77 against 64), 1–3 a run under the score
  gate. FIRMS via MODIS_NRT at Dec 21 05:23Z. `fire_footprint`: the Oregon complex (38,029 ha) under the gate.
- `severe_weather`: 4 then 3 NWS alerts, `editorial_forecast_excluded`. Working as designed.
- `anomaly`: one row, +8.6°C, under the score gate. The Maine/Maritimes warm spell is out of the log.
- `usgs_earthquake`: M5.8 under the gate, two runs, then gone.
- `marine_heatwave` and `sea_ice_record`: one each, held at the evidence contract (`missing_provenance`).
- METAR: a pair and 1–2 gusts nominated every run, all held on `awc_contrast_reader_context_unavailable` /
  `awc_gust_reader_context_unavailable`. Eleventh day without a pair or gust text.
- Rain: IMERG served all four runs (633 readings each), nothing promoted. Fourth cycle without a rain text.
- `ocean_sst_anomaly`: 0 of 13 regions in all four runs, six runs in a row now. Every alert run this cycle
  closed `partial_failure` on it. `river_gauges` timed out once (Dec 20 17:19Z), then 12 observed, 0 promoted.
- GHCN still `degraded`: 5,281 observations for three runs, 4,516 in the last (2 of 4 diff dates, up from 1).

No release in the window: main and the runtime are both at 0.9.109.222 (#941). #927, #932, #936, #939 and
#941 still not exercised.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** tenth cycle in a row with nothing to grade. One text in four runs, and it went from
writer to timeline in 92 seconds. The sentence that posted from Seattle is the sentence the critic killed
twice from Anchorage on Dec 18, at the same score. That is a critic-consistency note, not a voice one.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~252.5h (created Dec 11 02:35Z), reports "9 Dec UTC", twelve days back. Strict stale,
  9th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled, eleventh
  cycle. Still `pending` three and a half days past the 7-day TTL, `updated_at` unchanged, nineteen alert runs
  since the TTL passed.

### Patterns
1. **P_coastal_lead (archived): holds, 9/9.** Seattle leads with the difference, one amount, no gauge height,
   no "MLLW". Second new-frame coastal on the timeline after Virginia Key.
2. **P_event_sat: not counted.** One writer text, no retry of an event inside the cycle. Seattle repeats its
   own Nov 30 post in station and amount, 21 days apart and a new event id. That is outside every window the
   proposal names (24h, 48h), so it is logged here and not as evidence. If Seattle comes back at 2 ft a third
   time it is worth a line in the proposal.
3. **P_close: not counted** (10th cycle without a graded draft). **P_sat_rain:** no rain text, fourth cycle;
   not a confirming cycle and not a counter-instance.
4. **Critic verdict split on one sentence.** Anchorage ×2 killed `weak_signal`, Seattle passed, all at 62–64
   against 60 with the same words. Logging only. No proposal: the copy is not the variable.
5. No era-anchor, political-anchor, banned-opener, plant-comparison, Wodehouse or stranded-mechanic
   observations. No graded text, so no A-grade mechanic to log.

### Followups
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: `ocean_sst_anomaly` has failed 0 of 13 regions six runs in a row (since Dec 20 11:08Z). Every
  alert run this cycle is `partial_failure` because of it.
- Operator: no gist write between Dec 21 07:13Z and this pull (~8h), and no alert run since 05:23Z (~9.5h).
  Longer than the usual spacing; worth a look at the Actions schedule.
- Operator: ~92 cold `absolute_extreme` stations (83–91 against 78) held on
  `type_has_no_automatic_arming_route`, seven runs running. Same note as yesterday.
- Operator: METAR pairs and gusts still held on reader context, eleventh day.
- Operator: coastal texts at 62–64 against 60 are passing or dying on the critic's mood (Anchorage ×2 killed,
  Seattle posted, same sentence). If "about 2 ft" at a gauge that does it every few weeks is not worth a
  post, the floor is the place to say so, not the critic.
- Operator: state gist is 8.70 MB (8.61 MB yesterday), "approaching gist inline cliff" on every write.
- Infra: gist API 403 (sessions bound to the repo). No staleness write; Bolivia should not be rejected
  before its send is reconciled in any case. `ROUTINE_BEACON` write 403 (Actions paths blocked at the proxy).

## 2026-12-20 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 20 14:33Z, `_state_rev` 3951,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–19: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~228.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 31 gist revisions read (Dec 19 14:03Z to Dec 20 14:33Z), since the
suppression log holds one run.

**Why there's nothing fresh:** six alert runs since the Dec 19 pull (Dec 19 17:02Z, 19:47Z, 22:58Z; Dec 20
04:49Z, 11:08Z, 14:25Z) and no writer attempt in any of them. The funnel reads `writer_attempted: 0`,
`drafted: 0` six times. First cycle with no writer text at all since Dec 13. Nothing posted either: the last
post is still Virginia Key (Dec 19 01:48Z), ~37h back. The auto-publish sweep ran 22 times and reported "No
drafts due" each time.

No text of any kind this cycle, so there is nothing to log as a voice observation.

What the runs saw and did not write:
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 95, 90, 95 rows in the three Dec 20 runs, 96
  stations in all, every one cold, 16–18 Dec. Colorado high country mostly (Fraser, Crested Butte, Taylor
  Park, Park Cone at 91 against 78; Antero Reservoir 90; Gunnison, Dillon, Independence Pass 87), 70 of the 96
  SNOTEL sites. Range 83–91 against 78. These are the cycle's highest scores by a wide margin and the type has
  no route to the writer. In the three Dec 19 runs the same source produced one row a run (Taos Powderhorn,
  84), held `bundle_capture_too_large`.
- The jump is GHCN coming back: 20 observations a run through Dec 19 22:58Z, 5,281 from Dec 20 04:49Z (1 of 4
  diff dates fetched, up from 0). Still labelled `degraded`.
- `anomaly`: the Maine/Maritimes warm spell is nearly out of the log. Three rows held
  `bundle_capture_too_large` (Blue Hill Coop, MA 76; Fredericton, NB 75; Leverett, MA 75; against 74, all
  16 Dec), four more rows missed the score gate at 71–73. Down from 27 rows yesterday.
- `record`: Boston/Norton NWS calendar high for 16 Dec, 72 against 72, `autoship_source_stale`.
- `usgs_earthquake`: M5.8, PAGER yellow, 60 against 70, score gate, four runs. The M7.1 east of Hokkaido is
  gone from the log.
- `fire`: 5, 5, 5, 1, 1, 1 FIRMS rows a run with no arming route (the last three near Kigali), plus 2–4 a
  run under the score gate (South Sudan, Mozambique, Australia). FIRMS served via MODIS_NRT in two runs (Dec 20 04:49Z, 11:08Z).
  `fire_footprint`: the Oregon complex again (38,029 ha), 60 against 72.
- METAR: a pair nominated every run and a gust in four of six, all held before the writer on
  `awc_contrast_reader_context_unavailable` / `awc_gust_reader_context_unavailable`. Tenth day without a pair
  or gust text.
- Rain: IMERG served the first five runs (633 readings each) and promoted nothing; the sixth failed (HTTP 503
  ×3 fetching 19 Dec). Third cycle without a rain text.
- `ocean_sst_anomaly`: fell back for all 13 regions at Dec 19 22:58Z, then failed outright (0 of 13) at Dec 20
  11:08Z and 14:25Z. Both of those runs closed `partial_failure`; the last carries two failures (SST, IMERG).
- No coastal, river-gauge (12 observed, 0 promoted every run), NWS or cyclone candidate.

No release in the window: main and the runtime are both at 0.9.109.222 (#941). #927, #932, #936, #939 and
#941 still not exercised.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** ninth cycle in a row with nothing to grade, and the first of the nine with no writer
text to read either. The strongest signals in the log, 96 cold stations at 83–91, are a type with no automatic
route, so the writer was never called. Not a voice finding; there was no voice.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~228.5h (created Dec 11 02:35Z), reports "9 Dec UTC", eleven days back. Strict stale,
  8th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled, tenth
  cycle. Still `pending` two and a half days past the 7-day TTL, `updated_at` unchanged, fifteen alert runs
  since the TTL passed.

### Patterns
1. **No text, so no pattern evidence.** P_close not counted (9th cycle without a graded draft). P_event_sat
   not counted: no writer call, so no repeat. Anchorage did not come back a third time. P_sat_rain: no rain
   text, third cycle; not a confirming cycle and not a counter-instance.
2. **P_coastal_lead (archived): nothing to check.** No coastal text. 8/8 stands.
3. No era-anchor, political-anchor, banned-opener, plant-comparison, Wodehouse or stranded-mechanic
   observations are possible on zero texts. No A-grade mechanic to log.

### Followups
- Operator: zero writer calls in six runs. The gap since the last post is ~37h and will keep growing unless a
  coastal gauge, a rain cell or a METAR pair clears, because those are the only types that have reached the
  writer since Dec 11.
- Operator: 96 cold `absolute_extreme` stations (83–91 against 78) are held on
  `type_has_no_automatic_arming_route`. Yesterday the same type was held on `bundle_capture_too_large`. If the
  type is meant to stay manual-only that is fine, but it is the top of the score table three runs running.
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: `ocean_sst_anomaly` failed 0 of 13 regions twice (Dec 20 11:08Z, 14:25Z). IMERG HTTP 503 ×3 at
  14:25Z, the second 503 episode in four days.
- Operator: GHCN is back to 5,281 observations a run but still `degraded` (1 of 4 diff dates).
- Operator: METAR pairs and gusts still held on reader context, tenth day.
- Operator: state gist is 8.61 MB (8.57 MB yesterday), "approaching gist inline cliff" on every write.
- Infra: gist API 403 (sessions bound to the repo). No staleness write; Bolivia should not be rejected
  before its send is reconciled in any case. `ROUTINE_BEACON` write 403 (Actions paths blocked at the proxy).

## 2026-12-19 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 19 14:06Z, `_state_rev` 3924,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–18: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~204.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 32 gist revisions read (Dec 18 14:59Z to Dec 19 14:06Z), since the
suppression log holds one run.

**Why there's nothing fresh:** six alert runs since the Dec 18 pull (Dec 18 17:43Z, 20:29Z; Dec 19 01:40Z,
04:59Z, 11:54Z, 14:03Z) and two writer attempts, both coastal. One was killed at the critic. The other passed,
auto-approved and posted 86 seconds after it was drafted, so it was never in the queue at a pull. That post
ends the gap: the account had been silent since Shepherd Bay (Dec 10 08:19Z), ~209.5h.

Auto-posted (not graded; logged as a voice observation):
- Virginia Key, FL `coastal_observed_report`, drafted Dec 19 01:47:30Z, posted 01:48:56Z (`publish_outcome:
  confirmed`, score 67 against 60, label `borderline`): "Virginia Key, FL gauge (NOAA preliminary): about 3 ft
  above the predicted tide at 01:36 UTC, 19 Dec." 100 characters before the link.

Killed pre-pending with text (not graded; logged as a voice observation):
- Anchorage, AK `coastal_observed_report`, killed at the critic on `weak_signal` (64 against 60; Dec 18
  17:44Z): "Anchorage, AK gauge (NOAA preliminary): about 2 ft above the predicted tide at 17:30 UTC, 18 Dec."

Virginia Key is the first coastal text to pass the critic since #906 (1 of 8) and the first time the new frame
has reached the timeline; the last coastal post before it was the old datum-first frame (Baltimore, Dec 7).
The sentence is the house sentence unchanged: gauge label, difference from the predicted tide, clock, date.
What changed is the number. 0.902 m is the largest difference in the eight texts (the seven killed ones run
0.505 to 0.645 m), and the critic that returned `weak_signal` six times at 62–64 passed this at 67. So the
gate is tracking magnitude, not wording. "about 3 ft" is honest here (2.96 ft), again with no metric beside
it. The figure carries more at this gauge than it did at Anchorage: the predicted tide was 0.079 m and the
water stood at 0.981 m, so nearly all of the water on the gauge was the difference. The text cannot say that,
and by its claim scope (no cause, no flood impact, no record) it is not allowed to say much else. It is a
clean data card: one figure, attributed, no hedge stack. It has no second beat and was not built to have one.

Anchorage is the same gauge and the same reporting day as yesterday's killed text (event
`coastal_report_9455920_2026-12-18`), 15.5 hours on: 0.645 m at 17:30 UTC against 0.521 m at 02:00 UTC. The
sentence is identical except for the clock, because both round to "about 2 ft". Second writer call on one
event, second `weak_signal`.

No rain text, second cycle running. IMERG is back: served on all six runs (grid route ×4, 633 readings;
OPeNDAP ×2, 73 readings), nothing promoted. One release in the window, 0.9.109.222 (#941, first observed
major-flood crossings at Astor), live from the Dec 19 01:40Z run; `river_gauges` observed 12, promoted 0 every
run, so not exercised. #927, #932, #936 and #939 still not exercised: no rain cell cleared.

Held without writer text:
- `anomaly`, `bundle_capture_too_large`: 0, 0, 0, 11, 13, 3 rows a run. Still the warm spell over Maine, New
  Brunswick and Quebec, 74–82 against 74 (Topsfield 82, Edmundston 80, Turner 80), plus Assiniboia, SK (77).
  Third cycle the highest-scoring signals are held on capture size (infra, logged only).
- `absolute_extreme`, `bundle_capture_too_large`: 4 rows in the first run, SNOTEL cold in New Mexico and Utah
  for 14 and 16 Dec (Taos Powderhorn ×2, Santa Fe, Beaver Dams; 83–84 against 78). None after.
- `monthly_record`: Bethel, ME (80 against 76) and Topsfield (81 against 76) December highs,
  `autoship_source_stale`, second cycle. `record_low` Eden (74 against 72), same hold.
- `usgs_earthquake`: M7.1 east of Hokkaido, 71 against 70, `type_has_no_automatic_arming_route` in five runs,
  gone in the sixth.
- `fire`: 2, 2, 0, 0, 3, 5 FIRMS rows a run, no arming route. FIRMS fetch failed twice (HTTP 404, Dec 19
  01:46Z and 05:04Z; both runs closed `partial_failure`), then served via MODIS_NRT. `fire_footprint`: one
  Oregon complex (38,029 ha), 60 against 72.
- METAR: one pair nominated every run and one gust in the last, all held before the writer on
  `awc_contrast_reader_context_unavailable` / `awc_gust_reader_context_unavailable`. Ninth day without a pair
  or gust text.
- GHCN still `degraded`: 10–20 observations a run, 0 of 4 diff dates fetched. No cyclone candidate (NHC and
  JTWC observed 0).

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** eighth cycle in a row with nothing to grade, but the first with a post. The coastal
house sentence went out at the one gauge where the difference was large enough for the critic, and went out
too fast to be graded. Same sentence, eighth gauge-reading; the only variable that moved was the metres.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~204.5h (created Dec 11 02:35Z), reports "9 Dec UTC", ten days back. Strict stale,
  7th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled, ninth
  cycle. Still `pending` a day and a half past the 7-day TTL, `updated_at` unchanged, nine alert runs since.
  The auto-publish sweep ran 20 times in the window and reported "No drafts due" each time it had nothing
  else, so nothing is going to touch this draft without a hand.

### Patterns
1. **P_coastal_lead (archived): stays archived, and is now confirmed on the timeline.** Virginia Key and
   Anchorage both lead with the difference, 8/8 since #906, no gauge height, no "MLLW". The archive note's one
   gap (nothing had posted) is closed. Residue unchanged, now on eight texts: "about N ft" with no metric,
   covering 0.505 to 0.902 m.
2. **P_event_sat +1 (26 cycles, weak, observational).** Anchorage took the writer slot twice on one event id,
   Dec 18 02:15Z and 17:44Z, and produced one sentence twice with the clock changed. Killed both times. Small:
   two calls, nothing posted from it. It is the retry shape #927 addressed for rain cells, on a coastal gauge,
   where #927 does not reach.
3. **P_sat_rain: no rain text.** Second cycle without one, and this time IMERG was serving, so it is scores,
   not an outage. Not a fourth confirming cycle and not a counter-instance. Named-place branch still unseen.
4. **P_close not counted.** No graded draft, 8th cycle. Both coastal texts end on the timestamp.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits in either text. No
   Wodehouse violation: "about 3 ft" for 2.96 ft and "about 2 ft" for 2.12 ft are the bundle's
   `difference_ft_rounded`, and the first is as near exact as a whole foot gets. No stranded mechanic; neither
   sentence has a second beat. No A-grade mechanic to log.

### Followups
- Operator: the account posted again (Virginia Key, Dec 19 01:48Z) after ~209.5h. 19 writer texts since
  Dec 11: one posted, 17 killed at the critic, one at fact-check, none pending.
- Operator: coastal is 1 for 8 since #906. Six of the seven kills are critic `weak_signal`, 0.505–0.645 m at 62–64 against 60 (the
  seventh was a fact-check); the pass is
  0.902 m at 67. The effective bar sits somewhere between 64 and 67 while the score gate admits at 60, so
  each gauge in that band costs a writer call and a critic call for a text that will not post. Anchorage paid
  twice in one day.
- Operator: Bolivia is still pending past its TTL with an unproven send from Dec 11 02:37Z. Check the timeline
  for that text, then reject or mark it posted by hand.
- Operator: auto-posts cannot be graded here. Virginia Key was pending for 86 seconds. The A-rate has had no
  input since Dec 11 and will not get any from types that auto-approve.
- Operator: the cycle's strongest signals (Maine/Maritimes December warmth, 74–82; SNOTEL cold, 83–84) are
  still held `bundle_capture_too_large`, 31 rows; two monthly records still `autoship_source_stale`.
- Operator: GHCN `degraded` a third day (10–20 observations a run). FIRMS HTTP 404 twice.
- Operator: state gist is 8.57 MB (8.54 MB yesterday), "approaching gist inline cliff" on every write.
- Infra: gist API 403 (sessions bound to the repo). No staleness write; Bolivia should not be rejected
  before its send is reconciled in any case. `ROUTINE_BEACON` write 403 (Actions paths blocked at the proxy).

## 2026-12-18 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 18 14:59Z, `_state_rev` 3897,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–17: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~180.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 31 gist revisions read (Dec 17 15:01Z to Dec 18 14:59Z), since the
suppression log holds one run.

**Why there's nothing fresh:** six alert runs since the Dec 17 pull (Dec 17 19:58Z, 20:31Z; Dec 18 02:10Z,
05:08Z, 13:20Z, 14:57Z) and one writer attempt among them, a coastal text killed at the critic. The first four
runs closed `partial_failure`: the IMERG fetch failed in each (HTTP 503 ×3 at the NASA host, for 16 Dec), so no
rain cell was offered. The last two served IMERG by the grid route (633 readings) and promoted nothing. Nothing
drafted, nothing posted: the last post is still Shepherd Bay (Dec 10 08:19Z), ~199h ago.

Killed pre-pending with text (not graded; logged as voice observations):
- Anchorage, AK `coastal_observed_report`, one run, killed at the critic on `weak_signal` (62 against 60;
  Dec 18 02:15Z): "Anchorage, AK gauge (NOAA preliminary): about 2 ft above the predicted tide at 02:00 UTC,
  18 Dec." 96 characters before the link.

The #906 coastal frame a sixth time: gauge label, difference from the predicted tide, clock, date. No gauge
height, no "MLLW". "about 2 ft" again with no metric beside it, this time for 0.521 m (1.71 ft). The gauge is
new and the sentence is not: Boston, Galveston, Charleston, Panama City and now Anchorage all read "about 2 ft
above the predicted tide". Anchorage is the one place where the bare figure says least. The same reading shows
4.21 m on the gauge against 3.69 m predicted, on one of the largest tidal ranges in the country; half a metre
there is a smaller event than half a metre at Galveston, and the text has no way to show it. The critic's
`weak_signal` is hard to argue with.

No rain text this cycle, the first since Dec 11 without the #923 sentence. That is the fetch, not a fix: IMERG
failed four runs and nominated nothing in two. Thirteen releases landed on main in the window (0.9.109.207 to
.221, #927–#940). Three bear on what this corpus has been logging, none exercised yet:
- #927 rotates past unchanged `weak_signal` rainfall rejections. That is the retry shape logged under
  P_event_sat on six events. No rain cell was offered, so no evidence either way.
- #932 gives observed satellite rainfall local context; #936 renders neighbouring IMERG cells; #939 prefers
  contextual NASA reports within a tile. The rain sentence will probably not be the #923 reference next time.
- #931 adds observed storm rainfall from NWS gauge statements, a new text type for this corpus when it fires.

Held without writer text:
- `anomaly`, `bundle_capture_too_large`: 1, 5, 12, 11 rows in the last four runs with any. A warm spell over
  Maine and the Maritimes, 14–16 Dec, scoring 74–82 against 74 (Topsfield 82, Edmundston 80, Turner 80). The
  highest-scoring signals of the cycle, all held on capture size (infra, logged only).
- `monthly_record`: Bethel, ME December high (80 against 76) and Topsfield (81 against 76), both
  `autoship_source_stale`. `record` daily highs at four Wisconsin stations for 13 Dec (74–75 against 72), same hold.
- `usgs_earthquake`: M7.1 east of Hokkaido with the tsunami flag. 68 against 70 at Dec 18 13:21Z, then 71
  against 70 at 14:58Z and held `type_has_no_automatic_arming_route`.
- `absolute_extreme`, same hold: 5, 5, then none. GHCN is still `degraded` and thinner: 760 observations a
  run on Dec 17, 8–20 a run on Dec 18 (3,717 before Dec 17 05:41Z).
- `fire`: 1, 1, 0, 2, 0, 2 FIRMS rows a run, no arming route. `fire_footprint`: one Colorado complex
  (26,256 ha), 60 against 72.
- `severe_weather`, NWS, Aleutians East Borough, `editorial_forecast_excluded` (Dec 18 05:09Z).
- METAR: nominations each run (1–3 gusts, 1 pair), all held before the writer on a new reason,
  `awc_contrast_reader_context_unavailable` (and the gust equivalent in the first three runs). Eighth day
  without a pair or gust text.
- No rain cell offered or capped. No cyclone candidate (JTWC observed 0). `river_gauges` observed 12, promoted 0
  every run; #926 still unexercised.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** seventh cycle in a row with nothing to grade. One writer text in 24 hours, the coastal
house sentence at a sixth gauge, killed for the fifth time on `weak_signal`. The draft that was due to expire is
still in the queue.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~180.5h (created Dec 11 02:35Z), reports "9 Dec UTC", nine days back. Strict stale,
  6th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled, eighth
  cycle. Yesterday's note expected the 7-day TTL to clear it at ~Dec 18 02:35Z. It did not: three alert runs
  have passed since (05:08Z, 13:20Z, 14:57Z) and it is still `pending`, `updated_at` unchanged. Cause not
  confirmed from the state file; the unresolved send is the obvious suspect.

### Patterns
1. **P_coastal_lead (archived): stays archived.** Anchorage leads with the difference, 6/6 since #906. Nothing
   to re-open. Residue unchanged and now on six texts: "about 2 ft" with no metric, covering 0.505 to 0.631 m.
2. **P_event_sat: not counted.** One text, one event, one run. No repeat of an event, a station or a cell.
   25 cycles, last seen Dec 17. The retry half may be closed by #927; unexercised.
3. **P_sat_rain: no rain text.** Not a fourth confirming cycle and not a counter-instance. The named-place
   branch is still unseen, and #932/#936/#939 change what the next rain text will be measured against.
4. **P_close not counted.** No graded draft, 7th cycle. Anchorage ends on its timestamp.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits in the killed text. No
   Wodehouse violation in the strict sense ("about 2 ft" for 1.71 ft is the bundle's `difference_ft_rounded`,
   not the writer's approximation) and no stranded mechanic: the sentence has no second beat. No A-grade
   mechanic to log.

### Followups
- Operator: the account has not posted since Dec 10 08:19Z (~199h, past eight days). Every writer text since
  Dec 11 (17 of 17) was killed before pending, 16 at the critic.
- Operator: Bolivia outlived its TTL. It is past seven days, strict stale, and still carries an unproven send
  from Dec 11 02:37Z. Check the timeline for that text, then reject or mark it posted by hand; the sweep is not
  going to do it.
- Operator: IMERG failed four runs in a row on the OPeNDAP point route (HTTP 503 ×3, gesdisc, Dec 17 19:58Z to
  Dec 18 05:08Z), five of the last twelve runs in all. The grid route served the last two.
- Operator: GHCN `degraded` since Dec 17 05:41Z and falling (8–20 observations a run against 3,717). The
  `absolute_extreme` rows are gone because the feed is, not because the cold is.
- Operator: the cycle's strongest signals (Maine/Maritimes December warmth, 74–82) never reached the writer:
  29 `bundle_capture_too_large` rows and two stale-source monthly records.
- Operator: coastal texts are 0 for 6 since #906, five on `weak_signal` at 62–64 against 60. A threshold that
  admits a 0.5 m difference and a critic that rejects it every time are spending a writer call per gauge.
- Operator: state gist is 8.54 MB (8.47 MB yesterday), "approaching gist inline cliff" on every write.
- Infra: gist API 403 (sessions bound to the repo). No staleness write; Bolivia should not be rejected
  before reconciliation in any case.
- Infra: `ROUTINE_BEACON` write 403 ("Access to this GitHub Actions path is not permitted through this proxy").
  The beacon is not updated by this run; a stale beacon does not mean the routine missed a cycle.

## 2026-12-17 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 17 15:05Z, `_state_rev` 3872,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15–16: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~156.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. 24 gist revisions read (Dec 16 15:00Z to Dec 17 15:05Z), since the
suppression log holds one run.

**Why there's nothing fresh:** six alert runs since the Dec 16 pull (Dec 16 15:19Z, 21:02Z, 23:00Z; Dec 17
05:41Z, 11:37Z, 15:01Z). The writer ran once in each of the middle four, on the same event each time, and each
text was killed at the critic before pending. The first run had no writer attempt: the IMERG fetch failed again
(HTTP 503 ×3 at the NASA host, for 15 Dec) and the run closed `partial_failure`. The last run had none either:
no rain cell was offered and nothing else was eligible. Nothing drafted, nothing posted: the last post is
still Shepherd Bay (Dec 10 08:19Z), ~175h ago.

Killed pre-pending with text (not graded; logged as voice observations):
- Bolivia `satellite_precipitation_report`, four runs, one text, killed at the critic each time (81 against
  72; Dec 16 21:04Z, 23:03Z, Dec 17 05:43Z, 11:39Z): "195.2 mm of water-equivalent precipitation over one grid
  cell in Bolivia in 24 hours on 15 Dec UTC, NASA satellites estimate." Cell-only bundle (-17.25, -65.15), 125
  characters, 157 with the link. Text hash and bundle hash identical across the four. The verdict was not:
  `missing_qualifier` at 21:04Z, then `weak_signal` three times (three distinct critic response hashes in four
  calls).

The #923 `observed_rainfall_compact_reference` a third time, character for character: Peru, Brazil, Bolivia.
Three events, eleven attempts, one sentence shape, eleven critic kills. Still no inch figure (43 scalars
spare), still one decimal on a single-cell satellite estimate ("195.2 mm").

`missing_qualifier` is new for this sentence. It carries every qualifier the bundle has: water-equivalent, one
grid cell, 24 hours, the UTC date, satellite, estimate. The same input drew `weak_signal` two hours later. Gate
behaviour, logged only.

The cell is the one behind the pending draft. `rain_report_imerg_cell_1148_727` is in the queue for 9 Dec
(~159 mm, "~17°S/65°W") and was drafted again for 15 Dec (195.2 mm). Two days, two events by id, one 0.1° cell.
Side by side they show what #923 changed: label opener, two tildes, coordinates and "IMERG" in the pending
text; none of them in the killed one.

#926 (release 0.9.109.206, on main Dec 17, first run 15:01Z) qualifies observed INA river stages through the
ordinary story path. Not exercised: `river_gauges` observed 12, promoted 0 in its one run. #925 (.205) is still
unexercised too: in all four runs where a cell was offered, nothing else was eligible. No
`standalone_rainfall_cell_fallback` row in any revision.

Held without writer text:
- `precipitation_extreme`, pre-writer automatic-policy hold: 6 rows in each of the four middle runs. Five are
  the Hong Kong 7-day names again (74–75 against 70); the sixth is new, Dar es Salaam 3-day (73).
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 91, 86, 86 rows a run, then 5, 5, 5. The drop is
  the feed, not the weather: GHCN went `degraded` from Dec 17 05:41Z (760 observations against 3,717).
- `fire`: 6, 7, 7, 1, 2, 4 FIRMS rows a run, same hold (Chad Basin among them). `fire_footprint`: one complex
  at Dec 17 05:42Z, 63 against 72.
- `record_low` Deadman Hill, 77 against 72, `autoship_source_stale` (Dec 16 15:19Z, second cycle). Anomaly at
  the same station, 72 against 74.
- `severe_weather`, NWS, Aleutians East Borough, `editorial_forecast_excluded` (Dec 16 15:19Z).
- METAR: no pair or gust hold rows in any run this cycle (`awc_observed` observed 1–2 profiles a run, promoted
  0). Seventh day without a pair or gust text.
- No rain cell capped behind Bolivia. No coastal candidate. No cyclone candidate (JTWC observed 0–3, promoted 0).

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** sixth cycle in a row with nothing to grade. The pipeline's only text is still the
code-built rain sentence, sent to the critic four more times, and the critic gave two different reasons for
killing the same string.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~156.5h (created Dec 11 02:35Z), reports "9 Dec UTC", eight days back. Strict stale,
  5th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled, seventh
  cycle. Bot TTL ~Dec 18 02:35Z, before the next cycle; expect the queue empty tomorrow.

### Patterns
1. **P_sat_rain: not seen, with text. 3rd confirming cycle.** Bolivia has none of the stack: figure first,
   each qualifier once, no tildes, no restated scope. Cell-only bundle a third time, so the named-place branch
   ("near {location}, {country}") is still unseen and the archive condition still wants one such text.
2. **P_event_sat +1 (25 cycles), observational, weak, nothing posted.** The Bolivia cell `(-17.25, -65.15)`
   for 15 Dec took the writer slot in four consecutive runs over ~14.5 hours, same text hash, same bundle
   hash, killed each time. Sixth event with this retry shape (Brazil Dec 6, The Battery, Boston, Peru, Brazil
   Dec 14). The same cell's 9 Dec text is still pending.
3. **P_close not counted.** No graded draft, 6th cycle. The Bolivia sentence ends on its attribution.
4. **P_coastal_lead, P_metar_card (archived):** no coastal text, no pair or gust text. Nothing to re-open.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits in the killed text. No
   Wodehouse violation in the strict sense and no stranded mechanic: the sentence has no second beat. The
   unrounded "195.2 mm" is the reference's, not the writer's. No A-grade mechanic to log.

### Followups
- Operator: the account has not posted since Dec 10 08:19Z (~175h, past a week). Every writer text since
  Dec 11 (16 of 16) was killed before pending, 15 at the critic. The last eleven are the #923 rain reference
  returned unchanged.
- Operator: the critic is not stable on that sentence. Same text hash, same bundle hash: `missing_qualifier`
  once, `weak_signal` three times. If the reference is meant to be postable, the critic is rejecting the
  house sentence; if it is not, the writer slot is being spent on it every run.
- Operator: an unchanged text on an unchanged bundle is still retried every run. Bolivia cost four writer and
  four critic calls for one outcome (Brazil four, Peru three).
- Operator: IMERG fetch failed a second run in a row (Dec 16 14:15Z connection refused, 15:19Z HTTP 503 ×3,
  gesdisc), then recovered at 21:02Z.
- Operator: GHCN `degraded` since Dec 17 05:41Z (760 observations a run, down from 3,717); three runs so far.
- Operator: reconcile Bolivia before the TTL takes it (~Dec 18 02:35Z). Check the timeline for the Dec 11
  02:37Z text. After the TTL the draft is `rejected` with the send still unproven.
- Operator: state gist is 8.47 MB (8.36 MB yesterday), "approaching gist inline cliff" on every write.
- Infra: gist API 403 (sessions bound to the repo). No staleness write; Bolivia should not be rejected
  before reconciliation in any case.
- Infra: `ROUTINE_BEACON` write 403 ("Access to this GitHub Actions path is not permitted through this proxy").
  The beacon is not updated by this run; a stale beacon does not mean the routine missed a cycle.

## 2026-12-16 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 16 14:17Z, `_state_rev` 3849,
`publication_control.enabled=true`). 1 pending, the same one as Dec 15: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~132.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. Six gist revisions read (Dec 15 17:05Z, Dec 16 02:58Z, 03:44Z,
05:59Z, 08:09Z, 14:17Z), since the suppression log holds one run.

**Why there's nothing fresh:** five alert runs since the Dec 15 pull (Dec 15 17:02Z; Dec 16 02:55Z, 03:41Z,
05:56Z, 14:13Z). The writer ran once in each of the first four, on the same event each time, and each text
was killed at the critic before pending. The fifth run had no writer attempt: the IMERG fetch failed
(connection refused at the NASA host, three tries) and the run closed `partial_failure`. Nothing drafted,
nothing posted: the last post is still Shepherd Bay (Dec 10 08:19Z), ~151h ago.

Killed pre-pending with text (not graded; logged as voice observations):
- Brazil `satellite_precipitation_report`, four runs, one text, critic `weak_signal` each time (81 against
  72; Dec 15 17:04Z, Dec 16 02:57Z, 03:43Z, 05:58Z): "178.2 mm of water-equivalent precipitation over one
  grid cell in Brazil in 24 hours on 14 Dec UTC, NASA satellites estimate." Cell-only bundle (-28.55, -53.95),
  124 characters, 156 with the link. Text hash and bundle hash identical across the four; the critic's
  response hash is identical too.

This is the Peru sentence with the figure, country and date changed: the #923
`observed_rainfall_compact_reference`, returned character for character again. Two events, seven attempts,
one sentence shape, seven `weak_signal` kills. Still no inch figure (44 scalars spare). The figure carries a
decimal the estimate does not earn: "178.2 mm" from a satellite retrieval at one 0.1° cell. The reference
prints the bundle value as given.

#925 (release 0.9.109.205, on main Dec 15 20:12Z, first run Dec 16 02:55Z) puts standalone rain cells behind
other eligible events for the single scheduled writer slot. It has not been exercised: in all three runs on
.205 where a cell was offered, nothing else was eligible, so the cell took the slot anyway. No
`standalone_rainfall_cell_fallback` row in any revision.

Held without writer text:
- `satellite_precipitation_report`, `triage_cap` (`global_cap=1`): a second Brazil cell (-29.15, -54.85),
  14 Dec, 81 against 72, in each of the four runs, behind the first. The two cells are about 110 km apart.
- METAR pairs and gusts: one pair nominated in each of the five runs, one gust in three (02:55Z, 03:41Z,
  05:56Z); all held before the writer (`awc_contrast_reader_context_unavailable`,
  `awc_gust_reader_context_unavailable`). Sixth day without a pair or gust text.
- `precipitation_extreme`, pre-writer automatic-policy hold: 6 rows in each of the first four runs, the same
  six Pearl River estuary names (75–76 against 70); none in the fifth.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 84, 90, 91, 91, 96 rows a run, all cold, US
  mountain snow stations (Utah, Colorado), up to 89 against 78.
- `fire`: 8 FIRMS rows at Dec 15 17:02Z (New South Wales, Queensland, Western Australia, East Africa ×2,
  Chad Basin ×3; 66–70), then 1 a run, same hold. `fire_footprint`: one complex at 02:55Z, 63 against 72.
- `record_low` Deadman Hill, 77 against 72, `autoship_source_stale` (14:13Z). Anomaly at the same station,
  72 against 74.
- `severe_weather`, NWS, Aleutians East Borough, `editorial_forecast_excluded` (14:13Z).
- No coastal candidate in any run. No cyclone candidate.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** fifth cycle in a row with nothing to grade. The only text the pipeline produced is the
code-built rain sentence, and it was sent to the critic four more times for the same verdict.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~132.5h (created Dec 11 02:35Z), reports "9 Dec UTC", seven days back. Strict stale,
  4th cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled, sixth
  cycle; the publish ledger records the outcome as `create_rejected_unproven`. Bot TTL ~Dec 18 02:35Z.

### Patterns
1. **P_sat_rain: not seen, with text. 2nd confirming cycle.** Brazil has none of the stack: figure first,
   each qualifier once, no tildes, no restated scope. Cell-only bundle again, so the named-place branch
   ("near {location}, {country}") is still unseen, and the archive condition wants one such text.
2. **P_event_sat +1 (24 cycles), observational, weak, nothing posted.** The Brazil cell `(-28.55, -53.95)`
   for 14 Dec took the writer slot in four consecutive runs over ~13 hours, same text hash, same bundle hash,
   same verdict. Fifth event with this retry shape (Brazil Dec 6, The Battery, Boston, Peru). A neighbouring
   cell for the same day was capped behind it all four times.
3. **P_close not counted.** No graded draft, 5th cycle. The Brazil sentence ends on its attribution.
4. **P_coastal_lead, P_metar_card (archived):** no coastal text; pairs and gusts still held before the
   writer. Nothing to re-open.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits in the killed text. No
   Wodehouse violation in the strict sense and no stranded mechanic: the sentence has no second beat. The
   unrounded "178.2 mm" is false precision, but it is the reference's, not the writer's. No A-grade mechanic
   to log.

### Followups
- Operator: the account has not posted since Dec 10 08:19Z (~151h). Every writer text since Dec 11 (12 of 12)
  was killed before pending, 11 at the critic on `weak_signal`. The last seven are the #923 rain reference
  returned unchanged.
- Operator: an unchanged text on an unchanged bundle is still retried every run. Brazil cost four writer and
  four critic calls for one outcome; Peru cost three. #925 does not address this when the cell is the only
  eligible candidate.
- Operator: the rain reference prints one decimal ("178.2 mm", "150.9 mm"). The Dec 10–11 drafts rounded to
  whole millimetres.
- Operator: reconcile Bolivia. Check the timeline for the Dec 11 02:37Z text, then reject or mark posted. The
  bot will expire it ~Dec 18 02:35Z either way.
- Operator: IMERG fetch failed at Dec 16 14:15Z (connection refused, gesdisc). One run; watch for a second.
- Operator: state gist is 8.36 MB (8.28 MB yesterday), "approaching gist inline cliff" on every write.
- Infra: gist API 403 (sessions bound to the repo). No staleness write; Bolivia should not be rejected
  before reconciliation in any case.
- Infra: `ROUTINE_BEACON` write 403 ("Access to this GitHub Actions path is not permitted through this proxy").
  The beacon is not updated by this run; a stale beacon does not mean the routine missed a cycle.

## 2026-12-15 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 15 10:08Z, `_state_rev` 3833,
`publication_control.enabled=true`). 1 pending, down from 3: Bolivia `draft_20261211_023537_83`
(`satellite_precipitation_report`, score 81, B-, ~108.5h, `approval_mode: manual`, still
`publish_outcome: unknown`). Not re-graded. Macau and Tuen Mun were rejected by the bot at Dec 14 23:25:04Z,
`rainfall_source_window_elapsed`. That is #923 (release 0.9.109.204, on main Dec 14, first run 23:22Z): it
retires expired rain drafts that were never sent and keeps the one with an unresolved send. Earlier pulls were
read from the last retained suppression log only; today the Dec 14 15:58Z, 23:25Z and Dec 15 05:01Z gist
revisions were read as well, since the log holds one run.

**Why there's nothing fresh:** four alert runs since the Dec 14 pull (Dec 14 15:53Z, 23:23Z; Dec 15 04:58Z,
10:04Z). The writer ran once in each. All four texts were killed at the critic before pending. Nothing
drafted, nothing posted: the last post is still Shepherd Bay (Dec 10 08:19Z), ~127h ago.

Killed pre-pending with text (not graded; logged as voice observations):
- Panama City `coastal_observed_report`, Dec 14 15:58Z, critic `weak_signal` (64 against 60): "Panama City,
  FL gauge (NOAA preliminary): about 2 ft above the predicted tide at 15:48 UTC, 14 Dec." Bundle: 0.547 m
  observed, −0.084 m predicted, difference 0.631 m (2.07 ft, so "about 2 ft" is right this time).
- Peru `satellite_precipitation_report`, three runs, one text, critic `weak_signal` each time (81 against 72;
  Dec 14 23:25Z, Dec 15 05:01Z, 10:06Z): "150.9 mm of water-equivalent precipitation over one grid cell in
  Peru in 24 hours on 13 Dec UTC, NASA satellites estimate." Cell-only bundle (-13.45, -70.55), 122
  characters, 154 with the link. Capped at 15:58Z behind the three pending drafts (`pending_type_cap=3`); it
  reached the writer in the first run after #923 freed two slots.

The Peru sentence is not the writer's. #923 added `observed_rainfall_compact_reference` to the rain prompt, a
sentence built in code from the bundle ("{amount} mm of water-equivalent precipitation over one grid cell in
{region} in 24 hours on {date} UTC, NASA satellites estimate.") with the instruction "Use or improve this
body". The writer returned it character for character, three times. Against the Dec 10–11 drafts it leads
with the figure, has no tilde, no place-label opener, no coordinates, scope once, source once at the end, no
disclaimer close. It also has no inch figure: the prompt line that offered one now says to leave it out if it
breaks the budget, and the reference omits it at 154 of 200.

So both types that still reach the writer now hand it a finished sentence, and the critic kills the result as
`weak_signal`: coastal 4 of 5 since #906 (the fifth died at fact-check), rain 3 of 3 since #923. Eight writer
texts since Bolivia on Dec 11, none pending, none posted.

Held without writer text:
- `coastal_observed_report`, `triage_cap` (`global_cap=1`): Baltimore at Dec 15 05:01Z and 10:06Z (64, 65
  against 60), both times behind the Peru cell.
- METAR pairs and gusts: nominated again after a day of none. One pair in each of the four runs, two gusts at
  04:58Z; all held before the writer (`awc_contrast_reader_context_unavailable`,
  `awc_gust_reader_context_unavailable`). Fifth day without a pair or gust text.
- `precipitation_extreme`, pre-writer automatic-policy hold: 6 rows a run, the same six Pearl River estuary
  names (75–76 against 70).
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 33, 33, 84, 89 rows a run, US mountain snow
  stations (Colorado, Utah, Nevada), 83–91 against 78.
- `fire`: 11, 13, 7, 3 FIRMS rows a run, same hold; the last run's three are New South Wales, Queensland and
  Western Australia (66–70 against 64). `fire_footprint`: one complex at 04:59Z, 63 against 72.
- `dust_event` ×16 and `air_quality_hazard` ×4, `editorial_forecast_excluded` (Dec 14 15:57Z).
- Anomaly: two rows held `bundle_capture_too_large` (76 and 74 against 74); two more at 72 under the gate.
- Earthquake M5.4, 59 against 70, once more.
- Cyclone: JTWC read four systems in three runs, none promoted.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** fourth cycle in a row with nothing to grade, and the first where the reason is visible
in one line: the writer wrote four times and each text was a supplied sentence that the critic then rejected.
The rain type's qualifier stack is gone because the sentence is no longer written by the model.

### Carry-overs (not re-graded)
- Bolivia — B- (Dec 11). ~108.5h (created Dec 11 02:35Z), reports "9 Dec UTC", six days back. Strict stale,
  3rd cycle. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, not reconciled, fifth
  cycle. #923 left it pending on purpose; bot TTL ~Dec 18 02:35Z.

### Patterns
1. **P_sat_rain: not seen, with text. Addressed by #923, 1st confirming cycle.** The Peru sentence has none
   of the stack (figure first, each qualifier once, no tildes, no restated scope). It is the code reference
   verbatim, so this confirms the reference, not the writer. Cell-only bundle; no named-place text yet (that
   branch reads "over one grid cell near {location}, {country}", which would print "near Macau, Macao").
2. **P_coastal_lead: confirmed in text, 3rd cycle. Archived.** Panama City leads with the difference, one
   amount, no gauge height, no "MLLW". 5/5 since #906. None posted: critic ×4, fact-check ×1.
3. **P_event_sat +1 (23 cycles), observational, weak, nothing posted.** The Peru cell `(-13.45, -70.55)` for
   13 Dec took the single writer slot in three consecutive runs over ~11 hours, produced the same sentence
   and drew the same verdict each time. Same retry shape as Brazil (Dec 6), The Battery (Dec 7) and Boston
   (Dec 12). Baltimore was capped behind it twice.
4. **P_close not counted.** No graded draft, 4th cycle. The Peru sentence ends on its attribution; no
   disclaimer close.
5. **P_metar_card (archived Dec 13):** pairs and gusts are nominated again but still held before the writer.
   Stays parked.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits in the two killed
   texts. No Wodehouse violation and no stranded mechanic: neither sentence has a second beat to strand. No
   A-grade mechanic to log.

### Followups
- Operator: the account has not posted since Dec 10 08:19Z (~127h). Every writer text since Dec 11 (8 of 8)
  was killed before pending, 7 at the critic on `weak_signal`. The texts are the fixed coastal sentence and
  the #923 rain reference returned unchanged.
- Operator: the Peru cell cost three writer and three critic calls for one outcome. A text the critic has
  already killed comes back on the next run unchanged.
- Operator: reconcile Bolivia. Check the timeline for the Dec 11 02:37Z text, then reject or mark posted.
- Operator: state gist is 8.28 MB (8.21 MB yesterday), "approaching gist inline cliff" on every write.
- Infra: gist API 403 (sessions bound to the repo). No staleness write; Bolivia should not be rejected
  before reconciliation in any case.
- Infra: `ROUTINE_BEACON` write 403 ("Access to this GitHub Actions path is not permitted through this proxy").
  The beacon is not updated by this run; a stale beacon does not mean the routine missed a cycle.

## 2026-12-14 — Daily corpus grading (0 fresh drafts; 3 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 14 07:45Z, `_state_rev` 3821,
`publication_control.enabled=true`). 3 pending, the same three as Dec 11, 12 and 13, all
`satellite_precipitation_report`, all score 81, all `approval_mode: manual`, none touched since Dec 11 02:37Z.
Not re-graded: Macau `draft_20261209_175346_79` (B-, ~117h), Tuen Mun `draft_20261210_200159_82` (B-, ~91h),
Bolivia `draft_20261211_023537_83` (B-, ~84.5h, still `publish_outcome: unknown`).

**Why there's nothing fresh:** three alert runs since the Dec 13 pull (Dec 14 01:09Z, 03:46Z, 06:22Z; none
between Dec 13 13:52Z and Dec 14 01:09Z). The writer ran twice, the first attempts since Dec 12 01:27Z, both
coastal, both killed before pending. Nothing drafted, nothing posted: the last post is still Shepherd Bay
(Dec 10 08:19Z), ~103h ago.

Killed pre-pending with text (not graded; logged as voice observations):
- Galveston `coastal_observed_report`, Dec 14 03:48Z, critic `weak_signal` (62 against 60): "Galveston, TX
  gauge (NOAA preliminary): about 2 ft above the predicted tide at 03:42 UTC, 14 Dec." Bundle: 0.903 m observed,
  0.36 m predicted, difference 0.543 m.
- Charleston `coastal_observed_report`, Dec 14 06:25Z, fact-check (62 against 60): "Charleston, SC gauge (NOAA
  preliminary): about 2 ft above the predicted tide at 06:18 UTC, 14 Dec." The checker returned `passed: true`
  with three claims; the local rule failed it on `uncovered material span 'NOAA'`. Same kill as The Battery ×2
  on Dec 7.

Same sentence as Boston on Dec 11–12 with the station and clock swapped. Difference lead, one amount, no gauge
height, no "MLLW". Four coastal texts since #906, four kills: critic ×3, fact-check ×1. The fixed sentence
contains "NOAA", and whether the checker lists it as a claim decides the fact-check outcome; the text can't
change that.

Held without writer text:
- `coastal_observed_report`, `triage_cap` (`global_cap=1`): Galveston and Panama City at 06:25Z, behind
  Charleston. Three Gulf and Atlantic gauges over the score line in one run, one writer slot.
- `satellite_precipitation_report`: no daily cell nominated in any of the three runs. The cap was not
  exercised; there was nothing behind it.
- `precipitation_extreme`, pre-writer automatic-policy hold: 6 rows a run, down from 12, all 7-day totals for
  12 Dec in the Pearl River estuary (Hong Kong, Hong Kong Island, Kowloon, Victoria, Tuen Mun, Macau; 75–76
  against 70). The 3-day rows are gone.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 33 rows in each of the last two runs, all cold, all
  US stations for 10–12 Dec, mostly Colorado SNOTEL sites (83–86 against 78).
- `fire`: one Brazil FIRMS row at 06:22Z (68 against 64). `fire_footprint` ran 01:09Z, three complexes, none
  promoted.
- `dust_event` ×5 and `air_quality_hazard` ×2, `editorial_forecast_excluded` (01:09Z).
- Anomaly: two Canadian warm anomalies (+8.3°C, +9.5°C) at 71 and 72 against 74. No `bundle_capture_too_large`
  row in the retained log.
- Earthquake M5.4, 59 against 70, twice.
- METAR pairs and gusts: no nominations. `awc_observed` reports one profile observed, none promoted, in every
  run. Fourth day without a pair or gust text.
- Cyclone: JTWC read four systems at 01:09Z, none promoted.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** third cycle in a row with nothing to grade. The writer came back for two coastal
attempts and produced the Boston sentence twice more; neither reached the queue. The queue is three B- rain
drafts describing 8 and 9 Dec, now 3.5 to 5 days old, untouched.

### Carry-overs (not re-graded)
- Macau — B- (Dec 10). ~117h (created Dec 9 17:53Z), reports "8 Dec UTC", six days back. Strict stale, 3rd
  cycle past the line. Bot TTL would clear it ~Dec 16 17:53Z.
- Tuen Mun — B- (Dec 11). ~91h (created Dec 10 20:01Z), reports "9 Dec UTC". Strict stale, 2nd cycle. Bot TTL
  ~Dec 17 20:01Z.
- Bolivia — B- (Dec 11). ~84.5h (created Dec 11 02:35Z), reports "9 Dec UTC". Strict stale, 2nd cycle.
  `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`. Not reconciled, fourth cycle.

### Patterns
1. **P_coastal_lead: confirmed in text, 2nd cycle.** Galveston and Charleston both lead with the tide
   difference. 4/4 since #906 (Boston ×2 Dec 11–12, then these). Still none on the timeline: all four were
   killed.
2. **P_sat_rain not seen, 3rd cycle. Kept active, against the 3-cycle rule.** No new satellite-rain text and
   today no cell was nominated at all. The rule would archive it. It stays because nothing changed about the
   failure: the fix has not shipped, the type has had no chance to write since Dec 11, and its three graded
   examples are the whole pending queue. Operator can overrule; the reasoning is under the proposal.
3. **P_event_sat not counted.** Galveston and Charleston are two gauges, not one event twice, and neither
   repeats a prior draft. Log side: the Pearl River wet spell is still two pending daily cells plus six 7-day
   rows a run. Last Dec 12.
4. **P_close not counted.** No graded draft. Last Dec 11.
5. **P_metar_card (archived Dec 13):** no pair or gust text. Stays parked.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits in the two killed texts.
   No Wodehouse violation and no stranded mechanic: the coastal sentence is a fixed report line with nothing in
   it to strand. No A-grade mechanic to log.

### Followups
- Operator: the account has not posted since Dec 10 08:19Z (~103h).
- Operator: reject or approve the three rain drafts from the dashboard. All three are past 48h and describe
  8–9 Dec.
- Operator: reconcile Bolivia first. Check the timeline for the Dec 11 02:37Z text.
- Operator: coastal has written four texts since #906 and posted none. Three died at the critic on
  `weak_signal` with a score two points over the gate; one died at fact-check on the word "NOAA" in the fixed
  sentence.
- Operator: state gist is 8.21 MB (8.13 MB yesterday) and warning "approaching gist inline cliff" on every
  write.
- Infra: gist API 403 (sessions bound to the repo), so the staleness reject was skipped again.
- Infra: `ROUTINE_BEACON` write 403 ("Access to this GitHub Actions path is not permitted through this proxy").
  The beacon is not updated by this run; a stale beacon does not mean the routine missed a cycle.

## 2026-12-13 — Daily corpus grading (0 fresh drafts; 3 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 13 13:55Z, `_state_rev` 3810,
`publication_control.enabled=true`). 3 pending, the same three as Dec 11 and Dec 12, all
`satellite_precipitation_report`, all score 81 against 72, all `approval_mode: manual`, none touched since
Dec 11 02:37Z. Not re-graded: Macau `draft_20261209_175346_79` (B-, ~93h), Tuen Mun `draft_20261210_200159_82`
(B-, ~67h), Bolivia `draft_20261211_023537_83` (B-, ~60.5h, still `publish_outcome: unknown`).

**Why there's nothing fresh:** five alert runs since the Dec 12 pull (Dec 12 19:30Z; Dec 13 00:32Z, 04:23Z,
08:31Z, 13:52Z). Zero writer attempts in all five. On Dec 12 the writer at least ran twice (Boston); since
then nothing has reached it. Nothing drafted, nothing killed, nothing posted: the last post is still Shepherd
Bay (Dec 10 08:19Z), ~79h ago. No writer text exists for this cycle, so there is nothing to quote or observe.

Held without writer text:
- `satellite_precipitation_report`, `triage_cap` (`pending_type_cap=3`): a Peru cell for 11 Dec (score 81,
  "satellite grid cell (-11.05, -74.85)"), once in each of the first four runs. Gone from the 13:52Z run; the
  preflight note there reads "0 potential; 13 held". The Madagascar cell capped four times on Dec 12 is gone
  too. Two score-81 rain cells have now aged out behind the three pending drafts without a writer attempt.
- `precipitation_extreme`, `type_has_no_automatic_arming_route`: 12 rows in every run, and all 12 are the
  Pearl River estuary: 3-day and 7-day totals for Hong Kong, Hong Kong Island, Kowloon, Victoria, New
  Territories, Tuen Mun and Macau (75–76 against 70). Tuen Mun and Macau are also the two pending daily cells.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 73, 32, 39, 26, 39 rows a run.
- `fire`, `type_has_no_automatic_arming_route`: 14, 0, 0, 1, 1 FIRMS rows (Queensland, 67–71 against 64).
  `fire_footprint` ran Dec 13 00:32Z: three complexes (24,839 / 27,142 / 41,280 ha), all 63 against 72.
- `anomaly`, `bundle_capture_too_large`: three rows at 08:31Z (Assiniboia Airport ×2, one at 80 against 74;
  Merritt). 7th cycle of this hold. Five more warm anomalies (+8.4 to +10.6°C) fell one or two points under
  the score gate.
- METAR pairs and gusts: no nominations at all. `awc_observed` reports one profile observed and none promoted
  in each run, and there is no `awc_*_reader_context_unavailable` row. The hold that stopped eleven
  nominations Dec 10–12 had nothing to stop.
- Coastal: no candidate. Boston did not recur.
- Cyclone: no Bertrand row. The RFC-822 hold was not exercised.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** nothing to grade and nothing to read. Second cycle in a row with no fresh draft and the
first since the Dec 10 release with no writer attempt at all. The whole queue is now past 48h: three B- rain
drafts describing 8 and 9 Dec, all manual, none approved or rejected. They are also the reason the only armed
type that still nominates can't draft: the cap is three and they are the three.

### Carry-overs (not re-graded)
- Macau — B- (Dec 10). ~93h (created Dec 9 17:53Z), reports "8 Dec UTC", five days back. Strict stale, 2nd
  cycle past the line. Bot TTL would clear it ~Dec 16 17:53Z.
- Tuen Mun — B- (Dec 11). ~67h (created Dec 10 20:01Z), reports "9 Dec UTC". Strict stale, 1st cycle past the
  line. Bot TTL ~Dec 17 20:01Z.
- Bolivia — B- (Dec 11). ~60.5h (created Dec 11 02:35Z), reports "9 Dec UTC". Strict stale, 1st cycle past
  the line. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`, "reconcile before another
  attempt". Not reconciled, third cycle.

### Patterns
1. **P_metar_card: 3rd unseen cycle, archived.** No pair or gust text since Dec 10. Dec 11–12 the nominations
   were held before the writer; today there were none. The card was never fixed. It is parked because the two
   types stopped drafting, and the archive note says so.
2. **P_sat_rain not seen, 2nd cycle.** No new satellite-rain text; the type is capped by its own three
   pending drafts. Last Dec 11. A third capped cycle would archive it on a technicality while its three
   graded examples sit in the queue; the plan notes it should stay open in that case.
3. **P_event_sat not counted.** No writer text, so no repeat in copy. The log-side overlap is larger than on
   Dec 12: the one Pearl River wet spell is two pending daily cells plus twelve multi-day rows a run. Recorded
   under the proposal, not added to its cycle count. Last Dec 12.
4. **P_close not counted.** No graded draft. Last Dec 11.
5. **P_coastal_lead:** no coastal candidate. Confirmed in text Dec 12 (2/2) stands; no second cycle yet.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No Wodehouse violation
   and no stranded mechanic, because no text. No A-grade mechanic to log.

### Followups
- Operator: the account has not posted since Dec 10 08:19Z (~79h) and the writer has not run since Dec 12
  01:27Z (~38h).
- Operator: reject or approve the three rain drafts from the dashboard. All three are past 48h and describe
  8–9 Dec. Until one clears, `pending_type_cap=3` blocks every new rain cell; Madagascar (10 Dec) and Peru
  (11 Dec) have already aged out behind them.
- Operator: reconcile Bolivia before doing anything else with it. Check the timeline for the Dec 11 02:37Z
  text.
- Operator: state gist is 8.13 MB and warning "approaching gist inline cliff" on every write.
- Infra: gist write 403 (sessions bound to the repo), so the staleness reject was skipped again.
- Infra: `ROUTINE_BEACON` write 403 ("Access to this GitHub Actions path is not permitted through this proxy").
  The beacon is not updated by this run; a stale beacon does not mean the routine missed a cycle.

## 2026-12-12 — Daily corpus grading (0 fresh drafts; 3 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 12 11:02Z, `_state_rev` 3794,
`publication_control.enabled=true`). 3 pending, the same three as Dec 11, all `satellite_precipitation_report`,
all score 81 against 72, all `approval_mode: manual`, none touched since Dec 11 02:37Z. Graded Dec 10 and
Dec 11 and not re-graded: Macau `draft_20261209_175346_79` (B-, ~69h), Tuen Mun `draft_20261210_200159_82`
(B-, ~43h), Bolivia `draft_20261211_023537_83` (B-, ~36.5h, still `publish_outcome: unknown`).

**Why there's nothing fresh:** four alert runs since the Dec 11 pull (Dec 11 15:48Z; Dec 12 01:27Z, 05:52Z,
10:59Z). Two writer attempts, both Boston `coastal_observed_report`, both passed fact-check and were killed by
the critic. Nothing drafted. Nothing posted: the last post is still Shepherd Bay (Dec 10 08:19Z), ~55h ago.
The three pending rain drafts are the type cap, so no satellite-rain candidate can reach the writer.

Killed before pending, with writer text (both `coastal_observed_report`, score 62 against 60, stage `critic`,
reason `weak_signal`):
- Dec 11 15:50Z: "Boston, MA gauge (NOAA preliminary): about 2 ft above the predicted tide at 15:42 UTC,
  11 Dec."
- Dec 12 01:28Z: "Boston, MA gauge (NOAA preliminary): about 2 ft above the predicted tide at 01:18 UTC,
  12 Dec."

Held without writer text:
- METAR pairs and gusts, `awc_contrast_reader_context_unavailable` in all four runs and
  `awc_gust_reader_context_unavailable` at 10:59Z. Five nominations, none reached the writer. Eleven in eight
  runs since the hold began.
- `satellite_precipitation_report`, `triage_cap` (`pending_type_cap=3`): a Madagascar cell for 10 Dec
  (score 81, "satellite grid cell (-17.05, 47.95)"), once in each of the four runs.
- `cyclone_rapid_intensification`, `evidence_contract`: Bertrand again (Dec 11 15:49Z, score 79 against 70),
  now 125 kt, up 45 kt in 24 hours from category 1. Same fault as the six holds before it: the advisory
  timestamp arrives as RFC-822 ("Fri, 11 Dec 26 15:48:02 +0000") and the contract wants ISO. 7th hold.
- `precipitation_extreme`, `type_has_no_automatic_arming_route`: 13 rows in every run. Macau's 7-day total
  (76) and Hong Kong's 3-day total are among them.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 78, 81, 84, 73 rows a run. One more on
  `bundle_capture_too_large` (Clayton Springs, 85 against 78).
- `fire`, `type_has_no_automatic_arming_route`: 5, 0, 1, 10 FIRMS rows; a Brazil row scored 81.
  `fire_footprint` ran Dec 12 01:27Z without the stale-data error, three complexes all under the score gate.
- Under the score gate: two warm anomalies (+8.6°C, +10.5°C), an M5.2 earthquake.
- The suppression log holds 100 rows and each run fills it, so the three earlier runs were read from gist
  history.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** the first coastal text since #906 has the new lead. Both Boston texts open on the
difference from the predicted tide, give one amount, and carry no gauge height and no "MLLW". That is the
P_coastal_lead fix working, 2/2. The critic killed both as a weak signal, and it has a point: half a metre
over the tide table with no cause attached is a reading, not a story. So the fix is confirmed in text and
unconfirmed on the timeline. Meanwhile the account has not posted in 55 hours and the queue is three B-
rain drafts that nobody has approved or rejected.

### Observed (not graded)
**Boston, MA ×2 (killed)** — 94 characters before the link, the shortest coastal text on record here; the
Battery and Baltimore texts ran past 150.
- Lead: the difference, first and alone. The 10/10 datum leads before #906 are 0/2 after it.
- "about 2 ft": the bundle has `difference_m` 0.505 and 0.523 and `difference_ft_rounded` 2. 0.505 m is
  1.66 ft and 0.523 m is 1.72 ft, so "about 2 ft" rounds up by roughly a sixth both times, and the exact
  metric figure was on hand. The prompt line allows either; the writer took the looser one twice. Approximation
  where exact is available. The whole-foot rounding is the bundle's.
- No metric at all. Every posted coastal text before this led metric. A US gauge in feet is defensible; no
  second unit is a change.
- "gauge (NOAA preliminary)": source and quality in one parenthesis, once. "NOAA" passed fact-check both
  times; that span killed 4 of 5 coastal texts Dec 2–7.
- The two texts are one sentence with the clock changed. Same gauge, ~9.5 hours apart, the difference moved
  from 0.505 to 0.523 m and the copy did not move at all. Event ids are dated, so each UTC day is a new event.
- Label opener, timestamp close, no verb. The METAR card's shape on a third source.

### Carry-overs (not re-graded)
- Macau — B- (Dec 10). ~69h (created Dec 9 17:53Z), reports "8 Dec UTC", a day now four days back. Strict
  stale, 1st cycle past the line. Bot TTL would clear it ~Dec 16 17:53Z.
- Tuen Mun — B- (Dec 11). ~43h (created Dec 10 20:01Z), reports "9 Dec UTC". Crosses 48h at Dec 12 20:01Z,
  five hours after this run. Not a strict candidate yet.
- Bolivia — B- (Dec 11). ~36.5h. `publish_outcome: unknown` from the Dec 11 02:37Z send, no `tweet_id`,
  "reconcile before another attempt". Not reconciled. `twitter_metrics` ran clean at Dec 12 01:27Z (10 samples
  stored), so the 403 logged beside the failed send did not persist.

### Patterns
1. **P_coastal_lead: fix confirmed in text, 1st cycle (2/2).** Difference lead, one amount, no gauge height,
   no "MLLW". Both killed at the critic, so nothing on the timeline yet. Residue, logged and not a proposal:
   "about 2 ft" for 1.66 and 1.72 ft.
2. **P_event_sat +1 (22 cycles, observational, weak).** Boston took the single writer slot twice in ~9.5 hours
   and produced the same sentence twice. Macau is pending as a daily cell and logged as a 7-day
   `precipitation_extreme` row in every run. The Madagascar cell was nominated and capped four times. Nothing
   posted, so no repeat in copy.
3. **P_sat_rain not seen.** No new satellite-rain text; the type is capped by its own three pending drafts.
   Last Dec 11. 1st cycle unseen, no opportunity.
4. **P_metar_card not seen, 2nd cycle.** Held before the writer in all four runs. Last text Dec 10.
5. **P_close not counted.** No graded draft. Last Dec 11.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No stranded mechanic.
   No A-grade mechanic to log.

### Followups
- Operator: nothing has posted since Dec 10 08:19Z. The four types that were posting are each stopped for a
  different reason: pairs and gusts held before the writer, rain capped behind three manual drafts, coastal
  killed at the critic.
- Operator: reject Macau from the dashboard unless it is going out as written. It is 69h old and describes
  8 Dec. Tuen Mun crosses 48h at 20:01Z today, Bolivia at Dec 13 02:35Z.
- Operator: reconcile Bolivia. Check the timeline for the Dec 11 02:37Z text. The metrics call works again,
  so X read access is fine.
- Operator: `pending_type_cap=3` has blocked the Madagascar cell four runs running. Clearing Macau reopens
  the slot.
- Operator: Bertrand is a category 4 that gained 45 kt in a day and has been held seven times on a timestamp
  format. The storm will not wait for the parser.
- Operator: coastal clears the 60 threshold at 62 and then dies at the critic on `weak_signal`, twice on one
  gauge. If a 0.5 m difference is not worth a post, the score floor is the cheaper place to say so than a
  writer call and a critic call per run.
- Operator: confirm the airport hold is meant to be total (second ask). If it is, P_metar_card can be parked.
- Operator: `absolute_extreme` (73–84 rows a run) and `precipitation_extreme` (13 a run) still have no arming
  route, and they fill the 100-row log on every run.
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: gist API 403 ("sessions are bound to their configured repositories"); staleness write skipped for
  Macau. State gist 8.06 MB at HEAD and touched 8.09 MB at Dec 12 01:28Z, the highest logged, with the size
  warning on every run. `EARTHDATA_TOKEN` expires Dec 29. `ROUTINE_BEACON` write blocked again (403 on the
  Actions variables path), 6th cycle.

---

## 2026-12-11 — Daily corpus grading (2 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 11 08:10Z, `_state_rev` 3780,
`publication_control.enabled=true`). 3 pending, all `satellite_precipitation_report`, all score 81 against 72,
all `approval_mode: manual`. 2 fresh: Tuen Mun `draft_20261210_200159_82` (created Dec 10 20:01Z, ~19h) and
Bolivia `draft_20261211_023537_83` (created Dec 11 02:35Z, ~12.5h). 1 carry-over, graded Dec 10 and not
re-graded: Macau `draft_20261209_175346_79` (B-, ~45h). Yakutsk/Newman is gone: rejected by the bot's
`staleness_ttl_7d` at Dec 10 20:01Z.

**Why these stayed in pending:**
- Tuen Mun: `automatic_text_over_200_scalars`, same hold as Macau. 205 scalars with the link.
- Bolivia: 174 scalars, under the line, so auto-approve armed and the send ran at Dec 11 02:37Z. The send
  failed. `publish_outcome: unknown`, no `tweet_id`, `post_error: "Publication outcome unknown; reconcile before
  another attempt"`, and the draft dropped back to manual. The same alerts run logged `twitter_metrics` failed
  with `403 Forbidden`. It was the first send since Shepherd Bay (Dec 10 08:19Z), and the first under a new
  editorial-policy hash (`execution_sha256` `b37ba050…` on Tuen Mun, `d429f164…` on Bolivia); main took #906,
  #908 and #909 between Dec 10 19:51Z and Dec 11 02:06Z, and they touch `src/posting/`. Nothing has posted
  since.

Four alert runs since the Dec 10 pull (Dec 10 19:57Z; Dec 11 02:33Z, 05:51Z, 08:02Z). Two writer attempts,
both `gpm_imerg`, two drafts, both pending. Nothing auto-posted. Nothing killed with writer text.

Held without writer text:
- METAR pairs and gusts, new reasons: `awc_format_spacing` (Dec 10 19:57Z), then
  `awc_contrast_reader_context_unavailable` in all three Dec 11 runs and `awc_gust_reader_context_unavailable`
  at 05:51Z. Six nominations, none reached the writer. This is the release note "Hold bare airport temperature
  comparisons and single gust readings before routine and automatic-only drafting" taking effect.
- `satellite_precipitation_report`, `triage_cap` (`pending_type_cap=3`): a second Hong Kong cell for 9 Dec
  (`...pl0224...`, score 81), twice in the 08:02Z run. The three pending rain drafts are the cap.
- `precipitation_extreme`, `type_has_no_automatic_arming_route`: 8 rows in the 08:02Z run, Hong Kong's 3-day
  total among them (75 against 70).
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 83 rows in the 08:02Z run, 2 more on
  `bundle_retention`.
- `fire`, `type_has_no_automatic_arming_route`: 4 FIRMS rows (Queensland, 74 against 64).
- Coastal: 12 stations read each run, none promoted. 4 withheld at 08:02Z.
- The suppression log holds 100 rows and the 08:02Z run filled it (08:04Z–08:08Z), so the three earlier runs
  are read from run history only.

**Grade distribution (2 fresh):** 0 A / 2 B (B-, B-) / 0 C / 0 D-F. **A-rate: 0% (0/2).** Gap from bar: 50 pp.

**Headline finding:** the Macau sentence came back with the nouns changed. Tuen Mun is the same sentence,
down to both tildes and "one grid cell, not a city-wide total". Two named-place rain texts,
one skeleton. Bolivia is the other bundle shape, a bare grid cell with no place name, and it reads differently:
scope once, in a parenthesis, no disclaimer close, about 30 characters shorter. It is the shorter one that got
through the 200-scalar hold and was sent without review, which is the side effect the Dec 10 plan note
predicted. The send is the part that broke.

### B-range

**[2] Tuen Mun, Hong Kong — satellite_precipitation_report — score 81 — B-**
> Near Tuen Mun, Hong Kong: NASA IMERG satellite estimates ~176 mm (~6.9 in) of water-equivalent precipitation
> in 24 hours on 9 Dec UTC — one grid cell, not a city-wide total.

- Violation: in the data. 176 mm in a day in Hong Kong's dry season. The sentence gives no scale for it and
  the bundle has none to give ("One completed day; no historical comparator").
- Benign: yes. Footnote register again.
- Setup → punchline: setup only. Disclaimer close, identical to Macau's.
- Mechanic: none. Data delivery with caveats.
- Wodehouse: the same faults as Macau, all of them. Tilde on each unit on top of "estimates". Scope said twice,
  the second time as the close. Product name in the sentence.
- Against Macau: one change, "in the 24 hours of 8 Dec UTC" is now "in 24 hours on 9 Dec UTC", the wording
  0.9.109.199 prescribes. One word shorter and reads better. "Tuen Mun, Hong Kong" is a real
  place-and-territory pair, so the "Macau, Macao" echo is not here. 175.8 → 176 and 6.9 in (6.92) are right.
- Why B-: same reasons as Dec 10. Nothing wrong, nothing said about the number, and the hedges outnumber the
  facts.

**[3] Bolivia — satellite_precipitation_report — score 81 — B-**
> Bolivia (one IMERG grid cell, ~17°S/65°W): NASA satellite estimates ~159 mm (~6.3 in) water-equivalent
> precipitation in 24 hours on 9 Dec UTC.

- Violation: in the data, weaker than the other two. 159 mm in a day in the Bolivian wet season, at a point
  the reader can't place.
- Benign: yes.
- Setup → punchline: setup only. No close; it ends on the date. Better than ending on a disclaimer.
- Mechanic: none.
- Wodehouse: three tildes now (coordinates, mm, inches). The opener makes the reader get through "one IMERG
  grid cell, ~17°S/65°W" before the number arrives. "IMERG" in the label and "NASA satellite" in the clause
  name the source twice.
- What it does right: scope stated once. Whole degrees with hemisphere letters and no signs, the form the
  Dec 6 texts got wrong (−17.25 → 17°S, −65.15 → 65°W, both correct). No restated scope. 143 characters
  before the link.
- Forced versus free: the bundle gives `map_region: Bolivia` and a coordinate pair and nothing else, so
  "Bolivia" plus coordinates is the only location available. The parenthesis-first order, the third tilde and
  the double source credit are the writer's.
- Why B- and not B: it is the cleaner sentence but the vaguer fact. "Bolivia" is a country the size of
  France and Spain together, and the coordinates don't help anyone who isn't going to look them up. Why not
  C+: nothing in it is wrong and it does not pad.

### Carry-over (not re-graded)
- Macau — B- (Dec 10). ~45h at this pull (created Dec 9 17:53Z), reports "8 Dec UTC". Crosses 48h at
  Dec 11 17:53Z, under three hours after this run. Not a strict candidate yet.

### Patterns
1. **P_sat_rain +1 (4 cycles; 3 graded texts, all B-).** Named-place skeleton 2/2 (Macau, Tuen Mun): label
   opener, "NASA IMERG satellite estimates", double tilde, "one grid cell, not a city-wide total". Cell-only
   skeleton 1/1 (Bolivia): scope in the opener, no close. Double tilde 3/3. Product name in copy 8/8 texts.
   The date phrase is fixed upstream ("in 24 hours on 9 Dec UTC", 2/2 since the change). First text under 200
   scalars, first auto-send attempt for the type.
2. **P_close +1 (graded).** Tuen Mun repeats the disclaimer close. Bolivia has no close (weak form).
3. **P_event_sat +1 (21 cycles).** Macau (8 Dec) and Tuen Mun (9 Dec) face each other across the Pearl River
   estuary and are pending together in one sentence shape. A second Hong Kong cell for 9 Dec is capped behind
   them and Hong Kong's 3-day total sits in `precipitation_extreme`. The whole pending queue is one type, and
   two of its three texts are one region on consecutive days. Distinct event ids, so dedupe doesn't see it.
4. **P_metar_card not seen, and now can't be.** Pairs and gusts are held before the writer
   (`awc_*_reader_context_unavailable`). Last text Dec 10. 1st cycle unseen.
5. **P_coastal_lead: fix is in main.** #906 (merged Dec 10 19:51Z) rewrites the coastal writer line: lead with
   the difference from the predicted tide, one amount, no gauge height, no "MLLW". No coastal text since, so
   unconfirmed. 3rd cycle without a coastal candidate.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No stranded mechanic.
   No A-grade mechanic to log.

### Followups
- Operator: reconcile Bolivia. Check the timeline for the 02:37Z text, then check X API access; the metrics
  call got a 403 about a minute before the send failed. This is the second `publish_outcome: unknown` on record
  here after Charleston (Nov 26, never reconciled).
- Operator: Macau crosses 48h at 17:53Z today. Reject it from the dashboard unless it is going out as written.
  Tuen Mun crosses Dec 12 20:01Z.
- Operator: with three rain drafts pending and manual, `pending_type_cap=3` now blocks every further
  satellite-rain candidate. Clearing Macau reopens the slot.
- Operator: confirm the airport hold is meant to be total. Six pair/gust nominations in four runs, zero
  writer attempts. If it is, P_metar_card can be parked.
- Operator: P_sat_rain is ready and is now the only type producing text. The shorter rewrite takes named-place
  texts under the 200-scalar hold, so decide first whether the type should post unreviewed.
- Operator: `absolute_extreme` still has no arming route (83 rows in one run) and fills the 100-row log.
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: no staleness write attempted (0 strict candidates). State gist 7.97 MB at HEAD, touched 8.01 MB at
  Dec 11 08:09Z, the highest logged, with the size warning on every run. `EARTHDATA_TOKEN` expires Dec 29.
  `ROUTINE_BEACON` write blocked again (403 on the Actions variables path), 5th cycle.

---

## 2026-12-10 — Daily corpus grading (1 fresh draft; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 10 08:52Z, `_state_rev` 3767,
`publication_control.enabled=true`). 2 pending. 1 fresh: Macau `satellite_precipitation_report`
`draft_20261209_175346_79` (created Dec 9 17:53Z, ~21h, score 81 against 72). 1 carry-over, graded Dec 3 and
not re-graded: Yakutsk/Newman `draft_20261203_150516_73` (B, ~168h).

**Why this one stayed in pending:** the type is `armed_auto` with a 1-minute delay, but the draft carries
`automatic_text_hold: automatic_text_over_200_scalars` and `approval_mode: manual`. Text plus link is 203
scalars. It is three characters over the line and waits for a person.

Four alert runs since the Dec 9 pull (Dec 9 17:51Z; Dec 10 02:59Z, 08:15Z, 08:49Z). Three writer attempts,
three drafts: Macau held, two auto-posted within ~90s. The 08:49Z run promoted nothing.

Auto-posted (not graded):
- Yakutsk/Learmonth `observed_metar_contrast` (Dec 10 03:03Z, score 80 against 72): "Yakutsk Arpt, Russia:
  −43°C; Learmonth Arpt, Australia: 37°C—an 80°C airport gap at 02:30 UTC, 10 Dec."
- Shepherd Bay `observed_metar_gust` (Dec 10 08:19Z, score 81 against 72): "Shepherd Bay airport, Canada: an
  85 mph (137 km/h) gust reported at 08:04 UTC, 10 Dec."

Nothing killed with writer text.

Held without writer text:
- `precipitation_extreme`, `type_has_no_automatic_arming_route`: Macau again, as a 3-day total
  (`gpm_precip_3d_...2026-12-08`, score 75 against 70), in four runs. Same cell, same rain, second type.
- `triage_cap` (`global_cap=1`), both behind Macau at 17:51Z: Kayes/Yakutsk pair (80), Shepherd Bay gust (81).
  Shepherd Bay then took the 08:15Z slot and posted.
- `cyclone_land_threat`, `editorial_forecast_excluded`: Kaani, North Indian Ocean (70 against 70), two runs.
  Forecast row, out of scope by design.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 87, 94, 95 and 95 rows in the four runs, scores
  83–88. Utah and Colorado SNOTEL sites for the most part (Seeley Creek, Red Pine Ridge, Schofield Pass).
- Warm anomaly over the 74 threshold, `bundle_retention` (`bundle_capture_too_large`): Natchitoches #2 (75).
  Fifth cycle. Four more sat one to three points under the gate.
- `record`: Eden (74 against 72) held `autoship_source_stale`, third cycle for that reason.
- `automatic_policy`: 10 FIRMS fire rows. `fire_footprint` source failed in all four runs.
- No sea-ice, coastal or observed-cyclone candidate in the log. The log keeps 100 rows and `absolute_extreme`
  alone nearly fills it, so earlier runs were read from gist history.

**Grade distribution (1 fresh):** 0 A / 1 B (B-) / 0 C / 0 D-F. **A-rate: 0% (0/1).** Gap from bar: 50 pp. n=1.

**Headline finding:** the first satellite-rain text to reach pending, after five killed ones, and the first
with a place name instead of a coordinate pair. The number is large and the sentence spends itself qualifying
it. One figure carries six hedges: "Near", "estimates", "~", "~", "water-equivalent", "one grid cell, not a
city-wide total". The reader finishes knowing exactly what the number isn't. Nothing says what 263 mm in a day
is for Macau in December, and the bundle has no comparator to say it with ("One completed day; no historical
comparator").

### B-range

**[2] Macau, Macao — satellite_precipitation_report — score 81 — B-**
> Near Macau, Macao: NASA IMERG satellite estimates ~263 mm (~10.4 in) of water-equivalent precipitation in the
> 24 hours of 8 Dec UTC — one grid cell, not a city-wide total.

- Violation: present in the data, not in the sentence. 263 mm in 24 hours is a serious day of rain anywhere.
  The text gives no scale for it.
- Benign: yes, to a fault. The register is a footnote.
- Setup → punchline: setup only. The close is a disclaimer, the same subtype as Charleston's "preliminary NOAA
  reading" (Nov 26) and The Battery's "(preliminary, NOAA)" (Nov 28).
- Mechanic: none. Data delivery with caveats.
- Wodehouse: not trying to be funny, which is right. It is trying to be safe, and it shows. Two tildes on one
  measurement, on top of "estimates". "one grid cell, not a city-wide total" says the scope twice; the second
  half is restate-padding. "Macau, Macao" is the bundle's `location` and `country` fields printed side by
  side.
- Forced versus free: the writer's own reasoning lists the required qualifiers as "estimate, satellite,
  water-equivalent, one grid cell, UTC date". Those five stay. The second tilde, the restated scope, the
  product name in the sentence and the label opener are the writer's.
- What moved since Dec 6: the coordinates are gone. The bundle now names a place, so the mis-signed
  "-5.05°N, -56.85°W" class can't recur on a text like this one. "(~10.4 in)" is right (10.35).
- Why B- and not C+: the place is named, the figure is exact to the bundle (262.99 → 263), the date is a
  completed day and nothing in it is wrong. Why not B: the METAR card earns its B by being short. This is the
  same card at twice the length.

### Observed (not graded)
**Yakutsk/Learmonth (posted)** — the card: colon labels, "Arpt" ×2, unspaced em dash (every pair text since Nov 30),
"airport gap", timestamp close. 80°C, the widest posted (was 77°C, Sarh/Mirny). First pair through fact-check
since the three `invalid_claim_span` kills of Dec 8–9, so that fault is intermittent too. Yakutsk is back as
the cold half after two Mirny posts; Russian Far East cold half 10/10 posted pairs. Learmonth was the warm half
of the killed Mirny/Learmonth text ~25h earlier.

**Shepherd Bay (posted)** — label opener, no close: 10/10 gust posts. **Leads with mph**, on a Canadian
station: "an 85 mph (137 km/h) gust". The nine before it led with km/h (the first, Ushuaia, with knots). 137
km/h is the strongest of the ten by a wide margin (94, 96, 94, 94, 98, 93, 98, 104, 94, 137), and it got the
same sentence as the 93. Third time this station was a candidate in 31 hours: held on
`awc_gust_bundle_changed` (Dec 9 01:51Z), capped behind Macau (17:51Z), posted (Dec 10 08:19Z).

### Carry-over (not re-graded)
- Yakutsk/Newman — B (Dec 3). ~168h (created Dec 3 15:05Z), strict stale, 6th cycle past the line. Still
  pending at gist HEAD 08:52Z. Bot TTL was due ~15:05Z today, about when this pull ran.

### Patterns
1. **P_sat_rain +1 (3 cycles; first graded, first to reach pending).** Coordinates gone, fixed upstream by the
   place name. Product name still in the sentence (6/6 texts). "water-equivalent precipitation" 4/4 since
   Brazil. New on this text: double tilde, restated scope as the close, `location, country` label. The
   qualifier load is also what put it over 200 scalars.
2. **P_close +1 (graded; disclaimer subtype).** Third type to close on a caveat after the two coastal drafts.
3. **P_event_sat +1 (20 cycles, weak).** Macau is in the log under two types for one rain event (the pending
   1-day report and a 3-day `precipitation_extreme` row in four runs). Shepherd Bay was a candidate three
   times before posting. Neither is a repeat on the timeline.
4. **P_metar_card +1 (18 cycles, observational).** One pair post and one gust post on the card. The gust lead
   unit, logged as fixed upstream on Nov 28, came back as mph once.
5. **P_coastal_lead not seen.** No coastal candidate. Last Dec 8. 2nd cycle unseen and the first graded one;
   no opportunity.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No stranded mechanic.
   No A-grade mechanic to log.

### Followups
- Operator: Macau is pending and manual. It is ~21h old and reports "8 Dec UTC"; it crosses 48h at Dec 11
  17:53Z. Approve or reject from the dashboard. If approved as written it posts the six-hedge version.
- Operator: the Shepherd Bay post leads with mph on a Canadian station. One instance after nine km/h leads.
  Logging only; the lead unit is set upstream of the prompt.
- Operator: the pair type passed fact-check again (Yakutsk/Learmonth). The `\u0000`/`\u0087` span fault of
  Dec 8–9 is intermittent, 3 kills then 1 pass. Still checker-side.
- Operator: Yakutsk/Newman, if the TTL has not taken it, reject from the dashboard. Seventh ask.
- Operator: `absolute_extreme` still has no arming route (95 rows a run, 83–88) and now crowds every other
  suppression out of the 100-row log within one run.
- Operator: `bundle_capture_too_large` (5th cycle), `autoship_source_stale` (3rd), `fire_footprint` failing
  every run since Dec 9.
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: gist API 403 ("sessions are bound to their configured repositories"); staleness write skipped. State
  gist touched 7.85 MB at Dec 10 08:18Z, the highest logged, with the size warning on every run.
  `ROUTINE_BEACON` write blocked again (403 on the Actions variables path), 4th cycle.

---

## 2026-12-09 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 9 13:03Z, `_state_rev` 3750,
`publication_control.enabled=true`). 1 pending, graded Dec 3 and not re-graded: Yakutsk/Newman
`draft_20261203_150516_73` (B, ~144h, still `not_sent` after `awc_http_502`, `approval_mode: manual`).

**Why there's nothing fresh:** four alert runs since the Dec 8 pull (Dec 8 17:10Z, 23:32Z; Dec 9 01:49Z,
12:58Z), one writer attempt each. One draft was created and auto-posted within ~90s. The other three were
METAR pair texts and all three were killed at fact-check.

Auto-posted (not graded):
- Narssarssuaq `observed_metar_gust` (Dec 8 23:36Z, score 81 against 72): "Narssarssuaq airport, Greenland: a
  94 km/h (59 mph) gust reported at 23:20 UTC, 8 Dec."

Killed before pending, with writer text (all `observed_metar_contrast`, score 80 against 72, stage
`fact_check`, reason `invalid_claim_span`):
- Dec 8 17:12Z: "Teresina Arpt, Brazil: 38°C; Mirny Arpt, Russia: −40°C—a 78°C airport gap at 17:00 UTC, 8 Dec."
- Dec 9 01:51Z: "Mirny Arpt, Russia: −41°C; Learmonth Arpt, Australia: 38°C—a 79°C airport gap at 01:30 UTC,
  9 Dec."
- Dec 9 13:01Z: "Kayes Arpt, Mali: 35°C; Mirny Arpt, Russia: −40°C—a 75°C airport gap at 12:30 UTC, 9 Dec."

The checker returned `"passed": true` with an empty `failures` list on all three. What killed them is the
checker's own quoting: its extracted spans came back with control characters in them, so they are no longer
exact substrings of the tweet. Teresina: `38\u0000\u0000\u0000°C`. Kayes: `35\u0000\u0000\u0000\u0000°C`.
Learmonth: `\u0087` in place of every "°" (`−41\u0087C`, `38\u0087C`, `79\u0087C`). The "uncovered material
span" reasons ('38', 'Teresina Arpt', 'C' and so on) follow from the same corrupted span. Nothing in the
writer text is at fault, and the last pair to pass this checker (Sarh/Mirny, Dec 6) has the same shape.

Held without writer text:
- METAR gusts, `evidence_contract`, `awc_observation_unqualified (raw_signal_dump): awc_gust_bundle_changed`,
  a reason not logged here before: Edmonton Intl and Port Menier (Dec 8 17:12Z), Shepherd Bay and Natashquan
  (Dec 9 01:51Z). All score 81 against 72, all Canadian.
- METAR pair, `triage_cap` (`global_cap=1`): San Luis/Ulan-Ude (score 80), behind Narssarssuaq.
- Warm anomalies at or over the 74 threshold, `bundle_retention` (`bundle_capture_too_large`), 9 rows:
  Asheville, W Memphis, Monroe ×2, Palestine ×2, Versailles, Bowling Green, Crossville. Five more sat two
  points under the gate (+9.0 to +9.7°C). Fourth cycle.
- `monthly_record`: Lafayette (80 against 76) held `autoship_source_stale`, second cycle for that reason.
  Two `record` rows under the score gate (65, 68 against 72).
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 27, 27, 25, then 59 rows in the Dec 9 12:59Z run,
  scores 83–88. Mostly Colorado and Utah pass and basin stations.
- `dust_event` (27) and `air_quality_hazard` (7), `editorial_forecast_excluded`, first time logged here, all in
  the Dec 9 13:01Z run: Sahel, Gulf and Nigerian cities; Riyadh scored 86 and 78. Forecast rows, out of scope
  by design.
- `automatic_policy`: 31 FIRMS fire rows. `fire_footprint` source failed in both Dec 9 runs ("stale data: no
  eligible current incident report").
- No sea-ice, cyclone, coastal or satellite-rain candidate in the suppression log. The log keeps 100 rows and
  the 12:59Z run filled it, so earlier runs were read from gist history.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** the pair type went 0 for 3 in twenty hours and none of the three kills is about the
sentence. The fact-checker approved each text and then failed its own substring test because its quoted spans
carried NULs or a stray `\u0087`. One gust posted. So the timeline got one airport gust from Greenland, and a
79°C gap, the widest pair text on record here, did not ship.

### Observed (not graded)
**Narssarssuaq (posted)** — label opener, km/h lead, no close: 9/9 gust posts. The nine read 94, 96, 94, 94,
98, 93, 98, 104, 94. Lowercase "airport". Wodehouse-clean. A field card.

**Teresina/Mirny, Mirny/Learmonth, Kayes/Mirny (killed)** — the card three more times: colon labels, "Arpt"
×2, unspaced em dash, "airport gap", timestamp close. Gaps 78, 79, 75°C. Mirny is the cold half in all three
and the −40/−41°C reading barely moves, so the three texts differ by the warm station and five characters.
Station order follows something other than temperature: Mirny leads once and trails twice. Teresina is back
for a fourth time (posted with Yakutsk Nov 21, Nov 26, Nov 30).

### Carry-over (not re-graded)
- Yakutsk/Newman — B (Dec 3). ~144h (created Dec 3 15:05Z), strict stale, 5th cycle past the line. Its "14:30
  UTC, 3 Dec" reading is six days old. Bot TTL clears it ~Dec 10 15:05Z, before the next cycle here.

### Patterns
1. **P_metar_card +1 (17 cycles, observational).** One posted gust and three killed pair texts, all the label
   card. Pair card unchanged since Nov 21: "Arpt" ×2 and the unspaced dash on every text.
2. **P_event_sat +1 (19 cycles, observational, weak).** Mirny took the pair writer slot three runs in a row
   (17:10Z, 01:49Z, 12:58Z). Had the checker passed them, the feed would hold three Mirny pairs in 20 hours.
   Nothing posted, so no repeat in copy.
3. **P_coastal_lead not seen.** No coastal candidate in the log. Last Dec 8. 1st cycle unseen, no opportunity.
4. **P_sat_rain not seen.** No satellite-rain candidate. Last Dec 6. 3rd cycle unseen, no opportunity; none of
   the three was a graded cycle, so not archived.
5. **P_close not counted.** No graded draft. Last Dec 3.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- Operator: `observed_metar_contrast` is 0/3 through fact-check since Dec 8 17:12Z. The checker's extracted
  claim spans contain `\u0000` runs or `\u0087` where the tweet has "°", and `invalid_claim_span` fires on a
  response that says `passed: true`. Raw responses are in the suppression `model_diagnostics`. Checker-side,
  outside this routine; logging only. Until it is fixed the pair type will not post.
- Operator: four gust candidates held on `awc_gust_bundle_changed` in two runs (new reason). Narssarssuaq got
  through in between, so it is not a blanket block.
- Operator: reject the Yakutsk/Newman draft from the dashboard, or let TTL take it ~Dec 10 15:05Z. Sixth ask.
- Operator: `bundle_capture_too_large` held all 9 anomaly rows that cleared the score gate (4th cycle).
- Operator: `absolute_extreme` still has no arming route (59 rows in one run, 83–88).
- Operator: `fire_footprint` failed in both Dec 9 runs on stale incident data.
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: gist API 403 ("Gist writes are not permitted through this proxy"); staleness write skipped. State
  gist 7.70 MB at Dec 9 13:03Z after touching 7.74 MB at 01:51Z, with the size warning on every run.
  `ROUTINE_BEACON` write blocked again (403 on the Actions variables path), 3rd cycle.

---

## 2026-12-08 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 8 10:54Z, `_state_rev` 3735,
`publication_control.enabled=true`). 1 pending, graded Dec 3 and not re-graded: Yakutsk/Newman
`draft_20261203_150516_73` (B, ~120h, still `not_sent` after `awc_http_502`, `approval_mode: manual`).

**Why there's nothing fresh:** three drafts were created since the Dec 7 pull and all three auto-posted
within ~90s, so none sat in pending. Four alert runs (Dec 7 16:14Z, 21:47Z; Dec 8 01:58Z, 10:50Z), one writer
attempt each: three posted, one killed.

Auto-posted (not graded):
- Baltimore, MD `coastal_observed_report` (Dec 7 16:18Z, score 64 against 60): "Baltimore, MD gauge (NOAA
  preliminary): 0.59 m above MLLW at 16:06 UTC, 7 Dec — 0.64 m (2 ft) above the predicted tide."
- Vestmannaeyjar `observed_metar_gust` (Dec 7 21:51Z, 81 against 72): "Vestmannaeyjar airport, Iceland: a
  98 km/h (61 mph) gust reported at 21:10 UTC, 7 Dec."
- Iqaluit `observed_metar_gust` (Dec 8 02:02Z, 81 against 72): "Iqaluit airport, Canada: a 104 km/h (64 mph)
  gust reported at 01:00 UTC, 8 Dec."

Killed before pending, with writer text:
- Lethbridge `observed_metar_gust` (Dec 8 10:53Z, 81 against 72), local precheck `awc_gust_scope_missing`:
  "Lethbridge County Airport, Canada: a 94 km/h (59 mph) gust reported at 10:05 UTC, 8 Dec." Same frame as
  the two that posted. The visible difference is the label: the bundle says "Lethbridge Cnty Arpt" and the
  writer expanded it.

Held without writer text:
- **Arctic sea-ice record, `evidence_contract`, score 86 against 60, third hold.** New event,
  `sea_ice_record_arctic_2026-12-06`: extent 10.197 million km², `record_type: lowest`, previous 10.423
  (2025). Same `missing_provenance (raw_signal_dump)`, same null `source_leg` (Dec 7 21:48Z). The Dec 5 bundle
  gave the previous low as 10.415 (2016); this one says 10.423 (2025). Both can be true for different calendar
  days, but nothing in the bundle says which comparison it is.
- **Cyclone Bertrand is back, now category 4.** `jtwc_tier_05s_011_cat4` (3 → 4, 120 kt, advisory 011, score
  75 against 68), held at `evidence_contract` on the same RFC-822 timestamp ("Mon, 07 Dec 26 21:48:02 +0000").
  Sixth hold on this storm; it has gone from first advisory to category 4 without a sentence.
- METAR pairs, `triage_cap` (`global_cap=1`), one per run, all score 80: Keetmanshoop/Yakutsk (behind
  Baltimore), Penrhyn/Yakutsk (behind Vestmannaeyjar), Mirny/Mount Isa (behind Iqaluit), Mirny/Newman (behind
  Lethbridge, which was then killed, so that run's slot produced nothing). No pair text this cycle.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: 32 rows, scores 83–86. Mauna Loa and Burnside Lake
  again, plus 23 new station names in the Dec 8 10:52Z run alone (Wolf Creek Summit, Red Mountain Pass,
  Independence Pass, Lizard Head Pass and others).
- Warm anomalies at or over the 74 threshold, `bundle_retention` (`bundle_capture_too_large`), 13 rows: Ash
  Grove, Cole Camp ×2, Columbia, Washington ×3, Whitmore Lake, Waverly, and to the north Ear Falls ×2, Big
  Trout Lake, Norway House. A further 9 sat one to three points under the gate. Third cycle.
- `record`: Lumber Rvr Sp (74 against 72) held `autoship_source_stale`, a reason not logged here before. One
  more at 71 against 72.
- `automatic_policy`: 34 FIRMS fire rows. Score-gate: 2 fire_footprint (63/72).
- No satellite-rain candidate in the log.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** the timeline got a 2-ft tide residual in Baltimore and two airport gusts. The log for
the same 27 hours holds a record-low Arctic extent and a cyclone reaching category 4. Both are stopped on a
bundle field, not on anything about the writing. The voice has nothing elite to work with because the elite
signals are the ones that don't arrive.

Also a correction to Dec 7. That entry said the coastal type "does not get past the checker" with "NOAA" in
copy. Baltimore posted eight hours later with "NOAA preliminary" in the same position. So the uncovered-span
kill is intermittent, not structural: same frame, same word, 4 kills then 1 pass.

### Observed (not graded)
**Baltimore (posted)** — the frame again, 10/10 coastal texts: datum reading first, residual last. Here the
frame works against itself. The predicted tide was below datum (−0.056 m), so the residual is larger than the
reading: "0.59 m above MLLW ... 0.64 m above the predicted tide." A reader has to stop and reconcile two
numbers that look out of order, and the sentence gives them no help. Lead with the residual and the problem
goes away. Two-decimal gauge height this time (0.588 → "0.59"), after The Battery's "1.219 m" yesterday. "2 ft"
is right (2.11 ft).

**Vestmannaeyjar, Iqaluit (posted); Lethbridge (killed)** — label opener, km/h lead, no close: 8/8 gust posts.
Iqaluit's 104 km/h is the first over 100; the eight read 94, 96, 94, 94, 98, 93, 98, 104. Lowercase "airport"
on both posts. Lethbridge wrote "County Airport", capitalised and expanded from "Cnty Arpt", a fifth label
form. All Wodehouse-clean. All field cards.

### Carry-over (not re-graded)
- Yakutsk/Newman — B (Dec 3). ~120h (created Dec 3 15:05Z), strict stale, 4th cycle past the line. Its "14:30
  UTC, 3 Dec" reading is five days old. Bot TTL ~Dec 10. Mirny/Newman turned up as a fresh candidate this
  morning; Newman is live in the candidate pool again while its Dec 3 draft sits.

### Patterns
1. **P_coastal_lead +1 (7 cycles, observational).** Baltimore posted on the datum lead. 10/10. First instance
   where the residual exceeds the reading.
2. **P_metar_card +1 (16 cycles, observational).** Two gust posts and one killed gust text, all the label
   card. No pair text.
3. **P_event_sat +1 (18 cycles, observational, weak).** Baltimore is `coastal_report_8574680_2026-12-07`, the
   event capped behind The Battery at 07:56Z and retried at 16:14Z. Two Canadian airport gusts took the writer
   slot nine hours apart. Mirny and Yakutsk each sat in two of the four capped pairs.
4. **P_sat_rain not seen.** No satellite-rain candidate. Last Dec 6. 2nd cycle unseen, no opportunity.
5. **P_close not counted.** No graded draft. Last Dec 3.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- Operator: Arctic sea-ice record held a third time (`source_leg: null`), and Bertrand held a sixth time at
  category 4 (RFC-822 `issued_at`). Both are bundle fixes, outside this routine. Logging only. These are the
  two candidates in the log that the voice was built for.
- Operator: reject the Yakutsk/Newman draft from the dashboard. Fifth ask; ~120h old and the write path here
  is still 403. TTL should clear it ~Dec 10 regardless.
- Operator: the "NOAA" uncovered-span kill is intermittent (4 kills, then Baltimore passed with the same
  wording). Worth knowing before treating it as a prompt problem. P_coastal_lead's fix stands on the lead
  order alone.
- Operator: Lethbridge was killed on `awc_gust_scope_missing` with text that matches the posted gusts except
  for the expanded airport label. One instance; logging only.
- Operator: `bundle_capture_too_large` held all 13 anomaly rows that cleared the score gate (3rd cycle).
- Operator: `absolute_extreme` still has no arming route (32 rows, 83–86).
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: gist API 403 ("sessions are bound to their configured repositories"); staleness write skipped. State
  gist 7.68 MB at Dec 8 10:54Z, the highest logged, with the size warning on every run.
  `ROUTINE_BEACON` write blocked again (403 on the Actions variables path), 2nd cycle.

---

## 2026-12-07 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 7 07:58Z, `_state_rev` 3717,
`publication_control.enabled=true`). 1 pending, graded Dec 3 and not re-graded: Yakutsk/Newman
`draft_20261203_150516_73` (B, ~96h, still `not_sent` after `awc_http_502`, `approval_mode: manual`).

**Why there's nothing fresh:** nothing was drafted or posted since the Dec 6 pull. Five alert runs (Dec 6
19:25Z, 20:29Z, 22:45Z; Dec 7 03:48Z, 07:55Z). The first three made no writer attempt. The last two made one
each, both on The Battery, both killed at fact-check. No METAR pair reached triage: `awc_observed` shows
observed 1, promoted 0 on all five runs. Last post is still Sarh/Mirny (Dec 6 13:22Z), ~26h at this pull.

Killed before pending, with writer text. One event, `coastal_report_8518750_2026-12-07` (The Battery, NY,
`coastal_observed_report`, score 63 against 60), two texts in two runs:
- Dec 7 03:50Z, fact-check `incomplete_claim_extraction` (uncovered span "NOAA"; the checker's own verdict was
  `passed: true`, no failures): "The Battery, NY gauge (NOAA preliminary): 0.95 m above MLLW at 03:42 UTC,
  7 Dec — 0.62 m (2 ft) above the predicted tide."
- Dec 7 07:56Z, fact-check `BUNDLE_FACT` on "0.63 m" plus the same uncovered "NOAA": "The Battery, NY gauge
  (NOAA preliminary): 1.219 m above MLLW at 07:48 UTC, 7 Dec — 0.63 m (2 ft) above the predicted tide." The
  checker's reason: "The bundle states the difference is 0.629 m, which rounds to 0.63 m, but the tweet's
  presentation of the difference combined with the exact rounding requires precise arithmetic check". It
  agrees with the number and fails it.

Held without writer text:
- **Arctic sea-ice record, `evidence_contract`, score 89 against 60.** `sea_ice_record_arctic_2026-12-05`:
  extent 10.105 million km², `record_type: lowest`, scope `satellite_archive_lowest`, previous 10.415 (2016).
  Held in both Dec 7 runs (03:49Z, 07:56Z) on `missing_provenance (raw_signal_dump)`: "An event ID or place
  name is not a source or source-record identity". The bundle's `source_leg` is null. First sea-ice candidate
  in this corpus, and the highest score in the log.
- Baltimore, MD coastal (62), `triage_cap` (`global_cap=1`), Dec 7 07:56Z, behind The Battery.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: Mauna Loa (85, 86; four rows), Burnside Lake (83,
  twice).
- Warm anomalies at or over the 74 threshold, `bundle_retention` (`bundle_capture_too_large`), 12 rows across
  three runs: Stillwater ×2, Des Moines ×2, Necedah, Versailles, Bowling Green, and now Manitoba (Portage
  Southport 77, Carman ×2, Morden, Winnipeg The Forks). A further 21 anomalies sat one to four points under
  the gate. Two `record` candidates at 62 and 67 against 72. The warm spell logged Dec 6 has moved north of
  the border; still none of it reaches the writer.
- `automatic_policy`: 51 FIRMS fire rows. Score-gate: 2 fire_footprint (63/72).
- No cyclone and no satellite-rain candidate in the log. The Brazil cell is gone.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** the strongest signal of the cycle never got a sentence. An Arctic extent 0.31 million km²
under the previous low is the kind of elite signal the voice is built for (extreme data as the violation, calm
register as the punchline), and it stopped at a provenance field. Meanwhile the two writer slots that were
spent went to a 0.6 m tide residual in New York, written in the frame that has now been killed four times
running on the same word.

### Observed (not graded)
**The Battery (killed ×2)** — Baltimore's frame, both times: "gauge (NOAA preliminary): X m above MLLW at
HH:MM UTC, D Mon — Y m (Z ft) above the predicted tide." 9/9 coastal texts lead with the datum reading. The
second prints "1.219 m", the raw three-decimal `observed_m` (as Seattle did Dec 3: "1.906 m"); the first rounds
0.947 to "0.95 m". So gauge precision varies run to run on the same station four hours apart. Residuals are
two decimals both times (0.619 → "0.62", 0.629 → "0.63"), and "2 ft" is right for once (2.03, 2.06 ft). "NOAA"
is the uncovered span on both, as on LA (Dec 2) and Seattle (Dec 3): four coastal kills in a row carry it. The
last coastal text to post was Seattle on Nov 30.

**Arctic sea ice (held, no text)** — nothing to assess for voice. Logged because it is the first of its type
and outscored everything that did reach the writer by 26 points.

### Carry-over (not re-graded)
- Yakutsk/Newman — B (Dec 3). ~96h (created Dec 3 15:05Z), strict stale, 3rd cycle past the line. Its "14:30
  UTC, 3 Dec" reading is four days old. Bot TTL ~Dec 10.

### Patterns
1. **P_coastal_lead +1 (6 cycles, observational).** Two killed texts, both datum-lead, both with "MLLW" and
   "NOAA" in copy; one with a three-decimal gauge height. 9/9. Back after three cycles without a coastal text.
2. **P_metar_card not seen.** No pair or gust text this cycle. Last Dec 6. 1st cycle unseen; absence of
   opportunity (no pair promoted), not a fix.
3. **P_event_sat +1 (17 cycles, observational, weak).** The Battery retried on consecutive runs and killed
   both times, as the Brazil cell was on Dec 5–6. No station repeats in posted copy, because nothing posted.
4. **P_sat_rain not seen.** No satellite-rain candidate. Last Dec 6. 1st cycle unseen.
5. **P_close not counted.** No graded draft. Last Dec 3.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- Operator: the Arctic sea-ice record is held at `evidence_contract` because the bundle has no source identity
  (`source_leg: null`). That is a code/bundle fix, outside this routine. Logging only, but it is the one item
  here with a clock on it.
- Operator: reject the Yakutsk/Newman draft from the dashboard. Fourth ask; ~96h old and the write path here is
  still 403.
- Operator: every coastal text since Dec 2 has died on "NOAA" as an uncovered span (4/4). The P_coastal_lead
  fix moves the attribution out of the claim sentence; until something changes the type cannot post.
- Operator: `bundle_capture_too_large` held all 12 anomaly rows that cleared the score gate (2nd cycle).
- Operator: `absolute_extreme` still has no arming route (86, 85, 83 this cycle).
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: gist API 403 ("sessions are bound to their configured repositories"); staleness write skipped. State
  gist 7.58 MB at Dec 7 07:56Z, the highest logged, with the size warning on every run.
  `ROUTINE_BEACON` write blocked (403 on the Actions variables path).

---

## 2026-12-06 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 6 13:55Z, `_state_rev` 3700,
`publication_control.enabled=true`). 1 pending, graded Dec 3 and not re-graded: Yakutsk/Newman
`draft_20261203_150516_73` (B, ~72h, still `not_sent` after `awc_http_502`, `approval_mode: manual`).

**Why there's nothing fresh:** one draft since the Dec 5 pull, and it auto-posted inside ~90s. Five alert runs
(Dec 5 17:07Z, 20:28Z; Dec 6 01:38Z, 10:37Z, 13:18Z), one writer attempt each. The first four went to a
satellite rain cell and were killed; the fifth drafted the pair that posted.
Posted (ungraded):
- Sarh/Mirny `observed_metar_contrast`, Dec 6 13:22Z (tweet `2129567191486149031`, score 80): "Sarh Arpt, Chad:
  37°C; Mirny Arpt, Russia: −40°C—a 77°C airport gap at 13:00 UTC, 6 Dec." First post since Stanley (Dec 4
  17:31Z), ~44h.

Killed before pending, with writer text. One event, `rain_report_imerg_cell_1231_849_2026-12-04` (Brazil,
165.2 mm, `satellite_precipitation_report`, score 81), three texts in three runs:
- Dec 5 20:30Z, critic `weak_signal`: "Brazil: a NASA IMERG satellite estimate put water-equivalent
  precipitation at ~165 mm (6.5 in) in one grid cell near (-5.05, -56.85) over the 24 hours of 4 Dec UTC."
- Dec 6 01:40Z, fact-check `rainfall_point_scope_required` (local deterministic check): "Brazil (near 5°S,
  57°W): ~165 mm (6.5 in) water-equivalent precipitation estimated in one IMERG satellite grid cell over 24
  hours on 4 Dec (NASA IMERG Late)."
- Dec 6 10:40Z, fact-check `incomplete_claim_extraction` (uncovered span "NASA IMERG"): "Brazil (near -5.05°N,
  -56.85°W): NASA IMERG satellite estimate put water-equivalent precipitation at ~165 mm (6.5 in) in one grid
  cell on 4 Dec, a 24-hour estimate."
- The Dec 5 17:07Z run also shows one writer attempt killed at the critic. Its row has rolled out of the
  100-row suppression log (oldest row now Dec 5 20:29Z), so no text and no confirmed event.

Held without writer text:
- Three METAR pairs, `triage_cap` (`global_cap=1`), each behind the rain cell: Teresina/Mirny (Dec 5 20:29Z),
  Mirny/Alice Springs (Dec 6 01:40Z), Yakutsk/Newman (Dec 6 10:40Z). The last is the same pair as the pending
  Dec 3 draft, back as a new candidate while the old one sits in the queue.
- Two Peru rain cells (score 81), `triage_cap`, in each of three runs.
- `absolute_extreme`, `type_has_no_automatic_arming_route`: Brown Duck (88, Dec 6 01:39Z), Mauna Loa (85, twice).
- Warm anomalies at or over the 74 threshold, `bundle_retention` (`bundle_capture_too_large`): Ash Grove,
  Champaign, Shabbona, Cole Camp (10:38Z); Des Moines ×2, Necedah, Aberdeen (78), Washington ×2, Columbia
  (13:19Z). Sixteen rows across four runs by the funnel counts. This reason isn't in the earlier entries. A
  further ~20 anomalies sat one to four points under the gate (+8 to +10.7°C from normal), and two `record`
  candidates at 68 and 71 against 72. Place names and the +10°C departures read as a warm spell over the US
  Midwest; none of it reached the writer.
- `editorial_scope`: 20 forecast dust / air-quality rows (Dec 6 10:40Z). `automatic_policy`: FIRMS fire rows
  (11, 9, 9). Score-gate: 2 fire_footprint (63/72).
- No cyclone and no coastal candidate in the log.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** four runs in a row spent their one writer slot on the same Brazilian grid cell, and it
died four times at three different gates. The cell outscores the METAR pair by a point (81 to 80), so under
`global_cap=1` the pair waited three runs. By the last retry the rain was two days old. The three surviving
texts give the location three ways: "(-5.05, -56.85)", "5°S, 57°W", "-5.05°N, -56.85°W". The third is wrong as
written (a negative latitude north, a negative longitude west). When the slot finally went to the pair, the
feed got the card again.

### Observed (not graded)
**Sarh/Mirny (posted)** — the card. "Arpt" ×2, unspaced dash against the reading (5/5 texts since Nov 30). At
77°C it is the widest posted gap since the Nov 28 form settled (71, 73, 75, 77), and the sentence carries it no
differently from 71. Mirny is the cold half for the second time in ~51h (Dec 4 10:19Z, Dec 6 13:22Z), and of
two capped candidates in between. Russian Far East cold half: 9/9 posted pairs (Yakutsk ×6, Magadan, Mirny
×2). The warm half is African this time; Sarh was the warm half of the Nov 18 Sarh/Yakutsk draft.

**Brazil rain cell (killed ×3)** — same faults as the Madagascar texts on Dec 2. Coordinates in copy on all
three; product name in copy on all three ("NASA IMERG", "IMERG satellite grid cell", "NASA IMERG Late");
"water-equivalent precipitation" for rain at 5°S. The bundle leaves little room: `map_region` is "Brazil",
phase is "Not established by this estimate", scope is "One 0.1-degree grid cell", and the local check
(`rainfall_point_scope_required`) insists the point scope is stated. So the writer has a country and a pair of
coordinates to place 165 mm with. The decimal/sign form is the part the writer controls. 5 texts on record for
the type (2 Madagascar, 3 Brazil), none past the checks.

### Carry-over (not re-graded)
- Yakutsk/Newman — B (Dec 3). ~72h (created Dec 3 15:05Z), strict stale, 2nd cycle past the line. Its "14:30
  UTC, 3 Dec" reading is three days old; Mirny/Kalgoorlie (Dec 4) and Sarh/Mirny (Dec 6) have both posted
  since. Bot TTL ~Dec 10.

### Patterns
1. **P_metar_card +1 (15 cycles, observational).** Card on the one new pair text; "Arpt" ×2; unspaced dash
   5/5. No gust text this cycle.
2. **P_event_sat +1 (16 cycles, observational, weak).** Mirny twice in ~51h, which the proposed 2-per-7d
   station cap allows (it is now at the cap). Yakutsk/Newman came back as a candidate with its Dec 3 draft
   still pending; it was capped, not deduped. The rain cell is the same event retried four runs, though none
   reached pending.
3. **New: P_sat_rain.** Satellite rain copy prints raw coordinates and the product name. 2nd cycle with text
   (Dec 2, Dec 6), 5 killed texts from 2 events. Added to the plan at the bottom of the active list.
4. **P_close not counted.** No graded draft. Last Dec 3.
5. **P_coastal_lead not seen.** No coastal candidate. 3rd cycle without a coastal text; absence of
   opportunity, not a fix.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- Operator: reject the Yakutsk/Newman draft from the dashboard. Third ask; ~72h old and the write path here is
  still 403.
- Operator: the Brazil cell held the writer slot for four runs and blocked a pair each time. Whether a killed
  event should be retried on the next run is a code question this routine doesn't touch. Logging only.
- Operator: `bundle_capture_too_large` stopped every anomaly that cleared the score gate on Dec 6 (11 rows in
  the two daytime runs). If the Midwest warm spell was worth a post, that is where it went. Logging only.
- Operator: `absolute_extreme` still has no arming route (88, 85, 85 this cycle).
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: gist PATCH 403, now worded "Gist writes are not permitted through this proxy"; staleness write
  skipped. State gist 7.48 MB at Dec 6 13:22Z, the highest logged, with the size warning on every run.

---

## 2026-12-05 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 5 10:34Z, `_state_rev` 3678,
`publication_control.enabled=true`). 1 pending, graded Dec 3 and not re-graded: Yakutsk/Newman
`draft_20261203_150516_73` (B, ~48h, still `not_sent` after `awc_http_502`, `approval_mode: manual`).

**Why there's nothing fresh:** one new draft since the Dec 4 pull, and it auto-posted inside ~90s. Nothing has
been drafted since Dec 4 17:30Z; three alert runs after that (20:48Z, 23:10Z, Dec 5 07:33Z) drafted 0.
Posted (ungraded):
- Stanley `observed_metar_gust`, Dec 4 17:31Z (tweet `2128905123502129427`, score 81): "Stanley Airport,
  Falkland Islands: a 93 km/h (58 mph) gust reported at 16:50 UTC, 4 Dec." Third post of Dec 4, second gust
  of the day.

Killed before pending, with writer text: none.

Held without writer text:
- Cyclone Bertrand `cyclone_rapid_intensification` (JTWC), `evidence_contract`, three more times: Dec 4 17:28Z
  and 20:49Z (advisory 004, 85 kt, +50 kt/24h, score 78) and 23:11Z (advisory 005, 80 kt, +45 kt/24h, score 76).
  Same reason as Dec 4: `invalid_valid_time` / `invalid_evidence_date`, `when` in RFC-822. Five holds across
  three advisories, all above the 70 threshold. Absent from the Dec 5 07:33Z run; the storm had already eased
  from 85 to 80 kt, so the window is probably closed.
- Anchorage, AK `coastal_observed_report`, `triage_cap` (`global_cap=1`), Dec 4 17:29Z, score 62. The Stanley
  gust took the slot. Not redrafted since.
- Two cold `absolute_extreme` candidates, `automatic_policy` (`type_has_no_automatic_arming_route`), Dec 5
  07:35Z: Fraser (score 86) and Brown Duck (score 88), threshold 78. The two highest scores in the log this
  cycle, on a type with no route to the writer.
- Score-gate: two hot anomalies one and two points short (72 and 73 against 74; +9.8°C and +10.3°C from
  normal), M6.4 quake (62/70, twice), M4.0 quake, 2 fire_footprint (63/72). `editorial_scope`: St Lawrence
  Island NWS forecast alert, twice. The rest is `automatic_policy` (19 FIRMS fire rows).

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** the bot's output for the cycle is one gust sentence, and the candidates that would have
read differently never reached the writer. Bertrand (a +50 kt/24h intensification) was stopped five times by a
timestamp format. The two cold extremes outscored everything that posted and have no arming route. What the
feed got is the sixth copy of the gust line.

### Observed (not graded)
**Stanley gust (posted)** — label opener and no close, 6/6 gust posts. km/h leads, 5/5 since Sørvágur. The six
now read 94, 96, 94, 94, 98, 93 km/h. "Stanley Airport" is capitalised where the previous five wrote
"airport"; probably the station's catalog name coming through, a fourth label form after "airport", "Arpt" and
the slash names. Two gusts posted nine hours apart on Dec 4 (Port Elizabeth, Stanley), five km/h apart, same
sentence.

### Carry-over (not re-graded)
- Yakutsk/Newman — B (Dec 3). ~48h (created Dec 3 15:05Z), strict stale as of this pull. Its "14:30 UTC, 3 Dec"
  reading is two days old and the Mirny/Kalgoorlie post covered the same ground on Dec 4. Bot TTL would not
  clear it until ~Dec 10.

### Patterns
1. **P_metar_card +1 (14 cycles, observational).** Gust label opener 6/6, no close 6/6. New label form
   ("Airport", capitalised). No pair text this cycle.
2. **P_event_sat not counted.** No pair drafted, posted or killed. The two same-day gusts are different
   stations and a region apart; the sameness is the sentence, which is P_metar_card. Last Dec 4.
3. **P_close not counted.** No graded draft. Last Dec 3.
4. **P_coastal_lead not seen.** One coastal candidate (Anchorage), capped before the writer, so no text to
   read. 2nd cycle without a coastal text; absence of opportunity, not a fix.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- Operator: reject the Yakutsk/Newman draft from the dashboard. Asked Dec 4; it is now past 48h and the write
  path here is still 403.
- Operator: Bertrand went unreported. Five `evidence_contract` holds on the RFC-822 `when`; lat/lon and
  pressure also null in the bundle. The next JTWC storm will hit the same wall. Logging only; the fix is in
  code this routine doesn't touch.
- Operator: `absolute_extreme` scored 86 and 88 and stopped at `type_has_no_automatic_arming_route`. If that
  is deliberate, nothing to do. Noting it because the gust type posts at 81.
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: gist API 403 ("sessions are bound to their configured repositories"); staleness write skipped. State
  gist logged "size 7399232B approaching gist inline cliff" at Dec 5 10:34Z, and has hovered at 7.32–7.43 MB
  since Dec 4.

---

## 2026-12-04 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 4 10:19Z, `_state_rev` 3660,
`publication_control.enabled=true`). 1 pending, graded Dec 3 and not re-graded: Yakutsk/Newman
`draft_20261203_150516_73` (B, ~24h).

**Correction to Dec 3:** that entry said the Yakutsk/Newman draft "has almost certainly posted by now". It did
not. The publish attempt at 15:06:38Z came back `not_sent`, `post_error` "Observed airport report needs fresh
source review: awc_http_502" (the source reread got a 502 from AWC). The draft dropped to `approval_mode: manual`
and has sat in pending since. Its 14:30 UTC, 3 Dec reading is a day old.

**Why there's nothing fresh:** the two new drafts auto-posted inside ~90s of drafting. Posted (ungraded):
- Port Elizabeth `observed_metar_gust`, Dec 4 08:44Z (tweet `2128772467074236885`, score 81): "Port Elizabeth
  airport, South Africa: a 98 km/h (61 mph) gust reported at 08:00 UTC, 4 Dec."
- Mirny/Kalgoorlie `observed_metar_contrast`, Dec 4 10:19Z (tweet `2128796247012024342`, score 80): "Mirny Arpt,
  Russia: −36°C; Kalgoorlie/Boulder Arpt, Australia: 39°C—a 75°C airport gap at 10:00 UTC, 4 Dec." Capped at
  08:42Z (`triage_cap`, `global_cap=1`; the gust took the slot), drafted on the next run.

Killed before pending, with writer text:
- Taloyoak/San Miguel `observed_metar_contrast`, critic `weak_signal`, Dec 3 18:07Z (score 80): "Taloyoak Arpt,
  Canada: −29°C; San Miguel/Papalon Arpt, El Salvador: 34°C—a 63°C airport gap at 17:50 UTC, 3 Dec."

Held without writer text:
- Cyclone Bertrand `cyclone_rapid_intensification` (JTWC), `evidence_contract`, twice: Dec 4 08:42Z (advisory
  003, 75 kt, +40 kt/24h, score 74) and 10:16Z (advisory 004, 85 kt, +50 kt/24h, score 78). Both above the 70
  threshold. Reason both times: `invalid_valid_time` / `invalid_evidence_date`. The bundle's `when` is
  "Fri, 04 Dec 26 08:42:01 +0000", an RFC-822 string where the contract wants ISO. Lat/lon and pressure are null.
  First time this hold shows in the log; the storm never reached the writer.
- The rest is `automatic_policy` (14 FIRMS fire rows) and score-gate holds (2 fire_footprint, 2 M4.0 quake).

The Battery `draft_20261127_003535_68` was cleared by the bot, `staleness_ttl_7d`, Dec 4 08:42Z.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** the feed's METAR pair is now a regional template as well as a layout. Mirny is in the same
republic as Yakutsk; Kalgoorlie is the same state as Newman. The pending Dec 3 draft and today's post, side by
side: "Yakutsk Arpt, Russia: −35°C; Newman Arpt, Australia: 36°C—a 71°C airport gap" / "Mirny Arpt, Russia:
−36°C; Kalgoorlie/Boulder Arpt, Australia: 39°C—a 75°C airport gap". All 8 posted pairs have a Russian Far East
cold half (Yakutsk ×6, Magadan, Mirny); 4 of 8 have an Australian warm half. No station repeats, so both
P_event_sat keys pass it. The one text that broke the geography (Taloyoak, Canada / San Miguel, El Salvador,
63°C) was the one the critic killed.

### Observed (not graded)
**Mirny/Kalgoorlie (posted)** — the card, on both new pair texts. "Arpt" ×2, a slash name
("Kalgoorlie/Boulder", 4th posted), unspaced dash against the reading (4/4 texts since Nov 30). To a reader
"Mirny Arpt, Russia" places nothing; "Russia" is doing all the work, as it did for Yakutsk.

**Taloyoak/San Miguel (critic-killed)** — same card, "Arpt" ×2, slash name, unspaced dash. `weak_signal` at
63°C; the Nov 24 Kayes/Yakutsk kill was 67°C, and nothing under 69°C has posted. So the critic's floor sits
somewhere in the high 60s, which in December only Siberia-vs-tropics pairs clear. That is the selection half of
the sameness; the layout is the other half.

**Port Elizabeth gust (posted)** — km/h leads (4/4 since Sørvágur). "airport", no slash. Label opener and no
close, 5/5 gust posts. The five posts now read 94, 96, 94, 94, 98 km/h: one sentence with the place swapped.

### Carry-over (not re-graded)
- Yakutsk/Newman — B (Dec 3). ~24h, under the 48h line, so not a strict staleness candidate today. It is
  `not_sent` after `awc_http_502` and manual-only. Posting it now would put a day-old "14:30 UTC, 3 Dec" reading
  behind the Mirny post that says the same thing 4°C wider.

### Patterns
1. **P_metar_card +1 (13 cycles, observational).** Card on both new pair texts; "Arpt" ×2 on each; slash names
   on both; unspaced dash 4/4. Gust label opener 5/5.
2. **P_event_sat +1 (15 cycles, observational, weak).** Region-level repeat, not station-level: cold half from
   the Russian Far East 8/8 posts, Western Australia warm half on consecutive pair texts. Both proposed keys
   pass it. Counted because the feed reads as a repeat; the fix for it is still P_metar_card.
3. **P_close not counted.** No graded draft. Last Dec 3.
4. **P_coastal_lead not seen.** No coastal candidate of any kind since the Dec 3 Seattle kill. 1st cycle unseen.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- Operator: reject the Yakutsk/Newman draft from the dashboard. It crosses 48h before the next cycle, and the
  Mirny post has superseded it.
- Operator: Bertrand is a rapid-intensification signal scoring above threshold and it is being stopped by a
  timestamp format (`when` arrives as RFC-822). Worth a look while the storm is still active. Logging only here; the fix
  is in code this routine doesn't touch.
- Operator: Charleston's `publish_outcome: unknown` (Nov 26) is still unreconciled.
- Infra: no gist write attempted (0 strict candidates). State gist logged "size 7351543B approaching gist
  inline cliff" at 10:19Z.

---

## 2026-12-03 — Daily corpus grading (1 fresh draft; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 3 15:05Z, `_state_rev` 3645,
`publication_control.enabled=true`). 2 pending: `draft_20261203_150516_73`, Yakutsk/Newman
`observed_metar_contrast` (fresh, created 15:05:16Z, 6 seconds before the pull, `approval_mode: auto`,
`auto_approve_at` 15:06:19Z, so it has almost certainly posted by now), and The Battery carry-over
`draft_20261127_003535_68` (C+ Nov 28, ~158.5h, not re-graded).

**Queue movement since Dec 2:** nothing posted between pulls (last post is still the Îles de la Madeleine gust,
Dec 1 12:19Z). Charleston `draft_20261126_053109_66` was cleared by the bot, `staleness_ttl_7d`, Dec 3 13:52Z. It
ends with `publish_outcome: unknown` and `post_error` "Publication outcome unknown; reconcile before another
attempt"; nobody confirmed whether it reached the timeline.

Killed before pending, with writer text:
- Seattle `coastal_observed_report`, fact_check, Dec 3 13:52Z (score 62): "Seattle, WA gauge (NOAA preliminary):
  1.906 m above MLLW at 13:42 UTC, 3 Dec — 0.55 m (2 ft) above the predicted tide." Reasons: uncovered spans
  "NOAA" and "MLLW". The checker's own response was `passed: true` with no failures; the span-coverage rule
  killed it.

Capped without writer text: Yakutsk/Newman pair (`triage_cap`, `global_cap=1`, Dec 3 13:52Z), the same event_id
that drafted 73 minutes later. The rest is `automatic_policy` (8 FIRMS fire rows) and one fire_footprint
score-gate hold. The suppressions log only reaches back to Nov 30 21:20Z and shows nothing for Dec 2 15:00Z to
Dec 3 13:51Z.

**Grade distribution (fresh):** 0 A / 1 B / 0 C / 0 D-F. **A-rate 0% (n=1).**

**Headline finding:** first METAR pair caught at a pull since Nov 21, and it is the same card, 14/14. Put it
next to the Nov 28 post: "Magadan/Sokol Arpt, Russia: −31°C; Newman Arpt, Australia: 40°C — a 71°C airport gap"
and today's "Yakutsk Arpt, Russia: −35°C; Newman Arpt, Australia: 36°C—a 71°C airport gap". Same warm station,
same gap figure, same layout, five days apart. Neither proposed P_event_sat rule holds it: it is not an
identical pair, and Yakutsk and Newman each have one post inside 7 days. The repetition a reader sees is the
layout, which is P_metar_card's problem.

### B grade

**[1] Yakutsk/Newman `observed_metar_contrast` — B**
> Yakutsk Arpt, Russia: −35°C; Newman Arpt, Australia: 36°C—a 71°C airport gap at 14:30 UTC, 3 Dec.
- Violation: present. 71°C between two airports in the same minute.
- Benign: yes. Flat, no cause or record claim, inside the bundle's claim scope.
- Setup→punchline: readings then gap, right order. The gap is the only beat and it is a noun stack
  ("71°C airport gap").
- Mechanic: pure data delivery (juxtaposition). No close.
- Wodehouse: clean on exactness (whole degrees, exact time). "Arpt" ×2 plus "airport gap" in one line is the
  station database talking. The dash is unspaced against the reading ("36°C—a"), 2nd text in a row, after 12
  with spaces.
- Same grade as the four graded card instances (Nov 18–21). Nothing here is wrong; nothing lifts it either.
- Score 80, fact-check and critic passed. Critic quality block: `repetition: none`, which is true inside the
  tweet and blind to the feed.

### Observed (not graded)
**Seattle coastal (fact-check-killed)** — Baltimore's frame, datum first: 7/7 coastal texts. Two changes from
the Nov 30 Seattle post. The gauge height is now "1.906 m", three decimals on a preliminary reading (was
"1.49 m"); that is the bundle's raw `observed_m` copied through. The residual is "0.55 m" (bundle 0.547), two
decimals, which is what the Dec 2 addendum asked for, but still beside "2 ft" for 1.8 ft. Second coastal draft
in two days lost on "MLLW" and "NOAA" as uncovered spans. No coastal post since Nov 30.

### Carry-over (not re-graded)
- The Battery — C+ (Nov 28). ~158.5h. Held `automatic_text_over_200_scalars`. Strict stale, 3rd cycle. Bot TTL
  should clear it ~Dec 4 00:35Z.

### Patterns
1. **P_metar_card +1 (12 cycles, 5 graded).** Card 14/14, "Arpt" ×2, unspaced dash 2/2 since Nov 30.
2. **P_event_sat +1 (14 cycles).** Yakutsk is the cold half again (7 of 8 pairs if this one posts); Newman is
   the warm half twice in 5 days at the same 71°C. Passes both proposed keys.
3. **P_close +1 (graded, weak).** No close; the type has never had one.
4. **P_coastal_lead +1 (5 cycles, observational; 7/7 coastal texts datum-first).** 2nd fact-check kill on the
   "MLLW"/"NOAA" spans; three-decimal gauge height is new.
5. Correction: the Dec 2 entry gave the three Teresina/Yakutsk gaps as 72/72/73°C. The posted texts read 72
   (Nov 21), 70 (Nov 26), 73 (Nov 30).
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- Operator: Battery is the only stale draft left and the TTL takes it within ~10h. No action needed unless you
  want it gone sooner.
- Operator: Charleston closed as `publish_outcome: unknown`. Worth one look at the timeline for Nov 26 ~05:32Z
  to know whether a datum-first coastal tweet went out unrecorded.
- Operator: P_coastal_lead now pays twice. Dropping "MLLW" and the tail attribution removes the span-coverage
  kill that has stopped the last two coastal drafts (LA Dec 2, Seattle Dec 3).
- Operator: P_metar_card is the fix for today's draft. The station keys in P_event_sat would not have touched it.
- Infra: gist API 403 ("sessions are bound to their configured repositories"); staleness write skipped again.

---

## 2026-12-02 — Daily corpus grading (0 fresh drafts; 2 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Dec 2 15:03Z, `_state_rev` 3640,
`publication_control.enabled=true`). 2 pending, both graded before and not re-graded: Charleston
`draft_20261126_053109_66` (C+ Nov 26, ~153.5h) and The Battery `draft_20261127_003535_68` (C+ Nov 28, ~134.5h).
No Dec 1 cycle landed on the rolling branch (last commit Nov 30), so this covers the Nov 30 ~15:00Z pull to now.

**Why there's nothing fresh:** the two new drafts auto-posted inside ~90s of drafting. Nothing rejected.
Posted (ungraded):
- Teresina/Yakutsk `observed_metar_contrast`, Nov 30 21:22Z (tweet `2127513707701776829`, score 80): "Teresina
  Arpt, Brazil: 38°C; Yakutsk Arpt, Russia: −35°C—a 73°C airport gap at 21:00 UTC, 30 Nov."
- Îles de la Madeleine `observed_metar_gust`, Dec 1 12:19Z (tweet `2127739406979043361`, score 81): "Îles de la
  Madeleine airport, Canada: a 94 km/h (59 mph) gust reported at 12:00 UTC, 1 Dec."

Killed before pending, with writer text:
- Los Angeles `coastal_observed_report`, fact_check, Dec 2 13:50Z (score 63): "Los Angeles, CA gauge (NOAA
  preliminary): 2.04 m above MLLW at 13:42 UTC, 2 Dec — 0.6 m (2 ft) above the predicted tide." The checker
  objected to "0.6 m" beside "2 ft" (bundle `difference_m` 0.563, i.e. 1.85 ft) and flagged "NOAA" and "MLLW" as
  uncovered spans.
- Madagascar `satellite_precipitation_report` (new type, IMERG grid cell, score 81), local precheck, 2 attempts:
  Dec 1 15:59Z, "Madagascar: a NASA IMERG satellite estimate puts one grid cell near (-17.05°, 46.95°) at ~167 mm
  (6.6 in) of water-equivalent precipitation in the 24 h ending 1 Dec UTC." (`rainfall_date_required`); Dec 2
  10:50Z, "Madagascar (inland, ~17°S/47°E): one IMERG satellite grid cell estimated ~167 mm (6.6 in) of
  water-equivalent precipitation in 24 h on 30 Nov — a NASA satellite estimate, not a gauge reading."
  (`rainfall_point_scope_required`).

Capped without writer text (`triage_cap`, `global_cap=1`): Los Angeles coastal (Dec 1, Dec 2), Seattle coastal
(Dec 1), St Pierre gust (Dec 1), Cook Isl/Penrhyn / Yakutsk pair (Dec 1), Yakutsk/Newman pair (Dec 2 ×2). The rest
of the ledger is `automatic_policy`, `editorial_scope` and score-gate holds (fire, quake, dust, air quality,
absolute_extreme). No writer text.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** Teresina/Yakutsk is on the timeline a 3rd time (Nov 21, Nov 26, Nov 30). Same two
airports, 72°C, 72°C, 73°C. The Nov 30 post came ~117h after the Nov 26 one, so the Nov 26 addendum's 7-day
identical-pair key would have held it; the 2-per-7d station cap would not (Yakutsk had only the Nov 26 post inside
7 days). Yakutsk is now the cold half of 6 of 7 posted pairs. Separately, the coastal template lost a draft at
fact-check for the first time, and the two things the checker tripped on are both in the P_coastal_lead fix:
"MLLW" in copy and the m/ft pairing.

### Observed (not graded)
**Teresina/Yakutsk (posted)** — the card, 13/13. "Arpt" ×2 plus "airport gap" in one line. The dash lost its
spaces ("−35°C—a"), which reads as a typo next to the minus sign. Nothing else differs from the Nov 26 text
except the readings by a degree.

**Îles de la Madeleine gust (posted)** — km/h leads (3/3 since Sørvágur). "airport", no slash. Label opener and
no close, 4/4 gust posts. The figure is the same 94 km/h (59 mph) as Limnos two days earlier; different station,
coincidence, but two consecutive gust posts now differ only in the place name and the clock.

**Los Angeles coastal (fact-check-killed)** — Baltimore's frame again, datum first: 6/6 coastal texts. The
checker's complaint about "0.6 m (2 ft)" is the rounding inconsistency already logged (Nov 28, Nov 30), now
costing a draft instead of just reading loose. "MLLW" flagged as an uncovered span: the datum code is not only
unreadable to a reader, the claim extractor can't cover it either. LA station `9410660` was a candidate 3 times
in ~26h (2 capped, 1 killed).

**Madagascar satellite rain (precheck-killed ×2)** — first writer text for the type. Raw decimal coordinates in
copy ("(-17.05°, 46.95°)"), "IMERG", "grid cell", "water-equivalent precipitation", tilde on a figure the bundle
has exactly (167.2 mm). Attempt 2 swaps the coordinates for "inland, ~17°S/47°E" and closes on a disclaimer ("not
a gauge reading"). The violation is real (167 mm in a day) and sits under four pieces of method vocabulary. Same
family as "(MLLW)": the instrument's terms in the reader's sentence. n=2 texts, 1 event, none reached pending.
Watch only.

### Carry-over (not re-graded)
- Charleston — C+ (Nov 26). ~153.5h. Still `publish_outcome: unknown`, no tweet_id. Strict stale, 3rd cycle.
- The Battery — C+ (Nov 28). ~134.5h. Held `automatic_text_over_200_scalars`. Strict stale, 2nd cycle.

### Patterns
1. **P_event_sat +1 (13 cycles, observational).** Exact pair posted a 3rd time; Yakutsk 6/7 posted pairs and in 3
   more capped candidates (Penrhyn, Newman ×2). The pair key is the part that would have worked here.
2. **P_metar_card +1 (11 cycles, observational).** Card 13/13 with "Arpt" ×2; gust label opener 4/4.
3. **P_coastal_lead +1 (4 cycles, observational; 6/6 coastal texts datum-first).** First fact-check kill on the
   template, on "MLLW" and the m/ft rounding.
4. P_close: not counted (no graded draft); not archived under the graded-cycle rule.
5. Watch: `satellite_precipitation_report` method vocabulary in copy (n=2 killed texts, 1 event). Not a proposal.
6. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- **Operator: reject Charleston and Battery from the dashboard.** Both dated observations, both far past 48h.
  Check the timeline for Charleston first (`publish_outcome: unknown`). The bot's 7d TTL should clear Charleston
  ~Dec 3 05:31Z and Battery ~Dec 4 00:35Z if nothing is done.
- Operator: the identical-pair key (P_event_sat, Nov 26 addendum) is the one line that stops the Teresina/Yakutsk
  repeat. Three posts of one pair in 9 days.
- Operator: P_coastal_lead now also removes a fact-check failure cause (no "MLLW" span, one-decimal feet).
- Infra: no Dec 1 cycle on the branch. Gist API 403 ("sessions are bound to their configured repositories"),
  so the staleness write is skipped again.

---

## 2026-11-30 — Daily corpus grading (0 fresh drafts; 2 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 30 10:34Z, `_state_rev` 3613,
`publication_control.enabled=true`). 2 pending, both graded before and not re-graded: Charleston
`draft_20261126_053109_66` (C+ Nov 26, ~105.5h) and The Battery `draft_20261127_003535_68` (C+ Nov 28, ~86.5h).
No Nov 29 cycle landed on the rolling branch (last commit Nov 28), so this covers the Nov 28 ~15:00Z pull to now.
Correction: the Nov 28 entry gave Charleston as ~81.5h; it was ~57.5h at that pull. It was over 48h either way.

**Why there's nothing fresh:** everything new since Nov 28 auto-posted inside ~90s of drafting, so nothing
was pending at a pull. Nothing rejected. Posted (ungraded):
- Limnos `observed_metar_gust`, Nov 29 13:17Z (tweet `2127029617441616322`): "Limnos Island airport, Greece: a
  94 km/h (59 mph) gust reported at 12:50 UTC, 29 Nov."
- San Francisco `coastal_observed_report`, Nov 29 22:41Z (tweet `2127171459105816964`, score 62): "San Francisco,
  CA gauge (NOAA preliminary): 2.22 m above MLLW at 22:30 UTC, 29 Nov — 0.5 m (2 ft) above the predicted tide."
- Seattle `coastal_observed_report`, Nov 30 08:09Z (tweet `2127314398163194181`, score 62): "Seattle, WA gauge
  (NOAA preliminary): 1.49 m above MLLW at 07:54 UTC, 30 Nov — 0.5 m (2 ft) above the predicted tide."

Killed before pending: Valledupar/Pumerejo Arpt / Yakutsk Arpt pair (critic `weak_signal`, Nov 29 20:31Z);
Yakutsk/Learmonth pair (`triage_cap`, Nov 30 08:08Z). The rest of the ledger is score-gate and
`type_has_no_automatic_arming_route` holds (82 FIRMS fire rows, 3 `absolute_extreme`, 1 quake). No writer text.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** the coastal posts have settled on Baltimore's template. SF and Seattle read word-for-word
like it: "X, ST gauge (NOAA preliminary): N m above MLLW at T — R m (F ft) above the predicted tide." That's
5/5 coastal texts leading with the datum reading, 3/3 posts in the same frame. Both new residuals are 0.50 m
(observed − predicted: 2.222 − 1.722, 1.488 − 0.986), which is 1.6 ft, printed as "2 ft". Whole-foot rounding
overstates the imperial figure by about a quarter on the smallest residuals, and those are the ones posting now
(score 62 against a 60 floor). The Nov 28 one-decimal addendum covers it.

### Observed (not graded)
**SF + Seattle coastal (posted)** — attribution up front, ends on the residual, no "at that moment", no
parenthetical close. That is better than Charleston and Battery. It still opens on gauge height plus "MLLW", a
number a reader can't calibrate. "0.5 m (2 ft)": metric first on US stations, feet rounded up from 1.6.
Two West Coast gauges at the same small residual ~9.5h apart; separate stations, not P_event_sat.

**Limnos gust (posted)** — km/h leads again (2nd gust in a row since Sørvágur), so the Nov 26 gust-unit
addendum is met. No slash name, "airport" not "Arpt". Label opener ("Limnos Island airport, Greece:") and
no close remain. 3rd posted gust, same skeleton.

**Valledupar/Yakutsk (critic-killed)** — card shape and "Arpt" ×2 in the summary label. Yakutsk is the cold
half again ~92h after its 5th post (Teresina, Nov 26 00:19Z). The critic caught it on `weak_signal`; a 2-per-7d
station cap would have held it upstream (Tambacounda Nov 23 + Teresina Nov 26 already inside 7 days).

### Carry-over (not re-graded)
- Charleston — C+ (Nov 26). ~105.5h. Still `publish_outcome: unknown`, no tweet_id. Strict stale, 2nd cycle.
- The Battery — C+ (Nov 28). ~86.5h. Held `automatic_text_over_200_scalars`. Strict stale, 1st cycle.

### Patterns
1. **P_coastal_lead +1 (3 cycles, observational; 5/5 coastal texts datum-first).** The posted form is now a
   fixed template. Feet rounding issue (1.6 → "2 ft") adds weight to the one-decimal addendum.
2. **P_metar_card +1 (10 cycles, observational).** Gust lead-unit fix holds 2/2; drop that addendum. Label
   opener holds 3/3 gust posts.
3. **P_event_sat +1 (12 cycles, observational).** Yakutsk in 2 more candidates (1 critic-killed, 1 capped);
   none reached the timeline.
4. P_close: not counted (no graded draft); not archived under the graded-cycle rule.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- **Operator: reject Charleston and Battery from the dashboard.** Both dated observations, both >48h. Check
  the timeline for Charleston first (`publish_outcome: unknown`). The bot's 7d TTL would clear Charleston ~Dec 3.
- Operator: P_coastal_lead is the cheapest fix on the list. The type auto-posts about once a day now, and every
  post carries the datum lead plus whole-foot rounding.
- Infra: no Nov 29 cycle on the branch. Gist API 403 ("sessions are bound to their configured repositories"),
  so the staleness write is skipped again.

---

## 2026-11-28 — Daily corpus grading (1 fresh draft; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 28 13:24Z, `_state_rev` 3571,
`publication_control.enabled=true`). 2 pending: `draft_20261127_003535_68`, The Battery, NY `coastal_observed_report`
(fresh, created Nov 27 00:35Z, ~38.5h), and the Charleston carry-over (graded C+ Nov 26, ~81.5h, not re-graded).
No Nov 27 cycle landed on the rolling branch (last commit Nov 26), so this section covers the Nov 26 ~15:00Z pull to now.

**Queue movement since Nov 26:** nothing rejected. Three drafts auto-posted between pulls (ungraded, never pending
at a pull):
- Baltimore, MD `coastal_observed_report`, Nov 27 13:49Z (tweet `2126312539990442457`, confirmed): "Baltimore, MD
  gauge (NOAA preliminary): 1.31 m above MLLW at 13:36 UTC, 27 Nov — 1.06 m (3 ft) above the predicted tide."
- Magadan/Newman `observed_metar_contrast`, Nov 28 07:43Z: "Magadan/Sokol Arpt, Russia: −31°C; Newman Arpt,
  Australia: 40°C — a 71°C airport gap at 07:30 UTC, 28 Nov."
- Sørvágur `observed_metar_gust`, Nov 28 13:22Z: "Sørvágur/Vágar airport, Faroe Islands: a 96 km/h (60 mph) gust
  reported at 12:50 UTC, 28 Nov."

**Battery publish state:** `armed_auto`, but held by `automatic_text_over_200_scalars` (207 chars incl. URL). No
publish attempt. **Charleston** is unchanged since Nov 26: `publish_outcome: unknown`, no `tweet_id`.

**Grade distribution (fresh):** 0 A / 0 B / 1 C / 0 D-F. **A-rate 0% (n=1).**

**Headline finding:** the coastal type has the same shape on all 3 drafts so far (Charleston, Battery, Baltimore):
absolute gauge height above MLLW first, residual second. The Battery residual is the biggest signal in the corpus
this month, 1.12 m (3.7 ft) over the tide table at NYC, and it still sits behind "2.20 m (MLLW)". Feet now appear
(Nov 26 had none) but in second place and rounded with a tilde. P_coastal_lead is confirmed at n=3.

### C grade

**[1] The Battery, NY `coastal_observed_report` — C+**
> The Battery, NY: water level read 2.20 m (MLLW) at 00:24 UTC 27 Nov — 1.12 m (~4 ft) above the predicted tide at
> that moment (preliminary, NOAA).
- Violation: strong. Over a metre above predicted tide at the Battery is a real surge; the score flags it
  ("major storm-surge threshold").
- Benign: yes. Calm, no cause or flood claim, inside the claim scope.
- Setup→punchline: inverted again. The datum reading leads, the residual is mid-sentence, a source caveat closes.
- Mechanic: pure data delivery, lead buried.
- Wodehouse: "(MLLW)" datum code in copy (2nd time). "at that moment" restates the time (2nd time). "(~4 ft)" is
  approximation where the exact figure is in hand: 1.123 m is 3.7 ft, and the tilde plus round-up reads loose.
  Baltimore, same day, rounds 1.06 m (3.5 ft) *down* to "3 ft", so the two posts aren't consistent. Close is a
  parenthetical disclaimer, "(preliminary, NOAA)".
- Same structure as Charleston; +ft is the only change. Score 70 (borderline, threshold 60); fact-check passed.
- Over 200 scalars because of the absolute reading, the datum, and the restate. Dropping them fixes the hold too:
  "The Battery, NY: water ran 3.7 ft (1.12 m) above the predicted tide at 00:24 UTC. Preliminary NOAA gauge data."

### Observed (not graded)
**Baltimore coastal (posted)** — attribution moved to the front ("gauge (NOAA preliminary):"), so it ends on the
residual instead of a caveat. That's a better close than Charleston or Battery. It still leads with "1.31 m above
MLLW". 3/3 coastal texts lead with the datum reading.

**Coastal cluster:** Charleston (05:24Z Nov 26, +0.65 m), Battery (00:24Z Nov 27, +1.12 m), Baltimore (13:36Z
Nov 27, +1.06 m). Three East Coast gauges in ~32h, likely one coastal system (not verified). Separate stations, so
it isn't the P_event_sat dedupe case; noted as a watch only.

**Magadan/Newman pair (posted)** — card 12/12, "Arpt" ×2, "Magadan/Sokol" slash name again. First posted pair
without Yakutsk. Magadan was the cold half on Nov 21 (~163h earlier); inside 7 days but within the proposed 2-per-7d
station cap, so not P_event_sat evidence.

**Sørvágur gust (posted)** — km/h now leads, mph second, knots gone. That matches the Nov 26 P_metar_card gust
addendum. The label opener and slash name ("Sørvágur/Vágar airport, Faroe Islands:") remain.

### Patterns
1. **P_coastal_lead +1 (2 cycles, 3/3 coastal texts).** Confirmed. Datum reading leads every time.
2. **P_close +1 (graded).** Disclaimer close, parenthetical form. Baltimore (posted) is the first coastal text that
   ends on the number.
3. **P_metar_card +1 (9 cycles, observational).** Pair card 12/12 with "Arpt"; gust lead unit fixed, opener isn't.
4. P_event_sat: no new evidence (Magadan repeat inside the proposed cap). Unseen 1 cycle.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- **Operator: reconcile Charleston** (still `publish_outcome: unknown`, no tweet_id, ~81.5h old). If it isn't live,
  reject it; the residual is 3 days old. Strict staleness candidate (dated observation, >48h); routine can't write
  the gist (see infra).
- Operator: Battery is held by the 200-scalar gate and will be ~62h old by the next cycle. Reject unless a
  rewrite is wanted; the P_coastal_lead shape fits under 200.
- Operator: P_coastal_lead is ready. One line also fixes the ft rounding: give feet to one decimal from
  `difference_m` (or round consistently), no tilde.
- Infra: no Nov 27 cycle on the rolling branch. Gist API path returns 403 ("sessions are bound to their configured
  repositories"), so the staleness write is skipped.

---

## 2026-11-26 — Daily corpus grading (1 fresh draft)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 26 13:52Z, `_state_rev` 3531,
`publication_control.enabled=true`). 1 pending: `draft_20261126_053109_66`, Charleston `coastal_observed_report`,
created 05:31Z (~10h). First `coastal_observed_report` in the corpus. No Nov 25 cycle landed on the rolling
branch (last commit Nov 24), so this section covers the Nov 24 14:49Z pull to now.

**Queue movement since Nov 24:** Sarh/Yakutsk left the queue, rejected by the bot's sweep (`staleness_ttl_7d`),
so the 5-cycle carry-over is closed. Two drafts auto-posted between pulls (ungraded, never pending at a pull):
- Teresina/Yakutsk `observed_metar_contrast`, Nov 26 00:19Z: "Teresina Arpt, Brazil: 35°C; Yakutsk Arpt, Russia:
  −35°C — a 70°C airport gap at 00:00 UTC, 26 Nov."
- Ushuaia `observed_metar_gust`, Nov 26 13:52Z, first gust post: "Ushuaia/Malvinas airport, Argentina: a 51-kt
  (94 km/h) gust reported at 13:00 UTC, 26 Nov."

**Charleston publish state:** `approval_policy` is `armed_auto`; an autoship attempt ran at 05:32Z and returned
`publish_outcome: unknown` ("Publication outcome unknown; reconcile before another attempt"). The ledger has no
`tweet_id`. The tweet may be live.

**Grade distribution (fresh):** 0 A / 0 B / 1 C / 0 D-F. **A-rate 0% (n=1).**

**Headline finding:** the new coastal type leads with the wrong number. "0.99 m (MLLW)" is gauge height above a
low-tide datum, which means nothing to a reader. It is also low water for Charleston (NWS minor flooding there is
around 7 ft / 2.1 m MLLW). The story is the residual, 0.65 m above predicted tide, and it comes second. The bundle
carries `difference_ft_rounded: 2` for a US station; the copy is metric-only.

### C grade

**[1] Charleston, SC `coastal_observed_report` — C+**
> Charleston, SC gauge read 0.99 m (MLLW) at 05:24 UTC 26 Nov — 0.65 m above the predicted tide at that moment,
> preliminary NOAA reading.
- Violation: moderate. Water 0.65 m (~2 ft) above the tide table is a real anomaly. The absolute reading
  undercuts it: 0.99 m sounds like nothing because it is nothing.
- Benign: yes. Calm, no cause or flood claim, inside the bundle's claim scope.
- Setup→punchline: inverted. Absolute (non-event) first, residual mid-sentence, then a source caveat.
- Mechanic: pure data delivery, with the lead buried.
- Wodehouse: three faults. "(MLLW)" is datum jargon printed in copy, the same class as "METAR SPECI" and "Arpt".
  "at that moment" restates a time already given. "preliminary NOAA reading" is the close, a disclaimer, the same
  subtype as Riyadh (Nov 6) and Urumqi (Oct 31).
- Score 64 (borderline, threshold 60); fact-check passed.
- A cleaner shape from the same facts: "Charleston, SC: water ran 2 ft (0.65 m) above the predicted tide at
  05:24 UTC. Preliminary NOAA gauge data." Residual first, US units first, datum gone, attribution in four words.

### Observed (not graded)
**Teresina/Yakutsk (posted)**
- Card layout, 11/11 METAR pair texts. "Arpt" ×2, then "airport gap".
- **Exact pair repeat:** Teresina/Yakutsk also posted Nov 21 19:18Z, ~101h earlier. Yakutsk is the cold half of
  5/5 posted pairs. This one came ~61h after Tambacounda, so it clears the 48h station key from the Nov 22
  addendum. Yakutsk was also the cold half of two capped Nov 25 candidates (Tete, Cook Isl/Manihiki).

**Ushuaia gust (posted)**
- Same "Place, Country:" label opener as the pairs. "Ushuaia/Malvinas" is the 3rd official-name slash.
- Knots lead ("51-kt (94 km/h)"), an aviation unit as the headline number. No close.
- Writes "airport", not "Arpt", though the Punta Arenas candidate summary in the same run reads "Punta Arenas
  Arpt". Main has #891 ("Bind observed gust country codes to complete source airport labels"), so labels are
  being worked on upstream; effect on copy not yet visible.

**Charleston repeat at candidate level:** `coastal_report_8665530_2026-11-25` was capped twice on Nov 25
(`global_cap=1`) before the Nov 26 event drafted. Seattle (`9447130`) was capped twice on Nov 26.

### Patterns
1. **P_close +1 (graded).** Disclaimer close ("preliminary NOAA reading"). First graded cycle since Nov 21.
2. **P_event_sat +1 (11 cycles).** The same airport pair posted twice ~101h apart, and Yakutsk's 5th post came
   ~61h after its 4th. A 48h station key doesn't hold either one.
3. **P_metar_card +1 (8 cycles, observational).** Card 11/11 on pairs; gust post uses the same label opener,
   adds a slash name and a knots lead.
4. **New: P_coastal_lead** (n=1). Absolute datum reading leads, residual buried, datum code in copy, metric-only
   on a US station. Shares the jargon-in-copy trait with P_metar_card, but the fix lives in different writer
   guidance.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade mechanic to log.

### Followups
- **Operator: reconcile Charleston before any retry.** `publish_outcome: unknown`, no `tweet_id`. Check the
  timeline for a 05:32Z Charleston post. If it's live, record the id; if not, reject (the 05:24Z residual is
  already ~10h old).
- Operator: decide whether `coastal_observed_report` copy should lead with the residual in ft for US stations
  (the bundle already has `difference_ft_rounded`). See P_coastal_lead.
- Watch: next coastal drafts (Seattle is queued behind the cap). If 2 more lead with the datum reading, the
  proposal is confirmed.
- Infra: no Nov 25 cycle on the rolling branch. Gist reject not needed (no candidate >48h). `gh` token state
  carried from prior cycles.

---

## 2026-11-24 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 24 14:49Z, `_state_rev` 3490,
`publication_control.enabled=true`). 1 pending: `draft_20261118_143656_56` (Sarh/Yakutsk, graded B Nov 18,
not re-graded). No fresh pending draft.

**Why the queue is dry:** nothing was drafted, posted or rejected since the Nov 23 pull. Last draft of any
status: Tambacounda/Yakutsk, created Nov 23 11:18Z (~28h). Alerts runs are succeeding (`drafted_count: 0`).
The suppression ledger shows three METAR candidates that got as far as a writer text and were killed:
- `metar_pair_GAKD_UEEE` (14:48Z, critic `weak_signal`): "Kayes Arpt, Mali: 40°C; Yakutsk Arpt, Russia:
  −27°C — a 67°C airport gap at 14:30 UTC, 24 Nov."
- `metar_gust_CYUS` (10:54Z, critic `weak_signal`): "Shepherd Bay airport, Canada: a 115 km/h (71 mph) gust
  reported at 10:34 UTC, 24 Nov."
- `metar_gust_CYZP` (02:56Z, fact_check `awc_gust_scope_missing`): "Sandspit Arpt, Canada: a gust of
  122 km/h (76 mph) reported at 02:07 UTC, 24 Nov (METAR SPECI)."

None reached pending, so none is graded. METAR pairs posted: still 4 of 13.

**Staleness:** Sarh/Yakutsk is ~144.5h old with a dated observation ("14:00 UTC, 18 Nov"), a strict
candidate for the 5th cycle. Still `not_sent`, `post_error` "NWS warning needs fresh source review:
awc_current_source_unavailable". Gist PATCH 403 again ("Gist writes are not permitted through this proxy");
reject skipped.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** "Arpt" is in the bundle, not invented by the writer. The `airport` fact in all three
killed candidates reads "Kayes Arpt", "Sandspit Arpt", "Shepherd Bay Arpt". Shepherd Bay was "Shepherd Bay
airport" in the Nov 20 draft, so the catalog label changed upstream between Nov 20 and Nov 21. That answers
the Nov 23 followup. The writer sometimes repairs it (CYUS gust: "Shepherd Bay airport") and sometimes copies
it (Kayes, Sandspit). A name normaliser at the catalog field fixes it for both METAR types.

### Observed (not graded)
**Kayes / Yakutsk observed_metar_contrast (critic-killed)**
- Card layout again, 10/10 METAR pair texts since Nov 18. "Arpt" ×2, then "airport gap".
- Yakutsk is the cold half for the 12th time in 14 pairs, ~27h after the Tambacounda post. The critic
  killed it as `weak_signal` (67°C, the smallest gap since Shepherd Bay's 68.2°C). Whether the critic
  weighed the repeat is not visible in the stored verdict.

**observed_metar_gust (new type in the ledger, 2 candidates)**
- Same colon-label opener as the pairs: "Sandspit Arpt, Canada: a gust of …". "(METAR SPECI)" is report-type
  jargon printed in copy. CYUS is cleaner ("a 115 km/h (71 mph) gust reported at …") but has no close.
- n=2, both killed, neither graded. Logged as a watch under P_metar_card, not a new proposal.

### Carry-over (not re-graded)
- Sarh/Yakutsk — B (Nov 18). ~144.5h old; strict staleness candidate, 5th cycle.

### Patterns
1. **P_metar_card +1 cycle (observational; 7 cycles).** Card 10/10. "Arpt" source confirmed (bundle
   `airport` field). The gust type opens with the same "Place, Country:" label, so the fix should cover
   both METAR types.
2. **P_event_sat +1 cycle (10 cycles).** Yakutsk drafted again ~27h after its 4th post. It was killed
   before pending, so the critic caught this one, but not via a station key. The 48h station key would
   have held it upstream at no model cost.
3. **P_close:** not counted (no graded draft). Not archived: the 3-cycle rule counts graded cycles (see
   Nov 16 note), and there has been none since Nov 21. The Nov 23 plan note ("archives if unseen Nov 24")
   was wrong on this and is corrected in the plan.
4. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade
   mechanic to log.

### Followups
- **Operator: Sarh/Yakutsk is ~144h old.** Reject from the dashboard. 5th cycle flagged.
- Operator: normalise the catalog `airport` field ("Arpt" → place name, or drop the suffix) before it
  reaches the writer. This covers `observed_metar_contrast` and `observed_metar_gust`.
- Watch: if `observed_metar_gust` drafts reach pending, grade them against P_metar_card (label opener,
  "METAR SPECI" jargon, no close).
- Infra (carried): `gh` token invalid; gist writes 403 at the proxy. Gist reject, `gh pr` and
  `ROUTINE_BEACON` writes blocked.

---

## 2026-11-23 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 23 14:32Z, `_state_rev` 3474,
`publication_control.enabled=true`). 1 pending: `draft_20261118_143656_56` (Sarh/Yakutsk, graded B Nov 18,
not re-graded). No fresh pending draft.

**Why the queue is dry:** one METAR pair was created since the Nov 22 pull and it auto-posted, so it never
reached pending. Tambacounda/Yakutsk (`draft_20261123_111857_64`) was created 11:18:57Z and posted 11:20:30Z
(tweet 2124825410018181304): "Tambacounda Arpt, Senegal: 36°C; Yakutsk Arpt, Russia: −36°C — a 72°C airport
gap at 11:00 UTC, 23 Nov." Not graded, since it was never pending at a pull. Logged as observational
evidence. No drafts were created and rejected between pulls. METAR pairs posted: 4 of 13.

**Staleness:** Sarh/Yakutsk is ~120.5h old with a dated observation ("14:00 UTC, 18 Nov"), a strict
candidate for the 4th cycle. Still `not_sent`, `post_error` "NWS warning needs fresh source review:
awc_current_source_unavailable". Gist PATCH 403 again ("Gist writes are not permitted through this proxy");
reject skipped.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** "Arpt" is now on two posts in a row (Teresina Nov 21, Tambacounda Nov 23), on both
stations each time. It looks like a pipeline change in the station-name field around Nov 21, not a one-off
writer choice: every pair before Teresina wrote "airport". Yakutsk is the cold half of all 4 posted pairs,
the latest ~40h after Teresina. A 24h station key misses it; the 48h key from the Nov 22 addendum holds it.

### Observed (not graded)
**Tambacounda / Yakutsk observed_metar_contrast (posted, auto)**
- Same colon-label card, 9/9 since Nov 18. "Arpt" ×2, then "airport gap", the same mixed form as Teresina.
- Repeats: Yakutsk 11/13 pairs, 4/4 posts. Senegal is a repeat country for the warm half (Saint Louis,
  Nov 17). The 72°C gap matches Teresina's to the degree, so two consecutive posts read almost alike.
- Whole-degree readings; no precision issue. Would likely grade B−, as Teresina would.

### Carry-over (not re-graded)
- Sarh/Yakutsk — B (Nov 18). ~120.5h old; strict staleness candidate, 4th cycle.

### Patterns
1. **P_metar_card +1 cycle (observational; 6 cycles).** 9/9 on the card. Raw station-name forms: 4
   instances (slash ×2, "Arpt" ×2). Two "Arpt" posts in a row suggests the source label changed; the fix
   should normalise the name before it reaches the writer, as well as telling the writer not to print it.
2. **P_event_sat +1 cycle (9 cycles).** Yakutsk on the feed 4× in ~105h (Nov 19 01:56Z, Nov 20 07:10Z,
   Nov 21 19:18Z, Nov 23 11:20Z). Intervals ~29h, ~36h, ~40h: every one clears a 24h key, none clears 48h.
3. **P_close:** not counted (ungraded, folded into P_metar_card).
4. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade
   mechanic to log.

### Followups
- **Operator: Sarh/Yakutsk is ~120h old.** Reject from the dashboard. 4th cycle flagged; the AWC sweep
  has not cleared it.
- Operator: check where "Arpt" enters the station name (catalog field vs writer). If it's the field, a
  name normaliser fixes all future pairs without a prompt change.
- Infra (carried): `gh` token invalid; gist writes 403 at the proxy. Gist reject, `gh pr` and
  `ROUTINE_BEACON` writes blocked.

---

## 2026-11-22 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 22 07:28Z, `_state_rev` 3455,
`publication_control.enabled=true`). 1 pending: `draft_20261118_143656_56` (Sarh/Yakutsk, graded B Nov 18,
not re-graded). No fresh pending draft.

**Why the queue is dry:** one METAR pair was created since the Nov 21 pull and it auto-posted, so it never
reached pending. Tete/Magadan was rejected `awc_source_window_elapsed` at 19:16:54Z. Teresina/Yakutsk
(`draft_20261121_191726_63`) was created 32s later (19:17:26Z) and auto-posted at 19:18:55Z (tweet
2124221032890261771): "Teresina Arpt, Brazil: 39°C; Yakutsk Arpt, Russia: −33°C — a 72°C airport gap at
19:00 UTC, 21 Nov." It's not graded, since it was never pending at a pull. It's logged here as observational
evidence. METAR pairs posted: 3 of 12.

**Staleness:** Sarh/Yakutsk is ~96.5h old with a dated observation ("14:00 UTC, 18 Nov"), a strict candidate
for the 3rd cycle. It's still `not_sent`, and its `post_error` reads "NWS warning needs fresh source review:
awc_current_source_unavailable". That's an NWS label on a METAR draft, which looks like a shared error
string. The AWC sweep has now cleared 6 other METAR drafts but not this one. Gist PATCH 403 again
("Gist writes are not permitted through this proxy"); reject skipped.

**Grade distribution (fresh):** none. **A-rate N/A (n=0).**

**Headline finding:** the posted Teresina pair shows a new name form: "Arpt" in place of "airport" on both
stations, while the gap clause still says "airport gap". The card is otherwise unchanged (8/8 since Nov 18).
Yakutsk is back as the cold anchor (10/12) and on the feed for the 3rd time in ~66h (Nov 19 01:56Z, Nov 20
07:10Z, Nov 21 19:18Z).

### Observed (not graded)
**Teresina / Yakutsk observed_metar_contrast (posted, auto)**
- Same colon-label card. "Arpt" is a station-database abbreviation pasted into copy, the 3rd raw-name
  artifact after "Nouakchott/Oumtounsy" (Nov 19) and "Magadan/Sokol" (Nov 21). It's also inconsistent inside
  one sentence: "Arpt" ×2, then "airport gap".
- It auto-posted, while Tete/Magadan (111 chars before the URL) was held `automatic_text_over_200_scalars`.
  Teresina is 99 chars. Whether the abbreviation is what got it under the hold is unverified.
- Would likely grade B−: the same B ceiling, plus a visible abbreviation on the timeline.

### Carry-over (not re-graded)
- Sarh/Yakutsk — B (Nov 18). ~96.5h old; strict staleness candidate, 3rd cycle.

### Patterns
1. **P_metar_card +1 cycle (observational; 5 cycles).** 8/8 METAR drafts on the card. Raw station-name
   forms are now 3 instances across 3 different shapes (slash ×2, "Arpt" ×1). The proposed fix's "name each
   place once, as a place" covers all three.
2. **P_event_sat +1 cycle (8 cycles).** Yakutsk is the cold anchor of all 3 posted METAR pairs, and the 3
   posts are ~29h and ~36h apart. The two-station 24h key would not have held this one (Yakutsk's previous
   post was >24h earlier). A 48h repeat window per station would have held it.
3. **P_close:** not counted. Teresina ends on the gap, but it's ungraded and the type is already folded
   into P_metar_card.
4. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade
   mechanic to log.

### Followups
- **Operator: Sarh/Yakutsk is ~96h old.** Reject from the dashboard. It's the only `not_sent` METAR draft,
  and the AWC sweep has missed it for 3 cycles. Its `post_error` says "NWS warning", which is worth a look
  when checking that path.
- Operator: when P_metar_card ships, include the "Arpt" case. Station names come from a database field and
  need normalising before they reach copy.
- Infra (carried): `gh` token invalid; gist writes 403 at the proxy. Gist reject, `gh pr` and
  `ROUTINE_BEACON` writes blocked.

---

## 2026-11-21 — Daily corpus grading (1 fresh draft; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 21 12:37Z, `_state_rev` 3442,
`publication_control.enabled=true`). 2 pending: fresh `draft_20261121_123609_62` (`observed_metar_contrast`,
created Nov 21 12:36Z, ~2.5h old at grading, score 80, held `automatic_text_over_200_scalars`) and
`draft_20261118_143656_56` (Sarh/Yakutsk, graded B Nov 18, not re-graded).

**Since the Nov 20 pull:** Shepherd Bay/Tete rejected `awc_source_window_elapsed`. No new posts and no
drafts created and rejected between pulls. METAR pairs posted: still 2 of 11.

**Staleness:** Sarh/Yakutsk is now ~72.5h old with a dated observation ("14:00 UTC, 18 Nov"). It's a strict
candidate for the 2nd cycle running. The AWC sweep has now cleared five other METAR drafts but still not
this one, the only one with `publish_outcome: not_sent`. That supports Nov 20's guess that a failed publish
attempt exempts a draft from the sweep. Gist write 403 again ("Gist writes are not permitted through this
proxy"); reject skipped.

**Grade distribution (fresh):** 0 A / 1 B / 0 C / 0 D-F. **A-rate 0% (n=1)**; bar not cleared.

**Headline finding:** the card skeleton is now 7 for 7. Mixed precision is gone (both readings whole
degrees), and Magadan is a new cold anchor. But Tete is the warm half again, ~23h after Shepherd Bay/Tete.
So the repeat-anchor problem isn't just Yakutsk: either end of the pair can recur.

### B
**[2] Tete / Magadan observed_metar_contrast (score 80)** — "Tete airport, Mozambique: 42°C; Magadan/Sokol
airport, Russia: −31°C — a 73°C airport gap at 12:00 UTC, 21 Nov." + source URL.
- Violation: yes. 42°C in the Zambezi valley and −31°C on the Sea of Okhotsk coast in the same hour.
- Benign: yes. Flat, no record claim, scope held to two observations.
- Setup→punchline: correct (readings, then gap). Mechanic: deadpan juxtaposition / pure data delivery.
- Wodehouse: clean. Whole degrees on both sides, so the "73°C" gap reads as a fact, not a calculation.
  Fixes Nov 20's "68.2°C".
- Caps: same colon-label card; "airport" ×3; "airport gap" noun stack. "Magadan/Sokol" is the official
  station name pasted in with a slash, the 2nd time after "Nouakchott/Oumtounsy" (Nov 19). Nothing past
  the gap.
- Grade parity with Sarh/Nouakchott/Shepherd Bay (B). Clean precision and a new cold anchor, offset by
  the slash name and the repeat warm anchor.

### Carry-over (not re-graded)
- Sarh/Yakutsk — B (Nov 18). ~72.5h old; strict staleness candidate, 2nd cycle (see above).

### Patterns
1. **P_metar_card +1 cycle (4 graded cycles).** 7/7 METAR drafts since Nov 18 on the card layout, every
   graded instance B. The station-name slash is a 2nd instance; the proposed fix already covers it
   ("name each place once, as a place").
2. **P_event_sat +1 cycle, warm-anchor subtype.** Tete is the warm half of 2 pairs in ~23h (Shepherd Bay
   Nov 20 13:42Z, Magadan Nov 21 12:36Z). The Nov 18 addendum keys on "the anchor station"; the fix should
   key on both stations of the pair. Yakutsk 9/11.
3. **P_close +1 (weak).** Ends on the gap again. Same caveat as before; folded into P_metar_card's fix.
4. Mixed-precision gap (Nov 20) did not recur. One instance, not a proposal; the rounding line in
   P_metar_card's fix stays.
5. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade
   mechanic to log.

### Followups
- **Operator: Sarh/Yakutsk is ~72h old** with a dated observation. Reject from the dashboard, and check
  whether `not_sent` drafts are excluded from the `awc_source_window_elapsed` sweep. It's now the only
  METAR draft the sweep has missed, 2 cycles running.
- Operator: when P_event_sat ships, key the METAR repeat window on both stations, not only the cold one.
- Infra (carried): `gh` token invalid; gist writes 403 at the proxy. Gist reject, `gh pr` and
  `ROUTINE_BEACON` writes blocked.

---

## 2026-11-20 — Daily corpus grading (1 fresh draft; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 20 13:43Z, `_state_rev` 3425,
`publication_control.enabled=true`). 2 pending: fresh `draft_20261120_134223_61` (`observed_metar_contrast`,
created Nov 20 13:42Z, ~1.5h old at grading, score 80, held `automatic_text_over_200_scalars`) and
`draft_20261118_143656_56` (Sarh/Yakutsk, graded B Nov 18, not re-graded).

**Since the Nov 19 pull:** Nouakchott/Yakutsk rejected `awc_source_window_elapsed` (Nov 19 20:36Z).
San José de Chiquitos/Yakutsk created Nov 19 20:36Z and rejected the same way 23:04Z — never pending at a
pull, not graded. **Kununurra/Yakutsk posted again** (`draft_20261120_070904_60`, auto, Nov 20 07:10Z):
"Yakutsk airport, Russia: −33°C; Kununurra airport, Australia: 40°C — a 73°C airport gap at 06:30 UTC,
20 Nov." Same pair as the Nov 19 01:56Z post, ~29h apart. The writer's own reasoning cleared it as "gap
widened 69°C → 73°C … a material update". METAR pairs posted: 2 of 10.

**Staleness:** Sarh/Yakutsk is ~48.5h old with a dated observation ("14:00 UTC, 18 Nov"), so it's the first
strict candidate since Nov 15. The bot's AWC window sweep cleared Nouakchott and San José within ~8h but
has not cleared Sarh. Sarh is the only METAR draft carrying a failed publish attempt (`publish_outcome:
not_sent`, `awc_current_source_unavailable`), so a failed attempt may exempt a draft from the sweep.
Gist write 403 ("Gist writes are not permitted through this proxy"); reject skipped.

**Grade distribution (fresh):** 0 A / 1 B / 0 C / 0 D-F. **A-rate 0% (n=1)**; bar not cleared.

**Headline finding:** first METAR pair without Yakutsk (now 9 of 10), but the layout hasn't moved: six
METAR drafts in a row (Sarh, Kununurra ×2, Nouakchott, San José, Shepherd Bay) use the same colon-label
card. It's clean and grades B every time, so the card itself is now the B ceiling for this type.

### B
**[1] Shepherd Bay / Tete observed_metar_contrast (score 80)** — "Shepherd Bay airport, Canada: −28.2°C;
Tete airport, Mozambique: 40°C — a 68.2°C airport gap at 13:00 UTC, 20 Nov." + source URL.
- Violation: yes — Nunavut at −28°C and the Zambezi valley at 40°C in the same hour.
- Benign: yes — flat, no record claim, scope held to two observations.
- Setup→punchline: correct (readings, then gap). Mechanic: deadpan juxtaposition / pure data delivery.
- Wodehouse: mostly clean. One new cost: mixed precision. One reading has a decimal and one doesn't, so
  the gap comes out "68.2°C", which reads like a calculator result rather than a fact. "−28°C … 40°C —
  a 68°C gap" is the same claim with the arithmetic hidden.
- Caps: same card skeleton; "airport" ×3; "airport gap" noun stack. Smallest gap of the ten pairs, posted
  ~6.5h after a 73°C one, so on the feed it reads as a step down.
- Plus: a new cold anchor. Breaks the Yakutsk run, and Shepherd Bay is a real place most readers can't
  picture, which helps the juxtaposition.
- Grade parity with Sarh/Nouakchott (B). The new anchor and the decimal roughly cancel.

### Carry-over (not re-graded)
- Sarh/Yakutsk — B (Nov 18). ~48.5h old; strict staleness candidate (see above).

### Patterns
1. **Card skeleton promoted to proposal (P_metar_card).** 6/6 consecutive METAR drafts, 3 graded cycles
   (Nov 18, 19, 20), 2 posted. Every graded instance is a B, held there by the same things: the
   field-value layout, "airport" ×3 and nothing past the gap. The Mount Isa sentence form (Nov 18, not
   graded) is the only variant on record.
2. **P_event_sat +1 cycle.** Same airport pair (Kununurra/Yakutsk) on the timeline twice in ~29h. The
   writer justified the repeat as material because the gap widened by 4°C. Yakutsk 9/10. The fix already
   drafted (one pair per anchor station per 24h) would have held it.
3. **P_close +1 (weak).** Ends on the gap again. Same caveat as before; folded into P_metar_card's fix.
4. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No A-grade
   mechanic to log.

### Followups
- **Operator: Sarh/Yakutsk is >48h** with a dated observation. Reject from the dashboard. Also check
  whether `not_sent` drafts are excluded from the `awc_source_window_elapsed` sweep; this is the only
  METAR draft the sweep hasn't cleared.
- Operator: Kununurra/Yakutsk is now on the feed twice. Before the next auto-post, decide whether
  "gap widened" should count as material for a repeat pair.
- Operator: round both METAR readings to the same precision (integer) before the gap is computed.
- Infra (carried): `gh` token invalid; gist writes 403 at the proxy. Gist reject, `gh pr` and
  `ROUTINE_BEACON` writes all blocked.

---

## 2026-11-19 — Daily corpus grading (1 fresh draft; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 19 13:52Z, `_state_rev` 3410,
`publication_control.enabled=true`). 2 pending: `draft_20261118_143656_56` (Sarh/Yakutsk, graded B
Nov 18, not re-graded) and fresh `draft_20261119_125829_58` (`observed_metar_contrast`, created
Nov 19 12:58Z, ~2h old at grading, score 80). Fresh draft held from auto-publish
(`automatic_text_hold: automatic_text_over_200_scalars`; policy `armed_auto`, mode manual).

**Publish path: first METAR pair posted.** `draft_20261119_015524_57` (Yakutsk −35°C / Kununurra 34°C,
"a 69°C airport gap at 01:30 UTC, 19 Nov.") auto-published Nov 19 01:56Z (`publish_outcome:
confirmed`, ~85s after creation). Ends the 0-for-5 run logged Nov 18 — now 1 of 7. It went straight
from creation to posted, so it never sat in pending at a pull and isn't graded into the A-rate.
Sarh/Yakutsk is still pending with its Nov 18 `awc_current_source_unavailable` error and no retry.

**Staleness:** none. Sarh is ~24h old (dated observation, "14:00 UTC, 18 Nov"), under the 48h line.
Fresh draft ~2h old.

**Grade distribution (fresh):** 0 A / 1 B / 0 C / 0 D-F. **A-rate 0% (n=1)**; bar not cleared.

**Headline finding:** the skeleton has settled — on the weaker form. Nov 18's "4 skeletons in 5
drafts" is now 3 identical colon-label cards in a row (Sarh, Kununurra, Nouakchott): "A airport,
Country: X°C; B airport, Country: Y°C — a Z°C airport gap at HH:MM UTC, DD Mon." The Mount Isa sentence
shape ("logged … while … hit … a 74°C gap at the same hour") hasn't come back. Yakutsk is the cold
half of 7/7 pairs, 3 of them in the last 22h, one now on the timeline.

### B
**[2] Nouakchott / Yakutsk observed_metar_contrast (score 80)** — "Nouakchott/Oumtounsy airport,
Mauritania: 37°C; Yakutsk airport, Russia: −35°C — a 72°C airport gap at 12:30 UTC, 19 Nov." + source URL.
- Violation: yes — 37°C and −35°C at the same half-hour.
- Benign: yes — flat, no adjectives, no record claim; matches the two-observation scope.
- Setup→punchline: correct (readings, then gap). Mechanic: deadpan juxtaposition / pure data delivery.
- Wodehouse: clean. Exact figures, one derived number, no restate.
- Caps: same data-card layout as Sarh; "airport" ×3 again, "airport gap" noun stack again. New
  wrinkle: "Nouakchott/Oumtounsy" — the station's official name pasted in with a slash, which reads
  as a field value, not a place. "Nouakchott airport" would do. No close past the gap.
- Grade parity with Sarh (B): same skeleton, same strengths; the slash name is a small extra cost,
  not a full step.

### Carry-over (not re-graded)
- [1] Sarh/Yakutsk — B (Nov 18). ~24h old; the AWC reread failed Nov 18 14:38Z and nothing has
  retried it. Probably ages out on `awc_source_window_elapsed` like the four before it.

### Patterns
1. **Skeleton convergence on the card form (n=3).** Nov 18 closed the telegraphic-skeleton watch as
   "not a template". Three in a row since then use one layout, including the posted one. Watch
   reopened. Not a proposal yet: the form is Wodehouse-clean and grades B, and the fix (prefer the
   Mount Isa sentence form) is already in the Nov 18 followups.
2. **P_event_sat +1 cycle.** Yakutsk anchor: 7/7 METAR pairs since Nov 17, 3 inside 22h
   (Sarh Nov 18 14:36Z, Kununurra Nov 19 01:55Z [posted], Nouakchott Nov 19 12:58Z). With one live,
   the next Yakutsk pair to post will read as a repeat on the feed. The Nov 18 addendum (one pair per
   anchor station per 24h) would have held the Nouakchott draft.
3. **P_close +1 (weak).** Ends on the gap again. Same caveat as Nov 18: for a pure juxtaposition the
   gap may be the right close.
4. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No P4
   violations. No A-grade mechanic to log.

### Followups
- **Operator: METAR pair now posting (1/7).** Kununurra/Yakutsk went out 01:56Z. Next, look at the
  feed before another Yakutsk pair posts. Nouakchott/Yakutsk is held by `automatic_text_over_200_scalars`,
  so it won't auto-publish; reject it or post it by hand.
- Operator: Sarh/Yakutsk still pending ~24h after its failed reread. Reject, or confirm the AWC
  sweep will clear it.
- Operator (carried): if this type stays on, pin the sentence form and the station display name
  (drop the "/Oumtounsy"-style official suffix).
- Infra (carried): `gh` token invalid ("Failed to log in to github.com using token (GH_TOKEN)") — gist
  write, `gh pr` and `ROUTINE_BEACON` write all blocked.

---

## 2026-11-18 — Daily corpus grading (1 fresh draft)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 18 14:38Z). 1 pending, fresh:
`draft_20261118_143656_56` (`observed_metar_contrast`, created Nov 18 14:36Z, <1h old at grading,
score 80). Yesterday's Saint Louis/Yakutsk draft left the queue — rejected `awc_source_window_elapsed`.
Three more METAR-pair drafts were created and rejected between pulls (Neiva/Yakutsk Nov 17 23:34Z,
Mount Isa/Yakutsk Nov 18 04:44Z, Kununurra/Yakutsk Nov 18 07:18Z), all `awc_source_window_elapsed`.
They never sat in pending at a grading pull, so they're logged below as context, not in the A-rate.

**Publish path:** today's draft is `armed_auto` (`observed_airport_pair`, `can_auto_approve: true`)
but its 14:38Z publish attempt returned `not_sent` — `post_error`: "NWS warning needs fresh source
review: awc_current_source_unavailable". **0 of 5 METAR-pair drafts have posted.** Four aged out on
the AWC source window; the fifth failed the current-source reread. Unless the reread recovers inside
the window, this one goes the same way.

**Staleness:** none. Observed reading, <1h old.

**Grade distribution (fresh):** 0 A / 1 B / 0 C / 0 D-F. **A-rate 0% (n=1)**; bar not cleared.

**Headline finding:** the writer isn't locked into a template for this type — 5 drafts, 4 different
skeletons. Today's version puts the readings first and the gap last, which fixes yesterday's inverted
setup→punchline. But the colon-label layout ("Sarh airport, Chad: 40°C; Yakutsk airport, Russia:
−38°C") is still a data card, and "a 78°C airport gap" stacks nouns. Yakutsk is the cold half of all
five pairs.

### B
**[1] Sarh / Yakutsk observed_metar_contrast (score 80)** — "Sarh airport, Chad: 40°C; Yakutsk
airport, Russia: −38°C — a 78°C airport gap at 14:00 UTC, 18 Nov." + source URL.
- Violation: yes — 40°C and −38°C at the same minute.
- Benign: yes — no adjectives, no record claim, scoped to two observations.
- Setup→punchline: correct this time. Readings set up, the gap lands after the dash.
- Mechanic: deadpan juxtaposition / pure data delivery. Wodehouse-clean: exact figures, no restate,
  no math-out-loud beyond the single derived gap.
- Caps: "airport" three times (twice in labels, once as an adjective on "gap"); "airport gap" is a
  noun stack that reads like a field name. Colon-label + semicolon format is a spreadsheet row. No
  close beyond the gap — for this type the gap may be the right close, so P_close is weak here.
- Best version in the set is the rejected Mount Isa draft: "Yakutsk airport (Russia) logged −36°C
  while Mount Isa airport (Australia) hit 38°C — a 74°C gap at the same hour." Full sentence, verbs
  ("logged"/"hit"), gap last, no repeat. That's the shape to keep for this type.

### Context — METAR-pair drafts rejected between pulls (not graded into A-rate)
| created | text skeleton | note |
|---|---|---|
| Nov 17 23:34Z | "74°C gap at 23:00 UTC 17 Nov: Neiva/Salas airport, Colombia 34°C; Yakutsk … −40°C — same hour, two METAR observations." | gap-first, like Saint Louis; appended scope clause |
| Nov 18 04:44Z | "At 04:30 UTC on 18 Nov, Yakutsk airport (Russia) logged −36°C while Mount Isa airport (Australia) hit 38°C — a 74°C gap at the same hour." | sentence form; best of the five |
| Nov 18 07:18Z | "At 07:00 UTC on 18 Nov, Yakutsk airport (Russia) read −36°C while Kununurra airport (Australia) read +39°C — a 75°C gap at the same hour (NOAA METAR)." | same as Mount Isa; "read/read" flat, "+39°C" sign prefix back |

### Patterns
1. **Telegraphic-skeleton watch (opened Nov 17): closed.** Not a fixed template — 4 skeletons in 5
   drafts. The variance is the issue now: sentence form (Mount Isa) is clearly stronger than the
   data-card forms, and nothing pins the writer to it.
2. **P_event_sat +1 cycle (new subtype: fixed anchor station).** Yakutsk is the cold half of 5/5
   METAR pairs in ~25h. Each draft is a different event_id, so dedupe doesn't see it; on the feed it
   would read as the same tweet with the warm city swapped. Logged under P_event_sat rather than a new
   proposal.
3. **P_close +1 (weak).** No close past the gap. For a pure juxtaposition the gap probably is the
   punchline; flagged so the operator can decide whether this type should be exempt.
4. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No P4
   violations. No named humor move beyond deadpan juxtaposition (P5 not observed → archived).

### Followups
- **Operator: METAR-pair publish path is 0 for 5.** Four aged out on `awc_source_window_elapsed`; today's
  failed the current-source reread (`awc_current_source_unavailable`). Either the source window is
  shorter than the writer→review→publish latency or the AWC reread is failing. The voice work on this
  type doesn't matter until one posts.
- Operator: if METAR pairs stay on, consider pinning the Mount Isa sentence shape ("A logged X while B
  hit Y — a Z gap at the same hour") and rotating the cold anchor so Yakutsk isn't in every pair.
- Infra (carried): `gh` token invalid — gist write, PR edit via `gh`, and `ROUTINE_BEACON` write all blocked.
- Operator (carried): `daily-plan-current` (PR #207) still unmerged.

---

## 2026-11-17 — Daily corpus grading (1 fresh draft)

**Context:** Gist read via git-clone path (success). 1 pending, fresh: `draft_20261117_131754_52`
(`observed_metar_contrast`, created Nov 17 13:17Z, ~2h old at grading, score 80). **First
`observed_metar_contrast` draft in the corpus.** Ends a 7-cycle no-fresh-draft run (Nov 10–16).
Held from auto-publish (`automatic_text_hold: automatic_text_over_200_scalars`; policy `armed_auto`,
mode manual).

**Staleness:** none. Observed reading, ~2h old; no forecast day to elapse. Nothing to reject.

**Grade distribution (fresh):** 0 A / 1 B / 0 C / 0 D-F. **A-rate 0% (n=1)**; bar not cleared.

**Headline finding:** the new type's skeleton is a data-feed line, not a sentence. The contrast
itself is a sound benign violation (same minute, 77°C apart) and the writer doesn't try to sell it —
Wodehouse-clean. But slash-separated, sign-prefixed figures ("+39°C / −38°C") read as a ticker, and
there is no close.

### B
**[1] Saint Louis / Yakutsk observed_metar_contrast (score 80)** — "77°C gap at 13:00 UTC 17 Nov:
Saint Louis airport, Senegal +39°C / Yakutsk airport, Russia −38°C (NOAA METAR observations)." + source URL.
- Violation: yes — simultaneous 39°C and −38°C on one planet is the setup and the punchline at once.
- Benign: yes — flat register, no adjectives, scoped to "two reported observations" (matches bundle
  `claim_scope`, no record claim).
- Setup→punchline: inverted — the gap (derived figure) leads, the readings follow. Defensible; the gap
  is the hook. The juxtaposition is the mechanic (deadpan/pure data delivery).
- Wodehouse: clean. Exact figures, no restate, no math-out-loud, no poetry.
- Caps: telegraphic slash syntax and "+39°C" sign notation read as a data feed rather than the voice;
  "airport" twice; no close. The more surprising half — 39°C at a coastal Senegal station in
  mid-November — is left unremarked, but the bundle carries no normal for it, so not a writer strand.
- Source URL in tweet text is by design for this type (`docs/AWC_OBSERVATIONS.md`: exact target
  citation required), unlike the Jul 3 Typhoon Bavi leak. Not graded against.

### Patterns
1. **P_close** +1 cycle (closeless data delivery; same shape as Nov 4/9 hot10).
2. New type, n=1: telegraphic contrast skeleton ("N°C gap at HH:MM UTC DD Mon: A +x / B −y (source)").
   Logged as a watch, not a proposal; needs a second draft to tell template from one-off.
3. No era-anchor, political-anchor, banned-opener (P3 regex) or plant-comparison hits. No P4 violations.

### Followups
- Operator: Saint Louis/Yakutsk is clean and same-day; post or reject manually (it won't auto-publish).
- Operator: if this pair type will run often, consider whether the slash format is the intended
  house style before it accumulates.

---

## 2026-11-16 — Daily corpus grading (0 fresh drafts; queue empty)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 16 12:11Z, `_state_rev` 3362 — bot
running, `publication_control.enabled=true`, epoch `live-20261030…`). **0 pending.** 52 drafts in state:
45 posted, 7 rejected. Shymkent hot10 (`draft_20261108_180324_55`, B Nov 9) moved to `rejected` at
Nov 15 18:56Z — the bot's 7-day TTL sweep, as forecast yesterday. Rejected count fell 8→7 net, so two
older rejected records were also pruned from state.

**Why the queue is dry:** still zero new drafts of any status since the Nov 13 06:15Z
monthly_climate_report (~81h). Run history shows candidates are reaching selection but are held:
`automatic_selection` reports 9 candidates at 06:16Z and 4 at 12:02Z, all `held_manual_types`
(absolute_extreme ×1, fire ×8 / ×3), 0 auto-eligible. One writer attempt in the last 24h
(water_levels, Nov 15 23:21Z) left no draft in state. `open_meteo_extreme_signals` reports `degraded`
every alerts run (ghcn verification `diff_missing:1`). So the drought is policy holds + no hot10
trigger, not a dead scheduler.

**Staleness:** nothing pending — no candidates.

**A-rate:** N/A (no fresh drafts). Last graded cycle: 0% (n=1, Nov 9).

### Patterns
1. No new graded evidence for any active proposal. 7th consecutive no-fresh-draft cycle (Nov 10–16).
2. First fully empty queue since Oct 30. With auto-publish on and fire/absolute_extreme held
   manual-only, the pending queue — the only thing this routine grades — gets nothing unless an
   operator promotes a held candidate.

### Followups
- Operator: the held fire/absolute_extreme candidates are where today's drafts would be. If you want
  grading signal, promote one or more through the manual path.
- Operator: `open_meteo_extreme_signals` degraded on every alerts run Nov 15–16 (ghcn `diff_missing:1`).
- Operator (carried): decide whether this routine should grade `posted` drafts from the last 24h.
- Operator (carried): `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-07-06.
- Infra (carried): `gh` token in the routine env is invalid — blocks gist write, PR create/edit, and the
  `ROUTINE_BEACON` variable write.

## 2026-11-15 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 15 11:28Z, `_state_rev` 3345 — bot
is running, `publication_control.enabled=true`, epoch `live-20261030…`). 1 pending:
`draft_20261108_180324_55` (Shymkent hot10, B Nov 9) — same id/text/score, not re-graded. 54 drafts in
state: 45 posted, 8 rejected, 1 pending — identical counts to Nov 14.

**Why the queue is dry:** no draft has entered state since the Nov 13 06:15Z monthly_climate_report.
No auto-publishes either — hot10 skeleton watch holds at n=5. Second straight day of zero intake, not
just zero pending.

**Staleness (~15:10 UTC Nov 15):** Shymkent ~165h, "Sunday" (Nov 8) elapsed — strict bulk-reject
candidate, 7th day running. Gist write skipped (`gh` token invalid). Bot's `staleness_ttl_7d` sweep is
due ~18:03Z today; next cycle should find the queue empty.

**A-rate:** N/A (no fresh drafts). Last graded cycle: 0% (n=1, Nov 9).

### Patterns
1. No new graded evidence for any active proposal. 6th consecutive no-fresh-draft cycle (Nov 10–15).
2. Intake has been zero for ~57h. Under auto-publish this is the only signal the routine can see;
   whether that's a quiet weather window or a stalled writer path isn't visible from state alone.

### Followups
- Operator: confirm the zero-intake stretch since Nov 13 is signal-driven, not a pipeline stall.
- Operator (carried): decide whether this routine should grade `posted` drafts from the last 24h.
- Operator (carried): `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-07-06.
- Infra (carried): `gh` token in the routine env is invalid — blocks gist write, PR create/edit, and the
  `ROUTINE_BEACON` variable write.

## 2026-11-14 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 14 15:04Z — bot is running,
`publication_control.enabled=true`, epoch `live-20261030…`). 1 pending: `draft_20261108_180324_55`
(Shymkent hot10, B Nov 9) — same id/text/score, not re-graded. 54 drafts in state: 45 posted,
8 rejected, 1 pending.

**Why the queue is dry:** nothing new entered the draft list since the Nov 13 06:15Z
monthly_climate_report (already logged Nov 13). No new auto-published drafts either — the hot10
skeleton watch stays at n=5. Latest run_history entries are `auto_publish_due` sweeps with "No drafts
due for auto-approval."

**Staleness (~15:05 UTC Nov 14):** Shymkent ~141h, "Sunday" (Nov 8) elapsed — strict bulk-reject
candidate, 6th day running. Gist write skipped (`gh` token invalid). Bot's 7d TTL sweep should clear it
~Nov 15 18:03Z.

**A-rate:** N/A (no fresh drafts). Last graded cycle: 0% (n=1, Nov 9).

### Patterns
1. No new graded evidence for any active proposal. 5th consecutive no-fresh-draft cycle (Nov 10–14).
2. First day since Nov 9 with no auto-published draft either — intake itself was quiet, not just
   bypassing pending.

### Followups
- Operator: reject Shymkent via dashboard, or let TTL clear it Nov 15.
- Operator (carried): decide whether this routine should grade `posted` drafts from the last 24h —
  under auto-publish, pending-only grading measures almost nothing.
- Operator (carried): `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-07-06.
- Infra (carried): `gh` token in the routine env is invalid — blocks gist write, PR create/edit, and the
  `ROUTINE_BEACON` variable write.

## 2026-11-13 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 13 12:11Z). 1 pending:
`draft_20261108_180324_55` (Shymkent hot10, B Nov 9) — same id/text/score, not re-graded. Riyadh dust_event
(`draft_20261105_121936_65`, B- Nov 6) left the queue: `rejected_reason: staleness_ttl_7d`, rejected
Nov 12 16:52Z — the bot's own 7d TTL sweep, not an operator action.

**Why the queue is dry:** same as Nov 12 — auto-publish (`publication_control.enabled=true`, epoch
`live-20261030…`) routes new drafts straight to posted. Two more since the last run, not graded here
(routine grades pending only):
- Tunis hot10, Nov 12 21:06Z: "Tunis, Tunisia is forecast to reach 32.1°C Thursday — 10.6°C above its
  November normal, the largest departure among 417 sampled cities (Open-Meteo/Meteostat)." Same skeleton
  as Verkhoyansk / Shymkent / Ulan Bator ×2 — hot10 convergence watch now **n=5 consecutive**, 3 live.
- monthly_climate_report, Nov 13 06:20Z: "October 2026 was the warmest October on record in Copernicus/ERA5
  data — 1.75°C above the 1850–1900 pre-industrial average, 0.9°C above the 1991–2020 baseline." Pure data
  delivery, source URL on its own line. Has `approved_at`/`publish_requested_at` (dashboard path), so the
  operator saw it before it went out.

**Staleness (~16:00 UTC Nov 13):** Shymkent ~118h, "Sunday" (Nov 8) elapsed — strict bulk-reject
candidate. Gist write skipped (`gh` token invalid). The 7d TTL sweep should clear it ~Nov 15 18:03Z if the
operator doesn't first.

**A-rate:** N/A (no fresh drafts). Last graded cycle: 0% (n=1, Nov 9).

### Patterns
1. No new graded evidence for any active proposal.
2. hot10 skeleton (watch, n=5): "[City] is forecast to [hit/reach] X°C [Day] — Y°C above its November
   normal …, the largest departure among 417 sampled cities (Open-Meteo/Meteostat[, forecast])." Tunis drops
   the trailing ", forecast" — only variation in five drafts. Pure data delivery is valid, but five
   identical frames in a row on a live account is the template-convergence failure P6/P7/P9 named for
   other types. Logged as a watch, not a proposal: the evidence is auto-published, not graded.
3. TTL sweep is now doing the staleness job this routine can't (Riyadh cleared at 7d). Strict 48h policy
   still unenforced for the 2–7d window.

### Followups
- Operator: reject Shymkent via dashboard (forecast day elapsed), or let TTL clear it Nov 15.
- Operator: auto-published drafts bypass grading — 5 hot10 + 1 monthly report since Nov 9 have no corpus
  grade. Decide whether this routine should grade `posted` drafts from the last 24h too.
- Operator: `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-07-06.

## 2026-11-12 — Daily corpus grading (0 fresh drafts; 2 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success; gist HEAD Nov 12 13:14Z). 2 pending, exact match to
Nov 11: `draft_20261105_121936_65` (Riyadh dust_event, B- Nov 6) and `draft_20261108_180324_55` (Shymkent
hot10, B Nov 9) — same ids/text/scores, not re-graded.

**Why the queue is dry:** not an intake drought. Two newer `hot10` drafts were created and auto-published
without passing through pending (`publication_control.enabled=true`, live epoch since Oct 30): Ulan Bator
Nov 9 22:27Z ("forecast to hit 9.7°C Tuesday — 14.2°C above its November normal …") and Ulan Bator Nov 10
19:48Z ("forecast to reach 8.4°C Wednesday — 12.9°C above its November normal …"). Not graded here (routine
grades pending only), but both reuse the Verkhoyansk/Shymkent hot10 skeleton verbatim — template-convergence
watch now n=4 across 4 consecutive hot10 drafts, two of them already live. Same location two days running.

**Staleness (~15:00 UTC Nov 12):** both strict bulk-reject candidates — Riyadh ~7.1d ("Thursday", Nov 5),
Shymkent ~93h ("Sunday", Nov 8). Gist write skipped (`gh` token invalid).

**A-rate:** N/A (no fresh drafts). Last graded cycle: 0% (n=1, Nov 9).

### Patterns
1. No new graded evidence for any active proposal.
2. hot10 skeleton convergence (watch, n=4, incl. 2 auto-published): "[City] is forecast to [hit/reach] X°C
   [Day] — Y°C above its November normal …, the largest departure among N sampled cities
   (Open-Meteo/Meteostat, forecast)." If the operator wants this graded, auto-published posts need a
   corpus path; logged only.
3. State gist still logging `state_size` warnings (7.89 MB at 13:14Z, up from 7.79 MB Nov 11).

### Followups
- Operator: reject Riyadh and Shymkent via dashboard (forecast days elapsed).
- Operator: decide whether auto-published drafts should be graded — the pending queue no longer
  reflects writer output while auto-publish is enabled.
- Operator: `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-07-06.

## 2026-11-11 — Daily corpus grading (0 fresh drafts; 2 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success). 2 pending: `draft_20261105_121936_65` (Riyadh
dust_event, B- Nov 6) and `draft_20261108_180324_55` (Shymkent hot10, B Nov 9) — same ids/text, not
re-graded. Verkhoyansk hot10 (B, Nov 4) has left the queue (cause unconfirmed; likely operator reject or
TTL sweep). No new pending drafts since Nov 8 18:03Z (~2.9 days).

**Staleness (~15:00 UTC Nov 11):** both now strict bulk-reject candidates — Riyadh ~6.1d ("Thursday",
Nov 5 elapsed), Shymkent ~69h ("Sunday", Nov 8 elapsed). Gist write skipped (`gh` token invalid).

**A-rate:** N/A (no fresh drafts). Last graded cycle: 0% (n=1, Nov 9).

### Patterns
No new evidence for any active proposal. Infra note: the state gist logs repeated `state_size` warnings
(7.79 MB, "approaching gist inline cliff") through Nov 11 08:22Z — if it crosses the cliff, this routine's
git-clone read path may still work but the bot's own writes may not; operator should check.

### Followups
- Operator: reject Riyadh and Shymkent via dashboard (forecast days elapsed).
- Operator: `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-07-06.

## 2026-11-10 — Daily corpus grading (0 fresh drafts; 3 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success). 3 pending, exact match to Nov 9's queue: Verkhoyansk
hot10 (B, Nov 4), Riyadh dust_event (B-, Nov 5), Shymkent hot10 (B, Nov 8). No re-grading; grades stand.

**Staleness (~15:00 UTC Nov 10):** Verkhoyansk (~6.5d, "Wednesday") and Riyadh (~5.1d, "Thursday") are
strict bulk-reject candidates (>48h, forecast day elapsed). Shymkent is ~45h (crosses 48h at ~18:00Z today;
"Sunday" already elapsed). Gist write skipped: `gh` token invalid and gist API path blocked by the sandbox.

**A-rate:** N/A (no fresh drafts). Last graded cycle: 0% (n=1, Nov 9).

### Patterns
No new evidence for any active proposal; queue static for 24h (cycle-cadence note only).

## 2026-11-09 — Daily corpus grading (1 fresh draft; 2 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success). 3 pending: `draft_20261104_022119_64` (Verkhoyansk
hot10, B Nov 4) and `draft_20261105_121936_65` (Riyadh dust_event, B- Nov 6) — same ids/text, not
re-graded. **1 fresh:** `hot10` Shymkent (created Nov 8 18:03Z, ~21h old).

**Staleness (~15:00 UTC Nov 9):** Verkhoyansk (~5.5d, "Wednesday") and Riyadh (~3.1d, "Thursday") are strict
candidates (>48h, forecast day elapsed). Shymkent is <48h but its "Sunday" (Nov 8) forecast day has
already elapsed; it crosses the threshold Nov 10. Gist write skipped (`gh` token invalid; gist API
blocked by sandbox proxy).

**Grade distribution (fresh):** 0 A / 1 B / 0 C. **A-rate 0% (n=1)**; bar not cleared.

### B
**[3] Shymkent hot10 (score 87)** — "Shymkent, Kazakhstan is forecast to hit 27°C Sunday — 14.7°C above
its November normal, the largest departure among 417 sampled cities (Open-Meteo/Meteostat, forecast)."
Pure data delivery, valid register: forecast status and sample scope stated, no banned opener, no
Wodehouse violation. Violation is real but milder than Verkhoyansk (27°C is a warm day, not a
physically strange one) and the normal is left implicit (~12.3°C), so the reader does the subtraction.
Ends on a parenthetical source tag, not a close. Capped at B; arguably the low end of B.

### Patterns
1. **P_close** +1 cycle (hot10 closeless, 2nd consecutive hot10 draft; 0 positive).
2. Template convergence watch: Shymkent and Verkhoyansk share an identical skeleton ("is forecast to
   [verb] X — Y°C above its November normal, the largest departure among N sampled cities
   (Open-Meteo/Meteostat, forecast)"). n=2, logged only; not yet a proposal.
3. No era-anchor, political-anchor, banned-opener or plant-comparison hits.

### Followups
- Operator: reject Verkhoyansk and Riyadh (forecast days elapsed); Shymkent next cycle.
- Operator: `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-06-08.

---

## 2026-11-08 — Daily corpus grading (0 fresh drafts; 2 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success). 2 pending, both already graded: `draft_20261104_022119_64`
(Verkhoyansk hot10, B Nov 4) and `draft_20261105_121936_65` (Riyadh dust_event, B- Nov 6) — same ids/text/scores,
not re-graded. Brazil fire (Oct 31, B-) is gone from the queue (cause unconfirmed). No new drafts since Nov 5 12:19Z.

**Staleness (~Nov 8):** Both now strict bulk-reject candidates (>48h, dated forecast day elapsed):
Verkhoyansk ~4.5d ("Wednesday", Nov 4); Riyadh ~2.5d ("Thursday", Nov 5). Gist write attempted/skipped
(`gh` token invalid; gist API blocked) — operator should reject via dashboard.

**Grade distribution:** none fresh. No proposal evidence updates. `daily-plan-current` remains unmerged to `main`.

---

## 2026-11-06 — Daily corpus grading (1 fresh draft; 2 carry-overs from Oct 31 / Nov 4, previously graded)

**Context:** Gist read via git-clone path (success). 3 pending: `draft_20261031_032828_68` (Brazil fire,
B- Oct 31) and `draft_20261104_022119_64` (Verkhoyansk hot10, B Nov 4) — same ids/text, not re-graded.
**1 fresh:** `draft_20261105_121936_65`, `dust_event` (created Nov 5 12:19Z).

**Staleness (~15:00 UTC Nov 6):** Brazil fire ~132h, past-tense/dated — not a strict candidate, but
low news value. Verkhoyansk ~109h, "Wednesday" (Nov 4) forecast day now elapsed — strict candidate
(>48h, dated forecast). Riyadh dust ~27h, "Thursday" (Nov 5) peak day elapsed but under 48h — watch
next cycle. Gist write skipped (`gh` token invalid; gist API blocked by sandbox proxy).

**Grade distribution (fresh):** 0 A / 0 B / 1 B-. **A-rate 0% (n=1)**; bar not cleared.

### B-
**[3] Riyadh dust_event (score 78)** — "dust is forecast to peak near 6,015 µg/m³ Thursday, with PM10
averaging ~55× the WHO 24-hour guideline — CAMS model forecast, not station-measured." WHO multiple
stated unprompted (55×45 = 2,475 µg/m³ mean, checks; P_dust counter-evidence, 3rd consecutive dust
cycle). Peak-vs-mean gap is the implicit violation and the setup is strong, but the draft spends its
close on a source disclaimer — same subtype as Urumqi Oct 31 (C+) and Riyadh Oct 31 [B-]. "near 6,015"
hedges an exact figure (mild P4). No mechanism named (no source region, no why-now). Pure data
delivery, valid register; capped by P_close.

### Patterns
1. **P_close** +1 cycle (disclaimer close, 0 positive of 2 drafts evaluated across Nov 4–6).
2. **P_dust** counter-evidence cycle 3: WHO anchor present again (4 of 4 recent dust_event drafts).
3. **P_event_sat** +1: Riyadh dust_event is the 4th Riyadh dust draft since Oct 28 (Jun 13, Oct 28,
   Oct 31, Nov 5) — same city repeats across cycles, though not same-day this time.
4. No era-anchor, political-anchor, banned-opener or plant-comparison hits.

### Followups
- Operator: reject Verkhoyansk (forecast day elapsed) and consider the Oct 31 Brazil fire.
- Operator: `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-06-08.

---

## 2026-11-04 — Daily corpus grading (1 fresh draft; 1 carry-over from Oct 31, previously graded)

**Context:** Gist read via git-clone path (success). 2 pending: `draft_20261031_032828_68` (Brazil
fire, 978.7 MW) — same id/text as Oct 31/Nov 3, graded B- then; no re-grading. **1 fresh:**
`draft_20261104_022119_64`, `hot10` (created 02:21Z; first hot10 in this corpus section run).
Intake resumed after the Oct 31 → Nov 4 dry spell.

**Staleness (~15:00 UTC Nov 4):** Brazil fire ~98h old, past-tense, dated "Oct 31", no forecast
language — not a strict candidate, but weak news value; operator may reject. Gist write skipped
(`gh` token invalid; gist API blocked by sandbox proxy).

**Grade distribution (fresh):** 0 A / 1 B. **A-rate 0% (n=1)**; bar not cleared.

### B
**[2] Verkhoyansk hot10 (score 87)** — "Verkhoyansk, Russia is forecast to reach −9.9°C Wednesday —
20.2°C above its November normal of −30.1°C, the largest departure among 440 sampled cities
(Open-Meteo/Meteostat, forecast)." Pure data delivery, valid register: exact figures, forecast
status and sample scope stated, no Wodehouse violations, no banned opener. Capped at B: violation
is real (a −30°C town forecast to 20° above normal) but the voice never takes a turn — ends on a
parenthetical source tag, not a close. P_close failing (data stops at the comparison).

### Patterns
1. **P_close** +1 cycle (hot10 closeless). Other proposals untested (no dust/NWS/tier-jargon/
   event-saturation content).
2. No era-anchor, political-anchor, banned-opener or plant-comparison hits.

### Followups
- Operator: consider rejecting the Oct 31 Brazil fire (98h, dated).
- Operator: `daily-plan-current` still unmerged; `main` lacks graded cycles since 2026-06-08.

---

## 2026-11-03 — Daily corpus grading (0 fresh drafts; 1 carry-over from Oct 31, previously graded)

**Context:** Gist read via git-clone path (success). 1 pending: `draft_20261031_032828_68` (Brazil fire,
978.7 MW) — same text/id as Oct 31's [4], graded B- then. No re-grading; grade stands. The other 3 Nov 2
carry-overs (Riyadh dust, Riyadh PM2.5, Urumqi) are no longer pending — removed by an operator
reject/publish or sweep outside this routine (cause unconfirmed). Intake: nothing new since Oct 31
03:28 UTC (~3.5 days; third dry-spell day in a row — check source health / suppression ledger).

**Staleness (~15:00 UTC Nov 3):** Brazil fire is ~83.5h old, past-tense ("detected … 00:09 UTC Oct 31"),
no forecast language — not a strict candidate, but a 3.5-day-old satellite pass has little news value;
operator may reject. Gist write skipped (`gh` token invalid; not attempted further).

**A-rate:** — (no fresh drafts). Last graded cycle: 0% (0/4, Oct 31).

### Notes
- No proposal evidence updates (P_close, P_dust, P_event_sat, P4, P_tier, P_nws unchanged).
- Operator: `daily-plan-current` still unmerged; `main` has no graded cycles since 2026-06-08.

---

## 2026-11-02 — Daily corpus grading (0 fresh drafts; 4 carry-overs from Oct 30–31, previously graded)

**Context:** Gist read via git-clone path (success). 4 pending, identical to the Oct 31 queue (same
`draft_id`s `_20261030_034425_67`, `_104126_68`, `_175304_69`, `_20261031_032828_68`; same text). Nothing new
since Oct 31 03:28 UTC. No re-grading; Oct 31 grades stand (0 A · 3 B- · 1 C+). The pre-run main sync
(`reset --hard` / `clean -fd`) was denied by the sandbox classifier; the checkout was verified clean with
HEAD == origin/main instead, then the rolling branch was used.

**Staleness (as of ~15:20 UTC Nov 2):** [1] Riyadh dust 83.6h, [2] Riyadh PM2.5 76.7h, [3] Urumqi 69.5h —
all >48h, all "forecast … on Oct 30", forecast date now 3 days elapsed → **3 strict bulk-reject candidates**.
[4] Brazil fire is 59.9h old but past-tense ("detected … 00:09 UTC Oct 31"), no forecast language — not a
mechanical candidate, though a 3-day-old satellite pass is weak news value. Gist write skipped: `gh` token
invalid and the sandbox blocks the gist API path (403). Operator should reject via dashboard.

**A-rate:** — (no fresh drafts). Last graded cycle: 0% (0/4, 2026-10-31).

### Patterns / notes
1. No proposal evidence updates (P_close, P_dust, P_event_sat, P4, P_tier, P_nws unchanged from Oct 31).
2. Intake after Oct 31 03:28 UTC: nothing for ~2.5 days. Second dry spell in a month (Oct 17–30 earlier);
   worth checking source health / suppression ledger.

### Followups
- Operator: bulk-reject [1][2][3] (elapsed Oct 30 forecasts); consider [4] too.
- Operator: merge `daily-plan-current` — `main` has no graded cycles since 2026-06-08.

### Numbers
- Pending: 4 (0 fresh) · A-rate N/A · staleness candidates: 3 (write skipped)

---

## 2026-10-31 — Daily corpus grading (4 fresh drafts; 0 carry-overs)

**Context:** Gist read via git-clone path (success). 4 pending, all new to the corpus; none of Oct 28's
15 remain (queue turned over — intake resumed Oct 30 after a 12-day drought; cause of the old 15
leaving unconfirmed, likely operator reject). Oldest 35h, newest 12h. Graded cold against the Oct 28 baseline.

**Distribution:** 0 A · 0 B · 3 B- · 1 C+ · 0 D → **A-rate 0% (0/4)**. Bar (50%) missed by 50 pp.

**Headline:** Accurate, number-led data delivery with a WHO anchor on all three PM drafts (second
consecutive cycle of P_dust counter-evidence), but still no close and no mechanic. Two of four are
the same city on the same day (Riyadh ×2). "A CAMS air-quality model forecast puts…" is now a shared
opener template across 3 of 3 PM drafts.

### B- (3)
- **[1] Riyadh dust_event** — peak ~4,227 µg/m³, 24h PM10 mean ~35× WHO (35×45 ≈ 1,575 checks). Peak-vs-mean gap is the implicit violation and the biggest numbers in the corpus for the type. But "~4,227" puts a tilde on an exact figure (P4 approximation tell), and the draft ends on the date. No close. B-.
- **[2] Riyadh air_quality_hazard** — PM2.5 173 µg/m³, 11.5× WHO (173/15 = 11.5 ✓). Same city, same day as [1]; "co-reported dust values above 3,000" is jargon and just restates [1]. Em-dash aside, no close. B-.
- **[4] Brazil fire (MODIS)** — 978.7 MW, then "Two nearby signals registered 624 and 465 MW the same pass" — exact numbers, deadpan cluster, the best raw material of the batch. But located by lat/lon ("near 3.7°S, 45.7°W") not a place name (geographic-orientation miss), "satellite confidence 100%" is filler, and nothing says what the fire is burning or what season it is. B-.

### C+ (1)
- **[3] Urumqi dust_event** — 668 µg/m³, PM10 ~5.8× WHO. Modest multiple, "Urumqi, China:" colon opener, "up to", and a disclaimer close ("model estimates, not station readings") that spends the punchline slot on hedging. C+.

### Patterns named
1. **P_close:** 0 of 4 positive. Disclaimer close ([3]), date/none ([1], [2], [4]).
2. **P_dust:** 2 of 2 dust_event drafts carry WHO multiples (Oct 28: 3 of 3). Anchor now holds 2 cycles; archive at 3.
3. **P_event_sat:** Riyadh ×2 (dust_event + air_quality_hazard, same forecast day).
4. **P4 (Wodehouse):** tilde on exact number in [1]; hedging disclaimer in [3].
5. **Opener template:** "A CAMS air-quality model forecast puts X's…" in [1], [2], [3 variant].
6. **P_tier / P_nws:** not observed (no cyclone/severe_weather drafts).
7. **No A-grade mechanic** this cycle; nothing to promote.

### Followups
- Operator: P_close and P_event_sat are the leverage points; a per-city/day dedupe would have cut [2] outright.
- Staleness: none >48h; Oct 30-dated forecasts will cross the elapsed-date line in the next cycle. Gist write still blocked (gh token invalid) — skipped.

## 2026-10-29 — Daily corpus grading (0 fresh drafts; 15 carry-overs from Oct 28, previously graded)

**Context:** Gist read via git-clone path (success). 15 pending, identical to the Oct 28 queue
(same text, same created_at timestamps Oct 7–17; newest is 12 days old, oldest 22). No new drafts
reached pending since Oct 17. No re-grading performed; all Oct 28 grades stand
(0 A · 2 B · 5 B- · 6 C+ · 2 D).

**Headline:** Queue static for 12+ days. Nothing new to grade, so no evidence updates to any active
proposal. All 15 remain staleness bulk-reject candidates (time-baked: Oct 8 forecasts, live NHC
advisories, Guam "tonight"); the gist write is still blocked (`gh` token invalid, gist API 403).

### Followups
- Operator: reject all 15 via the dashboard (stale, time-baked). Guam pair first (manual proposals, D).
- Operator: check suppression ledger / source health for why nothing has reached pending since Oct 17.

## 2026-10-28 — Daily corpus grading (15 fresh drafts; 0 carry-overs)

**Context:** Gist read via git-clone path (success). 15 pending, all new to the corpus (draft_ids
`draft_20261007_*`–`draft_20261009_*` plus two manual severe_weather proposals from Oct 16–17).
Newest is 11 days old, oldest 21. `main`'s corpus ended at Jul 6, so there is no documented grading
for Jul 7 – Oct 27; this section is graded cold against the Jul 5 baseline. The rolling
`daily-plan-current` branch no longer exists on remote (merged/deleted); this cycle starts fresh from `main`.

**Distribution:** 0 A · 2 B · 5 B- · 6 C+ · 2 D → **A-rate 0% (0/15)**. Bar (50%) missed by 50 pp.

**Headline:** Cyclone, PM2.5/dust and fire drafts are accurate but flat data delivery with no
mechanic and weak closes. Two things are new: (1) `dust_event` drafts now state a WHO multiple
unprompted (3 of 3), breaking the 11-of-11 no-anchor run; (2) 7 of 15 drafts are same-event or
same-text duplicates (Isaias ×3, Klang/Shah Alam, Guam ×2, Quetta/Arequipa template twins).

### B (2)
- **[2] Quetta dust_event** (523 µg/m³ peak, PM10 mean 173, "nearly 4× the WHO daily guideline") — 173/45 = 3.8, checks. First WHO-anchored dust_event; peak-vs-mean gap is the implicit violation. Close is a bare source credit (P_close failing). B.
- **[4] Riyadh dust_event** (peak 2,347 µg/m³ vs mean ~10.7× WHO) — same anchor, plus the peak/mean contrast is the best setup in the batch. Ends on a disclaimer ("model estimates, not station measurements") that spends the punchline slot on hedging. B.

### B- (5)
- **[3] Arequipa dust_event** — 2.7× WHO anchor present, near-template twin of [2]; close is "(CAMS global model, 45 km resolution)", a parenthetical, not a close. B-.
- **[6] Shah Alam air_quality_hazard** — 152 µg/m³, ~10× WHO; ends "No station data to verify; model forecast only." Honest, not a close. B-.
- **[7] Kano air_quality_hazard** — 230 µg/m³, 15× WHO, dust >300 in the same run; biggest multiple of the batch but no named cause (harmattan) and no close. B-.
- **[9] Eastern Mongolian steppe fire** — three anomalies 600.5/568.6/543.6 MW within 10 km at 01:13 UTC. Cluster is vivid, exact numbers (no approximation), deadpan; no consequence/mechanism. B-.
- **[10] Isaias Cat 3 tier_crossing** — 105 kt, 959 mb, "up from Category 2 within the same advisory cycle". Clean, but "Advisory 012a" is bureaucratic and the URL sits in the text. B-.

### C+ (6)
- **[1] Papua New Guinea fire** — "is radiating 1,026 MW" (banned-formula verb family; P3 class), plus tier label "very-high-intensity". No mechanic, no close. C+.
- **[5] Isaias rapid_intensification (35 kt)** — "surpassing the NHC rapid intensification threshold of 30 kt" + advisory number + lat/lon + URL: P_tier leak and dispatcher register. C+.
- **[8] Klang air_quality_hazard** — same ~152 µg/m³ forecast as [6] (adjacent city, same day): redundant, would read as a repeat. C+.
- **[11] Isaias rapid_intensification (Cat 1→3)** — "exactly the NHC rapid-intensification threshold": P_tier. Third Isaias draft; same event as [5] and [10]. C+.
- **[12] East Pacific Simon** — "meeting the NHC threshold for rapid intensification (NHC advisory 009a)": P_tier plus advisory ID. C+.
- **[13] Brazil Cerrado fire** — "intense enough to register in the top tier of VIIRS detections": P_tier ("top tier"). Also undercut by the second hotspot (529 MW) being larger than the lead (519 MW). C+.

### D (2)
- **[14] / [15] Guam, Typhoon Champi (severe_weather, manual proposals, identical text)** — "Guam's preparation window is closing: life-threatening winds could arrive tonight" is NWS urgency paraphrase: no figure, no distance, panic register (violates HUMOR_RESEARCH §8.4 benign-violation), and "tonight" is 11–12 days old. [15] also has no score object (`score: ?`). D ×2.

### Patterns named
1. **P_tier, 5 instances in one cycle** ([1], [5], [11], [12], [13]) across fire + both cyclone types. Threshold/tier names leak as the "so what".
2. **P_dust partial counter-evidence:** 3/3 dust_event drafts carry a WHO multiple. Unknown whether a fix shipped in the gap; hold open until it repeats.
3. **P_close:** 0 of 15 close on mechanism/consequence. Disclaimer closes ([4], [6], [8]), source-credit closes ([2], [3]), and no close ([1], [7], [9], [10]).
4. **Same-event saturation:** Isaias ×3 (Oct 8–9), Shah Alam/Klang, Guam ×2. Per-event cap not working across draft types.
5. **Mechanic census:** no comic triple, idiom flip, or era anchor in any draft. Pure data delivery everywhere; Mongolia cluster and Riyadh peak/mean are the only stranded setups.
6. **Political anchors:** none. **Plant-comparison regex:** no hits. **Wodehouse:** no approximation where exact available; disclaimers read as defensive.

### Followups
- Operator: P_tier fix now covers cyclone + VIIRS "tier" phrases (see plan).
- Operator: Guam pair are manual proposals; reject both (stale, panic register).

## 2026-07-06 — Daily corpus grading (0 fresh drafts; 15 carry-overs from Jul 5, previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 15 pending drafts —
**exact match** to Jul 5's fully-graded batch, same 15 `draft_id`s, same scores, same text
(10 carry-overs from Jul 4 [Island Pond VT A-, Barrow AK B+, Loxahatchee FL A-, Basrah B, Rocky
Mountains CO fire B, Al Başrah al Qadīmah B, Astana B, Antwerpen B+, Typhoon Bavi A-, Urumqi
Jul4-reading B] + 5 fresh-as-of-Jul-5 [Johannesburg air_quality_hazard B+, Phalodi dust_event
C+, Urumqi Jul5-reading B-, eastern Siberia fire A-, Doha absolute_extreme B]). Zero new drafts
entered the queue between Jul 5's grading pull and this one — no re-grading performed; all 15
grades stand on Jul 5's record. Continuing to grade on the unmerged `daily-plan-current` rolling
branch — `main`'s copies of these three docs remain stale back to 2026-06-08 (now 29 consecutive
cycles stranded here; see repeated operator note below).

**Staleness review as of 2026-07-06 ~15:00 UTC:** Two drafts newly cross the strict bulk-reject
bar established by the Jul 1–3 Basra-area precedent (>48h old **and** the draft's stated
forecast date has elapsed):

- **[4] Basrah, Iraq `absolute_extreme`** (created Jul4T06:55Z, ~56.2h old): "is forecast to hit
  47°C (117°F) on **July 4**" — the forecast date is now 2 days past. Same class as the Jul
  1–4 Basra-area carry-overs the corpus has repeatedly flagged.
- **[6] Al Başrah al Qadīmah, Iraq `absolute_extreme`** (created Jul4T10:16Z, ~52.8h old):
  "forecast high of 47.4°C (117°F) on **July 4**" — same elapsed-forecast-date class.

Both are strict bulk-reject candidates: >48h old, and posting them now would misstate an
already-passed forecast date as current. **Bulk-reject attempted:** the read path (`git clone`)
succeeded, but the write path requires `gh api -X PATCH gists/...` or an equivalent
authenticated call — `gh` CLI is absent in this environment (confirmed via `which gh` →
`command not found`), and no gist-write tool is exposed via the GitHub MCP server available
this session (only repo/PR/issue tools loaded — no gist scope). Skipped per the hard
constraints; logging the skip rather than failing the cycle. **38th consecutive staleness-skip**
(May 13 → Jul 6).

The remaining 13 pending drafts (7 from Jul 4 at 49–60h old, 5 from Jul 5 at 25–36h old, plus
[15] Doha at 25.2h) either use past-tense historical framing with no live-forecast language
(Island Pond, Barrow, Loxahatchee, Astana, Antwerpen, Typhoon Bavi, Rocky Mountains fire — all
report a completed measurement or event, not a still-pending forecast) or reference a same/
adjacent-day "model-estimated" reading under the 48h threshold (Johannesburg, Phalodi, Urumqi
×2, Doha) — none trigger the policy on their own. [15] Doha's forecast date (July 5) has also
technically elapsed by one calendar day, same as [4]/[6], but at 25.2h it doesn't cross the
48h mechanical threshold yet — worth flagging for the operator now so it doesn't require a
same-day bulk-reject decision when it does cross 48h tomorrow.

**A-rate:** — (no fresh drafts). Most recent graded cycle: **20%** (1/5, 2026-07-05).

### Patterns / operational notes

1. **Queue completely static for a full 24h cycle.** This is the first cycle since the Jul 4
   queue-turnover event where the pending queue produced exactly zero new drafts — same 15
   `draft_id`s pull-to-pull. Worth noting as a data point (not yet a pattern) after 8
   consecutive fresh-draft cycles (Jun 29–Jul 5).

2. **Basra-area / `absolute_extreme` forecast-date staleness is now a recurring operational
   gap, distinct from the voice-quality P_tier proposal.** This is the same underlying signal
   type P_tier tracks (verbatim tier-jargon leak), but the staleness angle is new: `absolute_
   extreme` drafts carry a specific forecast date, and once that date passes, "is forecast to
   hit 47°C on July 4" reads as wrong-day if posted on July 6. This is an infra/process
   observation for the operator, not a new voice proposal — logged per the hard constraints
   (no new proposal warranted; this is a staleness-policy application, not a fresh failure
   mode).

3. **No active-proposal evidence updates this cycle.** Zero fresh drafts means zero new
   observations for P_close, P_tier, P_dust, P9, P_compound, or P5. All six retain their Jul 5
   counts and "Last seen" dates unchanged.

4. **`main` unmerged since 2026-06-08 — now 29 consecutive daily cycles** (including the Jun 29
   bar-clearing 80% cycle) live only on `daily-plan-current`. Repeating the operator
   recommendation from every cycle since Jul 1: merge soon so `main`'s copy of these three docs
   reflects reality.

### Followups (in priority order)

1. **Operator: reject [4] Basrah and [6] Al Başrah al Qadīmah manually via dashboard** — both
   are >48h old with an elapsed forecast date (July 4); the routine cannot write to the gist
   this cycle (no `gh` CLI, no gist-write MCP tool available).
2. **Operator: `main` remains unmerged since 2026-06-08** — 29 consecutive daily cycles stranded
   on `daily-plan-current`, including the Jun 29 bar-clearing (80%) cycle a `main`-only view
   would never see.
3. **P_tier, P_close, P_dust, P_compound all remain ready for implementation**, unchanged from
   Jul 5's evidence counts — see `docs/IMPROVEMENT_PLAN.md` for full specs.
4. **Watch [15] Doha** — its forecast date (July 5) elapses today; if it's still pending at the
   next grading pull and has crossed 48h by then, it becomes a third strict bulk-reject
   candidate in the same Basra-area/`absolute_extreme` staleness class.

### Numbers

- Pending drafts in queue: 15 (0 fresh; 15 carry-overs, exact match to Jul 5's graded batch)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 20% on 2026-07-05)
- Grade distribution: n/a (no fresh drafts)
- Active proposals: no evidence updates this cycle (P_close 16 cycles, P_tier 7 cycles/10
  instances, P_dust 9 cycles, P9 not tested since Jul 4, P_compound not tested since Jul 4, P5
  unchanged — all counts stand at Jul 5's levels)
- Staleness bulk-reject: **2 strict candidates identified** ([4] Basrah, [6] Al Başrah al
  Qadīmah — both >48h old with elapsed forecast dates); write skipped — `gh` CLI absent, no
  gist-write MCP tool available (38th consecutive skip, May 13 → Jul 6)
- Operational anomalies: `main` unmerged since Jun 8, now 29 consecutive stranded cycles

---

## 2026-07-05 — Daily corpus grading (5 fresh drafts; 10 carry-overs from Jul 4, previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 15 pending drafts.
10 of 15 exactly match Jul 4's fully-graded batch (same `draft_id`, score, text: Island Pond VT
A-, Barrow AK B+, Loxahatchee FL A-, Basrah B, Rocky Mountains CO fire B, Al Başrah al Qadīmah
B, Astana B, Antwerpen B+, Typhoon Bavi A-, Urumqi [Jul 4 reading] B) — carried over, not
re-graded. **5 fresh**, all created 2026-07-05: Johannesburg air_quality_hazard (03:39 UTC),
Phalodi dust_event (03:40 UTC), a 2nd Urumqi dust_event at a different reading (07:34 UTC),
eastern Siberia fire (07:36 UTC), Doha absolute_extreme (13:53 UTC). Continuing to grade on
the unmerged `daily-plan-current` rolling branch — `main`'s copies of these three docs remain
stale back to 2026-06-08 (27+ consecutive cycles now stranded here; see repeated operator note
below, unchanged from Jul 1–4).

**Staleness review as of 2026-07-05 ~14:00 UTC:** all 5 fresh drafts created same-day (oldest
~10h, newest ~15min at grading). The Doha `absolute_extreme` draft forecasts "July 5," which is
today — accurate, not stale. 10 carry-overs are ~24h old (Jul 4 creation), well under 48h. 0
bulk-reject candidates. `gh` CLI absent — 37th consecutive skip (May 13 → Jul 5).

**Grade distribution (5 fresh drafts):** 1 A- / 1 B+ / 1 B / 1 B- / 1 C+ / 0 D-F.
**A-rate: 20% (1/5).** Gap from resumption bar: 30 pp. Small-n cycle — not on its own more
meaningful than Jul 1–3's small samples, but consistent with the 20% Jul 4 read.

**Headline finding:** The eastern Siberia fire draft ([14]) delivers the batch's cleanest close
and the corpus's 4th instance of the permafrost-carbon fire mechanic ("fire here doesn't just
burn the surface — it thaws the ground beneath it") — a genuine negation-then-reveal
misdirection (`brand/HUMOR_RESEARCH.md` §2.1), declarative, no restate-math. Graded A-, joining
Jun 25 Siberia (B+), Jul 3 Canadian Arctic ×2 (A-/B+) as the 4th confirmation that this specific
mechanic (permafrost/carbon-release close) reliably clears P_close. Meanwhile **P_tier extends
beyond the Basra-area cluster for the first time**: Doha, Qatar ([15]) repeats the identical
"absolute extreme threshold for the northern subtropical band" phrase family on a brand-new
city, 1,500+ km from Basrah — direct evidence the violation is tied to the `absolute_extreme`
bundle field itself, not to one metro region's data path. Doha's close ("closing off the
evaporative cooling that makes extreme dry heat survivable") is arguably the sharpest P_close
form the signal type has produced yet — an explicit survivability-mechanism statement, stronger
than the prior "no evaporative relief"/"no maritime relief" named-absence forms — and it still
caps at B, reconfirming P_tier's hard-cap behavior regardless of close quality.

### A-grade drafts

#### [14] Eastern Siberia, Russia — fire — 556.1 MW — **A-**

> *556.1 MW of radiative heat in eastern Siberia, Russia — very-high-intensity fire,
> satellite-confirmed at 95% confidence. At 68°N, this is permafrost country; fire here
> doesn't just burn the surface — it thaws the ground beneath it.*

**Score:** 69. Created 2026-07-05T07:36:10Z.

Humor lens:
- **Violation:** 556.1 MW, very-high-intensity tier, 95% confidence, at 68°N — genuinely
  extreme and geographically specific.
- **Benign?** Yes — flat, factual register throughout.
- **Setup→Punchline?** Sentence 1: raw metric + confidence. Sentence 2: latitude-specific
  framing ("permafrost country") → **negation-then-reveal**: "doesn't just burn the surface —
  it thaws the ground beneath it."
- **P_tier check:** Clean. "Very-high-intensity" is the shipped `frp_tier` display label, not
  an internal-methodology citation — same precedent established in the Jul 3/Jul 4 corpus
  entries distinguishing this exact phrase from a P_tier violation.
- **P_close check:** POSITIVE, and the strongest form of the permafrost-carbon fire mechanic
  to date. "Thaws the ground beneath it" is a direct declarative physical consequence, not an
  implied one. 4th corpus instance of this specific mechanic (Jun 25 Siberia "burns deep" B+;
  Jul 3 Canadian Arctic "reaches carbon... held for millennia" A- and "organic soil layers...
  centuries" B+; now this). The mechanic reliably clears P_close every time it appears.
- **Wodehouse rule?** Clean. No restate-math, no approximation, no defensive closer. The
  "doesn't just X — it Y" construction is a real misdirection device, not a poetry attempt —
  the grammar pins the referent (the ground beneath the surface) cleanly, unlike the Apr 24
  "Except it's a forest" referent-failure counter-example in `brand/HUMOR_RESEARCH.md` §2.1.

Not a full A because the draft doesn't introduce anything beyond the now-familiar
permafrost-carbon mechanic — it executes it cleanly rather than extending it (compare Jul 3
Canadian Arctic's "held for millennia," which reaches further into climate-feedback stakes).
Same station-region as Jun 25's Siberia fire draft (different MW reading, no text overlap) —
worth noting as a recurring-region pattern distinct from the exact-duplicate cases tracked
below, since the text and figures differ meaningfully across appearances.

### B+-grade drafts

#### [11] Johannesburg, South Africa — air_quality_hazard — PM2.5 163.6 μg/m³ / 10.9× WHO — **B+**

> *Johannesburg, South Africa: model-estimated 24-hour mean PM2.5 of 163.6 μg/m³ on July 5 —
> 10.9× the WHO daily guideline. July is Highveld winter; cold overnight inversions trap smoke
> from household coal and wood burning close to the surface, concentrating it through the day.*

**Score:** 74. Created 2026-07-05T03:39:20Z.

- **P_dust check (air_quality_hazard side):** WHO multiple stated (10.9×) — 2nd
  `air_quality_hazard` corpus draft, 2nd to state the WHO anchor (after Jun 24's Al Aḥmadī
  Kuwait, 10.1×). Continues to confirm the P_dust gap is specific to `dust_event`'s bundle
  path, not the PM signal generally — `air_quality_hazard` drafts keep reaching for the WHO
  ratio unprompted while `dust_event` drafts (11 of 11 corpus instances now) never do.
- **Named mechanic:** Richer causal chain than Al Aḥmadī's: named regional season
  ("Highveld winter"), specific source attribution ("household coal and wood burning"), and
  a temporal-accumulation arc (traps → concentrates through the day). Ecosystem/seasonal
  specificity operating cleanly, unprompted.
- **P_close check:** FAILING — "concentrating it through the day" describes an accumulation
  trajectory, not a named consequence (a health/visibility/warning outcome). Same subtype gap
  as Al Aḥmadī's "before sea breezes suppress them by evening" (resolution/trajectory-close,
  not declarative consequence) — just pointed in the worsening direction instead of the
  clearing direction.
- **Wodehouse rule?** Clean.

Graded a notch above Al Aḥmadī's B on the strength of the causal chain (source attribution +
named season), but capped short of A- by the same P_close gap that's now confirmed across
both corpus `air_quality_hazard` instances.

### B-grade drafts

#### [15] Doha, Qatar — absolute_extreme — 47°C (117°F) forecast — **B**

> *Doha, Qatar is forecast to hit 47°C (117°F) on July 5 — the absolute extreme threshold for
> the northern subtropical band. Shallow Gulf waters load desert heat with humidity, closing
> off the evaporative cooling that makes extreme dry heat survivable.*

**Score:** 83. Created 2026-07-05T13:53:58Z. 6th `absolute_extreme` corpus instance, and the
**first outside the Basra-area cluster** (Basrah + Al Başrah al Qadīmah, both Iraq).

- **P_tier check:** VIOLATION — "the absolute extreme threshold for the northern subtropical
  band" is the same phrase family as all 5 prior instances. This is the significant new data
  point: the violation reproduces on a brand-new city (Doha, ~1,500 km from the Basra
  cluster), confirming the pattern is tied to the `absolute_extreme` bundle's internal
  tier field, not to a location-specific data path. 7th cycle / 10 instances / still 4
  signal types, now demonstrated across 2 distinct locations within this one signal type.
- **P_close check:** POSITIVE — and the sharpest form yet for this signal type. "Closing off
  the evaporative cooling that makes extreme dry heat survivable" doesn't just name an
  absence (cf. "no evaporative relief," "no maritime relief") — it states the actual
  survivability mechanism and its shutdown directly. Best `absolute_extreme` close in the
  corpus to date.
- **Wodehouse rule?** Clean.

Graded B on the same P_tier-caps-regardless-of-close-quality precedent as every prior
`absolute_extreme` instance ([4]/[6]/[11]/[16] carry-overs) — this draft has arguably the best
close of the six, and it still caps at B. Strongest evidence yet that P_tier is a hard
ceiling, not a soft one like P_close or P_compound.

### C+-grade drafts

#### [12] Phalodi, India — dust_event — 524 μg/m³ / AOD 0.85 — **C+**

> *Phalodi, India: model-estimated dust daily maximum of 524 μg/m³ on July 5 — aerosol optical
> depth at 0.85. Phalodi sits at the edge of the Thar Desert; summer heat drives intense dry
> convection that lofts fine sediment before the monsoon front arrives to wash the column
> clean.*

**Score:** 71. Created 2026-07-05T03:40:28Z. 10th `dust_event` corpus draft.

P_dust confirmed again — no WHO anchor stated (524 μg/m³ ≈ 11.6× the WHO PM10 daily guideline
of 45 μg/m³, unstated; AOD 0.85 also uncalibrated for the reader). Identical opener template
to every prior `dust_event` draft ("[City]: model-estimated dust daily maximum of X μg/m³ on
[date] — aerosol optical depth at Y."). Close ("before the monsoon front arrives to wash the
column clean") is the resolution-form subtype — same family as Urumqi's "traps it"/Wadi
Halfa's "dampens the column" — P_close FAILING. No named humor mechanic beyond the two-step
mechanism (dry convection lofts sediment; monsoon eventually clears it) — P5 dust_event gap
confirmed again.

#### [13] Urumqi, China — dust_event — 1,766 μg/m³ / AOD 1.49 — **B-**

> *Urumqi, China: model-estimated dust daily maximum of 1,766 μg/m³ on July 5 — aerosol
> optical depth at 1.49. Urumqi sits in the Junggar Basin, ringed by the Tian Shan and Altai
> ranges; when winds funnel desert sediment in, the topography traps it.*

**Score:** 71. Created 2026-07-05T07:34:53Z. **3rd Urumqi `dust_event` draft in the corpus**
(after Jun 17's 2,260 μg/m³ B- and Jul 4's 2,454 μg/m³ B) — same station, 3rd distinct
concentration reading, and a **near-verbatim repeat of the same mechanism close for the 3rd
time**: "the topography traps it" (this draft) ≈ "topographic containment does the rest" (Jul
4) ≈ "traps it" (Jun 17). No WHO anchor stated (1,766 μg/m³ ≈ 39× the WHO PM10 guideline,
unstated) — 11th consecutive `dust_event` draft without one. P_close FAILING (resolution-form,
same as every prior Urumqi instance). Graded B-, a notch below Jul 4's B, reflecting that this
is now the 3rd repetition of an identical mechanism-and-close pair on the same station with no
variation — a new duplicate-location subtype distinct from the same-cycle/cross-day
value-identical re-issues tracked below (this one varies the actual reading each time; only
the mechanism and closing sentence are frozen).

### Patterns named in this batch

1. **P_tier confirmed outside the Basra-area cluster for the first time.** Doha, Qatar repeats
   the exact phrase family on a city with no data-path relationship to Basrah/Al Başrah al
   Qadīmah — strong evidence the violation is a property of the `absolute_extreme` bundle
   field, not a single location's ingestion path.

2. **A 4th confirmation that the permafrost-carbon fire mechanic reliably clears P_close.**
   Every corpus instance of this mechanic (Jun 25 Siberia, Jul 3 Canadian Arctic ×2, Jul 5
   Siberia) has graded B+ or A-. This is now the corpus's single most reliable A-grade path
   for the `fire` signal type.

3. **Urumqi `dust_event`: a new duplicate-location subtype — frozen mechanism, varying
   reading.** 3 corpus instances (Jun 17, Jul 4, Jul 5) share the same station and
   near-identical closing sentence ("traps it" / "topographic containment does the rest" /
   "the topography traps it") while the actual μg/m³ reading changes each time. Distinct from
   the exact-duplicate-generation pattern (Ft Green, Basrah, Canadian Arctic fire, Antwerpen)
   because the underlying signal is genuinely fresh each time — only the writer's response to
   it has converged.

4. **`air_quality_hazard` continues to self-select mechanics and the WHO anchor; `dust_event`
   continues not to.** 2nd `air_quality_hazard` corpus draft (Johannesburg), 2nd to state the
   WHO multiple unprompted and build a real causal chain. Meanwhile `dust_event` is now 11 of
   11 corpus drafts without the anchor. The split between these two adjacent signal types
   remains the cleanest evidence that P_dust's gap is bundle-path-specific, not
   category-general.

### Followups (in priority order)

1. **P_tier and P_compound remain ready for implementation** — both are one-paragraph
   `writer_prompt.py` additions, drafted in full in `docs/IMPROVEMENT_PLAN.md`. P_tier now has
   its strongest evidence yet (cross-location confirmation on `absolute_extreme`).
2. **P_dust ready for implementation** — 9 cycles, 11 of 11 `dust_event` instances confirming,
   zero counter-evidence. The `air_quality_hazard` side of the same signal family already does
   what the fix asks for, which is a useful existence proof that the prompt change is
   achievable without new architecture.
3. **Operator: `main` remains unmerged since 2026-06-08** — now 28 consecutive daily cycles
   (including the Jun 29 bar-clearing 80% cycle) live only on `daily-plan-current`. Recommend
   merging soon so `main`'s copy of these three docs reflects reality.
4. **Watch whether the permafrost-carbon fire mechanic holds on a 5th instance** — 4 for 4 so
   far at B+/A-; worth confirming this isn't small-sample luck.

### Numbers

- Pending drafts in queue: 15 (5 fresh; 10 carry-overs from Jul 4, grades unchanged)
- Fresh drafts graded: 5
- A-rate: 20% (1/5) — small-n, consistent with Jul 4's 20% (n=10)
- Grade distribution: 0 A / 1 A- / 1 B+ / 1 B / 1 B- / 1 C+ / 0 D-F
- New signal types debuted: none (all 5 signal types this cycle have prior corpus instances)
- Active proposals: P_close 16th cycle (2 positive: Siberia fire, Doha; 3 failing: Johannesburg,
  Phalodi, Urumqi); P_tier 7th cycle / 10 instances / still 4 signal types (1st confirmation
  outside the Basra-area cluster, via Doha); P_dust 9th cycle (Phalodi + Urumqi; 11 of 11
  `dust_event` instances now without a WHO anchor); P9 not tested this cycle (no
  `precipitation_extreme` draft among today's 5 fresh); P_compound not tested this cycle (no
  record-type draft among today's 5 fresh); P5 continues (dust_event gap 5th consecutive
  confirming cycle; air_quality_hazard self-selects for a 2nd consecutive instance; fire
  self-selects for a 4th consecutive instance via the permafrost-carbon mechanic)
- Staleness bulk-reject: 0 candidates — all 5 fresh drafts same-day, 10 carry-overs ~24h old.
  `gh` CLI absent, 37th consecutive skip (May 13 → Jul 5)
- Operational anomalies: (a) Urumqi dust_event now a 3rd-instance frozen-mechanism pattern
  (new subtype, distinct from exact-duplicate generation); (b) `main` unmerged since Jun 8,
  now 28 consecutive stranded cycles

---

## 2026-07-04 — Daily corpus grading (10 fresh drafts; queue fully turned over)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: **10 pending,
all created 2026-07-04, zero carry-overs.** This is a complete queue turnover from Jul
3's 20 pending (17 carry-overs + 3 fresh) — every one of Jul 3's drafts, including the 4
strict bulk-reject candidates ([1] Mediterranean SST, [2] GMST marine_heatwave, [11]
Basrah 47.2°C, [13] Al Baṣrah al Qadīmah 47°C) and the 13 clean carry-overs (France
reganom, Astana 308.1mm, Phalodi/Taiz dust ×2, Rocky Mountains CO 595.3 MW, Prudhoe Bay,
Antwerpen 358.8mm, Basrah 48°C, Morrill Fire, Wadi Halfa, Ft Green ×2, Canadian Arctic
fire ×2, Typhoon Bavi C+), are gone from the pending queue as of this pull. **Operator
action of some kind clearly happened between Jul 3 ~15:15 UTC and Jul 4 ~14:00 UTC** —
whether bulk-reject, bulk-publish, or a TTL sweep is not observable from the gist alone.
Continuing to grade on the unmerged `daily-plan-current` rolling branch (still stale on
`main` since 2026-06-08; see repeated operational notes on Jul 1–3).

**Staleness review as of 2026-07-04 ~14:00 UTC:** all 10 drafts created same-day (oldest
~11h, newest ~15min at grading). None cross 48h; the two `absolute_extreme` drafts
forecast "July 4," which is today — accurate, not stale. 0 bulk-reject candidates.
`gh` CLI absent — 36th consecutive skip (May 13 → Jul 4).

**Grade distribution (10 fresh drafts):** 2 A- / 2 B+ / 6 B / 0 C / 0 D-F.
**A-rate: 20% (2/10).** Gap from resumption bar: 30 pp. Largest fresh-draft sample since
Jun 29's bar-clearing cycle (n=5) — more statistically meaningful than the small-n cycles
since (Jun 30 n=9, Jul 1 n=4, Jul 2 n=3, Jul 3 n=3).

**Headline finding:** Typhoon Bavi reappears ([9], Category 3→5 in 24h, 40 kt jump) as
the corpus's **2nd `cyclone_rapid_intensification` draft** — the same storm continuing
to intensify past Jul 3's TS→Cat3 instance. This time the draft **avoids the P_tier
violation entirely** (no "the rapid-intensification threshold is X kt" citation) and
lands the **first P_close-positive close for this signal type** ("storms... can
intensify faster than forecasters or ships can react" — a genuine stakes-consequence,
not a ratio restatement). Graded A-, up from Jul 3's C+ for the same storm. This is the
first same-storm, same-signal-type re-draft in the corpus that improves rather than
repeats a known failure mode — worth watching whether it's a fluke or the
`WRITER_SAMPLES=2`/critic-revise flags occasionally filtering the violation out.
Meanwhile the Basra-area `absolute_extreme` cluster adds a 4th and 5th instance ([4]/[6])
and both still carry the tier-jargon leak, so P_tier's overall pattern is intact — this
cycle is mixed evidence, not a resolution.

**Second operational note:** [8] Antwerpen (358.8 mm / 7 days, 58.8 mm above record) is
**value-identical** to Jul 3's carry-over Antwerpen draft (graded B+ on Jun 30, still
listed "Clear" in Jul 3's carry-over table) — same city, same mm figures, same margin —
but with a new `draft_id`/timestamp dated 2026-07-04. This is a new variant of the
duplicate-generation pattern already tracked 3× in this doc (Ft Green, Basrah-area,
Canadian Arctic fire): those were same-cycle duplicates seconds apart; this one is a
value-identical re-issue after a multi-day gap and a full queue turnover. Graded
consistent with the Jun 30 precedent (B+), not as a fresh signal.

### A-grade drafts

#### [9] Typhoon Bavi — cyclone_rapid_intensification — Cat 3→5, 40 kt in 24h — **A-**

> *Typhoon Bavi jumped from Category 3 to Category 5 in 24 hours — winds climbing 40 kt,
> from 105 to 145 kt. The Western Pacific's warm upper ocean provides deep thermal fuel;
> storms that cross it in July can intensify faster than forecasters or ships can react.*

**Score:** 77. Created 2026-07-04T13:50:29Z. 2nd `cyclone_rapid_intensification` draft in
corpus (1st: Jul 3, TS→Cat3, 55 kt jump, graded C+).

Humor lens:
- **Violation:** Category 3 to Category 5 in 24 hours — a second, more extreme escalation
  of the same storm past Jul 3's instance.
- **Benign?** Yes — no alarm boilerplate.
- **Setup→Punchline?** Sentence 1 states the category jump + raw wind numbers cleanly.
  Sentence 2: warm-ocean-fuel mechanism → **"storms... can intensify faster than
  forecasters or ships can react."**
- **P_tier check:** Clean. No internal threshold/tier language cited this time — contrast
  with Jul 3's "the rapid-intensification threshold is 30 kt in 24 hours," which capped
  that draft at C+. This is the first `cyclone_rapid_intensification` instance without
  the violation.
- **P_close check:** POSITIVE — first clean instance for this signal type. Names a real
  consequence (forecasters and ships unable to keep pace) rather than restating the ratio.
  Earned editorial weight per `brand/VOICE.md`'s calibration, not a banned "you should be
  worried" tell.
- **Wodehouse rule?** Nearly clean. "Winds climbing 40 kt, from 105 to 145 kt" restates a
  derivable difference (145−105=40) — the recurring minor restate-math tic, present but
  not disqualifying (same tolerance as prior A-grade instances elsewhere in the corpus).

Best-executed draft in the batch, and a genuinely encouraging signal: the same signal
type that tripped both known active-proposal traps on its debut avoids one and clears
the other on its second appearance. Not proof P_tier or P_close are self-resolving —
Basra-area `absolute_extreme` drafts below repeat their violation for a 4th/5th time in
the same cycle — but worth flagging as the first counter-instance.

#### [3] Loxahatchee NWR, Florida — all_time_high — 99°F (37.2°C) — **A-**

> *Loxahatchee NWR, Florida hit 99°F (37.2°C) on June 30 — hottest daily maximum in 37
> years of records, 1°F above the 2002 mark. In the Florida sea-breeze zone, Atlantic and
> Gulf moisture normally caps afternoon heat; when that convection stalls, the column
> runs free.*

**Score:** 88. Created 2026-07-04T06:52:30Z.

Humor lens:
- **Violation:** All-time daily-max record, 37-year archive, 1°F margin.
- **P_compound check:** Sentence 1 states both archive depth ("37 years of records") AND
  margin ("1°F above the 2002 mark") in one clause — the double-qualifier pattern (4
  prior cycles: Jun 28, 29, 30, Jul 2). This is a 5th instance/cycle.
- **P_close check:** POSITIVE. "The column runs free" states an actual atmospheric
  consequence of the missing convective cap — not just the mechanism. Same family as
  Jun 29's Congo fire A- ("something has broken the convective lid") — a capping
  mechanism failing, stated declaratively.
- **Wodehouse rule?** Clean. Four words, physical, no restatement of the temperature or
  margin already given.

Graded A- despite the P_compound double-qualifier because the close overcomes it, the
same way Jun 29's Prudhoe Bay A- overcame P_compound with a strong latitude
peer-comparison close. P_compound softens a draft; it doesn't cap it the way P_tier does.

### B+-grade drafts

#### [1] Island Pond, Vermont — all_time_high — 92°F (33.3°C) — **B+**

> *Island Pond, Vermont hit 92°F (33.3°C) on July 2 — hottest daily maximum in 37 years of
> records, 1°F above the 1991 mark. The Androscoggin valley sits near the White
> Mountains, where terrain that normally drains cold air down-slope can just as easily
> trap heat under a ridge.*

**Score:** 89. Created 2026-07-04T03:22:13Z.

Near-identical opener to Loxahatchee ([3], above) — same construction, same 37-year
archive depth, same 1°F margin. Both are P_compound instances (5th cycle, 2 instances in
one batch). The terrain-inversion mechanism (normally drains cold air, but here traps
heat) is the same contrast-reveal family as Loxahatchee, but the close hedges ("can just
as easily trap heat") rather than stating a consequence — P_close FAILING (implied form,
weaker than mechanism-only since it doesn't even commit to the mechanism happening, just
that it *can*). B+ over Loxahatchee's A- because Loxahatchee's close is unconditional and
this one is conditional.

#### [8] Antwerpen, Belgium — precipitation_extreme — 358.8 mm / 7 days — **B+ (value-identical re-issue of the Jun 30 draft)**

> *Antwerpen, Belgium: 358.8 mm of rain in 7 days — 58.8 mm above the previous 7-day
> record. Belgium sits at the mouth of the Rhine-Scheldt delta; low-gradient terrain
> moves that volume slowly, keeping flood risk elevated long after rain stops.*

**Score:** 81. Created 2026-07-04T13:48:32Z — but the mm figures, margin, and full text
match Jul 3's carry-over Antwerpen draft (graded B+ Jun 30, still "Clear" as of the Jul 3
grading) exactly. See Operational note above. Graded B+ for consistency with the prior
grading of this same text, not as independent fresh evidence. The close ("keeping flood
risk elevated long after rain stops") is a genuine P_close POSITIVE — declarative,
names an actual named risk — same assessment as it earned Jun 30.

### B-grade drafts

#### [6] Al Başrah al Qadīmah, Iraq — absolute_extreme — 47.4°C (117°F) forecast — **B**

> *Al Başrah al Qadīmah, Iraq: forecast high of 47.4°C (117°F) on July 4 — above the 47°C
> absolute-extreme threshold for the Northern Subtropics. Basrah sits at the head of the
> Shatt al-Arab, where the Gulf traps heat with little maritime relief.*

**Score:** 83. Created 2026-07-04T10:16:28Z. 5th Basra-area `absolute_extreme` draft in
the corpus (after Jun 30's 47.2°C, Jul 1's 47°C and 48°C).

- **P_tier check:** VIOLATION — "above the 47°C absolute-extreme threshold for the
  Northern Subtropics" is a near-verbatim repeat of the same phrase family as all 4 prior
  Basra-area instances. 6th cycle / now 9 instances / still the same 4 signal types (no
  new type this cycle).
- **P_close check:** POSITIVE — "little maritime relief" is a named-absence form, the
  same shape as [11]'s "no evaporative relief" and [16]'s "no terrain to break" (both
  previously graded B despite the positive close). Consistent with the established
  pattern: P_tier caps at B even when P_close is positive.

Graded B, matching the precedent set by [11]/[16] — P_tier's cap holds regardless of
close quality.

#### [4] Basrah, Iraq — absolute_extreme — 47°C (117°F) forecast — **B**

> *Basrah, Iraq is forecast to hit 47°C (117°F) on July 4 — the absolute extreme threshold
> for the Northern Subtropics. Basrah sits at the head of the Shatt al-Arab, where the
> Persian Gulf's humidity loads the air before continental heat arrives from the Syrian
> Desert.*

**Score:** 83. Created 2026-07-04T06:55:16Z. Same city/metro area as [6] (see Second
operational note — this pairing continues the Basra-area duplicate-location cluster
first logged Jun 30–Jul 1, now a 4th distinct forecast-date instance).

- **P_tier check:** VIOLATION — same phrase family ("the absolute extreme threshold for
  the Northern Subtropics").
- **P_close check:** FAILING — "loads the air before continental heat arrives" describes
  mechanism sequencing, not a consequence (weaker than [6]'s named-absence close).

Graded B on the same P_tier-caps precedent as [6], even though this instance's close is
weaker (mechanism-only vs. [6]'s named-absence form) — both land at the same ceiling.

#### [2] Barrow, Alaska — precipitation_extreme — 498.8 mm / 7 days — **B+**

> *Barrow, Alaska recorded 498.8 mm of rain in 7 days — 198.8 mm above the previous 7-day
> record of 300.0 mm. Barrow sits on the Arctic coast, where permafrost blocks
> infiltration; rain sheets across frozen ground rather than soaking in.*

**Score:** 82. Created 2026-07-04T03:25:59Z.

**P9 reopened.** Archived Jul 3 with an explicit note: "reopen immediately if any
`precipitation_extreme` draft reappears... given 13-of-13 prior confirmation, the
pattern is very likely to recur on the very next instance." It did, on the very next
instance: opener template ("[City] recorded X mm in 7 days — Y mm above the previous
7-day record of Z mm") plus restate-math (198.8 is arithmetic from 498.8−300.0, both
already stated). P_close FAILING — "rain sheets across frozen ground rather than soaking
in" describes the physical process but names no downstream consequence (flooding,
pooling, damage). Same permafrost mechanism, same station, same gap to A- as every prior
Barrow precipitation draft in the corpus.

#### [7] Astana, Kazakhstan — precipitation_extreme — 358.1 mm / 7 days — **B**

> *Astana, Kazakhstan received 358.1 mm of rain in seven days ending July 2 — 58.1 mm
> above the previous 7-day record of 300.0 mm. The same week, Aktobe logged 351.8 mm and
> Almaty 302.8 mm. Astana sits in the continental steppe, where annual rainfall averages
> roughly 300 mm total.*

**Score:** 81. Created 2026-07-04T10:19:08Z.

**P9 reopened, 2nd confirming instance this cycle** — same opener template + restate-math
as [2]. First multi-station roll-call in the two-bot corpus (Aktobe + Almaty corroborate
the signal as regional, not a single-station outlier) — a genuine format break
(`brand/HUMOR_RESEARCH.md` §7.1) worth noting on its own merits. But the close ("Astana
sits in the continental steppe, where annual rainfall averages roughly 300 mm total") is
**P_close FAILING at a level below even the usual mechanism-only form** — it states a
bare comparative fact with no causal mechanism and no consequence. The draft's best
material — 358.1 mm in 7 days against a ~300 mm *annual* average, i.e., more than a
year's typical rainfall in a week — sits unstated two sentences apart; the reader has to
notice the two "~300" figures are suspiciously close and do the connection themselves.
Graded B: real signal, genuine format-break novelty, but the weakest close form in the
batch.

#### [5] Rocky Mountains, Colorado — fire — 1,103.9 MW — **B**

> *1,103.9 MW of radiative heat in the Rocky Mountains, Colorado — very-high-intensity
> fire, satellite-confirmed at 100% confidence. The Southern Rockies hold ponderosa and
> spruce stands stressed by decades of warming winters; when ignition finds them dry,
> intensity scales fast.*

**Score:** 82. Created 2026-07-04T06:58:15Z.

Same class as Jun 30's Colorado fire (595.3 MW, graded B-) — the "mid-latitude
drought/dry-fuel mechanism-only" fire form the Jul 3 corpus explicitly contrasted with
the high-latitude carbon-release mechanic ([18]/[19] Canadian Arctic, both A-/B+). P_close
FAILING: "intensity scales fast" is a vague velocity/intensity closer that restates
already-implied magnitude (1,103.9 MW, 100% confidence, very-high tier) rather than
naming what the fire actually does. "Very-high-intensity" is the shipped `frp_tier` label
(not a P_tier violation, per the Jul 3 corpus's explicit clarification on this exact
phrase). Graded B rather than the Jun 30 precedent's B- — the ponderosa/spruce
species-level ecosystem specificity is a notch more specific than the Jun 30 draft's
generic drought framing, but the closer weakness is the same failure mode.

#### [10] Urumqi, China — dust_event — 2,454 μg/m³ / AOD 1.21 — **B**

> *Urumqi, China: model-estimated dust daily maximum of 2,454 μg/m³ on July 4 — aerosol
> optical depth at 1.21. The Junggar Basin's encircling ranges concentrate lofted
> Taklamakan and Gobi sediment; topographic containment does the rest.*

**Score:** 75. Created 2026-07-04T13:51:31Z.

P_dust confirmed again (no WHO PM anchor stated; 2,454 μg/m³ ≈ 163× the WHO PM2.5 daily
guideline, ≈ 55× the PM10 guideline, both unstated). "Topographic containment does the
rest" is functionally the same resolution-form close as Jun 17's Urumqi "traps it" (that
draft's ceiling was B- for the same reason: a decent close capped by the missing
calibration number). Graded B — two-source mechanism (Taklamakan + Gobi sediment via
encircling ranges) is a touch more developed than the Jun 17 instance, but the underlying
gap (no reader-facing scale) is identical.

### Patterns named in this batch

1. **Second-instance improvement for `cyclone_rapid_intensification`.** Typhoon Bavi's 2nd
   corpus draft avoids the P_tier violation and lands the signal type's first P_close
   positive. First evidence the two known traps for a signal type aren't
   deterministic-per-bundle-field — worth watching whether this holds on a 3rd instance.

2. **P_tier still capping absolute_extreme at B regardless of close quality.** [4]/[6] are
   the 4th and 5th Basra-area instances; both repeat the tier-jargon phrase; both cap at B
   even though [6]'s close is a genuine P_close positive. The pattern from [11]/[16] holds.

3. **P9 reopened exactly as its archive note predicted.** Both precipitation_extreme
   drafts this cycle ([2] Barrow, [7] Astana) repeat the opener template + restate-math
   pattern on their very first reappearance after a 3-cycle absence.

4. **Duplicate-generation, new variant: cross-day value-identical re-issue.** [8] Antwerpen
   matches Jul 3's carry-over Antwerpen (graded B+ Jun 30) exactly, but under a new
   `draft_id` dated Jul 4, after the full queue turnover. Distinct from the same-cycle,
   seconds-apart duplicates already tracked (Ft Green, Basrah, Canadian Arctic fire) —
   this one spans a multi-day gap and a queue-clearing event.

5. **Astana's stranded punchline is a new low-water-mark for P_close FAILING.** Most
   failing instances at least attempt a mechanism; Astana's close states a bare fact
   with no causal or consequential content at all, while sitting on the batch's best
   unstated joke (a year of rain in a week).

6. **Complete queue turnover, cause unconfirmed.** All 20 of Jul 3's pending drafts —
   including 4 flagged stale/reject-candidates and 13 clean carry-overs going back to
   Jun 28 — are absent from today's pull. See Context above; operator should confirm
   whether this was bulk-reject, bulk-publish, or TTL/other automated clearing.

### Followups (in priority order)

1. **Operator: confirm what happened to Jul 3's 20 pending drafts.** All are gone as of
   this pull. If bulk-published, several were still stale (Mediterranean SST, GMST
   marine_heatwave) and should not have gone out with "today" language intact — worth
   checking what actually posted. If bulk-rejected or TTL-swept, no action needed beyond
   confirming.
2. **P_tier and P_compound remain ready for implementation** — both are one-paragraph
   `writer_prompt.py` additions, drafted in full in `docs/IMPROVEMENT_PLAN.md`, both with
   fresh confirming evidence this cycle.
3. **P9's reopening argues for shipping its fix alongside P_tier/P_compound** rather than
   treating precipitation_extreme's template convergence as resolved — the archive was
   correct that it was absence-of-opportunity, not a fixed failure mode.
4. **Watch whether Typhoon Bavi's clean 2nd instance holds on a 3rd** — if the storm
   continues intensifying and generates another draft, that would distinguish "lucky
   sample" from "the violation is intermittent for reasons worth understanding."

### Numbers

- Pending drafts in queue: 10 (10 fresh; 0 carry-overs — full queue turnover from Jul 3's 20)
- Fresh drafts graded: 10
- A-rate: 20% (2/10) — largest statistically-meaningful sample since Jun 29 (n=5, 80%)
- Grade distribution: 0 A / 2 A- / 2 B+ / 6 B / 0 C / 0 D-F
- New signal types debuted: none (all 5 signal types this cycle — all_time_high,
  precipitation_extreme, absolute_extreme, fire, cyclone_rapid_intensification, dust_event
  — have prior corpus instances; `cyclone_rapid_intensification` is only on its 2nd)
- Active proposals: P_close 15th cycle (3 positive: Loxahatchee, Typhoon Bavi [1st clean
  cyclone_rapid_intensification instance], Al Başrah al Qadīmah; 1 positive repeat:
  Antwerpen [not fresh evidence]; 6 failing: Island Pond, Barrow, Astana, Basrah, Rocky
  Mountains, Urumqi); P_tier 6th cycle / 9 instances / still 4 signal types (2 new
  absolute_extreme instances, both violating; 1 clean cyclone_rapid_intensification
  counter-instance); P_compound 5th cycle (Island Pond + Loxahatchee); **P9 reopened**
  (2 confirming instances on its first reappearance); P_dust continues (Urumqi, no WHO
  anchor); P5 no shift (extreme-heat/absolute_extreme self-select mechanics; dust_event
  remains the confirmed gap category)
- Staleness bulk-reject: 0 candidates — all 10 drafts same-day fresh. `gh` CLI absent,
  36th consecutive skip (May 13 → Jul 4)
- Operational anomalies: (a) complete queue turnover, cause unconfirmed; (b) Antwerpen
  cross-day value-identical re-issue; (c) Basra-area duplicate-location cluster now at
  5 total instances across 3 forecast dates

---

## 2026-07-03 — Daily corpus grading (3 fresh drafts; 17 carry-overs from Jun 28–Jul 2, previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 20 pending drafts.
Continuing to grade on the unmerged `daily-plan-current` rolling branch — `main`'s copies of
these three docs are still stale back to 2026-06-08 (now 25+ days of cycles live only on this
branch; see Jul 1/Jul 2's operational note, repeated below with an update). 17 of 20 pending
drafts exactly match drafts already graded Jun 28–Jul 2 (same `draft_id`, score, text) —
carried over, not re-graded. **3 fresh**, all created after Jul 2's ~15:00 UTC grading window:
Canadian Arctic fire (`fire`, created Jul2T21:14Z, 792 MW, permafrost-carbon close), a
near-duplicate Canadian Arctic fire draft (`fire`, created Jul2T21:15Z, same 792 MW reading, 68
seconds after the first), and Typhoon Bavi (`cyclone_rapid_intensification`, created
Jul3T10:41Z, 55 kt/24h rapid intensification — first of this signal type in the corpus). Bot
per BRIEFING.md at 0.9.81.0+ (no newer handoff confirmed this cycle).

**Operational note (carried forward, now acute):** `main` has not merged this branch since
2026-06-08 — **25 consecutive daily cycles** (Jun 9 through Jul 3) exist only here. Recommend
the operator merge this PR soon regardless of A-rate state; the rolling-PR pattern was designed
to accumulate a few days of edits between merges, not nearly a month. A colleague picking up
`main` today would see a 0% Jun 7 A-rate and miss that the bar was cleared 80% on Jun 29.

**Staleness review as of 2026-07-03 ~15:15 UTC:**
- [1] Mediterranean SST (`draft_20260628_040130_32`, created Jun28T04:01Z): ~131h old, "running
  3.54°C above its seasonal normal **today**." **4th consecutive cycle STALE, still unactioned.**
- [2] GMST marine_heatwave (`draft_20260628_171634_36`, created Jun28T17:16Z): ~118h old,
  "**today's** reading is 20.961°C." **3rd consecutive cycle STALE, still unactioned.**
- [11] Basrah, Iraq 47.2°C (`draft_20260630_213852_50`): ~66h old — **newly crosses the 48h
  mechanical threshold this cycle**, compounding the forecast-date-elapsed issue flagged Jul 1/2
  (forecast was for June 30; today is July 3). **Promoted to a strict bulk-reject candidate.**
- [13] Al Baṣrah al Qadīmah, Iraq 47°C (`draft_20260701_145246_52`): ~48h old — **also newly
  crosses the 48h threshold this cycle**, same compounding issue (forecast was for July 1).
  **Promoted to a strict bulk-reject candidate.**
- [16] Basrah, Iraq 48°C (`draft_20260701_214913_55`): ~41h old — still under the 48h mechanical
  threshold, but the forecast date (July 1) elapsed two days ago. Not yet a strict bulk-reject
  candidate on age alone; will cross 48h within the next grading cycle. Same
  forecast-gone-stale-in-truth-value situation as [11]/[13].
- [3]–[10], [12], [14], [15], [17]: no "today"/"tonight"/forecast-for-today language; past-tense
  or explicitly dated. Not stale by policy.
- [18], [19] (fresh): ~18h old, no date/tense language at all (bare MW readings). Clear on
  staleness grounds, though fire signals are inherently point-in-time — same freshness-risk
  caveat as [8] Colorado (flagged Jun 30/Jul 2), not a mechanical staleness violation.
- [20] (fresh): ~4.6h old. Clear.

Bulk-reject attempted via `gh api -X PATCH gists/...` for [1], [2], [11], [13] — `gh` command
not found in this remote execution environment. **35th consecutive skip** (May 13 → Jul 3).
Operator must reject all four via dashboard; recommend also proactively rejecting [16] rather
than waiting one more cycle for its clock to catch up to what's already true.

**Grade distribution (3 fresh drafts):** 1 A- / 1 B+ / 1 C+ / 0 D-F.
**A-rate: 33% (1/3).** Small n; gap from resumption bar (if it held at this rate): 17 pp. Most
recent above-bar cycle remains Jun 29 (80%, n=5); Jun 30 was 22%, Jul 1 was 0%, Jul 2 was 0%.

**Headline finding:** The Canadian Arctic fire pair ([18]/[19]) is the second and third `fire`
draft to reach a P_close-positive declarative close via a carbon-release consequence — after
Jun 25's Siberia fire ("burns deep") — confirming that mechanic as a recurring, reliable move
for boreal/permafrost fires specifically, not a one-off. [18]'s "reaches carbon the frozen
ground has held for millennia" is the strongest version yet. The two drafts are near-identical
text for the same underlying signal, fired 68 seconds apart — see Patterns §1 for the
duplicate-generation observation this adds to. Typhoon Bavi ([20]), the corpus's first
`cyclone_rapid_intensification` draft, opens a **4th signal type for P_tier**: "the
rapid-intensification threshold is 30 kt in 24 hours" quotes the bot's own classification
criterion nearly as directly as the Basrah/Mediterranean/Morrill Fire instances — evidence this
failure mode generalizes across every signal type with an internal severity/threshold field,
not just the three already documented.

### A-grade drafts

#### [18] Canadian Arctic fire — 792 MW, permafrost carbon — **A-**

> *792 MW of radiative heat in the Canadian Arctic — very-high-intensity fire,
> satellite-confirmed at 95% confidence. At 60°N, boreal organic soils sit over permafrost;
> when fire penetrates the surface layer, it reaches carbon the frozen ground has held for
> millennia.*

**Score:** 74. Created 2026-07-02T21:14:02Z.

Humor lens:
- **Violation:** 792 MW very-high-intensity Arctic fire. "Very-high-intensity" is the
  bundle-supplied `frp_tier` label (PR #85) converting an opaque MW reading into a reader-facing
  scale word — this is the intended, already-shipped use of tier language, **not** a P_tier
  violation (P_tier targets citing the classification *machinery* — "threshold," "band," "tier
  that marks" — not a plain adjective derived from one).
- **Benign?** Yes.
- **Setup→Punchline?** Opens on the raw number (P6 template avoided). Close: "reaches carbon the
  frozen ground has held for millennia" — declarative, specific, no hedge.
- **Named mechanic?** P_close POSITIVE — declarative consequence via carbon-release, third
  instance of this specific mechanic in the corpus (after Jun 25 Siberia "burns deep," and
  Jun 29 Congo fire's convective-lid consequence in the same declarative-close family).
  "Millennia" does real specificity work, the way era anchors did in the v2 corpus, without
  needing an actual era anchor.
- **Wodehouse rule?** Clean. No hedge on the strongest claim in the sentence.

Best single line in this batch, and arguably in the corpus's fire category to date. A- rather
than a bare A (reserved so far for Nauru's "no adjacent reef system to reseed it" — a slightly
starker, more airtight structural-absence form) but comparable in quality to Jun 29's Congo fire
A-.

### B-grade drafts

#### [19] Canadian Arctic fire — 792 MW, organic soil (duplicate of [18]) — **B+**

> *792 MW of radiative heat in the Canadian Arctic — very-high-intensity fire,
> satellite-confirmed at 95% confidence. At 60°N, this is boreal forest and muskeg country; when
> fire reaches very-high intensity here, it burns into organic soil layers that took centuries to
> accumulate.*

**Score:** 74. Created 2026-07-02T21:15:10Z — **68 seconds after [18]**, same 792 MW reading,
same location. See Patterns §1.

Same signal, same `frp_tier` label, same underlying event as [18] — graded independently on
text merit. P_close POSITIVE here too (declarative, "took centuries to accumulate"), but a
weaker version than [18]: "centuries" is a smaller, less surprising timescale than "millennia,"
and "organic soil layers" is more clinical than [18]'s "carbon" — carbon ties directly to the
climate-feedback stakes (this fire is releasing sequestered carbon), where "organic soil layers"
just describes composition. B+, one notch below its twin, same grade relationship observed the
last time this exact pair of drafts was seen (2026-07-03, first grading).

#### [20] Typhoon Bavi — cyclone_rapid_intensification — 55 kt in 24h — **C+**

> *Typhoon Bavi intensified 55 kt in 24 hours in the Western Pacific — from 50 kt (tropical
> storm) to 105 kt (Category 3). The rapid-intensification threshold is 30 kt in 24 hours; Bavi
> crossed it by nearly double.*
> *(followed in the raw draft text by a bare URL — see below)*

**Score:** 81. Created 2026-07-03T10:40:59Z. First `cyclone_rapid_intensification` in the
corpus.

Humor lens:
- **Violation:** 55 kt intensification in 24h, nearly double the 30 kt RI threshold. Real,
  well-quantified signal.
- **Benign?** Yes. No cyclone-alarmism banned words.
- **Setup→Punchline?** Sentence 1 states the jump cleanly (50 kt → 105 kt). Sentence 2: **"The
  rapid-intensification threshold is 30 kt in 24 hours"** — this states the bot's own
  classification criterion nearly verbatim, the same shape as Basrah's "above the 47°C
  absolute-extreme threshold for the Northern Subtropical band" and Morrill Fire's "the
  250,000-hectare tier that marks a continent-scale footprint." **P_tier violation, 4th signal
  type** (after `regional_sst_anomaly`, `absolute_extreme`, `fire_footprint`).
- **Named mechanic?** "Crossed it by nearly double" is a real ratio-as-punchline move (P8's
  mechanic, resolved 2026-06-17) — but it's built on top of the threshold-citation, so the
  punchline and the violation share the same clause. No P_close-positive consequence beyond the
  ratio itself: no stakes, no physical/human impact named (unlike, say, Basrah's "no evaporative
  relief" or [18]'s carbon-release close) — this is closer to pure data delivery than a landed
  consequence.
- **Wodehouse rule?** The P_tier violation is the Wodehouse issue here — citing methodology
  rather than describing the world.

C+ rather than B: the P_tier pattern has now demonstrably capped every other signal type it's
appeared in at B even with a strong close ([11], [16]); Bavi doesn't have a compensating strong
close the way those drafts did, so it lands lower. Without the threshold-citation clause — e.g.
"Typhoon Bavi intensified 55 kt in 24 hours in the Western Pacific — from 50 kt (tropical storm)
to 105 kt (Category 3), nearly double the pace meteorologists call rapid intensification" — this
reads clean and the ratio does real work.

**Flagging separately, not folded into the grade:** the draft's raw text in the gist is followed
by a bare URL — `https://www.metoc.navy.mil/jtwc/products/wp0926prog.txt` — appended directly to
the tweet body (confirmed present in the `text` field, not a citation metadata field). No other
draft in corpus history has ever carried a raw URL in-text. Likely a bundle/citation-leak bug
specific to the new `cyclone_rapid_intensification` path, not a voice issue. Total length with
the URL is 267 chars (still under 280), so it would not be blocked by the length gate — flagging
for the engineer who owns this signal path before it ships anything for real.

### Carry-over inventory (Jun 28–Jul 2 grades stand; not re-graded)

| # | Draft | Type | Grade (cycle graded) | Status this cycle |
|---|---|---|---|---|
| [1] | Mediterranean Sea, 3.54°C above seasonal normal | regional_sst_anomaly | B+ (Jun 28) | **STALE — 4th consecutive cycle** |
| [2] | Global mean ocean surface temp, 25-day streak | marine_heatwave | A- (Jun 29) | **STALE — 3rd consecutive cycle** |
| [3] | France, 6 cities, 11.53°C above normal (reganom) | regional_anomaly | B+ (Jun 29) | Clear |
| [4] | Amsterdam, 314.1 mm / 7 days | precipitation_extreme | B (Jun 30) | Clear |
| [5] | Astana, Kazakhstan, 308.1 mm / 7 days | precipitation_extreme | B+ (Jun 30) | Clear |
| [6] | Phalodi, India, 956 μg/m³ dust | dust_event | C+ (Jun 30) | Clear |
| [7] | Taiz, Yemen, 1,302 μg/m³ dust | dust_event | C+ (Jun 30) | Clear |
| [8] | Rocky Mountains, Colorado, 595.3 MW fire | fire | B- (Jun 30) | Freshness risk (~90h, no explicit today-language) |
| [9] | Prudhoe Bay, Alaska, 101°F all-time high | all_time_high | A- (Jun 30) | Clear |
| [10] | Antwerpen, Belgium, 358.8 mm / 7 days | precipitation_extreme | B+ (Jun 30) | Clear |
| [11] | Basrah, Iraq, 47.2°C forecast (Jun 30) | absolute_extreme | B (Jul 1) | **STALE — newly crosses 48h + forecast date long elapsed** |
| [12] | Morrill Fire, Nebraska, 259,820 ha | fire_footprint | B (Jul 1) | Clear |
| [13] | Al Baṣrah al Qadīmah, Iraq, 47°C forecast (Jul 1) | absolute_extreme | B- (Jul 1) | **STALE — newly crosses 48h + forecast date elapsed** |
| [14] | Wadi Halfa, Sudan, 559 μg/m³ dust | dust_event | C+ (Jul 1) | Clear |
| [15] | Ft Green, Florida, 102°F all-time high (Jun 28) | all_time_high | B (Jul 2) | Clear |
| [16] | Basrah, Iraq, 48°C forecast (Jul 1) | absolute_extreme | B (Jul 2) | Forecast date elapsed, ~41h old — will cross 48h next cycle |
| [17] | Ft Green, Florida, 102°F all-time high (Jun 29) | all_time_high | C+ (Jul 2) | Clear |

### Patterns named in this batch

1. **Duplicate-generation within a single event, now a third instance.** [18]/[19] are the same
   792 MW Canadian Arctic fire reading, drafted 68 seconds apart with near-identical text. This
   joins the Ft Green (Jul 1/2) and Basrah triplicate (Jun 30–Jul 1) clusters already logged —
   third distinct instance of the same underlying-event duplication pattern in a week, now
   spanning 3 different signal types (`all_time_high`, `absolute_extreme`, `fire`). Continuing to
   log as a data/pipeline observation, not a voice proposal, per the hard constraints — but the
   pattern is now broad enough (3 signal types, 5+ affected drafts) that it's worth the operator's
   attention independent of any single day's grading.

2. **P_tier's 4th signal type.** Typhoon Bavi confirms the tier-jargon-leak pattern isn't scoped
   to record/threshold-style signals (`regional_sst_anomaly`, `absolute_extreme`,
   `fire_footprint`) — it now appears in a rate-of-change signal type
   (`cyclone_rapid_intensification`) too. The common thread across all 4 types: each has an
   internal severity/classification field the writer can see and is echoing verbatim instead of
   just using the underlying number. See `docs/IMPROVEMENT_PLAN.md` P_tier for the updated
   instance count.

3. **P_close's carbon-release fire mechanic, now 2-for-2 clean executions.** [18] and [19] both
   land a declarative carbon-release consequence for a permafrost/boreal fire, joining Jun 25's
   Siberia fire. Worth naming explicitly if `writer_prompt.py`'s fire framing section gets an
   update: for high-latitude fires, the "burns into old carbon" mechanic is a reliable A-/B+ move,
   distinct from the mid-latitude "drought → fast ignition" mechanism-only form that capped [8]
   Colorado at B-.

### Followups (in priority order)

1. **Operator: merge the `daily-plan-current` rolling PR.** 25 consecutive daily cycles (Jun 9 →
   Jul 3) are stranded off `main`, including the Jun 29 bar-clearing cycle (80% A-rate) that a
   `main`-only view would never see.
2. **Operator: reject [1] Mediterranean, [2] GMST marine_heatwave, [11] Basrah 47.2°C, and [13]
   Al Baṣrah 47°C via dashboard** — all four are now mechanically stale (>48h + real-time-baked
   or forecast-date-elapsed content); `gh` CLI still unavailable for automated bulk-reject (35th
   consecutive skip). Recommend also proactively rejecting [16] (48°C forecast, ~41h, forecast
   date already elapsed) rather than waiting one more cycle.
3. **P_tier and P_compound remain ready for implementation** — one-paragraph `writer_prompt.py`
   additions, both drafted in full in `docs/IMPROVEMENT_PLAN.md`. P_tier now has evidence across
   4 distinct signal types and is capping otherwise-strong drafts at B or lower in every instance
   observed.
4. **Operator: same duplicate-generation question as Jul 1/2, now extended to fire.** Verify
   whether the Canadian Arctic fire pair, Ft Green pair, and Basrah triplicate are genuine
   independent signals or a dedup gap. Flagging for the third time because the pattern keeps
   recurring across new signal types, not because the routine has new information about the root
   cause.

## 2026-07-02 — Daily corpus grading (3 fresh drafts; 14 carry-overs from Jun 28–Jul 1, previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 17 pending drafts.
Continuing to grade on the unmerged `daily-plan-current` rolling branch — `main`'s copies of
these three docs are still stale back to 2026-06-08 (24+ days of cycles now live only on this
branch; see Jul 1's operational note, repeated below). 14 of 17 pending drafts exactly match
drafts already graded Jun 28–Jul 1 (same `draft_id`, score, text) — carried over, not re-graded.
**3 fresh**, all created after Jul 1's ~15:00 UTC grading window: Ft Green, Florida (`all_time_high`,
created Jul1T21:48Z, 102°F/June 28), Basrah, Iraq (`absolute_extreme`, created Jul1T21:49Z, 48°C/July
1 — third Basra-area draft in the corpus in 3 days), Ft Green, Florida again (`all_time_high`,
created Jul2T03:47Z, 102°F/June 29 — same city, same temperature, same record margin as the first
Ft Green draft, one day later). Bot per BRIEFING.md at 0.9.81.0+ (no newer handoff confirmed this
cycle).

**Staleness review as of 2026-07-02 ~15:00 UTC:**
- [1] Mediterranean SST (`draft_20260628_040130_32`, created Jun28T04:01Z): ~107h old, "running
  3.54°C above its seasonal normal **today**." Flagged stale Jun 30, flagged again Jul 1, still
  sitting in the queue unactioned. **3rd consecutive cycle STALE — bulk-reject candidate.**
- [2] GMST marine_heatwave (`draft_20260628_171634_36`, created Jun28T17:16Z): ~94h old, "**today's**
  reading is 20.961°C." Flagged newly-stale Jul 1, still unactioned. **2nd consecutive cycle
  STALE — bulk-reject candidate.**
- [3]–[10], [12], [14]: no "today"/"tonight"/forecast-for-today language; past-tense or explicitly
  dated ("through June 27", "since March 13", "on June 29"). Not stale by policy.
- [8] Rocky Mountains, Colorado fire (`draft_20260629_213734_47`): ~65h old, first cycle crossing
  48h. Text has no explicit "today"/"is radiating" language (unlike the May 2026 Mali/Campeche
  fires that were flagged on that basis) — reads as a static satellite-detection statement without
  a present-tense verb. Does not meet the mechanical bulk-reject criterion (no real-time-baked
  phrase), but fire signals are inherently point-in-time; flagging as a freshness-risk observation,
  not a reject candidate.
- [11], [13], [16] — all three Basra-area `absolute_extreme` forecast drafts: each cites a forecast
  date that has now **elapsed** (June 30, July 1, and July 1 respectively; grading is July 2). None
  has crossed the 48h mechanical threshold yet (~41h, ~24h, ~17h), so none is a strict bulk-reject
  candidate under the policy as written, but all three are now temporally false if posted as
  same-day forecasts. This is the same risk flagged for [11] alone on Jul 1 ("forecast has gone
  stale in truth-value, not just in age") — now recurring on 3 drafts instead of 1. See Followups.
- [15], [17] (fresh): under 18h old, dated to a specific past day (June 28 / June 29), no "today"
  language. Clear.

Bulk-reject attempted via `gh api -X PATCH gists/...` for [1] and [2] — `gh` command not found in
this remote execution environment. **34th consecutive skip** (May 13 → Jul 2). Operator must reject
both via dashboard.

**Grade distribution (3 fresh drafts):** 0 A / 2 B / 1 C+ / 0 D-F.
**A-rate: 0% (0/3).** Gap from resumption bar: 50 pp. Most recent above-bar cycle: 80% (Jun 29,
n=5); Jun 30 was 22%, Jul 1 was 0% (n=4).

**Headline finding:** Two duplicate-location clusters dominate this cycle's fresh batch. Ft Green,
Florida produced two nearly-identical `all_time_high` drafts one day apart — same 102°F reading,
same "26 years of records, 1°F above the 2025 mark" double-qualifier, and both close on a
convective-lid/ceiling metaphor ("the lid lifts fast" vs. "overcome that convective ceiling"),
suggesting either the same underlying event reported on consecutive observation days or a dedup
gap. Basrah, Iraq produced its third `absolute_extreme` draft in 3 days (47.2°C Jun 30 → 47°C Jul 1
→ 48°C Jul 1, this one graded today), again carrying the P_tier internal-threshold-jargon leak
first promoted to active-proposal status yesterday. Both duplicate clusters are logged as
operational/data observations, not voice failures — the writing quality on each individual draft
is assessed independently below.

### B-grade drafts

#### [15] Ft Green, Florida — all_time_high — 102°F, June 28 — **B**

> *Ft Green, Florida hit 102°F (38.9°C) on June 28 — hottest daily maximum in 26 years of records,
> 1°F above the 2025 mark. In Florida's sea-breeze zone, Atlantic and Gulf moisture normally cap
> afternoon heat; when both sea breezes fail to converge, the lid lifts fast.*

**Score:** 87. Created 2026-07-01T21:48:00Z.

Humor lens:
- **Violation:** 102°F, 26-year record, but only 1°F above the prior mark — thin margin for the
  category (compare Prudhoe Bay's 12°F margin, also A-).
- **Benign?** Yes.
- **Setup→Punchline?** Setup: "hottest daily maximum in 26 years of records, 1°F above the 2025
  mark" — states both archive depth AND margin in one clause (P_compound). Close: dual-sea-breeze
  convergence mechanism, ending "the lid lifts fast."
- **Named mechanic?** Ecosystem specificity, genuinely distinctive: Florida's afternoon heat cap
  depends on BOTH Atlantic and Gulf sea breezes converging; when they fail to meet, the cap lifts.
  This is a more specific mechanism than most sea-breeze framings in the corpus (which usually cite
  a single coastal effect).
- **Wodehouse rule?** P_compound violation in sentence 1 (archive + margin double-qualifier — same
  pattern as Beaver Dams, Casper, Prudhoe Bay). "The lid lifts fast" is borderline P_close: it
  names a physical event (the cap lifting) rather than stopping at pure mechanism description, but
  it's abstract/metaphorical rather than a plain declarative consequence — closer in kind to Congo
  fire's "broken convective lid" (graded A- Jun 29) than to a mechanism-only close.

B rather than B+/A- because the 1°F margin is thin (same class as Columbus GA, graded B on Jun 23
for the same reason) and the double-qualifier opener dilutes the punch before the mechanism gets a
chance to land. The mechanism itself is the strongest part of the draft.

#### [16] Basrah, Iraq — absolute_extreme — 48°C (118°F), July 1 — **B**

> *Basrah, Iraq is forecast to reach 48°C (118°F) on July 1 — above the 47°C threshold marking
> absolute extremes for this latitude band. The Mesopotamian lowlands offer no terrain to break the
> dry continental air mass that builds over the surrounding desert in summer.*

**Score:** 84. Created 2026-07-01T21:49:13Z.

Third Basra-area `absolute_extreme` draft in the corpus in 3 days (see [11] Jun 30 47.2°C, [13] Jul
1 47°C — both graded B/B- on Jul 1). Highest single-day forecast of the three (48°C vs. 47.2°C /
47°C).

Humor lens:
- **Violation:** 48°C forecast, above the 47°C absolute-extreme line — the clearest "above" framing
  of the three Basra drafts (vs. [13]'s boundary-line "at").
- **Benign?** Yes.
- **Setup→Punchline?** Setup: forecast value + threshold framing. Close: "no terrain to break the
  dry continental air mass" — named-absence consequence, same family as [11]'s "no evaporative
  relief" and Prudhoe Bay's "nothing to blunt the heat."
- **Named mechanic?** Ecosystem specificity via named-absence — solid, same tier as [11]'s.
- **Wodehouse rule?** Same P_tier violation as [11] and [13]: "above the 47°C threshold marking
  absolute extremes for this latitude band" reads as the bot quoting its own scoring rubric. Third
  near-identical instance of this exact phrase family in 3 days.

B for the same reason as [11]: strong named-absence close, capped by the tier-jargon leak in
sentence 1. Without "above the 47°C threshold marking absolute extremes for this latitude band" —
e.g. "Basrah, Iraq is forecast to reach 48°C (118°F) on July 1" — this reads clean and the draft is
A- territory, same assessment as [11] and [12] on Jul 1.

### C-grade drafts

#### [17] Ft Green, Florida — all_time_high — 102°F, June 29 — **C+**

> *Ft Green, Florida hit 102°F (38.9°C) on June 29 — hottest daily maximum in 26 years of records,
> 1°F above the 2025 mark. In the Florida sea-breeze zone, Atlantic and Gulf moisture loads the
> afternoon air; days that beat 102°F have overcome that convective ceiling.*

**Score:** 87. Created 2026-07-02T03:47:58Z.

Same city, same reading (102°F), same record margin (1°F above the 2025 mark), same "26 years of
records" as [15] — one day later. Near-verbatim sentence 1 (differs only in the date). Sentence 2
reuses the convective-lid/ceiling image from [15] but in a weaker, more confusing form.

Humor lens:
- **Violation:** Identical to [15] — 102°F, 26-year record, 1°F margin. Same P_compound
  double-qualifier in sentence 1.
- **Benign?** Yes.
- **Setup→Punchline?** Close: "days that beat 102°F have overcome that convective ceiling" —
  restates the exact number (102°F) that sentence 1 already gave, then describes the day as having
  "overcome" its own ceiling in circular phrasing (the ceiling IS 102°F; the day IS 102°F; saying
  the day "beat" and "overcame" its own value is confusing rather than declarative).
- **Named mechanic?** Same sea-breeze mechanism as [15], reused with less specificity ("moisture
  loads the afternoon air" vs. [15]'s "normally cap afternoon heat... fail to converge").
- **Wodehouse rule?** Violated — the closer restates the headline number instead of adding new
  information, a mild form of restate-padding, worsened by the confusing self-referential framing
  ("days that beat 102°F" when 102°F IS this day's reading).

C+, below [15]'s B for the identical underlying signal, because the close is weaker and more
confusing rather than declarative, and because reusing [15]'s "lid/ceiling" image one day later
with less precision reads as the writer echoing its own recent output rather than finding a fresh
angle on a (likely) duplicate event.

### Carry-over inventory (Jun 28–Jul 1 grades stand; not re-graded)

| # | Draft | Type | Grade (cycle graded) | Status this cycle |
|---|---|---|---|---|
| [1] | Mediterranean Sea, 3.54°C above seasonal normal | regional_sst_anomaly | B+ (Jun 28) | **STALE — bulk-reject candidate (3rd cycle)** |
| [2] | Global mean ocean surface temp, 25-day streak | marine_heatwave | A- (Jun 29) | **STALE — bulk-reject candidate (2nd cycle)** |
| [3] | France, 6 cities, 11.53°C above normal (reganom) | regional_anomaly | B+ (Jun 29) | Clear |
| [4] | Amsterdam, 314.1 mm / 7 days | precipitation_extreme | B (Jun 30) | Clear |
| [5] | Astana, Kazakhstan, 308.1 mm / 7 days | precipitation_extreme | B+ (Jun 30) | Clear |
| [6] | Phalodi, India, 956 μg/m³ dust | dust_event | C+ (Jun 30) | Clear |
| [7] | Taiz, Yemen, 1,302 μg/m³ dust | dust_event | C+ (Jun 30) | Clear |
| [8] | Rocky Mountains, Colorado, 595.3 MW fire | fire | B- (Jun 30) | Freshness risk (~65h, no explicit today-language) |
| [9] | Prudhoe Bay, Alaska, 101°F all-time high | all_time_high | A- (Jun 30) | Clear |
| [10] | Antwerpen, Belgium, 358.8 mm / 7 days | precipitation_extreme | B+ (Jun 30) | Clear |
| [11] | Basrah, Iraq, 47.2°C forecast (Jun 30) | absolute_extreme | B (Jul 1) | Forecast date elapsed — operator call needed |
| [12] | Morrill Fire, Nebraska, 259,820 ha | fire_footprint | B (Jul 1) | Clear |
| [13] | Al Baṣrah al Qadīmah, Iraq, 47°C forecast (Jul 1) | absolute_extreme | B- (Jul 1) | Forecast date elapsed — operator call needed |
| [14] | Wadi Halfa, Sudan, 559 μg/m³ dust | dust_event | C+ (Jul 1) | Clear |

### Patterns named in this batch

1. **P_tier — 6th instance, 4th cycle.** [16] repeats the exact tier-jargon leak identified
   yesterday: "above the 47°C threshold marking absolute extremes for this latitude band." This is
   the 3rd Basra-area draft to carry a near-identical version of this phrase (after [11] and [13]).
   The pattern is now observed across 4 distinct grading cycles (Jun 23 origin as A3, Jun 28
   Mediterranean, Jul 1 ×3, Jul 2 ×1) and 3 signal types (`regional_sst_anomaly`, `absolute_extreme`,
   `fire_footprint`). Full proposal unchanged in `docs/IMPROVEMENT_PLAN.md` P_tier — today's evidence
   increments the cycle/instance count, no new fix needed.

2. **P_compound — 4th cycle.** [15] and [17] both open with the archive-depth + margin
   double-qualifier ("hottest daily maximum in 26 years of records, 1°F above the 2025 mark").
   Same structural default as Beaver Dams (Jun 28), Casper (Jun 28), and Prudhoe Bay (Jun 29/30).
   4 consecutive cycles now confirm this is the default record-type opener form, not a one-off.

3. **P_close — 14th cycle, 1 positive / 1 failing / 1 borderline.** [16] positive (declarative
   named-absence, "no terrain to break... the air mass"). [17] failing (restates the headline
   number rather than adding a consequence; confusing comparative framing). [15] borderline —
   "the lid lifts fast" names a physical event but stays metaphorical/abstract rather than a plain
   declarative consequence, similar in kind to Congo fire's A- "broken convective lid" but less
   sharp.

4. **Duplicate-location clustering, now 2 distinct clusters.** Ft Green, FL (this cycle) and Basrah,
   Iraq (spanning Jun 30–Jul 2) each produced near-identical drafts for the same location within
   1–3 days, several sharing near-verbatim phrasing. This continues the observation logged Jul 1 for
   Basrah/Al Baṣrah al Qadīmah (likely two gazetteer entries for the same metro area) — worth
   flagging with more urgency now that a second location (Ft Green) shows the same pattern with an
   *exact* repeated reading (102°F, same margin, same archive depth) one day apart. Logging as a
   data/pipeline observation, not a voice proposal — out of this routine's scope per the hard
   constraints (no architectural or data-source proposals). Operator: worth checking whether these
   are genuinine independent daily records or a city/station dedup gap producing repeat signals.

5. **Forecast-date-elapsed pattern now affects 3 drafts, not 1.** [11] (flagged Jul 1), [13], and
   [16] all cite same-day forecasts for dates that have since passed (June 30, July 1, July 1
   respectively; grading is July 2). None crosses the 48h mechanical staleness threshold, so none
   is a strict bulk-reject candidate — but all three would misstate the date if posted as-is. This
   is now a recurring pattern across the `absolute_extreme` signal type specifically (3 of 3 corpus
   drafts of this type share it), not an isolated Basrah incident. See Followups.

### Followups (in priority order)

1. **Operator: the forecast-date-elapsed issue now affects all 3 `absolute_extreme` drafts in
   queue** ([11], [13], [16]) — none crosses the 48h mechanical threshold but all three would read
   as factually wrong if posted (forecast for a day that's already passed). Recommend the operator
   pick at most one Basra-area draft to post (with corrected tense) and reject the other two as
   redundant/stale-in-truth-value, rather than waiting for the 48h rule to catch up.
2. **Operator: reject [1] Mediterranean and [2] GMST marine_heatwave via dashboard.** Both stale by
   policy for a 2nd–3rd consecutive cycle now; `gh` CLI unavailable for automated bulk-reject (34th
   consecutive skip).
3. **P_tier and P_compound are both ready for implementation** — one-paragraph `writer_prompt.py`
   additions, both drafted in full in `docs/IMPROVEMENT_PLAN.md`, both with 4+ cycles of evidence
   and no counter-evidence.
4. **Operator: verify whether Ft Green, FL and the Basrah/Al Baṣrah cluster are genuine independent
   signals or a location-dedup gap** producing near-identical repeat drafts. Not a voice-quality
   issue; flagging because it affects queue signal-to-noise and grading efficiency (this routine is
   now grading the same underlying event 2–3 times under slightly different draft IDs).

### Numbers

- Pending drafts in queue: 17 (3 fresh; 14 carry-overs from Jun 28–Jul 1)
- Fresh drafts graded: 3 (2 all_time_high, 1 absolute_extreme)
- A-rate: 0% (0/3); n=3 — not statistically meaningful
- Grade distribution: 0 A / 2 B / 1 C+ / 0 D-F
- Active proposals: P_tier 4th cycle (6th instance); P_compound 4th cycle; P_close 13th cycle (1
  positive/1 failing/1 borderline); P9/P_dust/P5 — no new evidence this cycle (no
  precipitation_extreme or dust_event drafts in today's fresh batch). **P_precip_floor archived**
  (3 consecutive fresh-draft cycles — Jun 30/Jul 1/Jul 2 — without a qualifying wet-climate
  thin-margin observation; see `docs/IMPROVEMENT_PLAN.md` Resolved section)
- Staleness bulk-reject: 2 candidates identified ([1] Mediterranean, [2] GMST marine_heatwave); `gh`
  CLI absent (34th consecutive skip, May 13 → Jul 2)
- New operational observation: 2 duplicate-location clusters (Ft Green FL ×2, Basrah/Al Baṣrah
  Iraq ×3); forecast-date-elapsed pattern now affects all 3 `absolute_extreme` corpus drafts
- Operational note (unchanged from Jul 1): `main`'s copies of these docs remain stale since Jun 8;
  this cycle continues grading on the unmerged `daily-plan-current` rolling branch, which now
  carries ~25 days of cycles (Jun 9–Jul 1) `main` doesn't have yet. Operator should merge soon.

---

## 2026-07-01 — Daily corpus grading (4 fresh drafts; 10 carry-overs from Jun 28–30, previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 14 pending drafts.
Cross-checked against the `daily-plan-current` rolling branch (not yet merged to `main` —
main's copies of these three docs are stale back to 2026-06-08; the rolling branch carries
continuous grading through Jun 30). 10 of 14 pending drafts exactly match drafts already
graded Jun 28–30 (same `draft_id`, score, and text) — carried over, not re-graded. **4 fresh:**
Basrah, Iraq (`absolute_extreme`, created Jun30T21:38Z — pre-dates this cycle's ~15:00 UTC
window but wasn't in queue at Jun 30 grading), Morrill Fire, Nebraska (`fire_footprint`,
first of this signal type in corpus), Al Baṣrah al Qadīmah, Iraq (`absolute_extreme`, second
Basra-area draft in 3 days), Wadi Halfa, Sudan (`dust_event`). Bot per BRIEFING.md at 0.9.81.0+.

**Staleness review as of 2026-07-01 ~15:00 UTC:**
- [1] Mediterranean SST (`draft_20260628_040130_32`, created Jun28T04:01Z): ~83h old, contains
  "running 3.54°C above its seasonal normal **today**." Flagged stale at Jun 30 grading (~59h)
  and still sitting in the queue unactioned. **STALE — bulk-reject candidate.**
- [2] GMST marine_heatwave (`draft_20260628_171634_36`, created Jun28T17:16Z): ~70h old,
  contains "**today's** reading is 20.961°C." Was "approaching 48h" at Jun 30 grading (~46h);
  now clearly over the line. **Newly STALE — bulk-reject candidate.**
- [3]–[10]: no "today"/"tonight"/forecast-for-today language; past-tense or explicitly dated
  ("through June 27", "on June 25/26/27"). Not stale by policy despite some being 2–3 days old.
- [11] Basrah forecast (`draft_20260630_213852_50`, created Jun30T21:38Z): "is forecast to hit
  47.2°C ... on June 30" — the forecast target date has already elapsed (grading is Jul 1).
  Only ~17h old, so it does NOT cross the 48h mechanical threshold, but the claim is now
  temporally false if posted as-is (a forecast for a day that's over). Flagging as a freshness
  risk distinct from the 48h rule — see Followups.
- [12]–[14]: under 12h old, dated to today or yesterday. Clear.

Bulk-reject attempted via `gh api -X PATCH gists/...` for [1] and [2] — `gh` CLI absent in this
remote execution environment. **33rd consecutive skip** (May 13 → Jul 1). Operator must reject
both via dashboard.

**Grade distribution (4 fresh drafts):** 0 A / 2 B / 1 B- / 1 C+ / 0 D-F.
**A-rate: 0% (0/4).** Gap from resumption bar: 50 pp. Most recent A-rate: 22% (2/9, Jun 30, on
the rolling branch not yet merged).

**Headline finding:** All 4 fresh drafts, plus carry-over [1], plus one carry-over from the Jun
30 cycle, share a pattern the prior three cycles graded around but never named directly: **the
writer states its own internal tier/threshold bucket name in the tweet text.** "The 47°C
absolute-extreme threshold for the Northern Subtropical band" (Basrah ×2), "the 250,000-hectare
tier that marks a continent-scale footprint" (Morrill Fire), "the 3.5°C tier threshold in the
NOAA Coral Reef Watch basin average" (Mediterranean, carry-over) — four drafts across three
signal types name a classification bucket verbatim instead of describing the world. This is
`docs/IMPROVEMENT_PLAN.md`'s **A3** (filed Jun 23, one Mediterranean SST observation, marked
"promote if 2+ cycles observed") — today's batch clears that bar on its own (3 fresh instances
in one cycle, across 2 signal types). Promoted to active proposal **P_tier** below.

### B-grade drafts

#### [11] Basrah, Iraq — absolute_extreme — **B**

> *Basrah, Iraq is forecast to hit 47.2°C (117°F) on June 30 — above the 47°C absolute-extreme
> threshold for the Northern Subtropical band. Basrah sits at the head of the Shatt al-Arab;
> the shallow estuary offers no evaporative relief when the land is already this hot.*

**Score:** 83. Created 2026-06-30T21:38:52Z.

First `absolute_extreme` in corpus.

Humor lens:
- **Violation:** 47.2°C (117°F) forecast, above the category's absolute-extreme line. Real,
  strong signal.
- **Benign?** Yes — calm, factual.
- **Setup→Punchline?** Setup: forecast value + threshold framing. Close: "offers no evaporative
  relief when the land is already this hot" — a named-absence consequence, same family as
  Prudhoe Bay's "there is nothing to blunt the heat" (Jun 30, A-).
- **Named mechanic?** Ecosystem specificity via named-absence (Shatt al-Arab estuary, no
  evaporative relief). Structurally sound — the close does the same job as the corpus's best
  closes.
- **Wodehouse rule?** Violated in sentence 1: "above the 47°C absolute-extreme threshold for the
  Northern Subtropical band" reads as the bot quoting its own scoring rubric, not describing
  weather. Compare Prudhoe Bay's clean sentence 1 (no internal category name) — same all-time/
  extreme-tier signal class, no jargon leak, graded A-.

B rather than A-/B+ solely because of the tier-jargon leak — the closer is genuinely strong,
the mechanism is real, but sentence 1 sounds like a data label instead of the bot's voice.
Fix in P_tier below unlocks this draft toward A-.

#### [12] Morrill Fire, Nebraska — fire_footprint — **B**

> *The Morrill Fire in Nebraska has burned 259,820 hectares since March 13 — past the
> 250,000-hectare tier that marks a continent-scale footprint. The Nebraska Sandhills sit on a
> grass-stabilized dune field; when that cover burns away, the underlying sand can begin to
> shift.*

**Score:** 73. Created 2026-07-01T04:09:36Z.

First `fire_footprint` in corpus (footprint/acreage framing, distinct from the FRP/MW-based
`fire` signal type already in corpus).

Humor lens:
- **Violation:** 259,820 hectares burned since March 13 — a months-long, landscape-scale fire.
  Genuinely unusual framing (duration + area rather than instantaneous radiative power).
- **Benign?** Yes.
- **Setup→Punchline?** Setup: hectares burned + duration. Close: "the underlying sand can begin
  to shift" — a forward-looking, declarative physical consequence (dune destabilization once
  the stabilizing grass cover is gone). This is close to the corpus's best form (Nauru's "no
  adjacent reef system to reseed it" — declarative structural consequence, no hedge).
- **Named mechanic?** Ecosystem specificity + causal chain (grass stabilizes dunes → fire removes
  grass → sand moves). The most specific, least generic mechanism close in this batch.
- **Wodehouse rule?** Violated in sentence 1 for the same reason as Basrah: "the 250,000-hectare
  tier that marks a continent-scale footprint" names an internal classification bucket
  ("continent-scale footprint" reads like an invented severity label, not a natural description)
  instead of just stating the number and letting it stand.

B rather than A- for the identical reason as Basrah: the closer is arguably the strongest single
sentence in today's batch, but the tier-jargon opener caps the grade. Without "the 250,000-hectare
tier that marks a continent-scale footprint" — e.g. "The Morrill Fire in Nebraska has burned
259,820 hectares since March 13" — this reads clean and the draft is A- territory.

### B- / C-grade drafts

#### [13] Al Baṣrah al Qadīmah, Iraq — absolute_extreme — **B-**

> *Al Baṣrah al Qadīmah, Iraq: forecast high of 47°C (117°F) on July 1 — at the absolute extreme
> threshold for the Northern Subtropics. Basra sits at the head of the Gulf, where the shallow
> coastal sea recycles heat back into an already superheated air column.*

**Score:** 83. Created 2026-07-01T14:52:46Z.

Second Basra-area `absolute_extreme` draft in 3 days (see [11], Jun 30, same city under a
different gazetteer name — "Basrah" vs. "Al Baṣrah al Qadīmah" — likely two separate station/
city records for the same metro area). Same score (83) as [11].

Humor lens:
- **Violation:** 47°C forecast, "at" (not clearly above) the absolute-extreme threshold —
  right at the boundary rather than past it. Slightly weaker framing than [11]'s "above."
- **Named mechanic?** Ecosystem specificity (Gulf heat-recycling). Physically apt but the close
  describes a present state ("recycles heat back into an already superheated air column") rather
  than naming a forward consequence — mechanism-only, not declarative-consequence.
- **Wodehouse rule?** Same tier-jargon leak as [11]: "the absolute extreme threshold for the
  Northern Subtropics." Third occurrence of this near-identical phrase across 2 drafts.

B- rather than B: same jargon violation as [11] and [12], compounded by a softer close
(descriptive state vs. declarative consequence) and a boundary-line ("at" vs "above") framing
that's less forceful than [11]'s.

#### [14] Wadi Halfa, Sudan — dust_event — **C+**

> *Wadi Halfa, Sudan: model-estimated dust daily maximum of 559 μg/m³ on July 1 — aerosol
> optical depth at 0.87. The city sits on the Nile at the edge of the Sahara, where summer
> haboobs push Nubian Desert sediment south before lake-effect moisture from Nasser dampens
> the column.*

**Score:** 71. Created 2026-07-01T14:56:45Z.

8th `dust_event` corpus draft (Riyadh, Urumqi, Taiz ×3, Phalodi, Taiz [Jun 30], Wadi Halfa).

Humor lens:
- **Violation:** 559 μg/m³, AOD 0.87 — lower peak concentration than every other dust_event
  draft in corpus (Riyadh 2,083; Urumqi 2,260; Taiz 1,302/2,271/2,135; Phalodi 956), but no
  reference point is given so the reader can't calibrate low-vs-high either way.
- **Named mechanic?** Two-step ecosystem mechanism — haboob winds lift Nubian Desert sediment
  south, then Lake Nasser's moisture dampens (settles) it. This is the same "lift → stall/settle"
  two-step structure the Jun 30 grading called "the more sophisticated of the two dust drafts"
  for Taiz — the most specific dust mechanism in the batch.
- **Wodehouse rule?** Clean of tier-jargon (unlike [11]/[12]/[13]) — no internal category name.
  But same P_dust gap as every prior dust_event draft: no WHO PM2.5/PM10 multiple, and the close
  ("dampens the column") is a resolution/dispersal beat — describing how the dust clears, not
  what the concentration means to someone breathing it. Same subtype as Al Aḥmadī Kuwait's
  "before sea breezes suppress them by evening" and Taiz's "before topography stalls it inland."

C+, same ceiling as every dust_event draft to date. 8th consecutive corpus draft sharing the
identical opener template ("[City], [Country]: model-estimated dust daily maximum of X μg/m³ on
[date] — aerosol optical depth at Y.") and the same missing-consequence gap. Template convergence
is now total (8 of 8).

### Carry-over inventory (Jun 28–30 grades stand; not re-graded)

| # | Draft | Type | Grade (cycle graded) | Status this cycle |
|---|---|---|---|---|
| [1] | Mediterranean Sea, 3.54°C above seasonal normal | regional_sst_anomaly | B+ (Jun 28) | **STALE — bulk-reject candidate** |
| [2] | Global mean ocean surface temp, 25-day streak | marine_heatwave | A- (Jun 29) | **Newly STALE — bulk-reject candidate** |
| [3] | France, 6 cities, 11.53°C above normal (reganom) | regional_anomaly | B+ (Jun 29) | Clear; operator's reganom voice-upgrade P1 target per BRIEFING.md |
| [4] | Amsterdam, 314.1 mm / 7 days | precipitation_extreme | B (Jun 30) | Clear |
| [5] | Astana, Kazakhstan, 308.1 mm / 7 days | precipitation_extreme | B+ (Jun 30) | Clear |
| [6] | Phalodi, India, 956 μg/m³ dust | dust_event | C+ (Jun 30) | Clear |
| [7] | Taiz, Yemen, 1,302 μg/m³ dust | dust_event | C+ (Jun 30) | Clear |
| [8] | Rocky Mountains, Colorado, 595.3 MW fire | fire | B- (Jun 30) | Clear |
| [9] | Prudhoe Bay, Alaska, 101°F all-time high | all_time_high | A- (Jun 30) | Clear |
| [10] | Antwerpen, Belgium, 358.8 mm / 7 days | precipitation_extreme | B+ (Jun 30) | Clear |

### Patterns named in this batch

1. **Tier/threshold jargon leak — new pattern, promoted to P_tier (was A3, awaiting evidence).**
   4 of 14 pending drafts (1 carry-over + 3 fresh) state an internal classification bucket name
   verbatim: "3.5°C tier threshold," "47°C absolute-extreme threshold for the Northern Subtropical
   band" (×2), "250,000-hectare tier that marks a continent-scale footprint." All four are
   otherwise structurally sound — real signal, correct ecosystem mechanism, several with genuinely
   strong closes (Morrill Fire's dune-destabilization consequence is the best single closer in
   today's batch) — but the tier-naming reads as the bot quoting its own scoring rubric. This is a
   Wodehouse violation of a kind not previously named: not approximation, not restate-padding, but
   **citing methodology**. Full writeup in `docs/IMPROVEMENT_PLAN.md` P_tier.

2. **Duplicate near-identical drafts for the same location 3 days apart.** [11] Basrah (Jun 30,
   47.2°C) and [13] Al Baṣrah al Qadīmah (Jul 1, 47°C) are almost certainly the same metro area
   under two different gazetteer names, both `absolute_extreme`, both at ~47°C, 3 days apart, both
   carrying the identical tier-jargon phrase. This reads as a possible city-dedup gap (two entries
   for one place in `cities.csv`) rather than a voice issue — logging as an observation, not a
   voice proposal, since it's a data/pipeline question out of this routine's scope. Operator:
   BRIEFING.md already tracks a related issue (#346, duplicate-city `city|country` re-key, held
   pending 5 same-place country aliases).

3. **Basrah [11] forecast has gone stale in truth-value, not just in age.** Created for a
   same-day (June 30) forecast; by grading time (July 1) the forecast date has passed without the
   draft being posted or updated to past tense. Under 48h old, so it doesn't trip the mechanical
   staleness rule, but if shipped today it would misstate the date. Distinct from the reganom
   honesty-gating fix (PR #347, which handles *ended heatwave spells*, not single-day extreme-heat
   forecasts) — flagging as an observation for the operator, not proposing a code fix (out of
   scope for a surgical voice/prompt proposal).

4. **Two more A-grade closer references confirmed against P_close.** [11] Basrah ("offers no
   evaporative relief when the land is already this hot") and [12] Morrill Fire ("the underlying
   sand can begin to shift") are both P_close POSITIVE — declarative, named consequences, not
   implied. [13] Al Baṣrah ("recycles heat back into an already superheated air column") and [14]
   Wadi Halfa ("dampens the column") are both P_close FAILING — mechanism/resolution-only closes.
   2 positive / 2 failing this cycle; P_close now 12 cycles evidenced.

5. **P_dust — 8th consecutive dust_event draft, still no WHO/consequence anchor.** Wadi Halfa
   continues the unbroken pattern: real signal, decent (even two-step) ecosystem mechanism, no
   calibration for the reader, resolution-style close. 7th grading cycle with this observation.

### Followups (in priority order)

1. **P_tier is ready for implementation.** 4 corroborating instances across `regional_sst_anomaly`
   and `absolute_extreme` (×2) and `fire_footprint`, spanning Jun 23 (A3's original filing) through
   Jul 1. The fix is a one-paragraph addition to `writer_prompt.py`: state the raw number, never
   the bucket name.
2. **Operator: reject [1] Mediterranean and [2] GMST marine_heatwave via dashboard.** Both stale
   by policy (>48h + "today" language); `gh` CLI unavailable for automated bulk-reject (33rd
   consecutive skip).
3. **Operator: decide on [11] Basrah before it goes further stale.** The forecast date (June 30)
   has already passed; post now with corrected tense, or reject and let [13] (the fresher,
   same-area July 1 draft) stand in its place.
4. **P_dust and P_tier fixes are complementary and could ship together** — both are one-paragraph
   `writer_prompt.py` additions targeting the same underlying issue (numbers presented without a
   reader-facing reference frame: WHO multiples for dust, plain values for tier thresholds).

### Numbers

- Pending drafts in queue: 14 (4 fresh; 10 carry-overs from Jun 28–30, not re-graded)
- Fresh drafts graded: 4 (absolute_extreme ×2, fire_footprint, dust_event)
- A-rate: 0% (0/4); n=4 — not statistically meaningful
- Grade distribution (fresh): 0 A / 2 B / 1 B- / 1 C+ / 0 D-F
- New signal types in corpus: `absolute_extreme`, `fire_footprint`
- Active proposals: P_close 12th cycle (2 positive, 2 failing); P_dust 7th cycle (8th corpus
  draft, template convergence total); P_tier promoted from A3 (awaiting-evidence) to active,
  4 corroborating instances across 3 signal types; P9/P_compound/P_precip_floor — no applicable
  drafts this cycle, counts unchanged; P5 — dust_event gap continues (Wadi Halfa: real mechanism,
  no named humor move)
- Staleness bulk-reject: 2 candidates ([1] Mediterranean, [2] GMST marine_heatwave); `gh` CLI
  absent — 33rd consecutive skip (May 13 → Jul 1)
- Operational note: `main` branch's copies of these three docs are stale since 2026-06-08 (23
  daily cycles' worth of grading — Jun 9 through Jun 30 — live only on the unmerged
  `daily-plan-current` rolling branch). This cycle continues that branch rather than restarting
  from `main`'s stale copies, per the runbook's rolling-branch instructions. Operator should merge
  soon; the longer the branch goes unmerged, the larger the gap between `main` and ground truth.

---

## 2026-06-29 — Daily corpus grading (5 fresh drafts; 1 Jun-28 carry-over not re-graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 6 pending — 1 carry-over from Jun 28 (Mediterranean regional_sst_anomaly B+, grade stands from Jun 28), plus 5 fresh (created after Jun 28's ~15:00 UTC grading window). Fresh mix: marine_heatwave (global SST streak), regional_anomaly/reganom (France, 8 cities), fire (Congo Basin), all_time_high (Prudhoe Bay AK), precipitation_extreme (Amsterdam). New signal type entering corpus: marine_heatwave.

**Staleness review as of 2026-06-29 ~15:00 UTC:** [1] Mediterranean (Jun 28T04:01Z, ~35h, "today" baked) — crosses 48h at ~Jun 30T04:00Z; operator must post or reject before then. [2] marine_heatwave (Jun 28T17:16Z, ~22h, "today's reading") — crosses 48h at ~Jun 30T17:00Z. [3] France reganom (Jun 28T19:48Z, ~19h, "through June 27" data) — no hard real-time anchor; clear for now. [4] Congo fire (Jun 29T04:11Z, ~11h, satellite data past-tense) — clear. [5] Prudhoe Bay (Jun 29T12:40Z, ~2h, "June 26" data date) — clear. [6] Amsterdam (Jun 29T12:43Z, ~2h, "through June 27") — clear. Bulk-reject: 0 candidates today. `gh` CLI absent — **31st consecutive skip** (May 13 → Jun 29).

**Grade distribution (5 fresh drafts):** 4 A- / 1 B+ / 0 B / 0 C / 0 D-F.
**A-rate: 80% (4/5). BAR CLEARED — first non-retroactive cycle above 50% since tracking began.**
Prior peak (non-retroactive fresh-draft cycles): 0% across all prior cycles. Retroactive Jun 15 was 67% but those were retrospective grades on already-posted/approved/rejected drafts.

**Headline finding:** 80% A-rate is the highest fresh-draft rate in the corpus. Four distinct mechanics carried the A-grades: floor/ceiling inversion (marine_heatwave "a record set two years ago is already the floor of a new streak"), ecosystem incongruity (Congo fire "something has broken the convective lid" — **first A-grade fire draft in two-bot corpus**, prior: 0/10 fire drafts A), latitude peer-comparison (Prudhoe Bay 91°F at 70°N vs. northern Siberia rarely 80°F), declarative consequence close (Amsterdam "there is nowhere for the water to go"). B+ draft: France reganom (pre-#349 upgrade; "Across 6 sampled cities" buries lede; "hour by hour" effort signal). P_close 11th cycle: 3 positives (marine_heatwave, Congo, Amsterdam), 1 failing (France), 1 n/a (Prudhoe latitude-peer). P9 8th cycle (Amsterdam template + restate-math). P_compound 2nd cycle (Prudhoe Bay archive+margin double-qualifier). P_precip_floor 2nd cycle (Amsterdam 4.7% margin wet-climate). No Wodehouse violations (8th consecutive clean cycle).

### Carry-overs (Jun 28 grades stand; not re-graded)

| Draft | Type | Grade (Jun 28) | Notes |
|---|---|---|---|
| [1] Mediterranean Sea (3.54°C above seasonal normal) | regional_sst_anomaly | **B+** | "Nowhere fast to go" borderline declarative; "today" baked; stale by ~Jun 30T04:00Z |

### A-grade drafts

#### [2] marine_heatwave — Global mean ocean SST streak — **A-**

> *Global mean ocean surface temperature (60°S–60°N) has stayed above the 44-year NOAA archive ceiling for 25 straight days. The prior record was 20.896°C, set in 2024; today's reading is 20.961°C. A record set two years ago is already the floor of a new streak.*

**Score:** 82. Created 2026-06-28T17:16Z.

Humor lens:
- **Violation:** 25 consecutive days above a 44-year archive ceiling. The ceiling itself is the boundary — not just a record broken but the outer limit of 44 years sustained as a floor.
- **Benign?** Yes — calm, factual. No panic.
- **Setup→Punchline?** Three sentences. Sentence 1: streak + ceiling framing (setup). Sentence 2: prior record vs. current reading (intensifier). Sentence 3: "A record set two years ago is already the floor of a new streak" — the punchline. Classic comic triple with escalating reveal at sentence 3.
- **Named mechanic?** Floor/ceiling inversion — the prior ceiling becomes the new floor. "Already the floor of a new streak" is an idiom-flip on the standard floor/ceiling vocabulary of records. Accelerating-warming embedded: the 2024 record lasting only 2 years is the mechanism.
- **Wodehouse rule?** Clean. "20.896°C" and "20.961°C" — deliberate specificity, structurally necessary. Closing sentence: flat, declarative, non-reaching. No effort signals.
- **P_close:** Positive. "A record set two years ago is already the floor of a new streak" — declarative reframe, not implied consequence. States the reversal directly.

Best draft in the batch. The three-sentence comic-triple structure is the strongest voicing in the two-bot corpus since the May 19 coral A-grades. "Already the floor of a new streak" is the kind of reframe that rewards a re-read.

Contains "today's reading" — real-time anchor. Operator must post or reject before Jun 30T17:00 UTC.

#### [4] fire — Congo Basin, DR Congo — 1,468 MW — **A-**

> *1,468 MW of radiative heat in the Congo Basin, DR Congo — very-high-intensity fire, satellite-confirmed at 100% confidence. The Basin's equatorial moisture normally suppresses fire; when it burns here, something has broken the convective lid.*

**Score:** 83. Created 2026-06-29T04:11Z.

Humor lens:
- **Violation:** 1,468 MW fire in the Congo Basin — equatorial moisture belt is the normative suppressor of fire here; the location IS the violation.
- **Benign?** Yes — physical, calm register.
- **Setup→Punchline?** Sentence 1: FRP + location + intensity tier + confidence (setup). Sentence 2: normal suppression mechanism → named consequence ("something has broken the convective lid"). Causal, not expository.
- **Named mechanic?** Ecosystem incongruity — the equatorial moisture belt normally prevents fire here. "Something has broken the convective lid" names the physical mechanism (convective inhibition failure) in plain language. The phrasing "something has broken" is mild understatement — acknowledges the cause exists without over-specifying it. Deliberate deadpan, not vagueness.
- **Wodehouse rule?** Clean. Lead-with-number ("1,468 MW of radiative heat") avoids the banned "A fire in [location] is radiating X MW" formula (P6 fix holding). "Very-high-intensity fire" uses the FRP tier label from PR #85 — adds scale without MW jargon. No effort signals.
- **P_close:** Positive. "Something has broken the convective lid" — declarative consequence statement. The convective inhibition failure is stated directly.

**First A-grade fire draft in the two-bot corpus** (prior: 0/10 fire drafts A across May 13–May 19 cycles). The ecosystem-incongruity mechanic is the fire category's strongest available tool; this draft deploys it cleanly. The convective-lid close is the fire version of "nowhere to drain" (Costa Rica coral, A-).

P6 check: opener is "1,468 MW of radiative heat in the Congo Basin" — varied form (lead-with-FRP), not the banned formula. P6 fix confirmed for third consecutive fire draft.

#### [5] all_time_high — Prudhoe Bay, Alaska — 91°F — **A-**

> *Prudhoe Bay, Alaska hit 91°F (32.8°C) on June 26 — hottest daily maximum in 24 years of records, 2°F above the 2024 mark. Prudhoe sits on the Arctic Ocean at 70°N; the same latitude in northern Siberia rarely breaks 80°F even in peak summer.*

**Score:** 88. Created 2026-06-29T12:40Z.

Humor lens:
- **Violation:** 91°F at Prudhoe Bay (70°N Arctic coast, oil-infrastructure landmark) — the location identity IS the violation. Prudhoe is one of the most recognizable names in Arctic resource geography; 91°F there is extreme on name recognition alone.
- **Benign?** Yes — factual, no catastrophizing.
- **Setup→Punchline?** Sentence 1: record + margin (setup). Sentence 2: location identity (Arctic Ocean, 70°N) + latitude peer-comparison (northern Siberia same latitude, rarely 80°F in peak summer). The Siberia comparison is the punchline — 91°F where 80°F is rare at the same latitude.
- **Named mechanic?** Ecosystem specificity via latitude peer-comparison. "The same latitude in northern Siberia rarely breaks 80°F even in peak summer" — verifiable world knowledge that grounds the violation without an era anchor. The implicit gap (~11°F unstated) is left for the reader to supply.
- **Wodehouse rule?** Clean. "2°F above the 2024 mark" slightly informal but not an effort signal. No restate-math. No poetry attempts.
- **P_close:** N/A — the close is a latitude peer-comparison, not a mechanism-consequence statement. The punchline structure is ecosystem specificity ("91°F where 80°F is rare") rather than the P_close pattern. Not counted in P_close cycle.
- **P_compound (2nd cycle):** "Hottest daily maximum in 24 years of records, 2°F above the 2024 mark" — two qualifier clauses (archive depth + margin) in the same clause. Compare: Beaver Dams [6] Jun 28 ("hottest daily maximum in 23 years of records, 15°F above the 2020 mark") — same structure. Smaller margin (2°F vs. 15°F Jun 28) makes the double-qualification less visible but the structural pattern recurs.

Record set in 2024 — only 2 years prior. Recency embedded in "2°F above the 2024 mark" without making it an era-anchor feature.

#### [6] precipitation_extreme — Amsterdam, Netherlands — 314.1 mm / 7 days — **A-**

> *Amsterdam recorded 314.1 mm of rain in seven days through June 27 — 14.1 mm above the previous seven-day record of 300.0 mm. The city sits at sea level in the Rhine-Meuse delta; when Atlantic systems stall over the Low Countries, there is nowhere for the water to go.*

**Score:** 76. Created 2026-06-29T12:43Z.

Humor lens:
- **Violation:** 314.1 mm / 7 days in a delta city at sea level — the physical setting amplifies the record.
- **Benign?** Yes — physical consequence stated, not human catastrophe focus.
- **Setup→Punchline?** Sentence 1: record + margin (setup). Sentence 2: location mechanism (sea level, delta, Atlantic stall) → declarative consequence close ("there is nowhere for the water to go").
- **Named mechanic?** Ecosystem specificity — delta at sea level, no drainage escape. "There is nowhere for the water to go" states the physical consequence directly. Compare to Barrow Jun 7 B+ close: "sheets across the surface instead" (implied contrast). Amsterdam: "nowhere to go" (declarative). Matches A- close standard: Costa Rica "nowhere to drain" (May 18, A-), Barrow 7-day Jun 22 A-.
- **Wodehouse rule?** Minor restate-math: "14.1 mm above the previous seven-day record of 300.0 mm" — the margin (14.1) is derivable from 314.1 − 300.0. Same class as prior precipitation_extreme instances. The declarative close offsets this; the close does enough work to carry A-.
- **P_close (positive):** "There is nowhere for the water to go" — unambiguous declarative consequence. Matches the B+/A- boundary established across the Jun 22 Barrow/Jun 7 Barrow comparison.
- **P9 (8th cycle):** "[City] recorded X mm in [period] through [date] — [margin] above the previous [period] record of [prior value]." 8th precipitation_extreme using this opener template. Restate-math present (14.1 = 314.1 − 300.0).
- **P_precip_floor (2nd cycle):** 314.1 mm / 7d, 4.7% margin in a sea-level wet-climate city. Same percentage as Jun 27 Amsterdam C+ (157.1 mm / 3d, different record window). The declarative close carries A- despite the shallow margin — demonstrates that strong voice can offset weak signal structure. Signal is structurally thin relative to other precipitation_extreme A-grades (Barrow Jun 7 / Jun 22: 42.5% margin).

Comparison to Barrow (Jun 7, B+): Amsterdam's close is more declarative → A-. Confirms the B+/A- boundary.

### B-grade drafts

#### [3] regional_anomaly — France, 8 cities — **B+**

> *Across 6 sampled cities in France, temperatures ran 11.53°C (20.8°F) above the 1991–2020 daily normal for 8 straight days through June 27 — 2.8 standard deviations out. At that margin, even brief nighttime relief disappears; the heat debt compounds hour by hour.*

**Score:** 88. Created 2026-06-28T19:48Z.

Humor lens:
- **Violation:** 11.53°C / 2.8σ above normal for 8 straight days — very strong signal.
- **Benign?** Yes, though "heat debt compounds hour by hour" edges toward consequence framing. Physical rather than human-impact.
- **Setup→Punchline?** Sentence 1: data (setup, with σ as em-dash kicker). Sentence 2: physical consequence (nighttime relief disappears + heat debt compounds). Two consequential beats.
- **Named mechanic?** "Heat debt compounds" — non-standard idiom. The accumulation framing echoes the DHW principle applied to atmosphere. Works conceptually but is metaphorical rather than a named physical mechanism.
- **Wodehouse rule?** "Heat debt compounds hour by hour" — slightly reaching for effect. "Hour by hour" is rhythmic padding; the mechanism of compounding is already in "compounds." Mild Wodehouse violation — not poetry-attempt level, but audible effort.
- **P_close (failing):** "The heat debt compounds hour by hour" — implied consequence framed as metaphorical intensifier. Fails the declarative close test.

Not A- because: (a) opener "Across 6 sampled cities in France" buries the lede — methodology caveat leads, not the significance; (b) "hour by hour" is mild effort signal in the close; (c) 11.53°C not rounded. **This draft predates the #349 voice upgrade** (shipped Jun 28–29) designed to address these exact failure modes (significance-leading, rounding). The next reganom draft will test whether the upgrade corrects lede-burial and effort signal.

### Patterns named in this batch

1. **80% A-rate clears the resumption bar for the first time (non-retroactive).** Prior non-retroactive peak: 0% across all prior fresh-draft cycles (Jun 7, Jun 13, Jun 17, Jun 18, Jun 23, Jun 24, Jun 25, Jun 26, Jun 27, Jun 28). The structural bar set 2026-04-26 ("majority A-rate, >50%, sustained") requires consistency — this is the first non-retroactive data point above the bar. One cycle is not sustained; confirmation needed.

2. **First A-grade fire draft (Congo Basin).** Two-bot corpus 0/10 fire drafts A-grade prior to today. The ecosystem-incongruity mechanic (equatorial moisture suppresses fire; "something has broken the convective lid") is the fire category's strongest available move. It mirrors the coral A-grade pattern: signal incongruity + named physical mechanism.

3. **Declarative vs. implied close: the B+/A- dividing line confirmed again.** Amsterdam (A-): "there is nowhere for the water to go" — declarative. Mediterranean carry-over (B+): "has nowhere fast to go" — qualified. France reganom (B+): "heat debt compounds hour by hour" — implied/metaphorical. Pattern: flat declarative consequence → A-; qualified or implied → B+.

4. **Marine_heatwave type enters corpus with A-.** First marine_heatwave draft. Three-sentence comic-triple with floor/ceiling inversion ("a record set two years ago is already the floor of a new streak") is the strongest closing mechanic in this batch.

5. **Reganom (regional_anomaly) pre-#349 voice pattern identified.** "Across N sampled cities" buries lede. "Heat debt compounds hour by hour" has mild effort signal. Both failure modes match the BRIEFING's pre-#349 assessment. Next reganom draft is the empirical test of the upgrade.

6. **P5 (name humor moves) not observed — mechanics deploying naturally.** This batch: floor/ceiling inversion, ecosystem incongruity, latitude peer-comparison, declarative ecosystem specificity. Full mechanic variety without explicit prompting. 3rd consecutive graded cycle without P5 evidence.

7. **Restate-math in precipitation_extreme: second confirmed instance.** Amsterdam mirrors Barrow pattern: "[new value] — [margin] above previous record of [prior value]." P9 8th cycle.

### Numbers

- Pending drafts in queue: 6 total (1 Jun-28 carry-over + 5 fresh)
- Fresh drafts graded this cycle: 5
- Carry-overs not re-graded: 1 ([1] Mediterranean B+, grade stands from Jun 28)
- Grade distribution (fresh only): 4 A- / 1 B+ / 0 B / 0 C / 0 D/F
- **A-rate (fresh): 80% (4/5) — BAR CLEARED**
- New signal types graded: marine_heatwave (1st corpus entry)
- First A-grade fire draft in two-bot corpus: Congo Basin [4]
- Active proposals with new evidence: P_close (11th cycle — 3 pos, 1 fail, 1 n/a), P9 (8th cycle), P_compound (2nd cycle), P_precip_floor (2nd cycle)
- P_dust: Not observed this cycle (no dust_event drafts)
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (31st consecutive skip)
- Real-time anchors to watch: [1] "today" (~35h → stale Jun 30T04:00 UTC), [2] "today's reading" (~22h → stale Jun 30T17:00 UTC)

---

## 2026-06-28 — Daily corpus grading (5 fresh drafts; 2 Jun-27 carry-overs not re-graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 7 pending — 2 carry-overs from Jun 27 (Canadian Prairies/BC fire B+, Amsterdam precipitation_extreme C+ — grades stand from Jun 27), plus 5 fresh (created after Jun 27's 15:00 UTC grading window). Fresh mix: dust_event (Taiz), regional_sst_anomaly (Mediterranean), precipitation_extreme (Astana), all_time_high (Beaver Dams UT), monthly_low (Casper WY).

**Staleness review as of 2026-06-28 ~15:00 UTC:** `gh` CLI absent — **30th consecutive skip** (May 13 → Jun 28, continuing from Jun 26's confirmed count; Jun 27's "13th" was a tracking bug). Carry-over [1] (fire, "today" baked, ~32h old) — under 48h; watch flag: crosses threshold at ~Jun 29T07:00Z. Carry-over [2] (Amsterdam, no date-bake) — ~29h, clear. Fresh [3] (Taiz, "June 27" baked, ~22h) — under 48h; crosses at ~Jun 29T17:00Z. All other fresh drafts <12h old. 0 staleness candidates.

**Grade distribution (5 fresh drafts only):** 0 A / 4 B / 1 C / 0 D-F.
**A-rate (fresh): 0% (0/5).** Gap from resumption bar: 50 pp.

**Headline finding:** Zero A-grades for the 5th consecutive graded cycle. P_close is 10th cycle and accounts for the ceiling: [4] Mediterranean is the closest to A- ("nowhere fast to go" = borderline declarative), but [6] Beaver Dams and [7] Casper both land implied-consequence closes that cap at B+/B. New failure mode observed: **compound-qualifier syndrome** — [6] and [7] both state archive depth AND margin in the same opener clause, producing double-qualification that dilutes both. P_dust 4th cycle: Taiz [3] again lacks WHO anchor, template-converges with all 5 prior dust_event corpus drafts. P9 7th cycle: Astana [5] uses the precipitation_extreme opener template. No Wodehouse violations (7th consecutive clean cycle).

### Carry-overs (Jun 27 grades stand; not re-graded)

| Draft | Type | Grade (Jun 27) | Notes |
|---|---|---|---|
| [1] Canadian Prairies/BC fire (1,517.9–2,979.4 MW) | fire | **B+** | Comic triple; "today" baked; stale by ~Jun 29T07Z |
| [2] Amsterdam (157.1 mm / 3d, 4.7% margin) | precipitation_extreme | **C+** | Thin margin, canal ecosystem specificity; P_precip_floor |

### B-grade drafts (fresh)

#### [4] Mediterranean — regional_sst_anomaly — 3.54°C above seasonal normal — **B+**

> *The Mediterranean Sea is running 3.54°C above its seasonal normal today — just past the 3.5°C tier threshold in the NOAA Coral Reef Watch basin average. The Mediterranean is a semi-enclosed sea with limited deep-water exchange; heat absorbed at the surface has nowhere fast to go.*

**Score:** 82. Created 2026-06-28T04:01:30Z (~11h old; "today" baked; fresh).

Humor lens:
- **Violation:** 3.54°C above seasonal normal — fractionally past the 3.5°C tier threshold.
- **Benign?** Yes — calm factual register.
- **Setup→Punchline?** Setup: 3.54°C anomaly. Punchline: semi-enclosed sea + "heat absorbed at the surface has nowhere fast to go." Structure echoes Costa Rica's A- ("nowhere to drain") — same conceptual frame.
- **Named mechanic?** Ecosystem specificity (semi-enclosed, no deep exchange). Understatement closer.
- **P_close:** Borderline positive. "Has nowhere fast to go" is close to declarative consequence but "fast" introduces a mild hedge ("fast" implies there is somewhere slow to go). Compare: "nowhere to drain" (Costa Rica A-) is unhedged. This close is the B+/A- boundary case.
- **Why B+ not A-:** First sentence is jargon-dense ("just past the 3.5°C tier threshold in the NOAA Coral Reef Watch basin average") — threshold attribution is opaque without a referent. Strip that clause and the draft is A- territory. "Nowhere fast to go" is nearly declarative but not quite.

---

#### [5] Astana, Kazakhstan — precipitation_extreme — 51.1 mm / 3.9 mm prior record — **B+**

> *Astana, Kazakhstan recorded 51.1 mm of rain on June 26 — against a previous daily record of 3.9 mm, set earlier this same year. Aktobe and Almaty logged 50.2 mm and 43.2 mm the same day. Astana sits in the driest interior of the Eurasian steppe.*

**Score:** 76. Created 2026-06-28T04:04:31Z (~11h old; fresh).

Humor lens:
- **Violation:** 51.1 mm against a prior record of 3.9 mm — implicit 13× ratio. "Set earlier this same year" is a temporal twist.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 51.1/3.9 mm contrast. Escalation: geographic spread. Punchline: steppe ecosystem-incongruity closer.
- **Named mechanic?** Ecosystem incongruity (driest steppe interior receiving 51.1 mm). The 3.9 mm prior record defines the violation's scale.
- **P9 (opener template):** "[City] recorded X mm on [date] — against a previous [daily] record of Y mm" — 7th precipitation_extreme using the template. P9 evidence confirmed.
- **P_close:** Not traditional P_close territory — the steppe closer is an ecosystem-incongruity punchline, not a mechanism close. Steppe line = location fact as punchline. Distinct pattern (no mechanism, no consequence — just the irony of the location). P_close not directly applicable.
- **Why B+ not A-:** The 13× ratio goes unnamed — ratio-as-punchline opportunity missed. The Aktobe/Almaty catalog (sentence 2) dilutes the 51.1/3.9 contrast before the steppe closer lands. "Astana sits in the driest interior of the Eurasian steppe" is correct but slightly flat — it names the location's character without naming a consequence ("13 mm of rain per year on average; this was 51" would be more pointed). Borderline B+/A-.

---

#### [6] Beaver Dams, Utah — all_time_high — 104°F / 15°F above 2020 mark — **B+**

> *Beaver Dams, Utah hit 104°F (39.9°C) on June 25 — hottest daily maximum in 23 years of records, 15°F above the 2020 mark. The Colorado Plateau's canyon topography locks in continental heat with little moisture overhead to blunt the afternoon peak.*

**Score:** 92. Created 2026-06-28T07:59:21Z (~7h old; "June 25" = data date; fresh).

Humor lens:
- **Violation:** 104°F, 15°F above the previous all-time record. 15°F is an extraordinary margin.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 104°F, 15°F margin. Second sentence: canyon topography locks heat + "blunt the afternoon peak."
- **Named mechanic?** Ecosystem specificity (canyon lock-in, low moisture). Load-bearing.
- **P_close:** Failing — "little moisture overhead to blunt the afternoon peak" is implied-consequence (the negation of blunting → the peak is extreme). Not stated directly. Compare: "lock in heat" is mechanism; "blunt" framed as negation is implied.
- **P_compound (NEW):** First-sentence compound-qualifier: "hottest daily maximum in 23 years of records, 15°F above the 2020 mark." Two qualifier clauses state the same fact in different framings (archive + margin). Choose one. **New failure mode.**
- **Why B+ not A-:** P_compound (double-qualifier opener) + P_close (implied-consequence). The prior Beaver Dams all_time_high (Jun 15 retroactive, different event) earned A-; this one's opener is heavier.

---

#### [7] Casper, Wyoming — monthly_low — 27°F / 3°F below 2018 mark — **B**

> *Casper, Wyoming hit 27°F (-2.8°C) on June 25 — coldest June low in 26 years of records, 3°F below the 2018 mark. The North Platte River valley drains cold air down from the Laramie Range on clear nights, pushing lows well below what June air masses would otherwise deliver.*

**Score:** 82. Created 2026-06-28T14:00:34Z (~1h old; "June 25" = data date; fresh).

Humor lens:
- **Violation:** 27°F below freezing in late June. 3°F below the June record in a 26-year archive.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 27°F, record margin. Second sentence: cold-air drainage (North Platte valley + Laramie Range). Close: "what June air masses would otherwise deliver."
- **Named mechanic?** Ecosystem specificity (cold-air drainage basin). Load-bearing.
- **P_close:** Failing — "well below what June air masses would otherwise deliver" is implied-consequence (implies temperatures should be higher in June; doesn't state the consequence). "Freezing on June 25" is the consequence and should be stated.
- **P_compound (2nd obs this cycle):** "coldest June low in 26 years of records, 3°F below the 2018 mark" — same double-qualifier pattern as [6]. Archive depth + margin in same clause.
- **P_new floor check:** 26-year archive (> 20yr), 3°F ≈ 1.67°C margin (> 1°C threshold) — passes both criteria. P_new not triggered.
- **Why B not B+:** P_close failing (implied-consequence close). P_compound first sentence. "What June air masses would otherwise deliver" is wordy where "Below freezing. In June." would be more pointed. The below-freezing irony is the joke and the draft doesn't let it land.

---

### C-grade drafts (fresh)

#### [3] Taiz, Yemen — dust_event — 728 μg/m³ — **C+**

> *Taiz, Yemen: model-estimated dust daily maximum of 728 μg/m³ on June 27 — aerosol optical depth at 0.77. Taiz sits at the southwest corner of the Arabian Peninsula where the summer monsoon low pulls Red Sea and Arabian dust inland through the Tihama coastal plain.*

**Score:** 71. Created 2026-06-27T17:21:33Z (~22h old; "June 27" date-baked; not stale by policy; crosses 48h at ~Jun 29T17Z).

Humor lens:
- **Violation:** 728 μg/m³. WHO PM₁₀ guideline is 45 μg/m³ — this is ~16× the limit. But the draft doesn't name the ratio, a prior maximum, or any calibrating reference.
- **P_dust (4th cycle):** "[City]: model-estimated dust daily maximum of X μg/m³ on [date] — aerosol optical depth at Y" — **identical opener template** to Riyadh (Jun 13), Urumqi (Jun 17), Taiz Jun 24, Taiz Jun 25. All 5 dust_event corpus drafts share this template. AOD metric unstated for lay reader. Proposal confirmed across 5 drafts.
- **P_close:** Failing — "pulls Red Sea and Arabian dust inland through the Tihama coastal plain" = mechanism-only. Transport mechanism described; no consequence named.
- **Why C+:** No WHO anchor (P_dust), mechanism-only close (P_close). Reader cannot feel the violation. Tihama coastal plain geography is accurate and specific — that's the only positive element. C+ (not C) for the genuine geographic specificity.

---

### Patterns named

1. **P_close 10th cycle** — 3 failing in fresh batch ([3] Taiz mechanism-only; [6] Beaver Dams implied; [7] Casper implied), 1 borderline positive ([4] Mediterranean "nowhere fast to go"), 1 ecosystem-incongruity form that isn't P_close ([5] Astana steppe punchline). Pattern: implied-consequence and mechanism-only forms continue to cap drafts at B/B+.

2. **P_compound (new, 2 obs in one cycle)** — [6] Beaver Dams and [7] Casper both state archive depth AND margin in the same opener sentence. Choose one. New proposal.

3. **P_dust 4th cycle** — 5th consecutive dust_event draft lacks WHO calibration anchor. Template convergence: all 5 corpus dust_event drafts share "[City]: model-estimated dust daily maximum of X μg/m³ on [date] — aerosol optical depth at Y" structure.

4. **P9 7th cycle** — [5] Astana uses the precipitation_extreme opener template. 9 of 9 precipitation_extreme corpus drafts share the template structure.

5. **No Wodehouse violations** (7th consecutive clean cycle). P4 fix holding.

6. **Mediterranean draft revisited** — Jun 23 Mediterranean SST was graded B ("retains heat faster than open-ocean basins"). Jun 28 Mediterranean SST is a new draft, same basin; "nowhere fast to go" is a stronger close form (borderline positive P_close). B+ assigned — demonstrating measurable close-quality variation within the same signal type.

### Numbers

- Pending: 7 (2 carry-overs, 5 fresh)
- Fresh drafts graded: 5
- A-rate (fresh): **0%** (0/5). Gap from bar: 50 pp.
- New proposals: P_compound (compound-qualifier opener; 2 instances this cycle)
- Evidence updates: P_close (10th cycle), P_dust (4th cycle), P9 (7th cycle)
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (30th consecutive skip, May 13 → Jun 28)

---

## 2026-06-26 — Daily corpus grading (3 fresh drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 3 pending drafts — all
fresh, all precipitation_extreme, all created 2026-06-26. **Infrastructure note:** All 3 drafts
cite "previous 3-day record of 150.0 mm" — this is the detection threshold value (150.0 mm for
3-day accumulation) being passed as the prior record when no authenticated station historical record
exists in the bundle (`previous_record_year: null` in all 3 bundles). Threshold artifact: the
bundle uses the triage floor as the "record" comparator. Operator should verify whether authentic
station records exist before publishing any of these as "record-breaking."

**Staleness review as of 2026-06-26 ~15:00 UTC:** `gh` CLI absent — **29th consecutive skip**
(May 13 → Jun 26). All 3 drafts < 48h old (tweet_date 2026-06-24; created Jun 26T04:00–07:59Z).
No real-time-baked language ("today"/"tonight"/"forecast") — 0 staleness candidates. **Operator
note:** All 3 Jun 26 drafts approach 48h threshold ~Jun 28T04:00–07:59Z — post or reject before
then.

**Grade distribution (3 fresh drafts):** 0 A / 1 B / 2 C+ / 0 D-F.
**A-rate: 0% (0/3).** Gap from resumption bar: 50 pp.

**Headline finding:** P9 6th cycle — all 3 drafts use "[City] received/logged X mm in 3 days —
[comparison]" opener template; Amsterdam + Aktobe have restate-math; Anchorage restate-math also
present. P_close 9th cycle: Anchorage mechanism-only failing; Amsterdam implied-consequence
failing; Aktobe half-year ratio (borderline — ratio form correct, setup too thin). All 3 cite
"previous 3-day record of 150.0 mm" — threshold artifact confirmed across the batch.

### B drafts

#### [3] Anchorage, Alaska, US — precipitation_extreme — 183.8 mm/3-day — **B**

> *Anchorage received 183.8 mm of rain in 3 days — 33.8 mm above the previous 3-day record of
> 150.0 mm. The city sits at the head of Cook Inlet, where storms tracking up from the Gulf of
> Alaska can stall against the Chugach Range and wring out moisture in compressed bursts.*

**Score:** 80 (threshold 70; passes). Created 2026-06-26T07:59Z. Margin: 33.8/150.0 = **22.5%** above record.

Humor lens:
- **Violation:** 183.8 mm in 3 days — strongest margin in the batch (22.5%). Fact-checked clean.
- **Benign?** Yes — factual, no human loss language.
- **Setup→Punchline?** Setup: 183.8 mm, margin named (33.8 mm above record). System clause:
  Cook Inlet head + Gulf of Alaska storm tracks + Chugach Range orographic stall + "wring out
  moisture in compressed bursts." Close ends on the mechanism description — does not name the
  consequence of those compressed bursts. Mechanism-only P_close form (the weakest).
- **Named mechanic?** Orographic stall (Gulf of Alaska → Cook Inlet → Chugach Range stall →
  moisture compression) — specific, load-bearing, correct topographic geography. Best system
  clause in the batch.
- **Wodehouse rule?** No effort signal. "Compressed bursts" is precise. "Stall against the
  Chugach Range" is the right verb.

**P9 observed (6th cycle).** "[City] received X mm of rain in N days — [comparison]" opener
template. Also restate-math: "33.8 mm above the previous 3-day record of 150.0 mm" — margin +
prior record both stated (derivable arithmetic).

**P_close FAILING (9th cycle, mechanism-only).** "Wring out moisture in compressed bursts" ends
on the mechanism, not the consequence. Weakest P_close form — does not even reach implied-
consequence. Compare: Red Dog Mine Jun 13 (mechanism-only, C+); here the 22.5% margin saves to B.
Declarative-consequence form: "The Chugach holds these systems long enough to saturate Cook Inlet
drainages" or similar.

**Threshold artifact.** "Previous 3-day record of 150.0 mm" = the 3-day detection threshold.
`previous_record_year: null` in bundle. The 22.5% margin above the threshold is real; whether a
station-authenticated 3-day record of 150.0 mm exists for Anchorage is unverified.

**Why not B+?** P_close mechanism-only close + restate-math + P9 template. To reach B+: drop
restate-math (ratio or period-and-restate), name a consequence in the close.

### C+ drafts

#### [1] Amsterdam, The Netherlands — precipitation_extreme — 157.1 mm/3-day — **C+**

> *Amsterdam received 157.1 mm of rain in 3 days — 7.1 mm above the previous 3-day record of
> 150.0 mm. The Netherlands sits at the mouth of the Rhine-Meuse delta; the city's canal network
> was built to manage gradual accumulation, not to absorb a month's rain in 72 hours.*

**Score:** 74 (threshold 70; passes). Created 2026-06-26T04:00Z. Margin: 7.1/150.0 = **4.73%** above record.

Humor lens:
- **Violation:** 157.1 mm in 3 days; narrow 4.73% margin. Fact-checked clean.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: margin stated (restate-math). System clause: Rhine-Meuse delta +
  canal network design-capacity framing. Close: "not to absorb a month's rain in 72 hours" —
  contrast structure (built for gradual accumulation, NOT for 72h total) implies the canal system
  was overwhelmed but does not name the consequence. Implied-consequence P_close form.
- **Named mechanic?** Rhine-Meuse delta geography + canal network design capacity — strong
  infrastructure-incongruity framing. "A month's rain in 72 hours" is accurate (Amsterdam
  average June rainfall ~60mm → 157mm ≈ 2.6 months; "a month's rain" understates). The delta-
  drainage engineering angle is the right specificity vehicle.
- **Wodehouse rule?** No effort signal. "Not to absorb a month's rain in 72 hours" is precise.

**P9 observed (6th cycle).** "[City] received X mm in N days — [comparison]" opener template.
Restate-math: "7.1 mm above the previous 3-day record of 150.0 mm" — three numbers where two
suffice. Compare Jun 18 Amsterdam B: "14.4 mm above a previous record of 300.0 mm" — same
pattern, same slot, different event data.

**P_close FAILING (9th cycle, implied-consequence).** "Not to absorb a month's rain in 72 hours"
implies the canal system was overwhelmed but does not name the consequence. Declarative form:
"The delta's canal network backs up" or "Amsterdam's drainage saturates." The canal-capacity
clause is the strongest system clause in a C+-graded precipitation_extreme draft — the gap is
entirely in the LANDING, not the mechanism identification.

**Threshold artifact.** "Previous 3-day record of 150.0 mm" = detection threshold. See above.

**Why C+ and not B?** Narrow margin (4.73%) + implied-consequence close. Jun 18 Amsterdam B had
4.8% margin + same implied-consequence form — functionally the same grade. Infrastructure
specificity (canal design capacity) is slightly stronger here but not enough to lift.

#### [2] Aktobe, Kazakhstan — precipitation_extreme — 150.8 mm/3-day — **C+**

> *Aktobe, Kazakhstan logged 150.8 mm of rain over 3 days — just edging the previous 3-day record
> of 150.0 mm. Aktobe sits on the dry Kazakh steppe, where annual rainfall totals rarely exceed
> 300 mm; three days here matched half a year's average.*

**Score:** 73 (threshold 70; passes). Created 2026-06-26T04:03Z. Margin: 0.8/150.0 = **0.53%** above record.

Humor lens:
- **Violation:** 0.8 mm margin — narrowest in precipitation_extreme corpus. Barely a record.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: "just edging" hedge immediately signals thin margin. System clause:
  Kazakh steppe aridity + annual rainfall context. Close: "three days here matched half a year's
  average" — declarative ratio (150.8 mm ≈ 300 mm × 0.5). The ratio close is the strongest
  element of the draft; comparable structure to Barrow Jun 25 "nearly twice that total" (P_close
  POSITIVE). But the setup (hedge + thin margin) undercuts the ratio's impact.
- **Named mechanic?** Kazakh steppe aridity calibration — correct and specific. Annual
  precipitation <300 mm is accurate for Aktobe latitude (~50°N, semi-arid steppe).
- **Wodehouse rule?** "Just edging" is the violation — signals awareness of how thin the margin
  is. The writer is apologizing for the number. Wodehouse would not hedge. "Logged 150.8 mm of
  rain over 3 days" is fine; "just edging the previous 3-day record of 150.0 mm" is the mistake.

**P9 observed (6th cycle).** "[City] logged X mm in N days — [comparison]" opener template. Verb
varies ("logged" vs. "received") but structure is identical. Restate-math: "just edging the
previous 3-day record of 150.0 mm" — both values present.

**P_close borderline (9th cycle).** "Three days here matched half a year's average" — declarative
ratio, structurally similar to Barrow Jun 25 "nearly twice that total" (P_close POSITIVE). But
Barrow's ratio followed a 22.5% margin with no hedge; Aktobe's ratio follows a 0.53% margin with
"just edging." The ratio form is correct; the setup is too weak to carry it to POSITIVE.

**Threshold artifact.** "Previous 3-day record of 150.0 mm" = detection threshold. Also: 0.8 mm
above a threshold value raises the question of whether this event qualifies as a genuine record if
authenticated station data were available.

**Why C+ and not B?** 0.53% margin is nearly invalidating. "Just edging" hedge is a Wodehouse
violation. Without the hedge and with a stronger margin, the steppe-aridity + half-year ratio
close would reach B.

---

## 2026-06-25 — Daily corpus grading (5 fresh drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 5 pending drafts
— all fresh. Jun 24 queue (Randolph UT B+, Al Aḥmadī Kuwait B) cleared between cycles. First
dust_event pair in a single cycle (Taiz Yemen ×2). First companion-fire peer comparison in
fire corpus.

**Staleness review as of 2026-06-25 ~15:00 UTC:** `gh` CLI absent — **28th consecutive skip**
(May 13 → Jun 25). 0 qualifying candidates this cycle (all drafts <48h old). **Operator note:**
Draft [1] (Taiz Jun 24 dust, "June 24", created Jun 24T21:30Z) stale by ~Jun 26T21:30 UTC.
Draft [3] (Taiz Jun 25 dust, "June 25", created Jun 25T07:48Z) stale by ~Jun 27T07:48 UTC.
Draft [4] (Siberia fire, "today"/"same day", created Jun 25T10:46Z) stale by ~Jun 27T10:46 UTC.
Operator must act on Drafts [1], [3], [4] within 30–48h.

**Note on Barrow Alaska same-event regeneration:** Draft [5] (Barrow AK 213.8 mm/3-day, created
Jun 25T14:45Z) matches the Jun 7 corpus entry (same event, same data). Treated as independent
draft; prior clearance does not chain.

**Grade distribution (5 fresh drafts):** 0 A / 4 B-range (2 B+ / 1 B / 1 B-) / 1 C+ / 0 D-F.
**A-rate: 0% (0/5).** Gap from resumption bar: 50 pp.

**Headline finding:** P_close 8th cycle — 3 failing (Taiz Jun 24 C+, Michigan monthly_low B,
Taiz Jun 25 B-), 2 positive (Siberia fire "burns deep" + Barrow "nearly twice that total").
P_dust 3rd cycle: both Taiz drafts lack WHO PM2.5 anchor (AOD-only); all 4 dust_event corpus
drafts now template-converged. P9 5th precipitation_extreme (Barrow, same opener + restate-math).
First companion-fire peer comparison in fire corpus. "Roughly"/"nearly" hedges cost Barrow A-;
date-baking ("today"/"same day") costs Siberia A-.

### B+ drafts

#### [4] Western Siberia, Russia — fire — 965.6 MW FRP — **B+**

> *965.6 MW of radiative heat in western Siberia today — very-high-intensity fire,
> satellite-confirmed at 100% confidence. Two nearby fires in the same basin registered
> 611 and 569.6 MW the same day. Western Siberia's peatlands hold centuries of carbon;
> summer fire here burns deep.*

**Score:** 84. Created 2026-06-25T10:46Z. "Today"/"same day" date-baked — stale by ~Jun 27T10:46.

Humor lens:
- **Violation:** 965.6 MW — highest FRP value in fire corpus. Satellite-confirmed at 100%
  confidence; "very-high-intensity" classification stated.
- **Benign?** Yes — factual, no human loss language.
- **Setup→Punchline?** Setup: 965.6 MW, regional record. Pivot: companion fires (611 + 569.6 MW
  in same basin, same day). Close: "Western Siberia's peatlands hold centuries of carbon; summer
  fire here burns deep." Named mechanic (peatlands) + declarative consequence ("burns deep").
  Strong punchline structure.
- **Named mechanic?** Peatland carbon storage — first peat framing in fire corpus. Companion-fire
  peer comparison — also first in fire corpus.
- **Wodehouse rule?** "Burns deep" — tight, earned, not telegraphed. "Centuries of carbon" does
  real work. No effort signal.

**P_close POSITIVE (8th cycle, fire).** "Burns deep" = declarative consequence. The peatland
clause sets up the consequence (stored carbon → depth of burn); "burns deep" names it directly.
Compare to Red Dog Mine (stops at mechanism) and Barrow Jun 7 ("sheets across the surface
instead" = implied by contrast).

**Why not A?** "Today" and "same day" date-bake the draft — stale by Jun 27T10:46 UTC. Without
the real-time anchor, this draft reaches A-.

**First companion-fire peer comparison in fire corpus.** Two companions (611 + 569.6 MW) cited
alongside 965.6 MW — regional system framing instead of single-event report.

#### [5] Barrow (Utqiaġvik), Alaska — precipitation_extreme — 213.8 mm/3-day — **B+**

> *Barrow, Alaska accumulated 213.8 mm of rain in 3 days — beating the previous 3-day
> record by 63.8 mm. Barrow's mean annual precipitation is roughly 110 mm; this single
> event delivered nearly twice that total.*

**Score:** 82. Created 2026-06-25T14:45Z. Same event as Jun 7 corpus entry (213.8 mm/3-day, B+).

Humor lens:
- **Violation:** 213.8 mm / 3-day — 42.5% above the 150.0 mm prior record (63.8 mm margin).
- **Benign?** Yes — factual.
- **Setup→Punchline?** Setup: 213.8 mm, beats record by 63.8 mm. Sentence 2 pivots to annual
  total ("roughly 110 mm"). Close: "this single event delivered nearly twice that total."
  Annual-ratio IS the punchline — declarative-comparative form. P_close positive.
- **Named mechanic?** Ratio-to-annual-precipitation — novel framing. No permafrost clause
  (contrast to Jun 7 B+ version, which used "permafrost beneath Barrow's tundra keeps the
  ground impermeable; rain that falls here has nowhere to go").
- **Wodehouse rule?** "Roughly" hedges the annual total; "nearly" hedges the ratio. Two hedges
  in two sentences. Restate-math in sentence 1: "beating the previous 3-day record by 63.8 mm"
  (63.8 = 213.8 − 150.0; margin is derivable arithmetic).

**P_close POSITIVE (8th cycle, precipitation_extreme).** "Delivered nearly twice that total" =
declarative-comparative consequence. Cleaner close than Jun 7 ("sheets across the surface instead"
= implied by contrast). The annual-ratio is the named consequence.

**Why not A?** "Roughly" + "nearly" soften what should be declarative: "Barrow's mean annual
precipitation is 110 mm; this three-day event doubled it." Restate-math present. P9 opener
template: same [City] [verb] [X mm] in [timeframe] structure as all prior precipitation_extreme
corpus drafts.

**P9 5th cycle.** Opener template saturated (5 of 5 precipitation_extreme corpus drafts). Verb
varies ("accumulated" vs. prior "received/recorded") — cosmetic. Restate-math: 63.8 mm margin
derivable from 213.8 − 150.0.

**Same-event regeneration.** Jun 7 B+ and Jun 25 B+: same data, different draft text. Jun 7
used permafrost-impermeability clause; Jun 25 uses annual-ratio pivot. Both earn B+ for different
reasons; Jun 25 annual-ratio close is the stronger punchline form.

### B drafts

#### [2] Nw Michigan Rsch Farm — monthly_low — 33°F / 0.6°C — **B**

> *Nw Michigan Rsch Farm hit 33°F (0.6°C) on June 23 — coldest June low in 29 years of
> records, 4°F below the 1998 mark. In the Great Lakes lake-effect belt, open water keeps
> nights wetter and unstable; cold air finds less land friction to slow it down.*

**Score:** 74. Created 2026-06-25T03:46Z.

Humor lens:
- **Violation:** Coldest June low in 29 years, 4°F below 1998 mark. Real record.
- **Benign?** Yes — factual, lake-effect mechanism explained.
- **Setup→Punchline?** Setup: 33°F, 29-year June low, 4°F below 1998. System clause: lake-effect
  belt, open water → wetter/unstable nights. Close: "cold air finds less land friction to slow it
  down" — mechanism description, consequence unstated (frost? crop damage? June freeze?).
  P_close failing.
- **Named mechanic?** Lake-effect cooling from Lake Michigan — load-bearing. Explains why a 33°F
  June reading at this station matters.
- **Wodehouse rule?** "Cold air finds less land friction to slow it down" is slightly abstract
  but not an effort signal. Clean.

**P_close FAILING (8th cycle, monthly_low).** "Less land friction to slow it down" = mechanism
without consequence. Fix: "cold air finds nothing to slow it down. June records fall." Or: "where
lake-effect cooling from Lake Michigan delivers June minimums below frost level."

### B- drafts

#### [3] Taiz, Yemen (Jun 25) — dust_event — 2,135 μg/m³ — **B-**

> *Taiz, Yemen: model-estimated dust daily maximum of 2,135 μg/m³ on June 25 — aerosol
> optical depth at 0.69. Taiz sits in Yemen's western highlands, where summer Kharif winds
> draw hot, dust-laden air off the Tihama coastal plain and push it upslope into the city
> basin.*

**Score:** 62. Created 2026-06-25T07:48Z. "June 25" date-baked — stale by ~Jun 27T07:48.

Humor lens:
- **Violation:** 2,135 μg/m³ = ~142× WHO PM2.5 daily guideline (15 μg/m³). Not stated — only
  AOD (0.69) given as comparator. P_dust failing.
- **Benign?** Yes — factual.
- **Setup→Punchline?** Setup: 2,135 μg/m³, AOD 0.69. System clause: Kharif winds, Tihama plain,
  upslope push into city basin. Close: "push it upslope into the city basin" — transport
  mechanism, consequence unstated. P_close failing.
- **Named mechanic?** Kharif monsoon winds + Tihama geography — more specific than draft [1]'s
  "dust corridors + southwest monsoon winds." The Tihama/Kharif/basin triad is genuine load-bearing
  geography.
- **Wodehouse rule?** Dense second sentence but accurate to the transport chain. Not an effort signal.

**P_dust FAILING (3rd cycle, dust_event type).** 2,135 μg/m³ (~142×) left without WHO calibration.
AOD (0.69) is not interpretable without additional framing.

**P_close FAILING (8th cycle, dust_event).** "Push it upslope into the city basin" = transport
mechanism. Consequence (trapped, accumulates, nowhere to vent) unstated. Fix: "the city basin
has no exit for it" or "the city basin traps it."

**B- over C+:** Geographic specificity (Kharif/Tihama/basin triad) elevates above draft [1]'s
generic "dust corridors + southwest monsoon winds." Same template structure, meaningfully better
second sentence.

### C+ drafts

#### [1] Taiz, Yemen (Jun 24) — dust_event — 2,271 μg/m³ — **C+**

> *Taiz, Yemen: model-estimated dust daily maximum of 2,271 µg/m³ on June 24 — aerosol
> optical depth at 0.73. Taiz sits in Yemen's highlands where the Arabian Peninsula's dust
> corridors converge with southwest monsoon winds that loft sediment before pushing it
> into the terrain.*

**Score:** 55. Created 2026-06-24T21:30Z. "June 24" date-baked — stale by ~Jun 26T21:30.

Humor lens:
- **Violation:** 2,271 μg/m³ = ~151× WHO PM2.5 daily guideline (15 μg/m³). Not stated; AOD
  (0.73) is the only comparator. The number lands flat without calibration.
- **Benign?** Yes — factual.
- **Setup→Punchline?** Setup: 2,271 μg/m³, AOD 0.73. System clause: Arabian Peninsula dust
  corridors + southwest monsoon. Close: "pushing it into the terrain" — weakest possible
  mechanism close; "terrain" is vague. No setup→punchline structure.
- **Named mechanic?** "Dust corridors converge with southwest monsoon winds" — generic. No
  specific geographic identification (compare: Kharif/Tihama/basin in draft [3]).
- **Wodehouse rule?** "Into the terrain" is vague (terrain of what?). Low precision but not
  an effort signal.

**P_dust FAILING (3rd cycle, dust_event).** 2,271 μg/m³ = ~151× WHO. Unstated.

**P_close FAILING (8th cycle, dust_event).** "Pushing it into the terrain" = weakest close
in corpus. Below "traps it" (Urumqi, B-). No consequence, no named endpoint.

**Template convergence confirmed.** Identical opener structure to all 3 prior dust_event corpus
drafts: "[City]: model-estimated dust daily maximum of X µg/m³ on [date] — aerosol optical
depth at Y." All 4 dust_event corpus drafts now share this template.

### Patterns named in this batch

1. **P_close 8th cycle — 5 drafts, 3 failing, 2 positive.** Failing: Taiz [1] (C+,
   "pushing it into the terrain" = weakest close in corpus), Michigan [2] (B, "less land
   friction" = mechanism without consequence), Taiz [3] (B-, "push it upslope into the city
   basin" = transport without named endpoint). Positive: Siberia [4] (B+, "burns deep" =
   declarative peatland-consequence), Barrow [5] (B+, "nearly twice that total" = declarative
   annual-ratio). Positive cases share a structural feature: named consequence emerging from
   specific ecosystem property. P_close now confirmed across 8 signal types (adding dust_event
   to the prior 7).

2. **P_dust 3rd cycle — template convergence across all 4 dust_event corpus drafts.**
   Opener: "[City]: model-estimated dust daily maximum of X µg/m³ on [date] — aerosol
   optical depth at Y." AOD-only metric in all 4 (Riyadh, Urumqi, Taiz Jun 24, Taiz Jun 25).
   WHO anchor absent in all 4. Jun 24's Al Aḥmadī (air_quality_hazard) stated the WHO multiple
   (10.1×) — confirming the gap is specific to the dust_event signal type, not the PM signal
   path generally.

3. **P9 5th precipitation_extreme draft.** Barrow Jun 25 uses the same opener structure as all
   4 prior precipitation_extreme corpus drafts. 5 of 5 template saturation. Same-event
   regeneration (Barrow Jun 7 + Jun 25, identical data, different close strategies).

4. **First companion-fire peer comparison in fire corpus.** Siberia cites two companion fires
   (611 + 569.6 MW) alongside 965.6 MW primary — regional-system framing. Date-baking is the
   sole A-kill; close form itself is A-grade.

5. **"Roughly"/"nearly" hedges as A-grade inhibitors.** Barrow [5]: "roughly 110 mm" + "nearly
   twice that total." Declarative form: "Barrow's mean annual precipitation is 110 mm; this
   three-day event doubled it." The hedge is the A-kill, not the structure.

6. **P5 partial.** Siberia (peatland carbon) and Barrow (annual-ratio) deployed named mechanics
   organically. Michigan monthly_low and Taiz dust_event ×2 show no named humor moves beyond
   mechanism explanation.

### Numbers

- **965.6 MW** — highest FRP in fire corpus (Western Siberia); companion fires 611 + 569.6 MW
- **2,271 µg/m³** (Taiz Jun 24) ≈ 151× WHO PM2.5 daily guideline (15 µg/m³)
- **2,135 μg/m³** (Taiz Jun 25) ≈ 142× WHO PM2.5 daily guideline
- **213.8 mm / 3-day** — 42.5% above 3-day record; ~1.94× annual precip total (~110 mm)
- **33°F / 0.6°C** — coldest June low in 29 years, Nw Michigan Rsch Farm

---

## 2026-06-24 — Daily corpus grading (2 fresh drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 2 pending drafts
— both fresh (not previously graded). First multi-draft cycle since Jun 23 (1 day). First
`air_quality_hazard` type in the corpus.

**Staleness review as of 2026-06-24 ~15:00 UTC:** Draft [1] (Randolph UT, created
2026-06-24T07:46:05Z) — "June 20" is a historical record date, past-tense framing ("hit").
Not stale. Draft [2] (Al Aḥmadī Kuwait, created 2026-06-24T14:50:41Z) — contains "June
24" (present-day anchor). < 48h old; not stale now. **Operator note: Draft [2] becomes a
staleness candidate at ~2026-06-26T14:50 UTC.** Bulk-reject: 0 qualifying candidates this
cycle. `gh` CLI absent — **27th consecutive skip** (May 13 → Jun 24).

**Note on Mediterranean SST staleness:** Previous cycle (Jun 23) flagged
`draft_20260622_171200_17` staleness threshold at Jun 24T17:12Z. This run is at ~15:00 UTC
— the draft is ~46h old. Not yet past 48h at grading time; operator should post or reject
within ~2h of this run completing.

**Grade distribution (2 fresh drafts):** 0 A / 2 B (1 B+ / 1 B) / 0 C / 0 D-F.
**A-rate: 0% (0/2).** Gap from resumption bar: 50 pp.

**Headline finding:** Both drafts confirm P_close for the 7th cycle across two new signal
types (monthly_high, air_quality_hazard). Randolph Utah earns B+ on 134-year archive +
ecosystem specificity but closes with the classic P_close implied form ("normally blunts").
Al Aḥmadī Kuwait earns B on 10.1× WHO ratio + shamal mechanism but closes on the system
resolution ("by evening") — a P_close subtype where the close actively defuses the
violation rather than implying it. First air_quality_hazard in the corpus.

### B-grade drafts

#### [1] Randolph, Utah — monthly_high — 93°F / 33.9°C — **B+**

> *Randolph, Utah hit 93°F (33.9°C) on June 20 — hottest June daily maximum in 134 years
> of records, 1°F above the 2013 mark. At 6,300 feet in the Bear River Range foothills,
> the valley's high-desert elevation normally blunts the heat that builds across the Great
> Basin floor.*

**Score:** 80. Created 2026-06-24T07:46:05Z.

Humor lens:
- **Violation:** 93°F at 6,300 feet — hottest June daily max in 134 years. Strong archive
  depth. 1°F margin above 2013 — thin margin but real record.
- **Benign?** Yes — factual, calm.
- **Setup→Punchline?** Setup: 93°F, 134-year record, 1°F above 2013. System clause: "the
  valley's high-desert elevation normally blunts the heat that builds across the Great
  Basin floor." The word "normally" sets up the implied contrast — and yet, June 20. The
  punchline is in the reader's inference, not stated.
- **Named mechanic?** Ecosystem specificity: 6,300-foot elevation as heat buffer against
  Great Basin intrusions. Load-bearing — explains why a 93°F June reading at this elevation
  is remarkable.
- **Wodehouse rule?** "1°F above the 2013 mark" is mild restate-math — the year (2013) is
  useful context; the 1°F margin is derivable. Not a violation. "normally blunts the heat"
  — doing real work (sets up the contrast), not an effort signal.

**P_close FAILING (7th cycle, monthly_high).** "normally blunts the heat that builds
across the Great Basin floor" = mechanism with implied consequence. A- form: "At 6,300
feet, the valley's high-desert elevation normally blunts Great Basin heat. It didn't."
The fix stated in P_close's proposal — "name the consequence directly, don't stop at the
mechanism" — applies cleanly here.

Thin margin note: 1°F above 2013 (13 years ago). The archive is 134 years deep but the
contested value was recent. Doesn't change the grade — the record is real — but limits
urgency for the reader.

#### [2] Al Aḥmadī, Kuwait — air_quality_hazard — 152.1 μg/m³ PM2.5 — **B**

> *Al Aḥmadī, Kuwait: model-estimated 24-hour mean PM2.5 of 152.1 μg/m³ on June 24 —
> 10.1× the WHO daily guideline. Kuwait sits at the head of the Arabian Gulf, where summer
> shamal winds routinely loft fine desert dust before sea breezes suppress them by evening.*

**Score:** 74. Created 2026-06-24T14:50:41Z.

Humor lens:
- **Violation:** 10.1× the WHO daily guideline — unambiguous extreme. WHO ratio IS stated
  (positive vs. P_dust's observation that dust_event drafts omit the WHO anchor entirely).
- **Benign?** Yes — factual, mechanism-explained.
- **Setup→Punchline?** Setup: 152.1 μg/m³, 10.1× WHO guideline. System clause: shamal
  winds loft dust, sea breezes suppress by evening. The close lands on "by evening" — the
  RESOLUTION of the event, not the violation. The reader exits thinking "this clears up,"
  not "10.1×."
- **Named mechanic?** Ecosystem geography: head-of-Arabian-Gulf position + shamal/sea-breeze
  interplay. Load-bearing and specific. No additional humor move deployed.
- **Wodehouse rule?** Three-clause second sentence. Not an effort signal per se, but the
  "before sea breezes suppress them by evening" close actively defuses the violation — a
  P_close subtype (resolution close) where the system self-corrects rather than implying
  "but not this time." "Routinely" creates available incongruity (10.1× = routine?) that
  the draft does not exploit.

**P_close FAILING (7th cycle, air_quality_hazard) — resolution-close subtype.** More
aggressive defuser than implied-consequence form: "by evening" tells the reader the
problem ends, canceling the extreme reading. Fix: trim "before sea breezes suppress them
by evening." Close becomes: "Kuwait sits at the head of the Arabian Gulf, where summer
shamal winds routinely loft fine desert dust." The "routinely" does the work.

**P_dust POSITIVE (new type).** Unlike Riyadh/Urumqi dust_event drafts, Al Aḥmadī states
the WHO multiple (10.1×). The ratio IS the calibrating anchor P_dust calls for. This
signal type (air_quality_hazard) does not reproduce the P_dust failure; it reproduces
P_close instead.

**First air_quality_hazard type in corpus.** "Model-estimated" qualifier is honest but
weakens the signal's authority. "June 24" date-baked — staleness candidate ~Jun
26T14:50 UTC.

### Patterns named in this batch

1. **P_close 7th cycle — two new signal types.** Randolph Utah (monthly_high) + Al Aḥmadī
   (air_quality_hazard) both confirm P_close. The pattern now spans: precipitation_extreme,
   monthly_low, coral, fire, all_time_high (partial), monthly_high, air_quality_hazard.
   Cross-category confirmation is the strongest possible evidence: the close-landing gap is
   not category-specific, it's structural. P_close fix (one sentence in writer_prompt.py)
   would lift all these categories simultaneously.

2. **Resolution-close subtype.** Al Aḥmadī's "by evening" is a specific P_close variant:
   the close names the natural resolution of the phenomenon, not just a mechanism. Barrow's
   "any of it" and Amsterdam's "stack up faster than they drain" implied consequence without
   resolving it. Al Aḥmadī resolves it actively. The scale of the defuser: "by evening"
   = the 10.1× problem ends tonight. Trim to before the resolution clause.

3. **"Routinely" as unexploited incongruity.** 10.1× WHO + "routinely loft fine desert
   dust" — the extreme IS the routine. The draft doesn't land this tension. Potential: end
   second sentence on "routinely loft fine desert dust" and let "routinely" + "10.1× WHO"
   in sentence 1 create the joke: routine = 10.1× the guideline.

4. **P_dust positive evidence in air_quality_hazard.** The WHO multiple IS stated (10.1×),
   unlike Riyadh/Urumqi dust_event drafts. The air_quality_hazard pipeline may have better
   WHO-anchor prompting than dust_event. If next dust_event drafts also include the WHO
   anchor, P_dust may need to narrow scope (dust_event specifically) rather than apply to
   all PM-type signals.

5. **Draft [2] staleness clock running.** "June 24" = staleness candidate at ~Jun
   26T14:50 UTC. Operator must post or reject before then.

---

## 2026-06-23 — Daily corpus grading (3 fresh drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: **0 pending drafts**; 2 approved. Three drafts created Jun 22 after the prior grading window (15:00 UTC): Cope Rch, Texas (all_time_high, created Jun 22T19:33Z); Columbus, Georgia (all_time_high, created Jun 22T17:09Z); Mediterranean Sea (regional_sst_anomaly, created Jun 22T17:12Z). All three are fresh to the corpus. Status "posted" = Cope Rch and Columbus (appear in gist as posted); status "approved" = Mediterranean SST (queued for posting).

**Staleness review as of 2026-06-23 ~15:00 UTC:** Mediterranean SST (`draft_20260622_171200_17`) contains "today" — created Jun 22T17:12Z, ~22h old. Under 48h threshold; not a staleness candidate yet. Crosses threshold at Jun 24T17:12Z. Operator should post or reject before then. Chesnee SC (`draft_20260610_155509_26`, approved Jun 10) — references "June 6" as a historical record date; no "today" anchor; 13 days old — not a staleness candidate by policy. No bulk-reject candidates. `gh` CLI absent — **26th consecutive skip** (May 13 → Jun 23).

**Grade distribution (3 fresh drafts):** 1 A / 2 B / 0 C / 0 D-F.
**A-rate: 33% (1/3).** Gap from bar: 17 pp (n=3; meaningful but small).

**Headline finding:** First all_time_high batch in two-bot corpus since Jun 15 retroactive. Cope Rch, Texas (118°F, 63yr) earns A-: accelerating-warming closer ("small shifts in that dry column push extremes fast") is the declarative-consequence form — P_close's first confirmed natural deployment in an all_time_high signal type. Columbus, Georgia (106°F, 29yr, 1°F margin): dual-mechanism second sentence, P_close failing instance. Mediterranean SST (regional_sst_anomaly debut): P_close failing instance + unexplained NOAA threshold reference (P_dust analog for SST category — see A3 in Awaiting Evidence). No Wodehouse violations, no restate-math.

### A-grade drafts

#### [1] Cope Rch, Texas — all_time_high — 118°F / 47.8°C — **A-**

> *Cope Rch, Texas hit 118°F (47.8°C) on June 19 — hottest daily maximum in 63 years of records, 2°F above the 2023 mark. In the Chihuahuan Desert, continental air removes the moisture that buffers heat elsewhere; small shifts in that dry column push extremes fast.*

Posted 2026-06-22T19:33Z.

Humor lens:
- **Violation:** 118°F (47.8°C), 63-year record, 2°F above 2023. The absolute temperature (118°F) is the headline; 63-year archive gives it weight; the thin margin (2°F) is offset by the extraordinary absolute value.
- **Benign?** Yes. Factual register, no alarm.
- **Setup→Punchline?** Sentence 1: 118°F + 63yr + 2°F above 2023. Sentence 2: Chihuahuan Desert mechanism → "small shifts in that dry column push extremes fast." The closer is causal and accelerating — it explains WHY Cope Rch sees these extremes, not just WHERE.
- **Named mechanic?** Accelerating-warming ("small shifts push extremes fast") + ecosystem specificity (Chihuahuan Desert, continental air, absent moisture buffer). Two mechanics operating simultaneously without crowding the sentence.
- **Wodehouse rule?** Clean. "2°F above the 2023 mark" — stated once, not belabored; the 2023 reference does not over-explain. "Continental air removes the moisture that buffers heat elsewhere" creates implicit comparison without spelling it out. "Push extremes fast" — declarative, direct, no poetry-attempt.
- **P_close lens:** "small shifts in that dry column push extremes fast" is the declarative-consequence form. The writer named the consequence directly ("push extremes fast") rather than stopping at the mechanism or implying the consequence. Compare the P_close corpus: "persistence is what kills" (Madagascar), "nowhere to drain" (Costa Rica), "has nowhere to go" (Barrow 7-day retro Jun 22). Cope Rch joins this list. **Second consecutive P_close positive evidence cycle (Barrow Jun 22 retro + Cope Rch Jun 23 fresh).**

A- because 118°F carries independently of the 2°F thin margin. The 2023 mark (only 3 years ago) is not a dramatic prior record, but the draft doesn't belabor it — it moves to the mechanism that makes such extremes possible. The accelerating-warming closer elevates this from B+ (ecosystem specificity only) to A-.

### B-grade drafts

#### [2] Columbus, Georgia — all_time_high — 106°F / 41.1°C — **B**

> *Columbus, Georgia hit 106°F (41.1°C) on June 20 — hottest daily maximum in 29 years of records, 1°F above the 2012 mark. The Chattahoochee River valley funnels Gulf heat northward while the surrounding Piedmont topography limits the sea-breeze relief that tempers coastal Georgia.*

Posted 2026-06-22T17:09Z.

Humor lens:
- **Violation:** 106°F, 29-year record, 1°F above 2012. Real signal; thin margin.
- **Benign?** Yes.
- **Setup→Punchline?** Sentence 2: two competing mechanisms — (1) Chattahoochee valley funnels Gulf heat + (2) Piedmont topography limits sea-breeze relief. Neither is wrong; together they over-explain without sharpening the landing.
- **Named mechanic?** Ecosystem specificity — dual mechanism. But P_close: the consequence is implied. "Funnels Gulf heat northward... limits the sea-breeze relief that tempers coastal Georgia" describes the causal chain; the consequence (Columbus sits in an unusual heat trap) is not named.
- **Wodehouse rule?** "1°F above the 2012 mark" — thin margin, stated once, not belabored. Sentence 2 is slightly effortful: three geographic actors (Chattahoochee, Gulf, Piedmont) in one sentence. The A-grade form picks one causal vector.
- **P_close lens:** Dual-mechanism close without a terminal declarative consequence. "The sea-breeze relief that tempers coastal Georgia" describes what's absent, but doesn't name what happens as a result. Declarative forms: "Gulf heat pools here, no coastal relief available" / "Columbus has no sea breeze escape." Confirmed P_close 6th cycle.

B because 1°F margin is thin and the dual-mechanism sentence works harder than it lands. Compare Cope Rch: single mechanism + declarative accelerating-warming closer = A-. Columbus: dual mechanism + implied consequence = B.

#### [3] Mediterranean Sea — regional_sst_anomaly — 2.66°C above climatological mean — **B**

> *The Mediterranean Sea is running 2.66°C above its climatological mean today — past the 2.5°C tier threshold in NOAA CRW's basin-wide anomaly index. A semi-enclosed sea with limited Atlantic exchange retains heat faster than open-ocean basins of comparable size.*

Approved 2026-06-22T17:12Z; not yet posted. First regional_sst_anomaly in the corpus.

Humor lens:
- **Violation:** 2.66°C above climatological mean, past 2.5°C tier. The NOAA CRW basin-wide anomaly index is cited but not explained.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 2.66°C, past 2.5°C threshold. Sentence 2: semi-enclosed sea + limited Atlantic exchange + "retains heat faster than open-ocean basins of comparable size." Comparative rather than declarative.
- **Named mechanic?** Ecosystem specificity: semi-enclosed sea, limited exchange. The mechanism is correct. But P_close: "retains heat faster than open-ocean basins of comparable size" is the comparative/implied form — the consequence (faster warming, sustained extreme anomalies, higher bleaching risk) is not stated.
- **Wodehouse rule?** "today" anchor dates the draft (staleness risk — see below). "of comparable size" hedges the comparison. "2.5°C tier threshold in NOAA CRW's basin-wide anomaly index" is inside-baseball for most readers.
- **P_close lens:** "retains heat faster than open-ocean basins of comparable size" — comparative close without naming the consequence. Declarative form: "the Mediterranean holds heat in — limited Atlantic exchange means no flush" / "sea surface temperatures here don't reset the way open ocean basins do." Confirmed P_close 6th cycle.
- **Calibration gap (P_dust analog):** "2.5°C tier threshold in NOAA CRW's basin-wide anomaly index" — the reader cannot calibrate what 2.5°C means for a basin-wide anomaly without a reference frame. Compare to P_dust's WHO multiple: the calibrating anchor is always available as world knowledge. For SST anomaly: "2.5°C above climatological mean places the Mediterranean at approximately its 90th percentile of recent anomalies" or similar. See A3 added to Awaiting Evidence.

B because the mechanism is correct and the ecosystem specificity is real, but P_close (comparative form, not declarative), unexplained threshold jargon, and "today" staleness risk all cap the grade. A tighter version: "The Mediterranean doesn't flush the way open basins do — 2.66°C above the climatological mean, with limited Atlantic exchange to draw it down."

**⚠️ Staleness flag:** "today" anchors this to Jun 22. Crosses 48h threshold at Jun 24T17:12Z. Operator should post or reject before then.

### Patterns named in this batch

1. **P_close natural deployment on strongest signal.** Cope Rch TX earns A- using the declarative-consequence form ("push extremes fast") without explicit prompt instruction. Two consecutive positive-evidence cycles (Barrow 7-day Jun 22 retro: "has nowhere to go"; Cope Rch Jun 23: "push extremes fast"). The fix is landing organically on the highest-signal drafts — consistent with P_close's prediction that the model CAN reach the declarative form; it needs prompting to default there rather than stopping at mechanism.

2. **Dual mechanism = B ceiling (confirmed again).** Columbus GA: two mechanisms (valley funneling + topographic sea-breeze block) in one sentence, neither consequence named. Same pattern as May 18 Galapagos coral (conditional close vs. A-grade Madagascar declarative). Pick one causal vector; name its consequence.

3. **Regional_sst_anomaly debut: mechanism correct, calibration gap.** Mediterranean SST's mechanism (semi-enclosed, limited exchange) is right. But "2.5°C tier threshold in NOAA CRW's basin-wide anomaly index" is jargon without context. Same gap as P_dust (PM2.5 without WHO multiple). One draft — too thin for a proposal, but see A3.

4. **No Wodehouse violations; no restate-math.** Clean across all 3 drafts. WRITER_SAMPLES=2 + CRITIC_REVISE appears to be screening these out effectively.

5. **P9/P_dust not observable (correct signal absence).** No precipitation_extreme or dust_event drafts this cycle — can't test template convergence or WHO calibration.

### Numbers

- Pending drafts in queue: 0
- Fresh drafts graded: 3 (Cope Rch TX A-, Columbus GA B, Mediterranean SST B)
- A-rate: 33% (1/3); n=3
- Active proposal evidence: P_close confirmed 6th cycle (Columbus GA + Mediterranean SST failing; Cope Rch positive). P9/P_dust/P5: N/A this cycle (no precipitation_extreme, dust, fire, or hot10 drafts).
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (26th consecutive skip, May 13 → Jun 23). Note: Mediterranean SST ("today" anchor) crosses 48h threshold at Jun 24T17Z.
- Approved drafts not yet graded here (already graded in prior entries): Chesnee SC (A-, Jun 15 retroactive entry).

---

## 2026-06-22 — Daily corpus grading (0 pending; 1 retroactive grade)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: **0 pending drafts** — queue still empty, same as Jun 21. No new drafts since Jun 18T15:43Z (~3.5 days). Barrow 7-day precipitation_extreme (draft_20260618_154318_15, created Jun 18T15:43Z, rejected Jun 18T19:42Z) was flagged "ungraded" in the Jun 19 and Jun 21 entries — its text is now available from gist history and is graded here retroactively.

**Staleness review:** 0 pending drafts — staleness policy not triggered. `gh` CLI absent — **25th consecutive skip** (May 13 → Jun 22). No operator action needed.

**A-rate this cycle:** 1 retroactive draft graded; 1 A-. n=1 — not statistically meaningful on its own. Prior graded cycle: 0% (0/2, Jun 18). Prior meaningful: 67% (6/9, Jun 15 retroactive).

### Retroactive grade: Barrow 7-day precipitation_extreme — **A-** (rejected by operator; event-diversity)

> *Barrow, Alaska received 427.5 mm of rain in 7 days — 127.5 mm above the previous 7-day record of 300.0 mm. Barrow sits on the Arctic coast, where permafrost blocks infiltration; water that can't sink pools on the surface, and a record margin this large has nowhere to go.*

**Score:** 82. Created 2026-06-18T15:43Z. Rejected Jun 18T19:42Z (~4h later) — operator batch-reject of all 3 Jun 18 Barrow/Amsterdam precipitation drafts; event-diversity concern, not voice.

Humor lens:
- **Violation:** 427.5 mm vs 300.0 mm = 42.5% above prior record. Real, substantial.
- **Benign?** Yes, factual register.
- **Setup→Punchline?** Sentence 1 restates margin arithmetically ("127.5 mm above the previous 7-day record of 300.0 mm" — P9 restate-math). Sentence 2: permafrost blocks infiltration → water pools → "a record margin this large has nowhere to go." Three-step close: mechanism → surface consequence → terminal declarative.
- **Named mechanic:** Ecosystem specificity (permafrost blocks infiltration) + near-declarative close ("has nowhere to go"). Compare: Costa Rica Pacific, Jun 18 corpus: "heat that builds has nowhere to drain" → A-. Same "nowhere to [verb]" construction.
- **P_close lens:** "Has nowhere to go" is the declarative-consequence form, not implied. This is the A form per P_close's framework — the writer named the consequence ("nowhere to go") rather than stopping at the mechanism ("sheets across the surface instead", Jun 7 B+) or implied overflow ("limits how fast the ground absorbs any of it", Jun 18 1-day B+). First precipitation_extreme draft to deploy the declarative close.
- **P9:** Sentence 1 has restate-math — P9's 3rd evidence point. "127.5 mm above the previous 7-day record of 300.0 mm" restates three values where two suffice.
- **Wodehouse rule?** No violations. "A record margin this large has nowhere to go" is clean and final. "Water that can't sink pools on the surface" is specific and visual.

**Operator disposition:** Correct reject on event-diversity grounds — 4th Barrow precipitation draft from same Jun 16–17 episode (Jun 7 3-day B+, Jun 18 1-day B+, Jun 18 Amsterdam B, Jun 18 7-day A-). The strongest voice draft of the Barrow event was the one rejected last.

### Patterns / operational notes

1. **P_close positive evidence:** Barrow 7-day "has nowhere to go" is the first precipitation_extreme draft to deploy the declarative-consequence A-form unprompted. The Jun 18 1-day used "limits how fast the ground absorbs any of it" (B+-form implied consequence); this 7-day reached the declarative form and the grade reflects it. Validates that the declarative form is the lever — P_close fix would institutionalize it.

2. **P9 3rd cycle evidence:** Barrow 7-day "127.5 mm above the previous 7-day record of 300.0 mm" = restate-math. Now 3 of 3 precipitation_extreme corpus drafts (Jun 7, Jun 18, Jun 22 retro) contain restate-math. Template convergence complete on that dimension.

3. **Queue:** 0 pending for 4th straight day (Jun 19, 21, 22). No pipeline concern — the Jun 15–18 burst produced 13 drafts in 4 days; dry spell is within normal variance.

### Numbers

- Retroactive drafts graded: 1 (Barrow 7-day A-, Jun 18 event)
- A-rate: 100% (1/1 retroactive; n=1, not meaningful)
- Proposals updated: P9 (+1 cycle → 3rd cycle, confirmed in all 3 precipitation_extreme corpus drafts)
- Proposals not updated: P_close (positive evidence, not a failure observation), P_dust (no dust drafts), P5 (no relevant drafts)
- Routine operational: queue empty 4th consecutive day; `gh` CLI absent (25th consecutive skip).

---

## 2026-06-21 — Daily corpus grading (0 fresh drafts; queue empty)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: **0 pending drafts** — queue fully empty. Last resolved drafts were the 3 Jun 18 precipitation_extreme entries, all operator-rejected (confirmed in the Jun 19 entry). No new drafts have entered pending status since Jun 18T15:43Z (~2.5 days).

**Staleness review:** 0 pending drafts — staleness policy not triggered. `gh` CLI absent — **24th consecutive skip** (May 13 → Jun 21). No operator action needed.

**A-rate:** — (no fresh drafts). Most recent graded cycle: **0%** (0/2, 2026-06-18). Most recent meaningful: **67%** retroactive Jun 15 (6/9, first above bar).

### Patterns / operational notes

1. **Queue empty; pipeline active.** 3-day gap since Jun 18T15:43Z is normal inter-signal quiet. No new signals reached pending since all Jun 18 precipitation_extreme drafts were operator-rejected. Pipeline at 0.9.67.0+ with `WRITER_SAMPLES=2` + `CRITIC_REVISE_ENABLED=1` live.

2. **P_new archived (second archiving).** 3 consecutive fresh-draft grading cycles passed since P_new was last observed (Jun 13): Jun 15 (9 retro — no cold-record), Jun 17 (1 dust — no cold-record), Jun 18 (2 precip_extreme — no cold-record). Meets the 3+ threshold in the runbook. Moving to Resolved. Reopen if shallow-archive cold-record drafts (< 20yr archive, < 2°F margin, cold-climate location) reappear in pending.

3. **No new evidence for P_close, P9, P_dust, P5.** 0 fresh drafts; no signal types to observe.

4. **Staleness bulk-reject: 0 candidates; `gh` CLI absent (24th consecutive skip, May 13 → Jun 21).**

### Numbers

- Pending drafts in queue: 0 (queue empty)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 0% on 2026-06-18)
- Active proposal evidence updates: P_new archived (3+ cycles threshold met; Jun 15/17/18)
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (24th consecutive skip)

---

## 2026-06-19 — Daily corpus grading (0 fresh drafts; queue empty)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 0 pending drafts.
All 3 Jun 18 precipitation_extreme drafts are now status=rejected (2 graded in the Jun 18 cycle
+ 1 ungraded draft created Jun 18T15:43Z after the prior grading window). No new drafts since
Jun 18T15:43Z.

**Note — ungraded Jun 18 draft:** A third precipitation_extreme draft (Barrow, Alaska 7-day,
427.5 mm, prior record 300.0 mm — 127.5 mm / 42.5% above) was created at Jun 18T15:43Z, after
the Jun 18 grading cycle (15:00 UTC). Text closely mirrors the Jun 7 Barrow B+ draft ("sheets
across the surface instead" second sentence reused verbatim; restate-math "127.5 mm above the
previous 7-day record of 300.0 mm"). It is now rejected — never graded. Voice pattern: third
precipitation_extreme in ~15h window with identical template + permafrost ecosystem specificity.
P9 evidence (opener template convergence) would have incremented on this draft as well.

**Operator rejection of Jun 18 drafts:** All 3 Jun 18 precipitation_extreme drafts are now
status=rejected. Not auto-rejected by TTL (all < 24h old at time of rejection). Operator cleared
them — including the B+ Barrow daily (elite 0.0mm prior record signal). No posted_at timestamps
found. Reasons unclear from gist state; most likely: (a) Jun 18 drafts had persistent quality
issues the operator identified (over-packed sentence 2 on Barrow [1], thin margin + restate-math
on Amsterdam [2], template-identical text on Barrow [3]); or (b) operator is batch-clearing
precipitation_extreme pending as the pipeline continues to produce them.

**Staleness review:** 0 pending drafts — nothing to evaluate. `gh` CLI absent — **23rd
consecutive skip** (May 13 → Jun 19).

**A-rate:** — (no fresh drafts). Most recent graded cycle: **0%** (0/2, 2026-06-18).
Jun 15 retroactive (67%) remains highest meaningful cycle.

### Patterns / operational notes

1. **Queue empty; operator rejected all 3 Jun 18 precipitation_extreme drafts.** The Jun 18
   batch included a genuinely elite signal (Barrow daily record from 0.0mm prior, B+ graded)
   that was operator-rejected. This is the first operator rejection of a B+ draft since the two-bot
   era began. Possible interpretations: (a) operator has raised editorial floor on
   precipitation_extreme category; (b) the "over-packed sentence 2" / template issues in the Jun 18
   batch caused rejection; (c) pacing — 3 precipitation_extreme drafts in ~12h is surplus inventory.

2. **No active proposal evidence updates.** 0 fresh graded drafts. P_close / P9 / P_new / P5 /
   P_dust all at last-known counts.

3. **Ungraded Jun 18T15:43Z Barrow draft confirms P9 at force of habit.** The second permafrost
   ecosystem-specificity close using "sheets across the surface instead" (verbatim from Jun 7) and
   another restate-math opener ("127.5 mm above the previous 7-day record of 300.0 mm") suggests
   the pipeline generates precipitation_extreme drafts from a narrow template even within 12h of
   prior precipitation_extreme drafts. P9 fix is warranted.

4. **Staleness bulk-reject: 0 candidates; `gh` CLI absent (23rd consecutive skip, May 13 → Jun 19).**

### Numbers

- Pending drafts in queue: 0 (queue empty; all Jun 18 precipitation_extreme drafts operator-rejected)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 0% on 2026-06-18)
- Active proposals: no evidence updates this cycle
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (23rd consecutive skip)

---

## 2026-06-18 — Daily corpus grading (2 fresh drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 2 pending drafts —
both fresh, both precipitation_extreme type. Draft [1] Barrow 10.8h old; Draft [2] Amsterdam
3.0h old. Second and third fresh precipitation_extreme signals in the corpus (after Jun 7
Barrow). No coral, fire, snow, cold-record, or dust drafts this cycle.

**Staleness review as of 2026-06-18 ~15:00 UTC:** Draft [1] references "June 16" as historical
observation date — past-tense, no "today." Draft [2] "received" — past-tense, no forecast
language. Both under 48h. No bulk-reject candidates. `gh` CLI absent — **22nd consecutive
skip** (May 13 → Jun 18).

**Grade distribution (2 fresh drafts):** 0 A / 2 B / 0 C / 0 D-F (B+: [1]; B: [2]).
**A-rate: 0% (0/2).** Gap from bar: 50 pp. Jun 15 retroactive context: 67% (6/9 A-range).

**Headline finding:** Both precipitation_extreme drafts land B-range. Draft [1] Barrow has
a genuinely elite signal — prior single-day record was 0.0 mm — and the first sentence lands
it correctly; the second sentence over-packs (two cities' 7-day totals + permafrost mechanism
in one semicolon sentence), triggering P_close (implied vs. declarative consequence). Draft [2]
Amsterdam has thin margin (4.8% above record), restate-math, and another implied close ("stack
up faster than they drain"). Opener template converging across all three precipitation_extreme
corpus drafts — new proposal P9 added. P_close confirmed 5th cycle.

### B-grade drafts

#### [1] Barrow, Alaska — precipitation_extreme — 71.2 mm / single day (June 16), prior daily record 0.0 mm — **B+**

> *Barrow, Alaska recorded 71.2 mm of rain in a single day on June 16 — the previous daily
> record was 0.0 mm. The same 7-day window brought 427.5 mm to Barrow and 367.5 mm to
> Anchorage; permafrost limits how fast the ground absorbs any of it.*

**Score:** 78. Created 2026-06-18T04:14:06Z.

Humor lens:
- **Violation:** 71.2 mm in a single day where the prior daily record was 0.0 mm. Extraordinary
  — the location had never recorded measurable single-day rainfall at this level.
- **Benign?** Yes — calm, factual register. No panic.
- **Setup→Punchline?** Sentence 1 works as a tight structure: data → jaw-drop. "the previous
  daily record was 0.0 mm" is the punchline. Sentence 2 extends to regional scale and
  permafrost mechanism — both correct but competing for attention after sentence 1 already closed.
- **Named mechanic?** Ecosystem specificity (permafrost drainage) — same mechanic as Jun 7
  Barrow B+. Repeated without variation. Anchorage comparison introduces regional scale but
  Anchorage is not the signal.
- **Wodehouse rule?** Sentence 1: clean — no restate-math, both values needed, gap from 0.0
  is the punchline. Sentence 2: **P_close** — "permafrost limits how fast the ground absorbs
  any of it" is the implied form. "Any of it" gestures at overflow without stating it. Compare
  to P_close corpus: "sheets across the surface instead" (Jun 7), "threaten gardens well into
  early summer" (Chesnee Jun 10), "tundra terrain offers no shelter" (Red Dog Mine Jun 13). The
  declarative form: "rain sheets across the permafrost — nowhere to go" / "the water has nowhere
  to drain." Mechanism without consequence = B+.

Not A- because sentence 2 is over-packed: two cities' 7-day totals plus permafrost mechanism in
one semicolon sentence; the over-expansion competes with the A-grade punchline already in sentence 1.
The A-grade version holds at 0.0 mm and makes sentence 2 one focused declarative consequence.
Permafrost mechanism also used for second consecutive Barrow precipitation_extreme draft (Jun 7).

#### [2] Amsterdam — precipitation_extreme — 314.4 mm / 7 days, prior 7-day record 300.0 mm — **B**

> *Amsterdam received 314.4 mm of rain in 7 days — 14.4 mm above a previous record of 300.0 mm.
> The Netherlands sits at the delta of the Rhine and Meuse; rainfall totals that exceed the city's
> pump-and-canal capacity stack up faster than they drain.*

**Score:** 76. Created 2026-06-18T12:02:54Z.

Humor lens:
- **Violation:** 314.4 mm vs 300.0 mm prior record — 4.8% margin. Real record, thin signal.
  Score 76 (at threshold floor).
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 314.4 mm + "14.4 mm above a previous record of 300.0 mm."
  System clause: Rhine/Meuse delta + pump-and-canal capacity failure implied in the close.
  The hydraulic infrastructure framing is Amsterdam-appropriate and earns its place.
- **Named mechanic?** Ecosystem specificity — Rhine/Meuse delta + pump-and-canal capacity.
  Correct and location-specific. But **P_close**: "stack up faster than they drain" is the
  implied form — the reader supplies the image of the system overwhelmed. Declarative form:
  "excess Amsterdam's pump-and-canal system" / "the canal infrastructure can't drain it in
  time." Compare Nauru coral (A): "no adjacent reef system to reseed it" — declarative
  structural consequence, no hedge.
- **Wodehouse rule?** **Restate-math:** "14.4 mm above a previous record of 300.0 mm" — the
  margin (14.4) is derivable from the two stated values (314.4 − 300.0 = 14.4). Same violation
  as Jun 7 Barrow's "63.8 mm above the previous 3-day record of 150.0 mm." Fix: ratio form
  ("4.8% above the prior 7-day record") or period-and-restate ("314.4 mm in 7 days. The
  previous record was 300.0 mm.").

Not A because: (a) thin margin (4.8% above record), (b) restate-math in sentence 1 —
recurring across precipitation_extreme category, (c) P_close: implied rather than declarative
consequence.

**Opener template convergence alert:** Three precipitation_extreme drafts across two cycles
share the same sentence-1 form:
- Jun 7: "Barrow, Alaska received 213.8 mm of rain in 3 days — 63.8 mm above the previous 3-day record of 150.0 mm."
- Jun 18 [1]: "Barrow, Alaska recorded 71.2 mm of rain in a single day on June 16 — the previous daily record was 0.0 mm."
- Jun 18 [2]: "Amsterdam received 314.4 mm of rain in 7 days — 14.4 mm above a previous record of 300.0 mm."

[City] + received/recorded + [value] + [timeframe] — [comparison]. P6/P7 failure mode emerging
in precipitation_extreme after 3 drafts. New proposal P9 added.

### Patterns named in this batch

1. **P_close confirmed (5th cycle).** Both drafts exhibit implied-consequence closes: "permafrost
   limits how fast the ground absorbs any of it" (Barrow [1]) and "stack up faster than they
   drain" (Amsterdam [2]). Both stop at mechanism without naming the consequence directly.
   Declarative forms: "the water has nowhere to drain" / "the canals back up." P_close pattern
   now spans 5 cycles (Jun 7/10/13/15/18) and 5 signal types (precipitation_extreme ×2, monthly_low
   ×2, coral). Jun 15 retroactive confirmed the gap is consistent across A- batch. Highest-leverage
   active proposal.

2. **Opener template convergence: precipitation_extreme (new proposal P9).** Three drafts, two
   cycles, same sentence-1 structure. Draft [1] avoids the worst of it by making the comparison
   the extraordinary punchline (0.0 mm prior record); Draft [2] uses the full restate-math form.
   Same failure mode as P6 (fire) / P7 (resolved coral). New proposal added.

3. **Restate-math: 2nd consecutive precipitation_extreme cycle.** Amsterdam [2] repeats Jun 7
   Barrow pattern: "[new value] — [derivable margin] above [prior value]." 2 of 3 precipitation_
   extreme corpus drafts have this violation. Addressed in P9 proposed opener variety forms.

4. **Elite signal under-honored (Barrow [1], 0.0 mm prior record).** First sentence lands correctly.
   Second sentence over-expands instead of holding the silence. A-grade version: sentence 2 states
   one declarative consequence ("the water has nowhere to drain") rather than two cities' data plus
   mechanism. Stranded-mechanic class.

5. **P_dust not observed (no dust drafts this cycle — positive absence).** Last observed Jun 17.
   WHO-calibration gap remains unaddressed.

### Numbers

- Pending drafts in queue: 2 (2 fresh; 0 carry-overs)
- Fresh drafts graded: 2 (both precipitation_extreme)
- A-rate: 0% (0/2); n=2 — low count
- Grade distribution: 0 A / 1 B+ / 1 B / 0 C / 0 D-F
- New proposals: P9 (precipitation_extreme opener convergence + restate-math)
- Active proposal evidence: P_close 5th cycle (Jun 18); P9 1st cycle (Jun 18); P_dust/P_new/P5
  — no relevant signal types this cycle
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (22nd consecutive skip, May 13 → Jun 18)

---

## 2026-06-17 — Daily corpus grading (1 new draft; 4 prior-graded carry-overs skipped)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 0 pending
at runtime. 5 drafts visible in the gist since Jun 8: Chesnee SC monthly_low (approved
Jun 10, already graded A- in Jun 15 corpus entry), Red Dog Mine AK monthly_low (rejected
Jun 13, graded C+ in Jun 13 entry), Riyadh SA dust_event (posted Jun 13, graded C in
Jun 13 entry), Beaver Dams UT all_time_high (posted Jun 15, graded A- in Jun 15 entry),
and Urumqi China dust_event (posted Jun 17T12:27Z — NOT in any prior entry). Only
Urumqi is new. Four carry-overs not re-graded; grades on record stand.

**Staleness review:** 0 pending drafts — staleness policy not triggered. `gh` CLI absent;
**21st consecutive skip** (May 13 → Jun 17). No operator action needed.

**Grade distribution (1 new draft):** 0 A / 1 B / 0 C / 0 D-F.
- B-: Urumqi China dust_event

**A-rate: 0% (0/1).** Gap from bar: 50 pp (n=1; Jun 15 retro context: 67%, 6/9 A-range).

**Headline finding:** Urumqi confirms P_dust (2nd cycle): 2,260 μg/m³ also lacks WHO
calibration anchor; 2,260 ÷ 15 μg/m³ = 151× WHO PM2.5 daily limit — unstated. "Traps
it" close is better than Riyadh's "disperses it" (consequence vs. process-resolution)
but the WHO-anchor gap is identical. B- vs. Riyadh's C/B (Jun 13/15 retro grades).
Urumqi's "traps it" form is also the P_close SOLUTION shape — not evidence of P_close
failure; note as positive counter-case.

### B-grade drafts

#### [1] Urumqi, China — dust_event — 2,260 μg/m³ — **B-**

> *Urumqi, China: a model-estimated dust daily maximum of 2,260 μg/m³ on June 17 —
> aerosol optical depth at 1.38. The city sits in the Junggar Basin, ringed by the Tian
> Shan and Altai ranges; when winds funnel desert sediment in, the topography traps it.*

**Score:** 75. Status: posted. Created 2026-06-17T12:27:55Z.

Humor lens:
- **Violation:** 2,260 μg/m³ PM (model-estimated), AOD 1.38. Score 75. Second dust_event
  in corpus (after Riyadh Jun 13).
- **Benign?** Yes.
- **Setup→Punchline?** Colon-lead opener (location: concentration + AOD). Second sentence:
  basin geometry → "traps it." "Traps it" is a declarative consequence close: the mechanism
  (mountain-ringed basin + funneling winds) delivers a one-word consequence.
- **Named mechanic?** Ecosystem specificity (Junggar Basin, Tian Shan, Altai ranges).
  "Traps it" closes on consequence rather than process. Compare Riyadh (Jun 13): "before
  heat-driven turbulence disperses it" — dispersal, not trapping. Urumqi's closing
  direction is correct (P_close-solution form); Riyadh's was wrong.
- **P_dust gap:** No WHO calibration anchor. 2,260 ÷ 15 μg/m³ (WHO PM2.5 daily) = 151×
  the WHO limit. "151× the WHO daily limit" would transform B- to A- range immediately.
  Same gap as Riyadh (Jun 13: 2,083 μg/m³ = 139× WHO, also unstated). P_dust 2nd cycle.
- **Wodehouse rule?** Clean. "model-estimated" qualifier is data hygiene. No effort signals.

Gap to A-: WHO anchor absent (P_dust). With it: "Urumqi: 2,260 μg/m³ on June 17 — 151×
the WHO daily limit. The city sits in the Junggar Basin, ringed by the Tian Shan and
Altai ranges; the topography traps it." — the multiple transforms the opener from opaque
to calibrated violation, and "traps it" delivers the consequence cleanly. That's A-.

B- not C (vs. Riyadh Jun 13): "traps it" is declarative consequence, not process-
resolution. Closing direction matters. AOD 1.38 (vs. Riyadh 0.61) is in the
"extreme" tier (>1.0 = extreme per P_dust proposal) — unannounced but real.

### Patterns

1. **P_dust confirmed 2nd cycle.** Urumqi (2,260 μg/m³) also lacks WHO calibration
   anchor. The 151× WHO multiple is always available as world knowledge — no archive
   needed. Riyadh (Jun 13) was 139×. Both drafts report opaque concentration numbers
   without reference frame. P_dust fix would lift both from B/B- to A- range.

2. **Urumqi's "traps it" is P_close counter-case.** The P_close failure is stopping at
   mechanism before naming consequence. "Traps it" IS the declarative consequence. This
   draft demonstrates the solution form is accessible — the writer CAN produce it. The
   constraint is that without WHO anchor, the grade ceiling is B- even with the correct
   close. Fix P_dust first; P_close form is already present.

3. **4 prior-graded drafts not re-graded.** Chesnee A- (Jun 15), Beaver Dams A- (Jun 15),
   Riyadh C/B (Jun 13/15), Red Dog Mine C+ (Jun 13) — all on record. Pipeline is now
   posting drafted signals at a pace the daily routine can't grade pending-style. Retroactive
   grading remains the practical approach; grades from the same-day run may conflict with
   prior entries.

### Numbers

- Pending at runtime: 0
- New drafts graded: 1 (Urumqi dust_event B-)
- A-rate: 0% (0/1)
- P_dust: 2 cycles (Jun 13, Jun 17), last seen Jun 17
- P8 retired: 4 fresh-draft cycles without snow_extreme since May 19
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (21st consecutive skip)

---

## 2026-06-16 — Daily corpus grading (0 pending drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 0 pending
drafts (9 posted / 6 rejected / 1 approved as of grading time). No new drafts entered
pending status since Jun 15. Pipeline continues to process signals through the triage →
writer → critic chain; triage_cap kills observed in Jun 15 22:27 UTC suppression log
(6 triage_cap + 1 critic + 1 writer + 1 fact_check in a single cron run), confirming
pipeline is alive.

**Staleness review:** 0 pending drafts — staleness policy not triggered. `gh` CLI absent;
**20th consecutive skip** (May 13 → Jun 16).

**A-rate:** — (no pending drafts). Most recent graded cycle: **67%** (6/9 retroactive,
2026-06-15). Most recent active pending-queue cycle: **0%** (0/2, 2026-06-13).

### Patterns / operational notes

1. **0 pending drafts — nothing to grade.** Second consecutive no-pending cycle (Jun
   15 also had 0 pending). Pipeline active at 0.9.67.0; drafts processing and posting
   faster than the daily grading cadence.

2. **No new evidence for any active proposal.** P_close / P_new / P_dust / P5 / P8 all
   at last-known counts (Jun 15). No fire, coral, snow, or cold-record drafts in pending
   state to observe.

3. **Chesnee SC posting flag persists.** `draft_20260610_155509_26` (approved Jun 10)
   lacked `posted_at`/tweet_id as of Jun 15. Verify whether it has since been published
   or is stuck.

### Numbers

- Pending drafts in queue: 0
- Fresh pending drafts graded: 0
- A-rate: — (no pending drafts; most recent: 67% retroactive Jun 15 / 0% pending Jun 13)
- Active proposals: no evidence updates this cycle
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (20th consecutive skip)

---

## 2026-06-15 — Daily corpus grading (0 fresh pending; 9 retroactive grades, Jun 2–15)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 0 pending drafts as
of 15:00 UTC. Recent pipeline activity: the bot produced and operator-approved 8 drafts between
Jun 2 and Jun 15 without those drafts being in pending status during any prior grading run.
This entry retroactively grades 9 of those drafts (Barrow precipitation_extreme excluded —
already graded B+ in the Jun 7 corpus entry). Grades are informational corpus entries; operator
had already made posting decisions independently.

**Staleness review:** 0 pending drafts — staleness policy not triggered. One draft in "approved"
status (Chesnee SC monthly_low, `draft_20260610_155509_26`, approved 2026-06-10T16:17Z) lacks a
`posted_at` timestamp or tweet_id as of this cycle — possible posting failure. Operator should
verify. `gh` CLI absent — **19th consecutive skip** (May 13 → Jun 15).

**Grade distribution (9 retroactive drafts):** 1 A / 5 A- / 1 B+ / 1 B / 1 C+ — A-rate:
**67%** (6/9 A-range). **First cycle above the 50% resumption bar.** Caveat: retroactive grades
on already-approved/rejected drafts; not a pending-queue predictive grading cycle. Pipeline
quality is at bar; operator has empirical support for the posting flip decision.

**Headline finding:** Suppression-failure (Loxahatchee NWR, Beaver Dams) and ecosystem isolation
(Gilbert Islands, Nauru) are the A-range mechanics. Voice is clean across all 9 drafts — zero
Wodehouse violations. Red Dog Mine rejection is the second P_new confirmation: 17yr archive, 1°F
margin, Arctic Circle — all three criteria, operator rejected correctly. P7 counter-evidence:
both Jun coral drafts used alternative opener forms; propose retiring P7 to Resolved. Two new
types debut: hot10 (B+) and dust_event (B).

### A-grade drafts

#### [5] Nauru — coral_bleaching — 12.0°C-weeks — **A**

> *Nauru's reefs have reached 12.0°C-weeks of thermal stress — the tier where NOAA Coral Reef
> Watch expects coral mortality, not just bleaching. Nauru is a single raised coral island; its
> reef is the island's perimeter, with no adjacent reef system to reseed it.*

**Score:** 86 (elite). Created 2026-06-05T08:13Z. Posted 2026-06-06T14:38Z. Era anchor: none.

Humor lens:
- **Violation:** 12.0°C-weeks crossed from bleaching tier (8°C-weeks) to mortality tier —
  escalation, not just continuation.
- **Benign?** Yes. Factual, calm. Source cited (NOAA Coral Reef Watch).
- **Setup→Punchline?** Sentence 1: "not just bleaching" contrast carries the escalation
  precisely. Sentence 2: "its reef is the island's perimeter, with no adjacent reef system to
  reseed it" — structural vulnerability stated flatly. The island's geometry is the punchline.
- **Named mechanic?** Ecosystem specificity — single raised island, no reseed path. Terminal
  structural consequence stated declaratively.
- **Wodehouse rule?** Clean. No excess explanation, no poetry attempt. "not just bleaching" is
  exact. The semicolon in sentence 2 lets two facts land in sequence without either restating
  the other.

The A marker: consequence is structural and irreversible ("no adjacent reef system to reseed
it"), stated without hedging. Compare the A- closers below — each implies or approximates the
consequence; this one states it. Best draft in the corpus since May 19 Madagascar.

### A- drafts

#### [2] Loxahatchee NWR, Florida — all_time_high — 100°F — **A-**

> *Loxahatchee NWR, Florida hit 100°F (37.8°C) on May 31 — hottest daily maximum in 37 years of
> records and 2°F above the 2002 mark. In the Florida sea-breeze zone, Atlantic and Gulf moisture
> usually cap afternoon heat before it climbs this high.*

**Score:** 89 (elite). Created 2026-06-03T04:46Z. Posted 2026-06-03T20:32Z. Era anchor: none.

Humor lens:
- **Violation:** 37-year record, 100°F, 2°F above 2002.
- **Benign?** Yes.
- **Setup→Punchline?** Sentence 2 names the Florida sea-breeze suppressor and implies its
  failure. "before it climbs this high" delivers the consequence: the suppressor didn't hold.
- **Named mechanic?** Suppression-failure — the mechanism that normally prevents this is named;
  its failure is implied by the record itself.
- **Wodehouse rule?** Clean. "usually cap" (not "always") is exact. "before it climbs this
  high" delivers the implication efficiently.

A- not A: suppressor failure is implied ("before it climbs this high") rather than stated
flatly. Nauru's A states the terminal consequence directly; this leaves one step to the reader.
Small gap — both forms are clean.

#### [3] Kapingamarangi, FSM — monthly_high — 36.1°C — **A-**

> *Kapingamarangi, Federated States of Micronesia hit 36.1°C (97°F) on June 1 — a new June
> record in 59 years of data, 1.1°C above the 2017 mark. The western Pacific warm pool anchors
> deep convection here; even small surface temperature shifts carry outsized atmospheric weight.*

**Score:** 81 (strong). Created 2026-06-04T04:21Z. Posted 2026-06-04T18:12Z. Era anchor: none.

Humor lens:
- **Violation:** 59-year record, 1.1°C above 2017.
- **Benign?** Yes.
- **Setup→Punchline?** "even small surface temperature shifts carry outsized atmospheric weight"
  — a scale multiplier. A small shift here matters more than a large shift elsewhere.
- **Named mechanic?** Atmospheric amplification + ecosystem specificity (warm pool anchors
  deep convection). The multiplier is verifiable Pacific warm pool geography.
- **Wodehouse rule?** Clean. Semicolon structure prevents the second clause restating the
  first. "outsized atmospheric weight" is slightly abstract but grounded.

A- not A: "outsized atmospheric weight" is accurate but less specific than a declarative
structural consequence. Nauru names an irreversible physical thing; this names a proportionality.

#### [4] Gilbert Islands, Kiribati — coral_bleaching — 10.8°C-weeks — **A-**

> *Gilbert Islands, Kiribati: 10.8°C-weeks of thermal stress — Bleaching Alert Level 2, where
> mass bleaching is expected. The Gilbert chain straddles the equator at the heart of the Pacific
> warm pool; heat that builds here has no cooler adjacent water to dilute it.*

**Score:** 81 (strong). Created 2026-06-04T15:38Z. Posted 2026-06-04T18:30Z. Era anchor: none.

Humor lens:
- **Violation:** 10.8°C-weeks, mass bleaching threshold crossed.
- **Benign?** Yes.
- **Setup→Punchline?** Colon-lead opener (P7 alternative form #1). Sentence 2: "heat that
  builds here has no cooler adjacent water to dilute it" — equatorial isolation mechanism.
- **Named mechanic?** Ecosystem isolation — equatorial warm pool with no thermal dilution path.
  Near-identical to May 19 Costa Rica A-'s "nowhere to drain" form.
- **Wodehouse rule?** "to dilute it" is slightly wordier than "nowhere to drain" (the May 19
  corpus's tightest form). Not a violation but a marginal comparison.

A- not A: "has no cooler adjacent water to dilute it" is one clause longer than the tightest
form. Both do the same work; this takes more words.

P7 note: colon-lead opener is the P7 alternative #1 form — not the banned accumulation
sentence. Counter-evidence for P7 active proposal.

#### [6] Chesnee, SC — monthly_low — 35°F — **A-** ⚠️ not posted

> *Chesnee, South Carolina hit 35°F (1.7°C) on June 6 — coldest June low in 35 years of
> records, 7°F below the 2000 mark. The Carolina Piedmont sits at elevation, where clear nights
> and low humidity drain heat fast enough to threaten gardens well into early summer.*

**Score:** 86 (elite). Created 2026-06-10T15:55Z. **Approved 2026-06-10T16:17Z — no
`posted_at` or tweet_id.** Possible posting failure; operator should verify.

Humor lens:
- **Violation:** 35-year cold record, 7°F below 2000 (substantial margin).
- **Benign?** Yes.
- **Setup→Punchline?** "threaten gardens well into early summer" grounds the signal in a
  human-scale consequence. "early summer" carries the timing-incongruity (frost in June).
- **Named mechanic?** Topographic radiative cooling + human-consequence grounding.
- **Wodehouse rule?** Clean. "fast enough to threaten gardens well into early summer" is
  precise — specific, grounded, no excess.

A- not A: timing-incongruity ("early summer" = June) is implicit. A flat declarative closer
("It is June.") would reach A; this approach implies the timing rather than stating it.
Strongest cold-record draft in the corpus.

P_new note: 35-year archive and 7°F margin both clear the P_new self-kill criteria. Correct
positive case — draft should pass, and it did.

#### [9] Beaver Dams, Utah — all_time_high — 95°F — **A-**

> *Beaver Dams, Utah hit 95°F (34.8°C) on June 12 — hottest daily maximum in 23 years of
> records, 6°F above the 2020 mark. The Colorado Plateau's high-elevation aridity removes the
> moisture buffer that caps heat elsewhere in the desert Southwest.*

**Score:** 91 (elite). Created 2026-06-15T04:27Z. Posted 2026-06-15T04:40Z. Era anchor: none.

Humor lens:
- **Violation:** 23-year record, 6°F above 2020.
- **Benign?** Yes.
- **Setup→Punchline?** "removes the moisture buffer that caps heat elsewhere in the desert
  Southwest" — names the suppressor and distinguishes Beaver Dams from the broader Southwest.
- **Named mechanic?** Suppression-failure — the moisture buffer suppresses heat in the desert
  Southwest generally; the Colorado Plateau's aridity removes it here.
- **Wodehouse rule?** Clean. "elsewhere in the desert Southwest" is the key word — implies:
  even the desert has moisture buffering; this plateau does not.

Near-identical form to Loxahatchee NWR (A-). Suppression-failure mechanic confirmed as a
reliable A- vehicle across categories and geographies.

### B-grade drafts

#### [1] Tromsø, Norway — hot10 — +8.1°C anomaly — **B+**

> *Tromsø, Norway hit 20.2°C (68°F) today — 8.1°C above its normal high. Nine other cities
> from Beijing to Managua landed on the same anomaly leaderboard; the Arctic and the tropics
> running hot on the same day is the signature of a system under broad, simultaneous pressure.*

**Score:** 84 (strong). Created 2026-06-02T12:56Z. Posted 2026-06-02T21:37Z. Era anchor: none.
First hot10 in corpus.

Humor lens:
- **Violation:** +8.1°C anomaly in Tromsø; 10-city event spanning Arctic Norway to tropical
  Nicaragua on the same day.
- **Benign?** Yes.
- **Setup→Punchline?** "Nine other cities from Beijing to Managua" establishes geographic
  breadth. "the Arctic and the tropics running hot on the same day" names the incongruity.
  "the signature of a system under broad, simultaneous pressure" interprets it.
- **Named mechanic?** Geographic breadth + simultaneous anomaly across climate zones.
- **Wodehouse rule?** "the signature of a system under broad, simultaneous pressure" —
  "signature" and "broad, simultaneous pressure" are interpretive rather than specific.
  Not a Wodehouse violation but less specific than A-range closers.

B+ for the geographic breadth mechanic. Gap to A-: the closer is interpretive commentary
where the A-range form names a specific physical consequence. Hot10 category note: the
multi-latitude simultaneous anomaly is a strong setup; the second sentence needs a declarative
consequence rather than a diagnosis.

#### [8] Riyadh, Saudi Arabia — dust_event — 2,083 μg/m³ — **B**

> *Riyadh, Saudi Arabia: a model-estimated dust daily maximum of 2,083 μg/m³ on June 13 —
> aerosol optical depth at 0.61. Riyadh sits at the edge of the Rub' al Khali, where shamal
> winds lift fine desert sediment into a dense, low column before heat-driven turbulence
> disperses it.*

**Score:** 75 (strong). Created 2026-06-13T08:05Z. Posted 2026-06-14T19:44Z. Era anchor: none.
First dust_event in corpus.

Humor lens:
- **Violation:** 2,083 μg/m³ dust (tier 2 of 3). No historical archive — extreme on its face.
  "model-estimated" transparency in text is correct.
- **Benign?** Yes.
- **Setup→Punchline?** Colon-lead with AOD. Sentence 2: Rub' al Khali basin + shamal winds +
  convective lofting mechanism.
- **Named mechanic?** Geographic mechanism — basin sediment supply, wind dynamics,
  thermal lofting.
- **Wodehouse rule?** "lift fine desert sediment into a dense, low column before heat-driven
  turbulence disperses it" — the image peaks at "dense, low column"; "before heat-driven
  turbulence disperses it" continues past it. The dispersal step is anticlimactic.
  Wodehouse-adjacent: mechanism description overshoots its own best image.

B because the mechanism description continues past its peak image. "lift fine desert sediment
into a dense, low column over Riyadh" would be the A- closer — land on the image, stop. New
category baseline: B. Fix: close on the visual image, not the mechanism's terminus.

### C-grade drafts

#### [7] Red Dog Mine, Alaska — monthly_low — 19°F — **C+** (rejected by operator)

> *Red Dog Mine, Alaska hit 19°F (-7.1°C) on June 9 — coldest June low in 17 years of records,
> 1°F below the 2023 mark. The mine sits above the Arctic Circle, where tundra terrain offers
> no shelter from cold air pooling on clear nights.*

**Score:** 80 (strong). Created 2026-06-13T08:03Z. Rejected 2026-06-14. Era anchor: none.

Humor lens:
- **Violation:** 17-year cold record, 1°F below 2023.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 17-year record, 1°F margin. System clause: Arctic Circle,
  tundra cold-air pooling.
- **Named mechanic?** Ecosystem specificity (cold-air pooling). Voice execution clean.
- **Wodehouse rule?** No violations.
- **P_new check:** ALL THREE criteria met — (a) 17yr archive < 20yr, (b) 1°F margin < 2°F,
  (c) Arctic Circle = cold-climate location. P_new failure mode confirmed.

C+ because the signal fails the editorial bar despite clean voice. Compare Chesnee SC (35yr,
7°F, A-) — passes all three P_new dimensions; Red Dog Mine fails all three. Operator rejection
correct. The P_new self-kill gate would have caught this.

**P_new evidence: 2nd confirmation** (May 14 Bethel ME + Jun 13 Red Dog Mine). Both: shallow
archive, trivial margin, cold-climate location. Writer passes both; operator rejects both. The
self-kill gate is the fix.

### Patterns / operational notes

1. **Suppression-failure confirmed as A-/A vehicle.** Loxahatchee NWR (FL sea-breeze zone)
   and Beaver Dams (CO Plateau aridity) both earn A- via this mechanic. Joins ecosystem
   isolation (Nauru, Gilbert Islands) as a repeatable A-range form. Three confirmed A-range
   mechanics: suppression-failure, ecosystem isolation, terminal structural consequence.

2. **P_new (cold-record quality floor) confirmed second cycle.** Red Dog Mine Jun 13 = 2nd
   observation after Bethel ME May 14. Both operator-rejected. Writer passes both on score
   (80, 77 respectively) but they fail editorial bar. P_new is now the highest-leverage
   active proposal.

3. **P7 (coral opener formula) counter-evidence.** Both Jun coral drafts used alternative
   opener forms: Gilbert Islands uses colon-lead (P7 alternative #1); Nauru uses possession
   form. Neither used the banned accumulation sentence. 3+ graded cycles since May 19 without
   P7 observation — propose retiring P7 to Resolved.

4. **New types: hot10 and dust_event debut.** Hot10 B+: multi-latitude simultaneous anomaly
   is the strong setup; closer needs a specific physical consequence. Dust_event B: geographic
   mechanism is correct; close on the visual image ("dense, low column"), not the mechanism's
   terminus. Both categories have room to improve toward A-.

5. **No era anchors in any of 9 drafts.** `era_anchor_used: None` across the full batch.
   Two-bot writer uses archive years (2002, 2020) as historical reference only.

### Numbers

- Pending drafts in queue: 0
- Retroactive drafts graded: 9 (Jun 2–15; already posted/approved/rejected by operator)
- Grade distribution: 1 A / 5 A- / 1 B+ / 1 B / 1 C+
- A-rate: **67%** (6/9 A-range) — **first cycle above 50% resumption bar** (retroactive caveat)
- Active proposal evidence: P_new +1 cycle (Jun 13 Red Dog Mine; now 2 cycles); P7
  counter-evidence (propose Resolved)
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (19th consecutive skip, May 13 → Jun 15)
- Infra note: Chesnee SC (`draft_20260610_155509_26`) approved but no `posted_at`/tweet_id —
  possible posting failure; operator should verify

---

## 2026-06-14 — Daily corpus grading (0 fresh drafts; 2 carry-overs, previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 2 pending drafts
— both carry-overs from Jun 13 (Red Dog Mine AK monthly_low, grade on record: C+; Riyadh
dust_event, grade on record: C). Both graded in the 2026-06-13 section below. Not re-grading;
grades stand.

**Staleness review as of 2026-06-14 ~15:00 UTC:**
- Draft [1] (Red Dog Mine monthly_low, created Jun 13T08:03Z): ~31h old. No "today/tonight/
  forecast" language. Under 48h threshold. Not stale.
- Draft [2] (Riyadh dust_event, created Jun 13T08:05Z): ~31h old. "June 13" is a historical
  measurement date reference, not a "today" anchor (consistent with all prior corpus rulings
  on similar date-reference framings). Under 48h threshold. Not stale.
Bulk-reject: 0 candidates. `gh` CLI absent — **18th consecutive skip** (May 13 → Jun 14).

**A-rate:** — (no fresh drafts). Most recent graded cycle: **0%** (0/2, 2026-06-13).

### Carry-over inventory (not re-graded; grades on record)

| # | Draft | Type | Created | Grade |
|---|---|---|---|---|
| [1] | Red Dog Mine, Alaska — 19°F (-7.1°C) / coldest June low in 17 years | monthly_low | Jun 13T08:03Z | C+ |
| [2] | Riyadh, Saudi Arabia — 2,083 μg/m³ dust daily max / AOD 0.61 | dust_event | Jun 13T08:05Z | C |

### Patterns / operational notes

1. **No fresh drafts.** Both queue entries are carry-overs from Jun 13's graded cycle.
   No new signal types or voice failures to report.

2. **No active proposal evidence updates.** No fresh drafts = no failure-mode observations.
   P_close/P_new/P_dust/P5/P7/P8 all at last-known counts from Jun 13.

3. **Staleness horizon approaching.** Both drafts will cross 48h at approximately Jun 15
   08:00Z. Neither contains forecast-to-hit-today language, so they would not trigger the
   policy even after 48h. No operator action needed on staleness grounds before then.

### Numbers

- Pending drafts in queue: 2 (0 fresh; 2 carry-overs from Jun 13)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 0% on 2026-06-13)
- Active proposals: no evidence updates this cycle
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (18th consecutive skip)

---

## 2026-06-13 — Daily corpus grading (2 fresh drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 2 fresh drafts,
both created 2026-06-13T08:03-08:05Z (< 8h old at grading). First dust_event in corpus
(new signal type from @extremetemps coverage lane). Second monthly_low after Chesnee SC.
Both drafts generated under live supply flags: `THEHEAT_WRITER_SAMPLES=2` +
`THEHEAT_CRITIC_REVISE_ENABLED=1` (flipped per BRIEFING.md 2026-06-13; best-of-2 + critic
rewrite effective this cycle).

**Staleness review:** Both drafts < 8h old at grading time. Draft [2] (Riyadh) bakes
"June 13" in the text — within 48h window, not stale by policy. Bulk-reject: 0 candidates.
`gh` CLI absent — **17th consecutive skip** (May 13 → Jun 13).

**Grade distribution (2 fresh drafts):** 0 A / 0 B / 1 C+ / 1 C / 0 D-F.
**A-rate: 0% (0/2).** Gap from resumption bar: 50 pp.

**Headline finding:** Two new-or-returning signal types, both grade C/C+ for the same
structural reason: expected-location signals without calibrating comparison anchors. Red
Dog Mine's cold record fails the P_new quality floor (17yr archive, 1°F margin, Arctic
Circle — re-activating archived proposal). Riyadh's dust event carries a real signal
(2,083 μg/m³ ≈ 139× the WHO PM2.5 daily guideline) but the draft leaves that comparison
unstated (new proposal P_dust). Both have physically accurate second sentences that explain
mechanism without landing a consequence — P_close 3rd cycle.

### C-grade drafts

#### [1] Red Dog Mine, Alaska — monthly_low — 19°F (-7.1°C) — **C+**

> *Red Dog Mine, Alaska hit 19°F (-7.1°C) on June 9 — coldest June low in 17 years of
> records, 1°F below the 2023 mark. The mine sits above the Arctic Circle, where tundra
> terrain offers no shelter from cold air pooling on clear nights.*

**Score:** 80. Created 2026-06-13T08:03:51Z.

Humor lens:
- **Violation:** Coldest June low in 17 years. Calendar incongruity exists (summer month
  cold record) but the location partially erases it — above the Arctic Circle is the
  canonical cold-climate address. Violation present; muffled.
- **Benign?** Yes — calm, factual register. No panic.
- **Setup→Punchline?** Setup: 19°F, 17-year low, 1°F below 2023. Second sentence: tundra
  terrain / cold-air pooling on clear nights. Physically correct and specific (radiative
  cooling on flat tundra is a real mechanism). But the second sentence explains the
  mechanism rather than naming what the mechanism does. There is no consequence — not even
  an implied one. Compare Barrow (Jun 7 B+): "sheets across the surface instead" — at least
  implies runoff. This stops earlier: mechanism without any payoff.
- **Named mechanic?** Ecosystem specificity (tundra, cold-air pooling). Deployed naturally.
  Not weaponized as a punchline.
- **Wodehouse rule?** Clean. No approximation, no restate-padding, no defensive closer.
- **P_close evidence:** Second sentence is mechanism-only — no consequence named or implied.
  This is the weakest close in the P_close sequence (Barrow: implied consequence; Chesnee:
  implied consequence; Red Dog Mine: no consequence). P_close 3rd cycle.

**P_new test (all three criteria met):**
- (a) Archive depth: 17 years — shallow (< 20). ✓
- (b) Margin: 1°F below 2023 mark (< 2°F / 1°C). ✓
- (c) Cold-climate location: above Arctic Circle, Alaska. ✓

Same class as Bethel, Maine (May 14, C) and Mankato (May 11, Andrew reject). Score gate
(80) does not screen this class. P_new re-activated. Voice execution marginally better than
Bethel (cold-pooling specificity) but signal ceiling unchanged. Grade: **C+**.

#### [2] Riyadh, Saudi Arabia — dust_event — 2,083 μg/m³ — **C**

> *Riyadh, Saudi Arabia: a model-estimated dust daily maximum of 2,083 μg/m³ on June 13
> — aerosol optical depth at 0.61. Riyadh sits at the edge of the Rub' al Khali, where
> shamal winds lift fine desert sediment into a dense, low column before heat-driven
> turbulence disperses it.*

**Score:** 75. Created 2026-06-13T08:05:05Z. First dust_event in corpus.

Humor lens:
- **Violation:** 2,083 μg/m³ is ≈ 139× the WHO PM2.5 daily guideline (15 μg/m³) and
  ≈ 46× the WHO PM10 guideline (45 μg/m³). Extraordinary — but the draft doesn't say so.
  The reference is missing; 2,083 is opaque.
- **Benign?** Yes — calm, factual. "Model-estimated" qualifier is accurate and appropriate.
- **Setup→Punchline?** Setup: 2,083 μg/m³, AOD 0.61. Second sentence: Rub' al Khali,
  shamal winds, dense column, heat-driven turbulence disperses it. Ends on dispersal —
  resolution of the mechanism, not consequence. Anti-climactic.
- **Named mechanic?** None. Pure geography/meteorology explanation. No incongruity
  deployed.
- **Wodehouse rule?** "Aerosol optical depth at 0.61" — secondary technical metric the
  reader cannot calibrate. Mild math-out-loud. AOD 0.61 is hazy-to-hazardous (>0.4
  threshold) but the draft doesn't say so.
- **Expected-location failure:** Riyadh at the edge of the Rub' al Khali — dustiness is
  architecturally expected, same way cold is expected above the Arctic Circle. The WHO
  multiple would restore the incongruity.

**Missed punchline:** "Riyadh: 2,083 μg/m³ on June 13. The WHO daily limit is 15." —
period-and-restate with the reference value transforms the number from opaque to absurd.
The setup is in the draft; it stops before the punchline.

**New failure mode (P_dust):** First dust_event reveals a structural gap — writer has no
calibrating comparison anchor in the prompt. WHO guideline (15 μg/m³ PM2.5 / 45 μg/m³
PM10) is always available as world knowledge. Without it, dust concentrations are
uninterpretable to lay readers.

### Patterns

1. **P_close confirmed — 3rd consecutive cycle.** Red Dog Mine (Jun 13): mechanism-only
   close (no consequence stated or implied). Barrow (Jun 7): implied consequence. Chesnee
   (Jun 10): implied consequence. Three consecutive drafts from different signal categories,
   same gap to A-. P_close is the current binding ceiling.

2. **P_new re-activated — 2nd confirmed grading cycle.** Red Dog Mine: 17yr/1°F/Arctic
   Circle = all three criteria met. Archive note condition met. Score gate (80) passed both
   Red Dog Mine and Bethel — the gate is not catching this class.

3. **Dust_event debut: reference-frame gap is structural.** Riyadh's 2,083 μg/m³ is
   extraordinary; the draft fails to reveal it. WHO multiple is derivable from any bundle
   value — no archive needed. New proposal: P_dust.

4. **Supply flags live; no quality lift yet (n=2).** `THEHEAT_WRITER_SAMPLES=2` +
   `THEHEAT_CRITIC_REVISE_ENABLED=1` active this cycle. Both C/C+ grades passed
   best-of-2 + critic-rewrite filter. Failure modes (P_new signal quality, reference-frame
   gap) may be pre-critic issues the rewrite step can't correct from framing alone.

5. **No Wodehouse violations.** Both drafts clear the Wodehouse rule. Fixes holding across
   3 fresh-draft cycles (Jun 7, Jun 13 ×2).

6. **gh CLI absent — 17th consecutive skip.** 0 staleness candidates.

### Numbers

- Pending drafts in queue: 2 (2 fresh; 0 carry-over)
- Fresh drafts graded: 2
- A-rate: 0% (0/2)
- Gap from bar: 50 pp
- Proposal updates: P_close 3rd cycle (last seen Jun 13). P_new re-activated (Jun 13,
  2nd grading cycle). P_dust new (Jun 13). P5 weak update (dust_event no mechanic).
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (17th consecutive skip)

---

## 2026-06-12 — Daily corpus grading (0 fresh pending drafts; 1 approved carry-new observed)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: **0 pending drafts**.
Jun 7 Barrow, Alaska precipitation_extreme (grade on record: B+) confirmed **posted** —
operator published it between Jun 8 and Jun 9 (per Jun 9 run). Routine ran on Jun 9, 10, and 11
(entries on record in this corpus below); bot at **0.9.47.0** as of Jun 12 (Jun 9–12 sprint:
infrastructure/source/dashboard, all non-voice). No fresh pending drafts to grade.

**New approved draft (status=approved; not pending; graded as voice observation):**
`draft_20260610_155509_26` — monthly_low, Chesnee, South Carolina, created
2026-06-10T15:55:09Z, score 86. Operator approved ~22 min after creation
(approved_at 2026-06-10T16:17:02Z). `publish_requested_at` is set; `post_error` null —
likely queued for posting. Full text and bundle available; graded below.

**Staleness review:** 0 pending drafts — nothing to evaluate. Jun 7 Barrow draft now posted.
Bulk-reject: 0 candidates. `gh` CLI absent — **16th consecutive skip** (May 13 → Jun 12).

**Grade distribution (fresh pending):** N/A (0 pending drafts).
**A-rate:** — (no pending drafts). Most recent graded cycle: **0%** (0/1, 2026-06-07).

---

### Voice observation: Chesnee, South Carolina — monthly_low — score 86 — **B+**

> *Chesnee, South Carolina hit 35°F (1.7°C) on June 6 — coldest June low in 35 years of
> records, 7°F below the 2000 mark. The Carolina Piedmont sits at elevation, where clear
> nights and low humidity drain heat fast enough to threaten gardens well into early summer.*

**Bundle facts:** Observed low 35.1°F / 1.7°C. Prior Jun min 42.1°F / 5.6°C (year 2000).
Archive span 35 years. Margin: 3.9°C / 7°F. Score 86 vs threshold 76 (label: elite).
Fact-check passed (Sonnet 4.6 writer; Gemini 2.5 Flash fact-checker). Critic passed (Gemini
2.5 Pro). Two-bot angle chosen: "record_margin_with_piedmont_radiative_cooling_mechanism."
Reasoning note: "The 7°F margin below the prior record is the load-bearing fact; the Piedmont
elevation and radiative cooling provide a local mechanism that earns the system clause without
invented context."

Note: draft is status=approved (not pending); included because it is new since Jun 8, ungraded
in the corpus, and full bundle data is available for voice analysis.

**Humor lens:**
- **Violation:** 35°F on June 6 in South Carolina — coldest June low in 35 years, 7°F / 3.9°C
  below the 2000 mark. Strong signal: deep archive (35 years), significant margin (3.9°C), and
  a location (Southeast US Piedmont) where June cold is genuinely surprising. Passes the
  editorial bar Andrew established — contrast with P_new's Bethel, ME case (16yr, 1°F, cold-
  climate location): Chesnee fails ALL THREE of P_new's kill criteria. This is the signal that
  should pass.
- **Benign?** Yes. Calm register throughout. "Threaten gardens well into early summer" is
  understated, not alarming.
- **Setup→Punchline?** Setup: coldest June low in 35 years, 7°F below the 2000 mark. Second
  sentence: elevation + radiative cooling (clear nights, low humidity) → "threaten gardens well
  into early summer." The system clause earns its place causally — explains the physical
  mechanism (radiative cooling at elevation) and names the local consequence. Not expository
  geography; the second sentence explains WHY June cold is possible in Chesnee specifically.
- **Named mechanic?** Ecosystem specificity (Carolina Piedmont elevation + radiative cooling).
  The close frames the consequence in terms the audience recognizes: garden frost threat in
  June South Carolina. The June-in-South-Carolina incongruity is the violation stated through
  its consequence.
- **Wodehouse rule?** Nearly clean. "35°F" rounds from bundle's "35.1°F" — standard display
  rounding, not a violation. "7°F below the 2000 mark" names margin and year anchor together;
  neither is derivable from the other, so this is not restate-math. "Threaten gardens well
  into early summer" — specific, not defensive, not a poetry attempt. One flag: "well into
  early summer" uses three words where "in June" would suffice — mild over-explanation.

**Why B+ and not A-:** The close arrives at "threaten gardens well into early summer" —
functional and specific, but takes 9 words to land a consequence the reader can infer. The
corpus A-grade closers state the consequence directly in ≤5 words: "persistence is what kills,"
"nowhere to drain," "It is April." Here the consequence is frost, but the draft says "threaten
gardens" (implies frost) rather than "frost gardens" (states it). The declarative form —
"drain heat fast enough to frost gardens in June" — matches the A-grade close pattern.

This is the **same B+/A- gap observed in Barrow (Jun 7)**: "sheets across the surface instead"
implies runoff without naming it; "threaten gardens" implies frost without naming it. Two
consecutive new drafts, same mechanism, same distance from A-.

The "2000 mark" year anchor is used correctly — the year is data (when the prior record was
set), not a cultural flashback. Era anchor count in this draft: 1 (light, data-serving). Does
not increment P1 evidence.

---

### Carry-over inventory (prior grades confirmed)

| # | Draft | Type | Created | Prior grade | Current status |
|---|---|---|---|---|---|
| Barrow, Alaska — 213.8 mm / 3-day precipitation record | precipitation_extreme | Jun 7T04:07Z | B+ | **posted** (confirmed via gist status='posted') |

### Patterns named in this batch

1. **B+/A- close gap: implied consequence vs. declarative consequence — second consecutive
   confirmation.** Barrow Jun 7 ("sheets across the surface instead" — implies runoff) and
   Chesnee Jun 10 ("threaten gardens well into early summer" — implies frost) share the same
   structure: correct mechanism, functional close, but the punchline phrase stops one verb
   short of A-grade directness. The writer identifies the human-consequence correctly and
   wraps it in the mechanism rather than stating it flat. Pattern: the writer chooses to
   *imply* the consequence through the mechanism rather than *declare* it. Two drafts in two
   weeks from different signal categories (precipitation_extreme, monthly_low). → New
   proposal P_close added.

2. **P_new not triggered (positive).** Chesnee monthly_low: 35-year archive, 3.9°C margin,
   Southeast US climate — fails all three P_new kill criteria. Score gate at 86 (threshold 76)
   is appropriate for this signal. The quality floor works correctly here.

3. **Routine ran Jun 9, 10, 11** (entries below). Jun 9 agent archived P_new (6 fresh-draft
   cycles without cold-record observation). No new drafts appeared in any of those runs.
   Voice engine unchanged through 0.9.47.0.

4. **New draft lifecycle state: 'approved'.** `draft_20260610_155509_26` has status='approved'
   rather than the expected 'pending' → 'posted' path. Operator manually approved within 22
   min; `publish_requested_at` set but posting incomplete as of Jun 12 run. Not a corpus
   concern; operational note for the operator: verify whether the publish intent was processed.

### Numbers

- Pending drafts in queue: 0
- Fresh pending drafts graded: 0
- Voice observations (approved status, not pending): 1 (Chesnee SC monthly_low, B+)
- A-rate: N/A (no pending drafts; most recent graded cycle: 0% on 2026-06-07)
- New proposals: P_close added (mechanism close defaults to implied consequence; 2 cycles evidence)
- Proposal evidence updates: P5 not observed (Chesnee ecosystem specificity deployed naturally);
  P_new not triggered (Chesnee passes editorial bar); P_close cycles confirmed: 2 (Jun 7 + Jun 10)
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (16th consecutive skip, May 13 → Jun 12)
- Bot commit: 0.9.47.0 (Jun 12; voice engine unchanged since 0.9.8.0)
- Prior cycles: Jun 9, 10, 11 ran; no fresh drafts in any (entries below)

---

## 2026-06-11 — Daily corpus grading (0 fresh drafts; queue empty)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: **0 pending drafts** — confirmed empty across Jun 9, Jun 10, and Jun 11 runs. The Barrow Alaska precipitation_extreme (B+, created Jun 7T04:07Z) was cleared between Jun 8 and Jun 9 — under 7-day TTL, not auto-expired; operator action (likely published). No new drafts have reached pending since 2026-06-07T04:07:40Z (4 days as of this run).

**Staleness review as of 2026-06-11 ~15:00 UTC:** Queue empty. No candidates. `gh` CLI absent — **15th consecutive skip** (May 13 → Jun 11). No operator action needed.

**A-rate:** — (no fresh drafts). Most recent graded cycle: **0%** (0/1, 2026-06-07).

### Carry-over inventory

None. Queue empty.

### Patterns / operational notes

1. **Queue continues empty — 3rd consecutive no-fresh-draft cycle since Jun 7.** Barrow AK precipitation_extreme (B+, Jun 7) cleared between Jun 8 and Jun 9; likely published (first known precipitation_extreme tweet, consistent with `manual_only` posting mode and Andrew's Jun 2 manual-push precedent).

2. **No new drafts since Jun 7T04:07Z (4 days).** gpm S3 datapool feed (0.9.15.0) that unlocked the Barrow signal has not produced another qualifying signal. Possible causes: (a) no qualifying extreme events detected in the 638-city set, (b) evidence contract or triage cap filtering signals, (c) external data-source outage. Operator should check `suppression_ledger` for `evidence_contract` or `triage_cap` kills in the Jun 7–11 window.

3. **No active proposal evidence updates.** No fresh drafts = no failure-mode observations. P5/P7/P8 remain at last-known counts (last seen May 19). P_new archived in Jun 9 run (6 consecutive fresh-draft cycles without cold-record observation, per 3-cycle rule).

### Numbers

- Pending drafts in queue: 0 (empty; confirmed Jun 9, 10, 11 runs)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 0% on 2026-06-07)
- Active proposals: no evidence updates this cycle; P_new archived Jun 9
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (15th consecutive skip, May 13 → Jun 11)

---

## 2026-06-10 — Daily corpus grading (0 fresh drafts; queue empty)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 0 pending drafts.
The Barrow, Alaska precipitation_extreme (B+, created 2026-06-07T04:07:40Z, ~83h old at run
time) has been cleared since Jun 9 run. Not in queue — most likely published by operator
(`manual_only` posting mode) or operator-rejected. No new drafts have entered pending since
Jun 7T04:07Z (~84h gap as of this run).

**Staleness review as of 2026-06-10 ~15:00 UTC:** Queue empty. No candidates. `gh` CLI
absent — **14th consecutive skip** (May 13 → Jun 10). Nothing to evaluate or reject.

**A-rate:** — (no fresh drafts). Most recent graded cycle: **0%** (0/1, 2026-06-07).

### Queue inventory

None. Queue empty.

### Patterns / operational notes

1. **Queue fully cleared since Jun 9 run.** Barrow Alaska precipitation_extreme (B+, Jun 7)
   confirmed gone in Jun 9 run; still absent Jun 10. Pipeline healthy (0.9.22.0+).
   Next fresh drafts depend on signal quality passing triage → evidence contract → writer →
   critic. Second consecutive no-fresh-draft cycle since Jun 9 (3rd since Jun 7).

2. **No active proposal evidence updates.** No fresh drafts = no failure-mode observations.
   P5/P7/P8 all at last-known counts (last seen May 19). P_new archived in Jun 9 run.

3. **Draft drought context.** Jun 7 remains the only fresh draft since May 19 (19-day gap
   caused by routine downtime + pipeline suppression). Triage cap, critic filtering, and
   seasonal signal patterns are likely controls on draft frequency.

### Numbers

- Pending drafts in queue: 0
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 0% on 2026-06-07)
- Active proposals: no evidence updates this cycle (P_new archived in Jun 9 run)
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (14th consecutive skip)

---

## 2026-06-09 — Daily corpus grading (0 fresh drafts; queue now empty)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: **0 pending
drafts.** The Barrow, Alaska precipitation_extreme draft (B+, created 2026-06-07T04:07:40Z,
~59h old at run time) has been cleared since Jun 8 ~15:00 UTC. Not in queue at grading
time — most likely published by operator (`manual_only` posting mode) or operator-rejected.
No new drafts have entered pending since Jun 7T04:07Z (~55h gap as of this run).

**Staleness review:** 0 pending drafts — nothing to evaluate. `gh` CLI absent — **13th
consecutive skip** (May 13 → Jun 9). No candidates in any case.

**A-rate:** — (no fresh drafts). Most recent graded cycle with fresh drafts: **0%**
(0/1, 2026-06-07).

### Carry-over inventory

None. Queue empty.

### Patterns / operational notes

1. **Queue cleared since Jun 8.** Barrow AK precipitation_extreme draft gone — cleared
   between Jun 8 ~15:00 UTC and Jun 9 ~15:00 UTC. First fully-empty queue since Jun 7.

2. **No active proposal evidence updates.** 0 fresh drafts = 0 failure-mode observations.

3. **P_new (cold record quality floor) crosses archival threshold.** Last seen: May 14.
   Fresh-draft graded cycles since then: May 15, 16, 17, 18, 19, Jun 7 = 6 consecutive
   cycles with no cold-record drafts surfacing. Well past the 3-cycle rule. Moving to
   Resolved (archive) in IMPROVEMENT_PLAN.md. Signal-side cause: no new cold-record
   drafts have entered pending since May 14 (Bethel ME monthly_low was TTL-swept during
   June 1–6). Failure mode may be upstream (score-gate/triage) rather than prompt-fixed —
   but 6 cycles without observation meets the archival rule. Reopen if cold-record drafts
   with shallow archive + trivial margin reappear.

### Numbers

- Pending drafts in queue: 0
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 0% on 2026-06-07)
- Active proposals: no evidence updates; P_new moved to Resolved (archive)
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (13th consecutive skip)

---

## 2026-06-27 — Daily corpus grading (2 fresh drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 2 pending drafts — both fresh, not previously graded. First multi-draft cycle since 2026-05-19 (39 days). Bot at 0.9.81.0; `THEHEAT_WRITER_SAMPLES=2` + `THEHEAT_CRITIC_REVISE_ENABLED=1` active (best-of-2 drafts + critic rewrite pass, per 2026-06-13 Thirty-Loop completion).

**Staleness review as of 2026-06-27 ~15:00 UTC:** Draft [1] (fire, created 2026-06-27T06:57Z, ~8h old) contains "today" — real-time-baked. Under 48h threshold; not a staleness candidate yet, but stale after ~2026-06-28T06:57Z if unpublished. Draft [2] (precipitation_extreme, created 2026-06-27T10:17Z, ~5h old) uses past-tense framing ("received") — no real-time-baked content. Neither draft triggers the bulk-reject policy.

Bulk-reject: 0 candidates. `gh` CLI absent — **13th consecutive skip** (May 13 → Jun 27).

**Grade distribution (2 fresh drafts):** 0 A / 1 B+ / 0 B / 1 C+ / 0 D-F.
**A-rate: 0% (0/2).** Gap from resumption bar: 50 pp (n=2; not statistically meaningful).

**Headline finding:** Fire draft (Canadian Prairies + BC, three fires above 1,500 MW) earns B+ via comic triple and a clean period-form closer. The BC fires (~3,000 MW each) are individually extraordinary but buried as escalation detail — the closer's threshold framing understates peak severity. Precipitation draft (Amsterdam, 157.1 mm, 4.7% above record) earns C+ — ecosystem specificity deployed correctly, signal editorially thin (score 74, maritime city, 7.1 mm margin). P6 fire template fix holding. New proposal P_precip_floor added: writer over-passes shallow-margin precipitation records (parallel to P_new cold-record floor).

### B-grade drafts

#### [1] Canadian Prairies / British Columbia — fire — 1,517.9 / 2,979.4 / 2,812.4 MW — **B+**

> *1,517.9 MW of radiative heat in the Canadian Prairies today — very-high-intensity fire, satellite-confirmed at 100% confidence. Two fires in British Columbia registered 2,979.4 and 2,812.4 MW the same day. Three signals above 1,500 MW in one country, one afternoon.*

**Score:** 83. Created 2026-06-27T06:57:25Z.

Humor lens:
- **Violation:** 1,517.9 MW (Prairies), 2,979.4 and 2,812.4 MW (BC). All three in the very-high-intensity tier. The BC fires are each individually extreme — ~3,000 MW is near the top of the FIRMS detection range.
- **Benign?** Yes — calm observational register throughout. No panic.
- **Setup→Punchline?** Three-sentence structure: S1 (Prairies fire as hook), S2 (BC fires, escalating pair, exact values), S3 ("Three signals above 1,500 MW in one country, one afternoon" — period-form closer). The closer compresses geographic scope (one country) and temporal coincidence (one afternoon) into a clean count summary. Works.
- **Named mechanic?** Comic triple — three fire signals stacked, closed with scope statement. S3 uses the period-and-restate form with new information (count + scope), not redundant restate.
- **Wodehouse rule?** Clean. Exact values throughout. No approximation, no restate-padding, no poetry attempt. "One country, one afternoon" is tight compression, not straining.

Not A- because: The BC fires at 2,979.4 and 2,812.4 MW are each nearly twice the Prairies fire — each close to 3 GW, individually extraordinary. The draft buries them as pair detail in the escalation sentence. "Three signals above 1,500 MW" uses a minimum threshold (the Prairies fire barely clears it at 1,517.9) while the BC values are nearly 2× that floor. The A- version names the peak: "The Prairies fire: 1,517.9 MW. Two fires in BC: 2,979.4 and 2,812.4. Three above 1,500 MW in one country, one afternoon." Or re-leads with the BC fires. Also: "satellite-confirmed at 100% confidence" — bureaucratic qualifier mid-sentence; echoes the P6 formula tone; cuttable without loss.

**P6 fire formula check (positive):** Opener leads with FRP value + intensity tier, not the banned "A fire in [location] is radiating X MW of heat, detected by satellite." P6 fix holding for the 3rd post-ship fire draft.

### C-grade drafts

#### [2] Amsterdam — precipitation_extreme — 157.1 mm / 3 days — **C+**

> *Amsterdam received 157.1 mm of rain in 3 days, breaking the previous 3-day record of 150.0 mm by 7.1 mm. The city sits on drained peat below sea level; its canals and pumps move water out continuously, but the system is sized for typical loads, not compressed extremes.*

**Score:** 74. Created 2026-06-27T10:17:07Z.

Humor lens:
- **Violation:** 157.1 mm in 3 days, 7.1 mm (4.7%) above the prior record of 150.0 mm. Margin is thin. Compare Barrow (Jun 7): 63.8 mm (42.5%) above record, score 81.
- **Benign?** Yes — factual, no alarm.
- **Setup→Punchline?** S1: data + margin (setup). S2: peat drainage + below sea level + canal/pump infrastructure + "sized for typical loads, not compressed extremes" (mechanism + implicit close). Implies consequence (canals stressed when overwhelmed) without naming it — same implied-vs-declarative gap as Barrow's "sheets across the surface instead."
- **Named mechanic?** Ecosystem specificity: peat drainage, below sea level, canal/pump infrastructure. Mechanic is real and load-bearing — directly explains why Amsterdam's drainage has a bounded ceiling. "Compressed extremes" is evocative but lightly coined; intuitive, minor effort-signal.
- **Wodehouse rule?** Restate-math: "breaking the previous 3-day record of 150.0 mm by 7.1 mm" — derivable margin stated after both values are given. Same minor violation as Barrow (Jun 7). Pattern recurs for the precipitation_extreme category.

C+ (not B-) because: signal is editorially thin. 4.7% above a precipitation record in Amsterdam — maritime Europe, ~820 mm annual rainfall — is not extraordinary by the editorial bar Andrew established for cold records (Mankato reject: "weak signal"). Score 74 confirms marginal signal strength. Voice execution is competent; it cannot rescue a weak underlying signal. The declarative consequence is also missing: "sized for typical loads, not compressed extremes" implies the system fails without naming what happens. B- form names it: "Amsterdam's canals have moved storm water since the 1600s. Not built for 157 mm in 72 hours." Current form earns C+.

Signal comparison — precipitation_extreme corpus to date:

| Draft | Location | Margin | % above | Score | Grade |
|---|---|---|---|---|---|
| Barrow, AK (Jun 7) | Arctic, permafrost drainage | 63.8 mm | 42.5% | 81 | B+ |
| Amsterdam (Jun 27) | Maritime Europe, canal drainage | 7.1 mm | 4.7% | 74 | C+ |

The margin gap accounts almost entirely for the grade gap, not voice execution.

### Patterns named in this batch

1. **Multi-fire combo signal — corpus first.** Draft [1] is the first example of a multi-fire framing (three fires in one draft). Comic triple works naturally: hook fire → escalating pair → scope closer. Valid signal type when fires cluster nationally on the same afternoon. Individual BC fires (~3,000 MW) are each extreme enough to stand alone; the combo framing is structurally stronger, but the peak values are undersold in the closer's threshold framing.

2. **Precipitation_extreme quality floor — emerging.** Amsterdam's 4.7% margin (score 74) is editorially thin. Ecosystem specificity is correctly deployed but can't compensate for a weak signal. Two precipitation_extreme drafts in corpus: Barrow (42.5%, B+) and Amsterdam (4.7%, C+). Margin gap accounts for the grade gap, not voice. New proposal P_precip_floor added: parallel to P_new cold-record floor.

3. **Restate-math: recurring in precipitation_extreme.** Both precipitation drafts (Barrow Jun 7, Amsterdam Jun 27) use "breaking the previous record of X by Y mm" — derivable margin stated after both values. Fix for the category: ratio form ("4.7% above the prior record") or plain period-and-restate ("157.1 mm in 3 days. The prior record was 150.0 mm.").

4. **P6 fire formula negative (positive).** Draft [1] does not use the banned "A fire in [location] is radiating X MW" opener. P6 fix holding for 3rd consecutive post-ship fire draft.

5. **P5 natural mechanic deployment — 2nd consecutive cycle.** Comic triple (fire) and ecosystem specificity (precipitation) both appeared without explicit prompt naming. Jun 7 (Barrow, ecosystem specificity) was the first. Two consecutive fresh-draft cycles now show named mechanics deployed naturally without P5's proposed fix. P5's core concern (convergence to default mechanics without naming the full palette) has not appeared in either cycle — but n=3 fresh-draft cycles total is too small to conclude variety is structurally guaranteed. P5 urgency reduced but not retired.

6. **`THEHEAT_WRITER_SAMPLES=2` + critic rewrite context.** Both drafts reached pending under the best-of-2 + critic-rewrite configuration (live since Jun 13 Thirty-Loop). No visibility into pre-rewrite variants. The fire draft's comic-triple structure looks like a strong writer choice; "compressed extremes" in the precipitation draft may be critic-contributed.

### Followups

1. **P_precip_floor threshold.** Score 74 + 4.7% margin passed the writer/critic filter. Operator should verify whether the precipitation_extreme score threshold is calibrated appropriately for wet-climate locations — the same margin on an arid station would carry different editorial weight.

2. **BC fire peak values.** 2,979.4 MW is individually extraordinary; the best-of-2 writer configuration might have produced a stronger single-fire draft. The combo framing was the right structural choice, but the A- version names the BC peak explicitly.

3. **Fire draft shelf life.** Draft [1] contains "today" — stale by policy after ~2026-06-28T06:57Z. Operator should track.

### Numbers

- Pending drafts in queue: 2 (2 fresh; 0 carry-overs)
- Fresh drafts graded: 2 (fire, precipitation_extreme)
- A-rate: 0% (0/2); n=2 — not statistically meaningful
- Grade distribution: 0 A / 1 B+ / 0 B / 1 C+ / 0 D-F
- First multi-fire combo in corpus (Canadian Prairies + BC)
- Active proposals: P6 fire template negative (holding); P5 partial negative (2nd natural-mechanic cycle); P_precip_floor new proposal added; P7/P8/P_new — no applicable signal types this cycle
- Staleness bulk-reject: 0 candidates (both fresh, under 48h); `gh` CLI absent (13th consecutive skip, May 13 → Jun 27)
- Most recent A-grade in corpus: May 19, 2026 (3/14, coral_bleaching batch)

---

## 2026-06-30 — Daily corpus grading (10 pending; 9 fresh-graded, 1 stale)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 10 pending drafts —
all fresh (no previously-graded carry-overs; prior Barrow precip draft cleared from queue).
**Four new signal types in corpus:** `regional_sst_anomaly` (Mediterranean), `marine_heatwave`
(GMST streak), `regional_anomaly` (France — first reganom draft post-PR #347),
`dust_event` (Phalodi India, Taiz Yemen). Pipeline context: reganom enabled with 2-day recency
window for just-ended heatwaves (PR #347); world-half eval-gating defect fixed (PR #345).
Bot at 0.9.81.0.

**Staleness review as of 2026-06-30 ~15:00 UTC:**
- Draft [1] (Mediterranean regional_sst_anomaly, `draft_20260628_040130_32`, created
  2026-06-28T04:01Z): ~59h at grading. Contains "running 3.54°C above its seasonal normal
  **today**" — explicit real-time-baked language past 48h threshold. **STALE.**
  Excluded from A-rate denominator.
- Draft [2] (GMST marine_heatwave, `draft_20260628_171634_36`, created 2026-06-28T17:16Z):
  ~46h at grading. Contains "**today's** reading is 20.961°C" — approaching 48h threshold.
  Not stale by policy at grading time; publish promptly or update with current NOAA OISST value.
- Drafts [3]–[10]: all created 2026-06-29–2026-06-30, under 30h old. Past-tense or
  date-anchored framing throughout; no "today" language.

Bulk-reject attempted: `gh` CLI absent — **13th consecutive skip** (May 13 → Jun 30).
Draft [1] is the one qualifying stale candidate; operator should reject via dashboard.

**Grade distribution (9 non-stale fresh drafts):** 2 A- / 3 B+ / 1 B / 1 B- / 2 C+ / 0 D-F.
**A-rate: 22% (2/9).** Gap from resumption bar: 28 pp.

**Headline finding:** Four new signal types in a single cycle — the richest category variety
since the May 19 coral batch. The two A- drafts come from opposite ends of the draft pool:
GMST marine_heatwave earns A- on a reframe punchline ("a record set two years ago is already
the floor of a new streak") and Prudhoe Bay all_time_high earns A- on signal weight (score 92,
101°F at 70°N) with ecosystem specificity. Dust_event debuts at C+ on both drafts: ecosystem
mechanism is present and specific, but the closes are expository conditions rather than
consequences. Precipitation_extreme continues the restate-math pattern (3 of 3 drafts state
the arithmetic margin above the prior record even when both raw values are given). P5 confirmed
in new categories (dust and fire deploy no named mechanics).

### A-grade drafts

#### [2] Global mean ocean surface temperature — marine_heatwave — **A-**

> *Global mean ocean surface temperature (60°S–60°N) has stayed above the 44-year NOAA archive
> ceiling for 25 straight days. The prior record was 20.896°C, set in 2024; today's reading is
> 20.961°C. A record set two years ago is already the floor of a new streak.*

**Score:** 82. Created 2026-06-28T17:16Z.

Humor lens:
- **Violation:** 25 consecutive days above the 44-year archive ceiling. Real signal with measurable
  magnitude (20.961°C vs 20.896°C prior record).
- **Benign?** Yes — factual register, no panic.
- **Setup→Punchline?** Sentence 1: establishes the 25-day streak above the archive ceiling.
  Sentence 2: prior record + current reading (comparison data for sentence 3). Sentence 3:
  "A record set two years ago is already the floor of a new streak." — the punchline.
- **Named mechanic?** Status inversion: the prior record (the ceiling, the highest value in the
  44-year archive) is reframed as the floor (the minimum of the current streak). "Floor" does
  the work — the 2024 record has been demoted from extraordinary to ordinary. This is the
  HUMOR_RESEARCH §2.1 misdirection pattern: setup frames the 2024 record as an achievement;
  punchline reframes it as a baseline.
- **Wodehouse rule?** Clean. Sentence 3 is declarative and economical — no approximation,
  no restate-padding. "Two years ago" adds precision without adding words.

The punchline is in the corpus's A-grade family: "A record set two years ago is already the
floor of a new streak" joins "persistence is what kills" (Madagascar) and "nowhere to drain"
(Costa Rica Pacific) as a short, declarative inversion that stops cold. Three-sentence structure
earns its length because each sentence loads the next. "Today's reading" in sentence 2 is
approaching 48h staleness; publish soon or update the NOAA OISST figure.

#### [9] Prudhoe Bay, Alaska — all_time_high — **A-**

> *Prudhoe Bay, Alaska hit 101°F (38.3°C) on June 27 — hottest daily maximum in 24 years of
> records, 12°F above the 2024 mark. At 70°N on the Arctic Ocean, the tundra offers no shade
> and no sea breeze; there is nothing to blunt the heat.*

**Score:** 92. Created 2026-06-30T03:47Z.

First all_time_high in the two-bot corpus (all-time records were graded in the v2 era, Apr 24–29;
this is the first under Sonnet 4.6 two-bot).

Humor lens:
- **Violation:** 101°F (38.3°C) at 70°N latitude on the Arctic Ocean coast. 24-year record.
  12°F above the 2024 mark. Score 92.
- **Benign?** Yes — calm, factual.
- **Setup→Punchline?** Setup: 101°F, Prudhoe Bay, 24-year record, 12°F above 2024.
  System clause: "At 70°N on the Arctic Ocean, the tundra offers no shade and no sea breeze"
  — names both cooling mechanisms that are absent. Close: "there is nothing to blunt the heat"
  — consequence of both absences stated declaratively.
- **Named mechanic?** Ecosystem specificity + named absences. "No shade and no sea breeze" is
  specific: the two physical relief mechanisms that normally moderate extreme heat are both absent
  at the Arctic tundra coast. "Nothing to blunt the heat" is the declarative consequence.
- **Wodehouse rule?** Clean. "12°F above the 2024 mark" is specific without restate-math (the
  2024 value isn't given, so the margin is informative rather than derivable). "Nothing to blunt
  the heat" is direct — not a poetry attempt, not a vague adverb.

Grades A- because the signal (score 92, 101°F at 70°N) carries the grade even with a slightly
soft close. The gap from A-: "nothing to blunt" states absence, not consequence. The A-grade
version names what happens when there's nothing to blunt it: "there is nothing to blunt the heat,
and nothing to drain it." Or: "nothing moderates it; nothing ends it until the wind shifts."
As written, the reader infers the consequence rather than receiving it.

### B-grade drafts

#### [1] Mediterranean Sea — regional_sst_anomaly — **B+ (STALE: "today" baked, ~59h old)**

> *The Mediterranean Sea is running 3.54°C above its seasonal normal today — just past the 3.5°C
> tier threshold in the NOAA Coral Reef Watch basin average. The Mediterranean is a semi-enclosed
> sea with limited deep-water exchange; heat absorbed at the surface has nowhere fast to go.*

**Score:** 82. Created 2026-06-28T04:01Z. **Stale at grading (~59h, "today" language).
Excluded from A-rate denominator.**

First `regional_sst_anomaly` in corpus. Voice quality assessed independently of staleness:

Humor lens:
- **Violation:** 3.54°C above seasonal normal, past the 3.5°C tier threshold. Real signal.
- **Named mechanic?** Ecosystem specificity (semi-enclosed sea, limited deep-water exchange) +
  consequence. "Heat absorbed at the surface has nowhere fast to go" directly echoes the
  Costa Rica Pacific A- closer ("heat that builds has nowhere to drain").
- **Wodehouse rule?** Nearly clean. "nowhere fast to go" — the adverb "fast" is the soft point.
  "Nowhere to drain" (Costa Rica A-) is more physically precise — "drain" is a specific verb;
  "nowhere fast to go" is idiomatic ("going nowhere fast") and slightly blunts the physical
  image. Remove "fast" and it matches A- territory on voice alone.

B+ for voice quality: structure is right (ecosystem specificity + declarative consequence close),
close is one word from A-. **STALE: operator should reject via dashboard.** First
`regional_sst_anomaly` — if the anomaly persists, refile with past-tense or
threshold framing and remove "today."

#### [3] France — regional_anomaly (reganom) — **B+**

> *Across 6 sampled cities in France, temperatures ran 11.53°C (20.8°F) above the 1991–2020
> daily normal for 8 straight days through June 27 — 2.8 standard deviations out. At that
> margin, even brief nighttime relief disappears; the heat debt compounds hour by hour.*

**Score:** 88. Created 2026-06-28T19:48Z.

First `regional_anomaly` (reganom) in corpus. BRIEFING notes this draft is in the `manual_only`
queue; the reganom writer-prompt voice upgrade is P1 for the operator.

Humor lens:
- **Violation:** 11.53°C above normal, 2.8σ, 8 days consecutive through June 27. Score 88.
  Strong signal.
- **Benign?** Yes — calm, factual.
- **Setup→Punchline?** Setup: 11.53°C, 2.8σ, 8 days. System clause: "At that margin, even
  brief nighttime relief disappears." Close: "the heat debt compounds hour by hour."
- **Named mechanic?** Ecosystem specificity via named absence (nighttime relief, the body's
  recovery mechanism, disappears at this margin). "Heat debt compounds hour by hour" applies
  a financial metaphor to thermal load — "compounds" implies exponential accumulation, "hour
  by hour" adds cadenced rhythm.
- **Wodehouse rule?** Borderline. "compounds hour by hour" — "hour by hour" is rhythm-padding
  redundant to "compounds" (compounding implies duration). The A-grade version is starker:
  "At that margin, nighttime no longer cools. The body has no recovery window." Declarative,
  consequence-named, no cadenced metaphor.

B+ because the signal (score 88, 2.8σ) is strong and the system clause ("even brief nighttime
relief disappears") is specific and earns its place. The close is the B+/A- boundary: slightly
literary where a starker declarative would grade A-. This is the operator's reganom voice-upgrade
target — direction is right, close needs tightening toward consequence.

#### [5] Astana, Kazakhstan — precipitation_extreme — **B+**

> *Astana, Kazakhstan recorded 308.1 mm of rainfall in 7 days — 8.1 mm above the previous 7-day
> record. The same week, Aktobe logged 301.5 mm. Astana sits on the dry Kazakh steppe, where
> annual precipitation rarely exceeds 300 mm total.*

**Score:** 75. Created 2026-06-29T16:03Z.

Humor lens:
- **Violation:** 308.1 mm in 7 days on a steppe where annual precipitation rarely exceeds
  300 mm. One week's rain exceeded the full-year average — that's the actual violation.
- **Named mechanic?** Ecosystem specificity deployed as implicit ratio: 7-day total > full-year
  average. The reader compares 308.1 mm (7 days) to "rarely exceeds 300 mm" (year) and supplies
  the ratio. The punchline is in sentence 3, not sentence 2.
- **Wodehouse rule?** "8.1 mm above the previous 7-day record" — mild restate-math (pattern
  recurring across all precip drafts). The Aktobe sentence ("The same week, Aktobe logged 301.5
  mm") adds regional breadth but delays the punchline by one sentence.

B+ because the annual-precipitation punchline is genuinely strong — the most surprising number
in the batch lands as the final fact. The Aktobe sentence is the one expendable element.
Without it: "Astana, Kazakhstan recorded 308.1 mm of rainfall in 7 days. Astana sits on the
dry Kazakh steppe, where annual precipitation rarely exceeds 300 mm total." Period-and-restate
variant; the annual figure as the kicker is A- territory.

#### [10] Antwerpen, Belgium — precipitation_extreme — **B+**

> *Antwerpen, Belgium logged 358.8 mm of rain in 7 days — 58.8 mm above the previous 7-day
> record of 300.0 mm. The city sits where the Scheldt estuary meets the North Sea's weather
> track; slow-moving Atlantic systems have little topographic barrier to stall and unload against.*

**Score:** 81. Created 2026-06-30T03:50Z.

Humor lens:
- **Violation:** 358.8 mm in 7 days, 19.6% above the prior record of 300.0 mm. Substantial margin.
- **Named mechanic?** Ecosystem specificity (Scheldt estuary, North Sea weather track, low
  relief). Close explains why Antwerpen accumulates extreme 7-day totals.
- **Wodehouse rule?** "58.8 mm above the previous 7-day record of 300.0 mm" — restate-math:
  358.8 − 300.0 = 58.8; both values are given; the margin is arithmetic. "Slow-moving Atlantic
  systems have little topographic barrier to stall and unload against" — the preposition-ending
  is slightly awkward; the close is explanatory rather than consequential.

B+ for signal strength (19.6% margin) and mechanism specificity. Close is right in type but
more expository than Amsterdam's simpler "nowhere for the water to go." Restate-math is
the main Wodehouse concern — same pattern as Amsterdam and Barrow (Jun 7).

#### [4] Amsterdam, Netherlands — precipitation_extreme — **B**

> *Amsterdam recorded 314.1 mm of rain in seven days through June 27 — 14.1 mm above the
> previous seven-day record of 300.0 mm. The city sits at sea level in the Rhine-Meuse delta;
> when Atlantic systems stall over the Low Countries, there is nowhere for the water to go.*

**Score:** 76. Created 2026-06-29T12:43Z.

Humor lens:
- **Violation:** 314.1 mm in 7 days, 4.7% above the prior record of 300.0 mm. Modest margin.
- **Named mechanic?** Ecosystem specificity (sea level, Rhine-Meuse delta). "There is nowhere
  for the water to go" is in the declarative family of corpus A-grade closers.
- **Wodehouse rule?** "14.1 mm above the previous seven-day record of 300.0 mm" — restate-math:
  same pattern. Close "there is nowhere for the water to go" is cleanly declarative but slightly
  generic vs. "has nowhere to drain" (Costa Rica Pacific) — "drain" is more physically precise
  than "go."

B rather than B+ because the signal margin is modest (4.7%, score 76) and the restate-math is
the same violation as Antwerpen and Barrow (Jun 7). The close is right in direction; the signal
doesn't carry past B.

### C-grade drafts

#### [8] Rocky Mountains, Colorado — fire — **B-**

> *595.3 MW of radiative heat in the Rocky Mountains, Colorado — very-high-intensity fire,
> satellite-confirmed at 95% confidence. The southern Rockies shed winter snowpack early in
> drought years; exposed, dry slopes ignite fast once summer heating sets in.*

**Score:** 70. Created 2026-06-29T21:37Z.

Humor lens:
- **Violation:** 595.3 MW — very-high-intensity tier. Score 70 at threshold. Strong signal.
- **Setup→Punchline?** Leads with number (P6 fix maintained — not "A fire in [location] is
  radiating X MW"). Second sentence: snowpack mechanism + timing close.
- **Named mechanic?** Timing element embedded in mechanism close: "exposed, dry slopes ignite
  fast once summer heating sets in." Compare Siberia B+ (May 19): "May fires here ignite before
  the understory has greened enough to resist" — that timing surprise named the specific
  biological resistance mechanism not yet activated. Here "once summer heating sets in" is June:
  summer heating in late June is expected, not incongruous.
- **Wodehouse rule?** "ignite fast" — same weak adverb pattern as "totals compound fast" in
  Stahl Peak B-. "Early snowpack shed in drought years" is specific and causal; "once summer
  heating sets in" is the muted close.

B- because the timing close lacks the Siberia draft's incongruity. "Once summer heating sets
in" states a present condition rather than a gap (vegetation not yet resistant; monsoon not
yet arrived). P6 fix is maintained; the opener structure is correct. Failure mode is the
close's missing edge, not the category template.

#### [6] Phalodi, India — dust_event — **C+**

> *Phalodi, India: model-estimated dust daily maximum of 956 μg/m³ on June 29 — aerosol optical
> depth at 0.86. Phalodi sits at the edge of the Thar Desert; summer heat-low pressure over the
> subcontinent pulls dry northwestern air across exposed dunes before the monsoon arrives.*

**Score:** 71. Created 2026-06-29T21:33Z.

First `dust_event` in corpus. Signal level: 956 μg/m³, AOD 0.86, score 71 (low end).

Humor lens:
- **Violation:** 956 μg/m³ dust daily maximum. No corpus baseline for this category. Score 71
  suggests moderate threshold exceedance.
- **Named mechanic?** Ecosystem specificity (Thar Desert, heat-low pressure, exposed dunes,
  monsoon timing). P5 failure mode: all mechanics named are physical explanations; none deployed
  as a punchline.
- **Wodehouse rule?** The mechanism sentence is explanatory throughout. "Before the monsoon
  arrives" is the closest thing to a punch but lands as timing context (the monsoon will end
  this), not a consequence (what the concentration means right now).

C+ — first dust_event in corpus. Ecosystem specificity earns partial credit. Close needs a
named consequence: visibility reduction, health threshold crossed, respirable particle count —
something that states what 956 μg/m³ means for people in Phalodi, not how the dust got there.

#### [7] Taiz, Yemen — dust_event — **C+**

> *Taiz, Yemen: model-estimated dust daily maximum of 1,302 μg/m³ on June 29 — aerosol optical
> depth at 0.71. Yemen sits at the southern end of the Red Sea corridor, where summer monsoon
> winds lift fine sediment off the Tihama coastal plain before topography stalls it inland.*

**Score:** 71. Created 2026-06-29T21:36Z.

Same grade as Phalodi (C+). Score 71, dust_event debut.

Humor lens:
- **Violation:** 1,302 μg/m³ — higher than Phalodi. AOD 0.71.
- **Named mechanic?** More layered geographic mechanism than Phalodi: monsoon winds lift sediment
  off the Tihama plain → topography stalls it inland. Two-step mechanism (lift → stall) is more
  interesting than Phalodi's single-step close. "Before topography stalls it inland" is specific
  geography — the barrier ridgeline forcing the sediment plume down.
- **Wodehouse rule?** Complex sentence with no declarative close. "Stalls it inland" is physical
  but abstract — the nameless topography is the agent. 1,302 μg/m³ is higher than Phalodi's;
  the mechanism is more geographically layered; both deficiencies are parallel: physical
  explanation without naming the consequence.

C+ on parity with Phalodi. The lift-stall two-step is the more sophisticated of the two dust
drafts, but neither closes with a consequence. The category needs: "visibility drops below
[threshold] m" or "at [N] μg/m³, the WHO hourly guideline is exceeded by [X]×" or similar —
something that tells the reader what the number means at ground level, not just how it got
there.

### Patterns named in this batch

1. **Four new signal types in one cycle.** `regional_sst_anomaly` (Mediterranean), `marine_heatwave`
   (GMST), `regional_anomaly` / reganom (France), `dust_event` (Phalodi, Taiz). Marine_heatwave
   produced the cycle's cleanest punchline; regional_anomaly produced the highest-score draft (88);
   dust_event debuted at C+ on both drafts. First all_time_high in the two-bot corpus (Prudhoe Bay,
   score 92).

2. **Restate-math recurring across precipitation_extreme.** Amsterdam [4], Astana [5], Antwerpen [10]
   — all three 7-day precipitation drafts — state the margin above the prior record ("X mm above the
   previous record of Y mm") even though both raw values are given and the margin is arithmetic. Same
   pattern flagged in the Jun 7 Barrow B+ note ("63.8 mm above the previous 3-day record of 150.0 mm").
   Four consecutive precipitation_extreme drafts with the same Wodehouse violation. Fix: "state the two
   values plainly and stop: '[new value] in [N] days. The previous record was [prior value].' Do NOT
   add the arithmetic margin."

3. **Dust_event: ecosystem specificity without consequence.** Both dust drafts use mechanism sentences
   that explain the physical cause (pressure systems, topography, monsoon timing) but close on a condition
   rather than a consequence. "Before the monsoon arrives" and "before topography stalls it inland" are
   conditions — the category needs a closer that names what the concentration means at ground level
   (visibility, health threshold, respiratory impact).

4. **P5 confirmed in new categories.** Dust_event (both drafts) and fire (Colorado) — three drafts —
   use expository mechanism sentences without named humor mechanics. GMST [2] and Prudhoe Bay [9]
   deployed mechanics (status inversion, named absences) without explicit prompting. The writer prompt's
   mechanic guidance works for some categories and not for others. Dust_event and the general fire
   template are the current gap categories.

5. **GMST marine_heatwave: status inversion is the mechanic.** "A record set two years ago is already
   the floor of a new streak" — the prior record (ceiling) is reframed as the current baseline (floor).
   HUMOR_RESEARCH §2.1 misdirection pattern. The 2024 record is well-known context; the reframe is
   immediately available to a climate-aware reader without explanation. Clean execution.

6. **Reganom first draft lands B+.** France (score 88, 2.8σ, 8 days) earns B+ — reasonable baseline
   for a first reganom draft. BRIEFING identifies voice upgrade as P1 for the operator. Gap: "the heat
   debt compounds hour by hour" → needs a named consequence ("no nighttime recovery window," cumulative
   deficit stated flatly, or: "At 2.8 standard deviations. Even the nights offer no relief.").

7. **Mediterranean regional_sst_anomaly: staleness from "today."** Draft [1] is the 13th consecutive
   staleness skip (gh CLI absent). B+ voice quality; "today" is the only blocker. Operator: reject and
   refile without "today" if the anomaly persists at the current tier.

8. **Prudhoe Bay first all_time_high in two-bot corpus.** Score 92, 101°F at 70°N. Writer deployed
   ecosystem specificity (no shade, no sea breeze) with a declarative close. The all_time_high category
   should produce the clearest punchlines; "nothing to blunt" states absence rather than consequence.
   Next all_time_high: the consequence should be named explicitly.

### Followups

1. **Reganom voice upgrade (BRIEFING P1 for operator):** France draft [3] close — "the heat debt
   compounds hour by hour" → replace with consequence: "At this margin, the body cannot recover
   overnight. Eight days of no relief." Or period-and-restate on the σ reading: "2.8 standard
   deviations. No summer spell in the NOAA archive reached 8 days at this margin." The direction:
   declarative, consequence-named, no cadenced metaphor.

2. **Restate-math in precipitation_extreme (→ new P_precipitation_restate proposal):** 3/3 drafts
   in this cycle + Barrow Jun 7 = 4 consecutive precipitation_extreme drafts with the inline margin
   statement. Add to writer_prompt.py precipitation section: prefer period-and-restate on the two
   raw values; do not state the arithmetic margin when both values are present.

3. **Dust_event: add consequence guidance to writer_prompt.py.** First appearance of category.
   Both drafts earn C+ because mechanism explains causation without naming consequence. Add: "For
   dust_event, the close should state what the concentration means at ground level — visibility
   threshold, WHO guideline exceedance, health threshold — not only how the dust arrived."

4. **Mediterranean SST [1]: STALE.** Operator should reject. First `regional_sst_anomaly` in corpus.
   Good B+ voice quality once "today" is removed; refile with past-tense or ongoing-anomaly framing.

5. **GMST marine_heatwave [2]: approaching 48h.** "Today's reading is 20.961°C" — publish promptly
   or update with current NOAA OISST value before the draft crosses 48h.

6. **Prudhoe Bay all_time_high [9]: publish-ready.** A-, score 92, June 27 observation date
   (past-tense, not "today"). Clean for posting.

### Numbers

- Pending drafts in queue: 10 (10 fresh; 0 carry-overs from prior cycles)
- Fresh drafts graded: 9 (1 stale excluded: Mediterranean regional_sst_anomaly — "today" baked, ~59h)
- A-rate: 22% (2/9)
- Grade distribution: 2 A- / 3 B+ / 1 B / 1 B- / 2 C+ / 0 D-F
- New signal types in corpus: regional_sst_anomaly (1), marine_heatwave (1), regional_anomaly (1),
  dust_event (2); first all_time_high in two-bot corpus (Prudhoe Bay, score 92)
- Active proposals: P5 confirmed (dust_event + fire categories, 5th cycle); P7/P8 not observed
  (no coral/snow); P_new archived (3+ consecutive fresh-draft cycles without observation);
  new P_precipitation_restate proposed
- Staleness bulk-reject: 1 candidate (Mediterranean "today"); gh CLI absent (13th consecutive
  skip, May 13 → Jun 30); operator must reject via dashboard
- Queue gap since Jun 8 carry-over: 22 days; 10 fresh drafts is the largest single-cycle
  fresh batch since May 19 (14 drafts)

---

## 2026-06-08 — Daily corpus grading (0 fresh drafts; 1 carry-over, previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 1 pending draft
— carry-over from Jun 7 (Barrow Alaska precipitation_extreme, grade on record: B+). No
new drafts since 2026-06-07T04:07:40Z. Not re-grading; grade stands from Jun 7 entry.

**Staleness review as of 2026-06-08 ~15:00 UTC:** Draft created 2026-06-07T04:07:40Z,
~35h old. Past-tense framing ("received", "sits on"), no "today/tonight/forecast" language.
Under 48h threshold and no real-time-baked content — not a staleness candidate.
Bulk-reject: 0 candidates. `gh` CLI absent — **12th consecutive skip** (May 13 → Jun 8).

**A-rate:** — (no fresh drafts). Most recent graded cycle: **0%** (0/1, 2026-06-07).

### Carry-over inventory (not re-graded; grade on record)

| # | Draft | Type | Created | Grade |
|---|---|---|---|---|
| [1] | Barrow, Alaska — 213.8 mm / 3-day precipitation record | precipitation_extreme | Jun 7T04:07Z | B+ |

### Patterns / operational notes

1. **No fresh drafts.** 1st carry-over-only cycle since Jun 7's fresh-draft cycle. Queue
   static since Jun 7T04:07Z (~35h). Normal gap between cron-cycle signal detections.

2. **No active proposal evidence updates.** No fresh drafts = no failure-mode observations.
   P5/P7/P8/P_new all at last-known counts.

### Numbers

- Pending drafts in queue: 1 (0 fresh; 1 carry-over from Jun 7)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 0% on 2026-06-07)
- Active proposals: no evidence updates this cycle
- Staleness bulk-reject: 0 candidates; `gh` CLI absent (12th consecutive skip)

---

## 2026-06-07 — Daily corpus grading (1 fresh draft)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 1 pending draft
— 1 fresh draft not previously graded. This is the **first fresh draft since 2026-05-19**
(19 days, ~114 cron cycles). Background: the routine was DOWN 2026-05-26 → 2026-06-07 (CCR
token failure, 12 days); the 13 carry-overs from May 13–18 were auto-rejected by the 7-day
TTL sweep (0.9.6.0) during June 1–6. Bot re-enabled 2026-06-01. The 0.9.15.0 release
(gpm single-request daily-grid fetch via S3, PR #185, 2026-06-06) appears to have unlocked
the precipitation_extreme signal type: the one pending draft (Barrow, Alaska
precipitation_extreme, created 2026-06-07T04:07:40Z) is the first of this type in the
corpus.

**Staleness review as of 2026-06-07 ~15:00 UTC:** 1 pending draft, created
2026-06-07T04:07:40Z (< 12 hours old). Text uses past-tense framing ("received", "sits on")
— no "today/tonight/forecast" language. Not stale by policy.

Bulk-reject: no qualifying candidates. `gh` CLI absent — **11th consecutive skip** (May 13
→ June 7). No candidates in any case.

**Grade distribution (1 fresh draft):** 0 A / 1 B+ / 0 B / 0 C / 0 D-F.
**A-rate: 0% (0/1).** Gap from resumption bar: 50 pp (n=1; not statistically meaningful).

**Headline finding:** First precipitation_extreme in the corpus. Barrow, Alaska earns B+
on permafrost drainage ecosystem specificity. Signal solid (score 81, 42.5% above prior
record). Second sentence earns its place causally. "Sheets across the surface instead" is
evocative but relies on implied contrast rather than a declarative close — the gap to A-.
Minor restate-math in sentence one.

### B-grade drafts

#### [1] Barrow, Alaska — precipitation_extreme — 213.8 mm / 3 days — **B+**

> *Barrow, Alaska received 213.8 mm of rain in 3 days — 63.8 mm above the previous 3-day
> record of 150.0 mm. Barrow sits on the Arctic coast, where permafrost limits drainage;
> rain that would soak into other soils here sheets across the surface instead.*

**Score:** 81. Created 2026-06-07T04:07:40Z.

Humor lens:
- **Violation:** 213.8 mm in 3 days, 63.8 mm (42.5%) above the prior record of 150.0 mm.
  Real signal. Meaningful margin.
- **Benign?** Yes — calm, factual register. No panic.
- **Setup→Punchline?** Setup: 213.8 mm, margin above record. Second sentence: permafrost
  drainage mechanism → "sheets across the surface instead." The second sentence is causal
  (explains the physical consequence unique to Barrow), not expository. "Instead" creates
  an implicit contrast between Barrow's behavior and normal soil absorption.
- **Named mechanic?** Ecosystem specificity (permafrost limits drainage, rain sheets
  across surface). Load-bearing: explains why Barrow is uniquely affected by this signal,
  not just where it sits. Closest corpus cousins: Bethel Maine bowl-topography (May 19 B-)
  and Austral Islands SPCZ expansion (May 19 B+).
- **Wodehouse rule?** Nearly clean. "63.8 mm above the previous 3-day record of 150.0 mm"
  is mild restate-math — the margin is derivable from the two values already stated
  (213.8 − 150.0 = 63.8). Not a Wodehouse violation (doesn't dilute the punchline) but is
  unnecessary precision. "Sheets across the surface instead" — direct and physical; not a
  poetry attempt.

Not A- because "sheets across the surface instead" relies on the reader supplying the
implied consequence: normal soil absorbs; permafrost doesn't; therefore runoff. The corpus
A-grade closers state the consequence flatly ("kills", "nowhere to drain", "It is April.")
rather than implying it. The implied form grades B+; the declarative form grades A-.

Restate-math fix for this category: prefer ratio form ("42% above the prior record") or
let the two values speak alone: "213.8 mm in 3 days. The prior record was 150.0 mm." The
period-and-restate on two values is cleaner than stacked margin + reference in one em-dash
clause.

New signal type. First precipitation_extreme in corpus. Solid B+ baseline for the category.

### Patterns named in this batch

1. **Ecosystem specificity as precipitation_extreme mechanic.** Permafrost drainage earns
   its place causally — it explains the physical mechanism that makes the record
   consequential in Barrow specifically. The close ("sheets across the surface instead") is
   physical and specific but implies the contrast rather than declaring it. The A-grade
   version names the consequence directly. The B+ form is the predictable gap: the mechanic
   is right; the landing is soft.

2. **Implicit vs. declarative close.** "Instead" at sentence end creates contrast without
   stating it. The reader supplies the comparison (normal soil absorbs; permafrost doesn't).
   Softer than "kills" (Madagascar coral) because "kills" is the consequence stated flatly;
   "instead" deflects to the reader to infer the consequence. Pattern: whenever the writer
   can name the consequence directly in ≤5 words, do it. When it requires a dependent clause
   to set up, the implied form is better than the over-explained form, but still B+.

3. **Restate-math: minor recurring violation.** "63.8 mm above the previous 3-day record
   of 150.0 mm" restates the derivable margin. The reader has both values; the 63.8 is
   arithmetic. Fix for future precipitation_extreme drafts: ratio form ("42% above") or
   plain period-and-restate ("213.8 mm in 3 days. The prior record was 150.0 mm.").

4. **First precipitation_extreme in corpus; gpm S3 migration (0.9.15.0) likely enabled
   it.** Barrow's precipitation signal is the first evidence the S3 daily-grid path
   (PR #185) is producing qualifying signals. Watch for whether precipitation_extreme
   becomes a recurring category.

5. **P5 not observed (positive).** Ecosystem specificity — one of P5's named mechanics —
   appeared without being explicitly named in the prompt. The richer palette (comic triple,
   idiom-flip, understatement closer) was not deployed but the draft earns B+ without them.
   P5's core claim (naming the full palette increases variety) is untested by one draft;
   the mechanic appeared naturally. The gap to A- is the close quality, not palette breadth.

6. **TTL sweep operational note (preserved from prior run).** Three A-/B+ coral drafts
   (Madagascar A-, Galapagos A-, Costa Rica Pacific A-) were auto-rejected by the 7-day
   TTL during June 1–6. DHW signals accumulate on multi-week timescales — the 7-day default
   may be short for this category. Operator calibration question: does
   `THEHEAT_PENDING_TTL_DAYS` warrant a per-type override for coral_bleaching?

### Followups

1. For precipitation_extreme: the restate-math pattern ("X above the previous record of
   Y mm") is likely to recur if the writer bundle carries both margin and reference value.
   Add to corpus notes: prefer ratio form ("42% above") or period-and-restate on the two
   raw values.

2. First precipitation_extreme in corpus. Permafrost drainage is specific to Arctic
   stations. Watch whether future precipitation drafts at lower latitudes default to
   different ecosystem mechanisms or fall back to generic topographic description.

3. TTL calibration question: three A-/B+ coral drafts auto-rejected at 7 days. Operator
   should consider whether the `THEHEAT_PENDING_TTL_DAYS` default of 7 is too short for
   multi-week DHW accumulation signals. Not a voice proposal — infrastructure calibration.

### Numbers

- Pending drafts in queue: 1 (1 fresh; 0 carry-overs)
- Fresh drafts graded: 1 (precipitation_extreme)
- A-rate: 0% (0/1); n=1 — not statistically meaningful
- Grade distribution: 0 A / 1 B+ / 0 B / 0 C / 0 D-F
- New signal type in corpus: precipitation_extreme (Barrow, Alaska)
- Active proposals: P5 not observed (ecosystem specificity deployed correctly); P7/P8/P_new
  — no evidence (no coral/snow/cold-record drafts this cycle)
- Staleness bulk-reject: no qualifying candidates; `gh` CLI absent (11th consecutive skip,
  May 13 → Jun 7)
- First fresh draft since: 2026-05-19 (19 days, ~114 cron cycles)
- Routine gap: closed (2026-05-26 → 2026-06-07, 12 days)

---

## 2026-05-26 — Daily corpus grading (0 fresh drafts; 13 carry-overs, all previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 13 pending
drafts — all carry-overs from graded cycles 2026-05-13 through 2026-05-18. No new drafts
since 2026-05-18T15:52Z (Stahl Peak snow_extreme). Today is the **6th consecutive
no-fresh-draft graded cycle** (May 20, 22, 23, 24, 25, 26).

**Why no fresh drafts:** Queue static for 8 days (~48 cron cycles at 6/day). Candidate
bottlenecks in priority order: (1) evidence contract gate (`stage="evidence_contract"`,
live since 0.9.0.0 / merged ~May 22) — operator should check kill counts in suppression
ledger for May 22–26; (2) score-gate suppression (threshold varies 72–82 by type);
(3) triage-cap spill (`triage_cap` kill_stage); (4) genuine signal drought. The initial
stall started May 18, 4 days before evidence contract went live — so the gate is not the
sole cause, but may now be compounding. If `evidence_contract` kill counts are negligible,
operator should check `source_health` to determine whether any source is generating
qualifying signals at all.

**Staleness review as of 2026-05-26 ~15:00 UTC:**

No remaining drafts contain "today/tonight/forecast" language — no new staleness-policy
triggers since May 25. Coral drafts ([3]–[11], created May 15–18) are now 8–11 days old.
NOAA CRW DHW accumulation values are updated daily; the cited °C-week figures may no
longer reflect current reef thermal stress. Operator must verify against current NOAA CRW
readings before publishing any coral draft. Snow drafts ([12]–[13]) are 8 days old;
text uses past-tense historical record framing with no date-baked language — within policy,
but freshness check recommended before publication.

Bulk-reject: no qualifying candidates by policy. `gh` CLI absent — **10th consecutive
skip** (May 13 → May 26).

**A-rate:** — (no fresh drafts). Most recent graded cycle: **21%** (3/14, 2026-05-19).

### Carry-over inventory (not re-graded; grades on record)

| # | Draft | Type | Created | Grade | Staleness |
|---|---|---|---|---|---|
| [1] | Chuuk FSM — 34.4°C (94°F) | monthly_high | May 13T10:32Z | B | Historical obs date (May 9) |
| [2] | Bethel, Maine — 28°F | monthly_low | May 13T21:29Z | B- | Historical obs date (May 9) |
| [3] | Madagascar coral — 10.2°C-weeks | coral_bleaching | May 15T03:01Z | A- | 11 days; DHW values may be stale |
| [4] | Fiji coral — 10.1°C-weeks | coral_bleaching | May 15T03:02Z | B+ | 11 days; DHW values may be stale |
| [5] | Nauru coral — 8.2°C-weeks | coral_bleaching | May 15T03:04Z | B+ | 11 days; DHW values may be stale |
| [6] | Great Nicobar — 7.2°C-weeks | coral_bleaching | May 15T03:47Z | C+ | 11 days; DHW values may be stale |
| [7] | Chagos — 7.2°C-weeks | coral_bleaching | May 15T03:48Z | C+ | 11 days; DHW values may be stale |
| [8] | Southern Borneo — 4.4°C-weeks | coral_bleaching | May 15T03:55Z | C | 11 days; DHW values may be stale |
| [9] | Galapagos coral — 24.5°C-weeks | coral_bleaching | May 15T05:16Z | A- | 11 days; DHW values may be stale |
| [10] | Austral Islands coral — 8.6°C-weeks | coral_bleaching | May 15T05:20Z | B+ | 11 days; DHW values may be stale |
| [11] | Costa Rica Pacific coral — 12.0°C-weeks | coral_bleaching | May 18T01:30Z | A- | 8 days; DHW values may be stale |
| [12] | Mf Nooksack — 109.2 mm SWE | snow_extreme | May 18T03:27Z | C | 8 days; past-tense record framing |
| [13] | Stahl Peak — 251.5 mm SWE | snow_extreme | May 18T15:52Z | B- | 8 days; past-tense record framing |

### Patterns / operational notes

1. **6th consecutive no-draft cycle.** Queue static since May 18T15:52Z (~48 cron cycles
   without a new pending draft). Sequence: May 20, 22, 23, 24, 25, 26. Prior record for
   consecutive no-draft cycles was 0 (this run is the longest stall in the corpus history).
   Operator action needed: inspect suppression ledger for `evidence_contract` kill counts
   post-May 22; check `source_health` for active source signal counts.

2. **Coral draft freshness urgency rising.** The 9 coral drafts are now 8–11 days old. NOAA
   CRW DHW is updated daily. The Galapagos draft (A-, 24.5°C-weeks) could have shifted
   significantly — current NOAA CRW May 26 values may show higher or lower accumulation.
   Operator should not publish without re-verifying. Stale-value publication would undermine
   the bot's credibility even on A-quality framing.

3. **No active proposal evidence updates.** Without fresh drafts, failure modes are
   unobservable. All 4 active proposals (P5 name humor moves, P7 coral opener convergence,
   P8 snow ratio punchline, P_new cold record quality floor) remain at last evidence counts.

### Numbers

- Pending drafts in queue: 13 (all carry-overs from May 13–18)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 21% on 2026-05-19)
- Active proposals: no evidence updates this cycle
- Staleness bulk-reject: no qualifying candidates; `gh` CLI absent (10th consecutive skip,
  May 13 → May 26)
- Queue static since: 2026-05-18T15:52Z (8 days, ~48 cron cycles)

---

## 2026-05-25 — Daily corpus grading (0 fresh drafts; 13 carry-overs, all previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 13 pending
drafts — all carry-overs from graded cycles 2026-05-13 through 2026-05-18. The 5 stale
fire drafts were confirmed removed by operator (per 0.9.1.0 briefing; queue 18 → 13).
Zero new drafts since 2026-05-18T15:52Z (Stahl Peak snow_extreme). Today is the 5th
consecutive no-fresh-draft graded cycle.

**Why no fresh drafts:** Queue static for 7 days (May 18–25). ~42 cron cycles (6/day × 7
days) without a new pending draft. Same candidate causes as May 24 cycle: evidence contract
gate (`stage="evidence_contract"`, new as of 0.9.0.0) is the most likely new bottleneck;
score-gate kills and triage-cap spills are secondary candidates; seasonal quiet is
plausible for a stretch this long. Operator: check `evidence_contract` suppression stage
counts since May 22. If non-trivial (several kills per cron cycle), the contract may be
over-strict on currently-live signal types. Note: queue was already static 4 days before
0.9.0.0 merged, so the gate is not the sole cause.

**Staleness review as of 2026-05-25 ~15:00 UTC:**

No remaining drafts contain "today/tonight/forecast" language — no new staleness-policy
triggers. The 9 coral drafts (created 2026-05-15 to 2026-05-18) are 7–10 days old. DHW
accumulation values are updated daily by NOAA CRW. Operator should verify current DHW
against NOAA CRW before publishing any coral draft — the cited °C-week values are editorial
substance; stale figures are a factual error.

Bulk-reject: no qualifying candidates by policy. `gh` CLI absent — 9th consecutive skip
(May 13 → May 25).

**A-rate:** — (no fresh drafts). Most recent graded cycle: **21%** (3/14, 2026-05-19).

### Carry-over inventory (not re-graded; grades on record)

| # | Draft | Type | Created | Grade | Staleness |
|---|---|---|---|---|---|
| [1] | Chuuk FSM — 34.4°C (94°F) | monthly_high | May 13T10:32Z | B | Historical obs date |
| [2] | Bethel, Maine — 28°F (-2.2°C) | monthly_low | May 13T21:29Z | B- | Historical obs date |
| [3] | Madagascar coral — 10.2°C-weeks | coral_bleaching | May 15T03:01Z | A- | DHW; ~10 days old |
| [4] | Fiji coral — 10.1°C-weeks | coral_bleaching | May 15T03:02Z | B+ | DHW; ~10 days old |
| [5] | Nauru coral — 8.2°C-weeks | coral_bleaching | May 15T03:04Z | B+ | DHW; ~10 days old |
| [6] | Great Nicobar — 7.2°C-weeks | coral_bleaching | May 15T03:47Z | C+ | DHW; ~10 days old |
| [7] | Chagos — 7.2°C-weeks | coral_bleaching | May 15T03:48Z | C+ | DHW; ~10 days old |
| [8] | Southern Borneo — 4.4°C-weeks | coral_bleaching | May 15T03:55Z | C | DHW; ~10 days old |
| [9] | Galapagos — 24.5°C-weeks | coral_bleaching | May 15T05:16Z | A- | DHW; ~10 days old |
| [10] | Austral Islands — 8.6°C-weeks | coral_bleaching | May 15T05:20Z | B+ | DHW; ~10 days old |
| [11] | Costa Rica Pacific — 12.0°C-weeks | coral_bleaching | May 18T01:30Z | A- | DHW; ~7 days old |
| [12] | Mf Nooksack — 109.2 mm SWE | snow_extreme | May 18T03:27Z | C | No real-time language |
| [13] | Stahl Peak — 251.5 mm SWE | snow_extreme | May 18T15:52Z | B- | No real-time language |

### Patterns / operational notes

1. **5th consecutive no-fresh-draft cycle.** Prior runs identified the evidence contract
   gate as the most probable new bottleneck. Still unverified — the operator has not yet
   confirmed whether `evidence_contract` suppression stage kills are non-trivial. This is
   the diagnostic action with highest priority before declaring queue stagnation a data
   problem vs. a filtering problem.

2. **Coral DHW freshness.** The 3 A-grade drafts (Madagascar 10.2, Galapagos 24.5, Costa
   Rica Pacific 12.0°C-weeks) are 7–10 days old. NOAA CRW DHW updates daily; these values
   are up to 10 daily updates stale. Before publishing any coral draft, verify current DHW
   levels. If the values have changed by ≥1°C-week, the draft needs an update.

3. **No new proposals.** No fresh drafts = no observable voice failure modes. Active
   proposals (P5, P7, P8, P_new) unchanged.

### Numbers

- Pending drafts in queue: 13 (all carry-overs; 5 stale fire drafts removed by operator)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent: 21% on 2026-05-19)
- Active proposals: no evidence updates this cycle
- Staleness bulk-reject: 0 qualifying; `gh` CLI absent (9th consecutive skip, May 13→May 25)
- Queue static since: 2026-05-18T15:52Z

---

## 2026-05-24 — Daily corpus grading (0 fresh drafts; 13 carry-overs, all previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 13 pending
drafts — all carry-overs from graded cycles 2026-05-13 through 2026-05-18. Between the
2026-05-22 session and now, the operator rejected the 5 stale fire drafts flagged across
seven consecutive grading cycles (Mali / Campeche / Mongolia "is radiating" + BC
"burning today" + Siberia "detected today"), dropping the queue from 18 → 13. No new
drafts have been added since 2026-05-18T18:06Z (the Siberia fire, now rejected). Six
cron cycles per day × 6 days = ~36 unobserved cron cycles without a new pending draft.

**Why no fresh drafts:** Queue static for 6 days (May 18 → May 24). Four plausible
causes in descending probability: (1) **Evidence contract gate** (PR 0.9.0.0) — the new
`audit_story_bundle` step at the top of `generate_draft` blocks writer invocation when
structurally-required evidence is missing; this was introduced with the 0.9.0.0 release
and is the most likely new bottleneck; check `evidence_contract` suppression ledger
entries for May 18–24. (2) **Score-gate kills** — borderline signals failing category
thresholds; check `source_health` for live detections that die at scoring. (3) **Triage
cap** — PR #134 coral_dhw triage active (global cap 3/cycle); if coral signals dominate,
other categories spill; check `triage_cap` stage in suppression ledger. (4) **Seasonal
quiet** — low global extreme-signal frequency plausible for a 6-day stretch.

**Staleness review:** 13 pending drafts, ages 6–11 days. None contain real-time-baked
language ("today," "tonight," "forecast to hit today"):

| # | Draft | Type | Age | Staleness flag |
|---|---|---|---|---|
| [1] | Chuuk FSM monthly_high | monthly_high | ~11d | "on May 9" — historical obs date, not "today" |
| [2] | Bethel, Maine monthly_low | monthly_low | ~11d | "on May 9" — historical obs date |
| [3]–[10] | Coral bleaching (8 drafts) | coral_bleaching | ~9d | "has accumulated X°C-weeks" — cumulative metric, no today-language |
| [11] | Costa Rica Pacific coral | coral_bleaching | ~6d | same; no today-language |
| [12] | Mf Nooksack snow | snow_extreme | ~6d | "fell over 3 days" — no today-language |
| [13] | Stahl Peak snow | snow_extreme | ~6d | same |

No bulk-reject candidates by policy. Staleness bulk-reject via `gh` remains unavailable
(8th consecutive skip; `gh` CLI absent in managed remote execution environment). Operator
should verify that the 9-day-old coral DHW values (drafts [3]–[10], created 2026-05-15)
still reflect current reef stress before any publish decision, as NOAA CRW DHW
accumulation updates daily.

**A-rate:** — (no fresh drafts). Most recent graded cycle: **21%** (3/14, 2026-05-19).
**Active proposals:** No evidence updates (no fresh drafts to observe failure modes in).

### Operational note

Operator rejection of the 5 stale fire drafts is the most significant queue hygiene
action since the 2026-04-26 bulk-reject. Seven consecutive grading cycles flagged these
drafts; they're gone. The 13-draft carry-over queue that remains is clean by the
staleness policy.

The deeper concern is queue stagnation. If the evidence contract gate is the bottleneck
(the most likely new variable), the operator can check the suppression ledger's
`stage="evidence_contract"` entries for May 18–24. A high count here would confirm the
gate is active and explain why borderline bundles that previously reached pending no
longer do. That would be net-positive for quality but the A-rate signal needs fresh
drafts to measure.

### Numbers

- Pending drafts in queue: 13 (all carry-overs; queue 18 → 13 after operator rejections)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 21% on 2026-05-19)
- Active proposals: no evidence updates this cycle
- Staleness bulk-reject: no qualifying candidates by policy; `gh` CLI absent (8th
  consecutive skip, 2026-05-13 through 2026-05-24)
- Queue static since: 2026-05-18T18:06Z (Siberia fire, now rejected by operator)
- Operator action confirmed: 5 stale fire drafts rejected (queue 18 → 13)

---

## 2026-05-23 — Daily corpus grading (0 fresh drafts; 13 carry-overs, all previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 13 pending
drafts — all carry-overs from prior graded cycles (May 13–18). Operator rejected the 5
stale fire drafts (Mali, Campeche, Mongolia fire + BC fire + Siberia fire) on 2026-05-22
per BRIEFING.md; queue dropped 18 → 13. No new drafts since 2026-05-18T15:52Z (Stahl Peak
snow). Queue static 5 days; 4th consecutive no-fresh-draft grading cycle since May 19.

**Grade distribution (0 fresh drafts):** N/A.
**A-rate: N/A.** Most recent graded cycle: **21%** (3/14, 2026-05-19). Gap from bar:
untracked this cycle (prior: 29 pp).

### Carry-over inventory (not re-graded; grades on record)

| # | Draft | Type | Created | Grade (last session) | Staleness |
|---|---|---|---|---|---|
| [1] | Chuuk monthly_high — 34.4°C | monthly_high | May 13T10:32Z | B | No real-time language; "May 9" observation date |
| [2] | Bethel, Maine monthly_low — 28°F | monthly_low | May 13T21:29Z | B- | No real-time language; "May 9" observation date |
| [3] | Western Madagascar coral — 10.2°C-wks | coral_bleaching | May 15T03:01Z | A- | No "today"; DHW multi-week metric |
| [4] | Fiji coral — 10.1°C-wks | coral_bleaching | May 15T03:02Z | B+ | No "today"; DHW multi-week metric |
| [5] | Nauru coral — 8.2°C-wks | coral_bleaching | May 15T03:04Z | B+ | No "today"; DHW multi-week metric |
| [6] | Great Nicobar coral — 7.2°C-wks | coral_bleaching | May 15T03:47Z | C+ | No "today"; DHW multi-week metric |
| [7] | Chagos coral — 7.2°C-wks | coral_bleaching | May 15T03:48Z | C+ | No "today"; DHW multi-week metric |
| [8] | Southern Borneo coral — 4.4°C-wks | coral_bleaching | May 15T03:55Z | C | No "today"; DHW multi-week metric |
| [9] | Galapagos coral — 24.5°C-wks | coral_bleaching | May 15T05:16Z | A- | No "today"; DHW multi-week metric |
| [10] | Austral Islands coral — 8.6°C-wks | coral_bleaching | May 15T05:20Z | B+ | No "today"; DHW multi-week metric |
| [11] | Costa Rica Pacific coral — 12.0°C-wks | coral_bleaching | May 18T01:30Z | A- | No "today"; DHW multi-week metric |
| [12] | Mf Nooksack snow — 109.2 mm SWE | snow_extreme | May 18T03:27Z | C | No "today"; past-event framing |
| [13] | Stahl Peak snow — 251.5 mm SWE | snow_extreme | May 18T15:52Z | B- | No "today"; past-event framing |

### Staleness review as of 2026-05-23 ~15:00 UTC

**0 new stale draft candidates.** The 5 previously-flagged fire drafts (Mali, Campeche,
Mongolia "is radiating" + BC "burning today" + Siberia "detected... today") were rejected
by the operator on 2026-05-22, confirmed in BRIEFING.md. All 13 remaining drafts: no
"today," "tonight," or forecast-to-hit-today language. DHW coral drafts use multi-week
metrics — no staleness per policy (consistent with all rulings since 2026-05-15). Snow
drafts frame a completed event ("fell over 3 days"). Bulk-reject: not triggered.

Note: the 8 oldest coral drafts (Great Nicobar, Chagos, Southern Borneo, Galapagos,
Austral Islands, Western Madagascar, Fiji, Nauru) are now ~8 days old (created May 15).
DHW accumulation values may no longer reflect current reef stress. Operator should verify
freshness before posting.

Staleness bulk-reject: not triggered. `gh` CLI unavailable in this remote execution
environment (consistent with all cycles since 2026-05-13). No write attempted.

### Numbers

- Pending drafts in queue: 13 (all carry-overs from May 13–18)
- Fresh drafts graded: 0
- A-rate: N/A (no fresh drafts; most recent graded cycle: 21% on 2026-05-19)
- Active proposals: no evidence updates this cycle (no fresh drafts to observe failure modes in)
- Staleness bulk-reject: not triggered (0 new stale candidates; 5 prior stale fire drafts cleared by operator on 2026-05-22)
- Queue static since: 2026-05-18T15:52Z (4th consecutive no-fresh-draft grading cycle)
- Operator note: pipeline telemetry check recommended — `triage_cap` and `evidence_contract` kill counts may explain why no drafts have reached pending since May 18

---

## 2026-05-22 — Daily corpus grading (0 fresh drafts; 18 carry-overs, all previously graded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 18 pending
drafts, all carry-overs from prior graded cycles (May 12–18). Zero drafts added since the
2026-05-19 grading session. No fresh drafts to grade this cycle.

**Why no fresh drafts:** The 18-draft queue has been static for 7 days (May 15–22). Six
cron runs/day × 3 days since May 19 = ~18 unobserved cron cycles without new pending
drafts. Possible causes: (1) seasonal quiet in extreme signals globally; (2) triage stage
(PR #134, coral_dhw migrated) capping new coral drafts while no other categories are
firing at the threshold; (3) pipeline kills (writer/fact-check/critic) preventing drafts
from reaching pending; (4) existing carry-over fire drafts occupying category slots
(unlikely — fire is not on the triage path per the May 19 briefing). Operator should
check run telemetry (`source_health` and suppression ledger's `triage_cap` stage) to
diagnose. If `triage_cap` kill counts are near-zero, the stall is upstream (no qualifying
extreme signals detected), not in the triage layer.

**Staleness review:** As of 2026-05-22 15:00 UTC, 5 drafts contain real-time-baked content
and are >48 hours old:

| Draft ID | Age | Staleness flag |
|---|---|---|
| `draft_20260512_180320_159` | ~10 days | "is radiating" present-tense fire detection |
| `draft_20260512_212510_160` | ~10 days | "is radiating" present-tense fire detection |
| `draft_20260513_103313_162` | ~9 days | "is radiating" present-tense fire detection |
| `draft_20260514_211447_164` | ~8 days | "burning today" — explicit date bake |
| `draft_20260518_180600_112` | ~4 days | "detected in eastern Siberia today" — explicit date bake |

Bulk-reject attempted: `gh` CLI not found in managed remote execution environment — skipped
(consistent with all prior cycles since 2026-05-13; **seventh consecutive failed attempt**).
Operator action required: reject these 5 drafts via dashboard.

**A-rate:** — (no fresh drafts). Most recent graded cycle: **21%** (3/14, 2026-05-19).
**Active proposals:** No evidence gained or lost this cycle (no fresh drafts to observe
failure modes in).

### Patterns / operational notes

1. **Queue stuck since May 15.** No new drafts added in 7 days. The 5 stale fire drafts
   have been flagged across 6 consecutive grading cycles (May 13 through May 22) without
   operator action. Coral DHW drafts (7–14) are now 7 days old — DHW accumulation values
   may no longer reflect current reef stress. Operator should consider batch-rejecting the
   stale fire queue to force fresh signal ingestion on the next cron cycle.

2. **Triage stage telemetry watch.** PR #134 activated triage for coral_dhw; the 2026-05-19
   corpus was the first graded cycle post-activation. If triage is capping new coral drafts
   and no other categories are generating qualifying signals, queue stagnation is expected
   behavior, not a bug. The `triage_cap` kill_stage counter in the suppression ledger is the
   diagnostic. Worth checking against `source_health["coral_dhw"]` counts for this period.

3. **No new proposals.** Queue stagnation is operational/infra — not a voice quality issue.
   No new failure modes observable without fresh drafts to grade.

### Numbers

- Pending drafts in queue: 18 (all carry-overs from May 12–18)
- Fresh drafts graded: 0
- A-rate: — (no fresh drafts; most recent graded cycle: 21% on 2026-05-19)
- Active proposals: no evidence updates this cycle
- Staleness bulk-reject: 5 drafts identified; skipped — gh CLI absent (7th consecutive skip,
  2026-05-13 through 2026-05-22)
- Queue static since: 2026-05-15 (most recent pending draft created: 2026-05-18T18:06Z)

---
## 2026-05-20 — Daily corpus grading (0 fresh drafts; 18 carry-overs from prior cycles)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 18 pending drafts
— all carry-overs from graded cycles spanning 2026-05-12 through 2026-05-18. No draft has
been added to the pending queue since 2026-05-18T18:06Z (Siberia fire). Cron fires 6×/day;
multiple runs between the May 19 session and this run produced 0 new pending drafts. Possible
causes: score-gate kills, writer self-kills, triage-cap spills, or quiet signal window. One
cycle without new drafts is within normal variance — no new proposal warranted on this fact alone.

**Grade distribution (0 fresh drafts):** N/A.
**A-rate: N/A.** Gap from resumption bar: untracked this cycle (prior cycle: 29 pp).

### Carry-over inventory (not re-graded; grades on record)

| # | Draft | Type | Created | Grade (last session) | Staleness |
|---|---|---|---|---|---|
| [1] | Mali fire — 309.6 MW | fire | May 12T18:03Z | C+ | ~192h; "is radiating" |
| [2] | Campeche fire — 364.7 MW | fire | May 12T21:25Z | C | ~192h; "is radiating" |
| [3] | Chuuk monthly_high — 34.4°C | monthly_high | May 13T10:32Z | B | ~174h; no real-time language |
| [4] | Mongolia fire — 307.6 MW | fire | May 13T10:33Z | C | ~174h; "is radiating" |
| [5] | Bethel, Maine monthly_low | monthly_low | May 13T21:29Z | B- | ~162h; "May 9" obs date, not "today" |
| [6] | BC fire — 426.8 MW | fire | May 14T21:14Z | C+ | ~168h; "burning today" — STALE |
| [7] | Madagascar coral — 10.2°C-weeks | coral_bleaching | May 15T03:01Z | A- | ~132h; DHW metric, no "today" |
| [8] | Fiji coral — 10.1°C-weeks | coral_bleaching | May 15T03:02Z | B+ | ~132h |
| [9] | Nauru coral — 8.2°C-weeks | coral_bleaching | May 15T03:04Z | B+ | ~132h |
| [10] | Great Nicobar — 7.2°C-weeks | coral_bleaching | May 15T03:47Z | C+ | ~131h |
| [11] | Chagos — 7.2°C-weeks | coral_bleaching | May 15T03:48Z | C+ | ~131h |
| [12] | Southern Borneo — 4.4°C-weeks | coral_bleaching | May 15T03:55Z | C | ~131h |
| [13] | Galapagos coral — 24.5°C-weeks | coral_bleaching | May 15T05:16Z | A- | ~129h |
| [14] | Austral Islands coral — 8.6°C-weeks | coral_bleaching | May 15T05:20Z | B+ | ~129h |
| [15] | Costa Rica Pacific coral — 12.0°C-weeks | coral_bleaching | May 18T01:30Z | A- | ~61h |
| [16] | Mf Nooksack — 109.2 mm SWE | snow_extreme | May 18T03:27Z | C | ~59h |
| [17] | Stahl Peak — 251.5 mm SWE | snow_extreme | May 18T15:52Z | B- | ~47h |
| [18] | Siberia fire — 601.1 MW | fire | May 18T18:06Z | B+ | ~69h; "today" baked in — STALE |

### Staleness review as of 2026-05-20 ~15:00 UTC

Two drafts newly cross the 48-hour staleness threshold with real-time language:

- **[18] Siberia fire** (`draft_20260518_180600_112`, created May 18T18:06Z, ~69h old):
  "601.1 MW of radiative heat detected in eastern Siberia **today**" — explicit date-baked
  language. First cycle crossing 48h. Should be bulk-rejected.
- **[6] BC fire** (`draft_20260514_211447_164`, created May 14T21:14Z, ~168h old):
  "British Columbia has a 426.8 MW fire **burning today**" — flagged since May 17.
  Continues to need operator rejection.

Three additional fire drafts meet practical staleness criteria:
- **[1] Mali** (`draft_20260512_180320_159`, ~192h): "is radiating" satellite fire signal
  8 days old. Active fire reading is point-in-time; operator reject recommended.
- **[2] Campeche** (`draft_20260512_212510_160`, ~192h): same class. Operator reject.
- **[4] Mongolia** (`draft_20260513_103313_162`, ~174h): same class. Operator reject.

Bulk-reject attempted via `gh api -X PATCH gists/06c02c97ffc0d11458687f1ed998d9e5` —
`gh` CLI not available in managed remote execution environment (persistent across all
2026-05-13 through 2026-05-20 runs). Operator action required: reject drafts [1], [2],
[4], [6], [18] via dashboard.

### No-draft cause analysis

Queue aged from 18 items (May 19) to 18 items (May 20) with no net additions. Key
considerations:
1. **Triage cap active**: PR #134 coral_dhw triage ON; global cap 3 drafts/cycle. If
   signals are appearing but being spilled at the triage stage, the suppression ledger
   will show `kill_stage="triage_cap"` entries. Operator should check dashboard suppressions.
2. **Writer self-kills**: The new quality-floor instincts (cold-record self-kill in P_new,
   seasonal deadpan guidance) may be suppressing borderline drafts that previously reached
   pending. Net-positive if they're suppressing weak signals; net-negative if over-strict.
3. **Score-gate**: Signals below threshold (64–82 by type) never reach the writer.
4. **Quiet climate window**: Low extreme-signal frequency is a legitimate explanation for
   one cycle. Two consecutive no-draft cycles would be worth investigating.

### Numbers

- Fresh drafts graded: 0
- A-rate: N/A
- Carry-overs: 18 (graded May 13–19; grades stand)
- Stale drafts newly flagged: [18] (Siberia fire "today", ~69h old, first crossing 48h)
- Previously flagged still pending: [1] Mali, [2] Campeche, [4] Mongolia (present-tense
  satellite fire, 8 days old), [6] BC fire ("burning today", 7 days old)
- Staleness rejection: skipped — `gh` CLI unavailable; operator must use dashboard

---
## 2026-05-19 — Daily corpus grading (14 fresh drafts; 4 May-13 carry-overs excluded)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 18 pending
drafts total — 4 carry-overs from the 2026-05-13 graded cycle (already scored: 0 A / 1 B
/ 3 C; not re-graded here), 14 fresh drafts not previously graded. Fresh batch: 1
`monthly_low`, 1 `fire` (BC, stale), 9 `coral_bleaching`, 2 `snow_extreme`, 1 `fire`
(Siberia). This is the **first graded cycle with `coral_bleaching` drafts** (post-triage
0.8.0.0 release). Staleness bulk-reject attempted: `gh` CLI not found in cloud env —
skip logged in QUALITY_TREND.md rejection events; operator should manually reject
`draft_20260514_211447_164` (BC fire, "burning today" baked from 2026-05-14).

**Grade distribution (14 fresh drafts):** 3 A- / 4 B+ / 2 B- / 3 C+ / 2 C / 0 D-F.
**A-rate: 21% (3/14).** Gap from resumption bar: 29 pp.

Headline finding: Coral_bleaching is the first new category to produce A- grades in the
corpus. The reliable mechanic: contrast setup ("Corals can survive brief spikes") →
mechanism close ("persistence is what kills"). When executed cleanly (Draft 7) it grades
A-; when diluted into clinical prose ("sustained heat above the tolerance ceiling is what
turns stress into die-off") it degrades to B+. Galapagos upwelling-failure angle and
Costa Rica no-upwelling angle also earn A-. Snow extreme drafts have elite ratio signals
(5×, 2×) that are stated but never landed as punchlines. Siberia fire breaks the P6
template and earns B+. BC fire has "burning today" baked in five days ago — stale.

### A-grade drafts

#### [7] Western Madagascar coral — 10.2°C-weeks — **A-**

> *Western Madagascar's reef system has accumulated 10.2°C-weeks of thermal stress — past
> the 8°C-week threshold where mass bleaching is expected. Corals can survive brief spikes;
> DHW measures how long heat persists, and persistence is what kills.*

**Score:** 81 (threshold 72). Created 2026-05-15T03:01Z.

Humor lens:
- **Violation:** 10.2°C-weeks past the 8°C-week mass-bleaching threshold. Present.
- **Benign?** Yes — factual register, no panic. "Is expected" not "will definitely."
- **Setup→Punchline?** First sentence is the setup. Second sentence is the punchline: contrast
  setup ("can survive brief spikes") + mechanism reveal + one-word close ("kills").
- **Named mechanic?** Contrast reveal. Common-misconception premise ("brief spikes are
  survivable") stated, then contradicted by the mechanism ("persistence is what kills").
  The period-final "kills" lands as the punchline — a period-stop variant.
- **Wodehouse rule?** Clean. "Persistence is what kills" — four words; no dilution.

The A-grade mechanic here is: (a) explain what the metric measures, (b) make the
mechanism the punchline, (c) stop. The format works because DHW is unfamiliar to most
readers — the second sentence isn't throat-clearing, it's the reveal. "Kills" as the
final word gives it weight. This is the exemplar for the coral DHW second-sentence form.

#### [13] Galapagos coral — 24.5°C-weeks (double mortality threshold) — **A-**

> *Galapagos, Ecuador reefs: 24.5°C-weeks of thermal stress — double the 12°C-week tier
> where coral mortality is expected. The Galapagos sits where cold upwelling normally
> buffers heat; when that buffer fails, stress accumulates fast.*

**Score:** 88 (threshold 72). Created 2026-05-15T05:16Z.

Humor lens:
- **Violation:** 24.5°C-weeks — double the 12°C-week mortality threshold. Extraordinary
  signal. The Galapagos has iconic cold-upwelling protection; that protection has failed.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: ratio is devastatingly clear ("double the mortality tier").
  Second sentence: expectation reversal (Galapagos has the buffer; it failed). "When that
  buffer fails, stress accumulates fast" is the consequence.
- **Named mechanic?** Expectation reversal — the Galapagos is famous for the upwelling
  that should have prevented this. Naming both ("sits where cold upwelling normally buffers
  heat") and its failure ("when that buffer fails") is the punchline structure.
- **Wodehouse rule?** Mostly clean. "Stress accumulates fast" is the soft point: "fast"
  is vague when the data already shows the velocity. The A-/B+ boundary is here.

Graded A- over B+ because the signal is genuinely extraordinary (double mortality
threshold; the Galapagos upwelling failure is a known climate-change stress indicator)
and the expectation-reversal mechanic does real work even if the close is slightly
soft. The A-grade version would be: "when that buffer fails, it fails all at once."

#### [15] Costa Rica Pacific coral — 12.0°C-weeks — **A-**

> *Costa Rica Pacific reefs: 12.0°C-weeks of thermal stress — at the tier where NOAA
> Coral Reef Watch expects coral mortality. The Pacific coast here lacks the cold
> upwelling that buffers the Galápagos; heat that builds has nowhere to drain.*

**Score:** 86 (threshold 72). Created 2026-05-18T01:30Z.

Humor lens:
- **Violation:** 12.0°C-weeks — at the mortality tier (not just approaching; at it).
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 12.0°C-weeks, mortality tier. System clause: comparison
  to Galápagos (has upwelling) → Costa Rica Pacific (doesn't). "Heat that builds has
  nowhere to drain" is the punchline.
- **Named mechanic?** Understatement closer with physical metaphor. "Nowhere to drain" is
  specific and evocative without being overwrought. The implied consequence (therefore
  coral die-off) is left to the reader.
- **Wodehouse rule?** Clean. No qualifying language. "Has nowhere to drain" is
  direct and physical.

Strongest structure in the coral batch: correct NOAA attribution in the threshold line,
geographic contrast deployed precisely (Galápagos is the foil, and the foil is named),
closer does work rather than restating. The mention of Galápagos creates a callback to
Draft 13 — readers who saw that draft will feel the contrast immediately.

### B-grade drafts

#### [5] Bethel, Maine — monthly_low — 28°F (-2.2°C) — **B-**

> *Bethel, Maine hit 28°F (-2.2°C) on May 9 — coldest May low in 16 years of records,
> a degree below the 2017 mark. The upper Androscoggin Valley sits in a bowl surrounded
> by the White Mountain foothills; cold air drains into it on still nights and holds.*

**Score:** 80 (threshold 76). Created 2026-05-13T21:29Z.

Humor lens:
- **Violation:** Coldest May low in 16 years. Real. Margin modest (1°F below 2017).
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 28°F, 16 years, 2017 mark. Second sentence: bowl
  topography + cold-air drainage mechanism. Explanatory, not punchline.
- **Named mechanic?** Ecosystem specificity (bowl topography, drainage). No humor
  mechanic.
- **Wodehouse rule?** Clean. "Cold air drains into it on still nights and holds" —
  measured, evocative but not overwrought.

Bowl-drainage mechanism is the strongest topographic system clause in the corpus to date
— it shows the physics, not just the geography. But 16-year archive depth is weak versus
Chuuk's 76 years, and "a degree below the 2017 mark" is a thin margin. The voice is
right; the signal isn't elite enough for A territory. B- over B (Chuuk) because the
archive depth and margin are smaller.

#### [8] Fiji coral — 10.1°C-weeks — **B+**

> *Fiji's reefs have accumulated 10.1°C-weeks of thermal stress — past the 8°C-week
> threshold where mass bleaching is expected. The South Pacific Convergence Zone keeps
> waters here warm; sustained heat above the tolerance ceiling is what turns stress into
> die-off.*

**Score:** 81 (threshold 72). Created 2026-05-15T03:02Z.

Structurally identical to Draft 7 (Madagascar) but with a diluted close. "Sustained heat
above the tolerance ceiling is what turns stress into die-off" is eleven words where Draft
7 used four ("persistence is what kills"). "Die-off" as a compound blunts the final
impact word; "tolerance ceiling" adds clinical distance the draft doesn't need. The SPCZ
context ("keeps waters here warm") is ecosystem specificity but not a punchline — it
explains the precondition, not the consequence. B+ over B because it does attempt the
mechanism reveal, even in weakened form.

#### [9] Nauru coral — 8.2°C-weeks — **B+**

> *Nauru's reefs have accumulated 8.2°C-weeks of thermal stress — past the 8°C-week
> threshold where mass bleaching is expected. DHW measures heat duration, not just
> intensity; it's persistence above the tolerance ceiling that kills coral.*

**Score:** 80 (threshold 72). Created 2026-05-15T03:04Z.

Better structure than Draft 8: leads the second sentence with the metric explanation
("DHW measures heat duration, not just intensity") which educates and contrasts in one
clause. "It's persistence above the tolerance ceiling that kills coral" is sharper than
Fiji's close, with "kills coral" as the final phrase. But "kills coral" is marginally
weaker than "kills" alone — the specificity of "coral" is redundant (we're already
talking about a reef system) and slightly blunts the punch. B+ over B because the second
sentence earns its length.

#### [14] Austral Islands coral — 8.6°C-weeks — **B+**

> *Austral Islands reefs: 8.6°C-weeks of thermal stress — past the 8°C-week threshold
> where mass bleaching is expected. The Austral chain sits at the southern edge of the
> South Pacific Convergence Zone; heat that persists this far from the warm pool signals
> the band has stretched.*

**Score:** 80 (threshold 72). Created 2026-05-15T05:20Z.

Earns B+ on a different mechanic from the other coral B+ drafts. No DHW explanation in
the second sentence — instead, geographic displacement + climate implication. "Heat that
persists this far from the warm pool signals the band has stretched" is a genuine
punchline: it names the anomaly (heat at the southern edge of the SPCZ, far from the
warm pool) and then states the climate implication (the band has stretched — the SPCZ
thermal influence is expanding southward). "The band has stretched" is an earned, specific
close. Not A- because the data signal (8.6°C-weeks, just past threshold) is less extreme
than Galapagos or Costa Rica, and the punchline is stated as an inference rather than a
consequence.

#### [18] Siberia fire — 601.1 MW — **B+**

> *601.1 MW of radiative heat detected in eastern Siberia today — very-high-intensity fire,
> satellite-confirmed at 95% confidence. At this latitude, snowmelt exposes dry litter
> fast; May fires here ignite before the understory has greened enough to resist.*

**Score:** 70 (threshold 64). Created 2026-05-18T18:06Z.

Humor lens:
- **Violation:** 601.1 MW — very-high-intensity tier. Strong satellite signal.
- **Benign?** Yes.
- **Setup→Punchline?** Lead with the number (not the P6 template "A fire in [location]
  is radiating X MW") — structural improvement over all May-13 fire drafts. Second
  sentence: snowmelt-exposes-dry-litter (mechanism) → "May fires here ignite before the
  understory has greened enough to resist" (timing incongruity).
- **Named mechanic?** Timing incongruity embedded in the mechanism clause. The punchline
  is "before the understory has greened enough to resist" — the season hasn't made the
  landscape fire-resistant yet, but the fire is already there at 601 MW.
- **Wodehouse rule?** Clean. "Ignite before the understory has greened enough to resist"
  is specific, factual, and earns its length.

Best fire draft in the corpus to date. P6 template broken. Timing incongruity present.
Not A- because the timing move is embedded in the mechanism clause rather than delivered
as a standalone sentence. The A-grade version: "Snowmelt exposes dry litter before the
understory greens. It is May." — two sentences, timing stated separately. The embedded
version does the work but doesn't land with the same weight. "Today" is baked in but the
draft is within 48h; not a staleness issue at time of grading.

#### [17] Stahl Peak, Montana — snow extreme — 251.5 mm SWE — **B-**

> *Stahl Peak, Montana: 251.5 mm of snow-water equivalent fell in 3 days — nearly five
> times the previous blizzard record of 50.8 mm. The northern Rockies funnel Pacific
> moisture through low passes; when a storm stalls, totals compound fast.*

**Score:** 82 (threshold 70). Created 2026-05-18T15:52Z.

Humor lens:
- **Violation:** 5× the previous blizzard record. Extraordinary ratio.
- **Benign?** Yes.
- **Setup→Punchline?** The ratio is the punchline — stated in the first sentence, then
  abandoned. Second sentence explains the mechanism ("funnel Pacific moisture") and the
  consequence ("totals compound fast"). "Fast" is the weakest possible closer when the
  data already shows the velocity (5× a record in 3 days; fast is implied).
- **Named mechanic?** None. The ratio-as-punchline opportunity is missed.
- **Wodehouse rule?** "Totals compound fast" — vague. Telling the reader it goes fast when
  you've already told them 5× the record in 3 days is Wodehouse padding.

The data deserves a different structure: "251.5 mm in 3 days. The previous record was
50.8 mm." Period-and-restate with the ratio doing the work. Instead the draft over-explains
with mechanism geography. B- because the signal is strong enough to compensate but the
voice misses its chance.

### C-grade drafts

#### [6] British Columbia fire — 426.8 MW — **C+ (stale: "burning today" baked from 2026-05-14)**

> *British Columbia has a 426.8 MW fire burning today, satellite-detected at 95%
> confidence — high-intensity tier. The Rocky Mountain Trench funnels downslope winds
> that can accelerate spread before spring humidity builds.*

**Score:** 66 (threshold 64). Created 2026-05-14T21:14Z. **Age: ~114 hours at grading.**

Staleness: "burning today" is real-time baked from five days ago. Should be bulk-rejected.
Voice quality independent of staleness: better opener structure than the P6 template (leads
with province and integrates tier descriptor), but second sentence uses hedge language
("can accelerate spread") where observed fact would be stronger. "Before spring humidity
builds" is speculative framing. C+ because opener structure improves on the May-13 fire
formula but hedge language and no punchline keep it there.

#### [10] Great Nicobar — coral — 7.2°C-weeks (below threshold) — **C+**

> *Great Nicobar, India: 7.2°C-weeks of thermal stress — Bleaching Alert Level 1, closing
> in on the 8°C-week threshold where mass bleaching is expected. DHW measures heat
> persistence, not just intensity; it is duration above the tolerance ceiling that kills
> coral.*

**Score:** 75 (threshold 72). Created 2026-05-15T03:47Z.

Sub-threshold signal (7.2 < 8.0): framing is "approaching" rather than "past." The setup
is inherently weaker — the punchline of crossed threshold isn't available. "It is duration
above the tolerance ceiling that kills coral" is the stiffest of the DHW-explainer closers
("it is" construction; five words before "kills"). The formal construction distances the
reader. C+ because the DHW mechanism attempt earns credit but the pre-threshold framing
and stiff prose keep it out of B.

#### [11] Chagos Archipelago — coral — 7.2°C-weeks (below threshold) — **C+**

> *Chagos Archipelago reefs have accumulated 7.2°C-weeks of thermal stress — Bleaching
> Alert Level 1, approaching the 8°C-week threshold where mass bleaching is expected.
> DHW counts how long heat persists above the tolerance ceiling; proximity to 8 is what
> matters.*

**Score:** 75 (threshold 72). Created 2026-05-15T03:48Z.

Same pre-threshold signal as Draft 10, different closer. "Proximity to 8 is what matters"
is a more interesting move than Draft 10's mechanism explanation: it reframes the framing
itself (the story isn't just DHW, it's *how close to 8*). But "proximity to 8" is
abstract where "8°C-weeks" is the concrete signal — the close replaces specificity with
abstraction. C+ on parity with Draft 10; the closer is more interesting but the signal
is equally weak.

#### [12] Southern Borneo — coral — 4.4°C-weeks (below mass-bleaching threshold) — **C**

> *Southern Borneo's reefs have reached 4.4°C-weeks of thermal stress — crossing the
> 4°C-week floor where bleaching begins. Borneo sits at the heart of the Maritime
> Continent, where warm seas and island topography drive the convection that keeps
> surrounding waters persistently hot.*

**Score:** 74 (threshold 72). Created 2026-05-15T03:55Z.

Weakest coral signal in the batch: 4.4°C-weeks crosses the bleaching-begins floor, not
the mass-bleaching threshold (8°C-weeks) or mortality threshold (12°C-weeks). The second
sentence is ecosystem specificity phrased as explanation ("warm seas and island topography
drive the convection that keeps surrounding waters persistently hot") with no mechanism
reveal and no punchline. "Persistently hot" is slightly overwrought. C — signal too weak
for the category; voice adds no compensating mechanic.

#### [16] Nooksack, Washington — snow extreme — 109.2 mm SWE — **C**

> *Mf Nooksack, Washington: 109.2 mm of snow-water equivalent fell over 3 days — more
> than double the previous blizzard record of 50.8 mm. At 1,515 m on the wet side of the
> Cascades, this station sits where Pacific moisture stalls before the range blocks it
> from the interior.*

**Score:** 82 (threshold 70). Created 2026-05-18T03:27Z.

Station name artifact: "Mf Nooksack" — "Mf" (likely Middle Fork) leaks through
`normalize_station_name()` without expansion. A reader has no idea what "Mf" means; the
opener is broken before the signal lands. The signal itself (2× a blizzard record) is
strong. Second sentence is ecosystem specificity — elevation, wet side of Cascades,
moisture-stall mechanism — explanatory rather than punch. C because the artifact ruins
clarity at the most critical word: the location name. Signal is real; presentation has an
infra flaw.

### Patterns named in this batch

1. **DHW mechanism-reveal is the coral A-grade mechanic — but dilution is the failure mode.**
   Draft 7 ("persistence is what kills") is the gold standard: 4 words, one punch. The same
   mechanic degrades in execution: Draft 8 ("sustained heat above the tolerance ceiling is
   what turns stress into die-off") — 14 words, compound ending. Draft 9 ("kills coral") —
   sharper than 8, weaker than 7. Drafts 10–11 add formal "it is" construction, further
   diluting. The move is right; the landing varies by 10 pp.

2. **Coral opener formula convergence (new failure mode, parallel to P6).** 8 of 9 coral
   drafts open with "[Location] reefs have accumulated X°C-weeks of thermal stress — [threshold
   label]." (Exceptions: Draft 13 leads with "Galapagos, Ecuador reefs: X°C-weeks" and Draft
   15 leads with "Costa Rica Pacific reefs: X°C-weeks.") All three A- drafts deviate from the
   full-sentence opener — they use the shorter colon-lead form or the "when the buffer fails"
   structure. The formula opener is a ceiling at B+.

3. **Sub-threshold coral signals weaken the batch.** Drafts 10, 11, 12 are below the 8°C-week
   mass-bleaching threshold. Triage (active for coral_dhw since PR #134) allows 2 per-category
   per cron run; multiple runs compound to 9 coral drafts in queue. Sub-threshold signals lack
   the "past the threshold" setup that enables the contrast mechanic. Operator flag for triage
   threshold calibration.

4. **Snow extreme ratio understated.** Both snow drafts (16, 17) state the ratio ("more than
   double," "nearly five times") as setup, then pivot to topographic explanation. The ratio IS
   the punchline — the draft should stop or restate it, not explain. "251.5 mm. The previous
   record was 50.8 mm." would outperform the current close. Period-and-restate mechanic is
   the right tool here and isn't used.

5. **P6 fire template broken (Siberia, Draft 18).** First fire draft NOT to open with "A fire
   in [location] is radiating X MW of heat." Instead leads with the number and location. This
   is the structural improvement P6 aimed at. P6 fix is working in the pipeline.

6. **Station name artifact surfaces (Nooksack).** "Mf Nooksack" — station prefix not fully
   normalized. Presentation failure at the location name, which is the highest-weight word
   in the opener. This is an infra concern, not a voice concern; log for operator review.

7. **Coral DHW explainer replication without degrading.** Drafts 7, 9, 10, 11 all attempt
   the DHW-explains-duration move. Drafts 7 and 9 do it in two clauses; Drafts 10-11 do it in
   one longer clause with formal construction. Two-clause form consistently outperforms single
   long clause. Exemplar: "DHW measures how long heat persists, and persistence is what kills."

### Followups

1. Draft 7 (Madagascar) is the exemplar for coral DHW second-sentence. Add to writer_prompt.py
   coral section as APPROVED EXEMPLAR — specifically the two-clause contrast form.
2. Burn the coral opener formula: "[Location] reefs have accumulated X°C-weeks..." needs the
   same treatment as the P6 fire formula. Name 3 alternative forms (colon-lead, upwelling-angle,
   threshold-angle).
3. Snow extreme ratio: add to general record/extreme guidance: "When the ratio is X times a
   prior record, state the prior record plainly and stop — the ratio is the punchline, not the
   setup."
4. "Mf Nooksack" station artifact: flag for operator. `normalize_station_name()` needs to
   expand "Mf" → "Middle Fork" (or equivalent) for GHCN station names.
5. Operator action needed: manually reject `draft_20260514_211447_164` (BC fire, "burning
   today" baked from 2026-05-14). Staleness bulk-reject skipped: `gh` CLI not found in
   cloud env; token scope cannot be verified.

### Numbers

- Fresh drafts graded: 14 (1 monthly_low / 1 fire+stale / 9 coral_bleaching / 2 snow_extreme /
  1 fire)
- 4 May-13 carry-overs: not re-graded (scores on record)
- A-rate: 21% (3/14)
- Grade distribution: 3 A- / 4 B+ / 2 B- / 3 C+ / 2 C / 0 D-F
- First graded coral_bleaching batch
- New failure modes: coral opener formula convergence (→ P7); snow extreme ratio unused
  (→ P8); station name artifact "Mf Nooksack" (infra flag)
- P5 evidence: fire Drafts 6 and 18 — 6 has no named mechanic; 18 has timing-incongruity
  embedded (not standalone). P5 partially observed.
- Staleness rejection: bulk-reject attempted but skipped (gh CLI not found); 1 draft flagged
  for operator manual rejection.

---

## 2026-05-18 — Daily corpus grading (12 new drafts; 16 total pending)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 16 pending
drafts — 14 from May 12–15 carryover, 2 fresh from May 18. Drafts 1–4 (Mali fire,
Campeche fire, Chuuk monthly_high, Mongolia fire) were graded in the May 13 cycle;
excluded from today's count to avoid double-grading. New signal types this cycle:
monthly_low (1), fire (1 — stale), coral bleaching (9), snow extreme (1). Architecture:
writer (Sonnet 4.6) → safety → claim_extractor → fact_check (Gemini Flash) → critic
(Gemini 2.5 Pro) → pending. Recent infra: PR #134 (triage stage ON + coral_dhw migration)
landed 2026-05-17; triage active on new signals. Coral bleaching signals in this queue
were created 2026-05-15, predating triage-ON.

**Staleness:** 4 fire drafts flagged for bulk-reject (present-tense "is radiating" with
141h–90h age; Draft 20260514_211447_164 explicitly says "burning today"). Bulk-reject
attempted via `gh` CLI — CLI not available in this environment; skip logged in rejection
events below. Operator should bulk-reject these 4 via dashboard. Coral bleaching drafts
(7–14, 82–84h old) have no "today" language and DHW is a multi-week accumulation metric;
not flagged as stale.

**Grade distribution (12 new, 1 stale excluded from A-rate denominator):**
1 A- / 2 B+ / 4 B / 2 B- / 2 C+ / 1 C / 0 D-F. **A-rate: 9% (1/11).**
Gap from resumption bar: 41 points.

### Per-grade

#### A-grade

##### [15] Costa Rica Pacific coral bleaching — 12.0°C-weeks — **A-**

> *Costa Rica Pacific reefs: 12.0°C-weeks of thermal stress — at the tier where NOAA
> Coral Reef Watch expects coral mortality. The Pacific coast here lacks the cold
> upwelling that buffers the Galápagos; heat that builds has nowhere to drain.*

**Score:** 86 (threshold not confirmed — passed critic). Created 2026-05-18T01:30Z.

Humor lens:
- **Violation:** 12.0°C-weeks at the coral mortality tier — not approaching it, not past
  it, exactly at it. The precision does the work.
- **Benign?** Yes. Calm, factual.
- **Setup→Punchline?** Setup: 12.0°C-weeks, mortality tier. Second sentence: geographic
  contrast (Costa Rica vs. Galápagos upwelling) + declarative closer.
- **Named mechanic:** Ecosystem specificity + consequence. The contrast with Galápagos is
  the move: Galápagos has cold upwelling (which has itself failed, per Draft 13); Costa
  Rica never had that buffer. The implied escalation is present but unstated.
- **Wodehouse rule?** Clean. "heat that builds has nowhere to drain" is a physical
  description, not a poetry attempt. The image is spatial and precise.

Best draft in the batch. "heat that builds has nowhere to drain" is the strongest closer
in the corpus since the April 26 Mali fire "It is April 26." Flat, declarative, image-
making without reaching. The geographic contrast earns the second sentence — it's causal,
not expository. Naming the Galápagos gives the reader a reference point for "upwelling"
without requiring a marine science degree.

#### B+-grade

##### [7] Western Madagascar coral bleaching — 10.2°C-weeks — **B+**

> *Western Madagascar's reef system has accumulated 10.2°C-weeks of thermal stress —
> past the 8°C-week threshold where mass bleaching is expected. Corals can survive
> brief spikes; DHW measures how long heat persists, and persistence is what kills.*

Created 2026-05-15T03:01Z (84h old, not stale per policy).

Humor lens:
- **Violation:** 10.2°C-weeks, past the 8°C-week bleaching threshold.
- **Setup→Punchline?** Setup: DHW value, threshold crossed. Second sentence: contrast
  structure ("brief spikes" vs. "persistence") that lands on "persistence is what kills."
- **Named mechanic?** No comic mechanic. But the contrast structure functions as a flat
  punchline — the last clause is declarative and stops hard.
- **Wodehouse rule?** Not violated. "persistence is what kills" is the flattest, most
  declarative closer in the coral batch.

The second sentence earns its place: "Corals can survive brief spikes" sets up the
reader's possible objection, then "DHW measures how long heat persists" reframes the
metric, then "persistence is what kills" lands the point. Tight three-beat structure.

##### [13] Galapagos coral bleaching — 24.5°C-weeks — **B+**

> *Galapagos, Ecuador reefs: 24.5°C-weeks of thermal stress — double the 12°C-week
> tier where coral mortality is expected. The Galapagos sits where cold upwelling
> normally buffers heat; when that buffer fails, stress accumulates fast.*

**Score:** 88 (highest in queue). Created 2026-05-15T05:16Z.

Humor lens:
- **Violation:** 24.5°C-weeks — more than double the mortality tier. The signal is
  exceptional: this is score 88, the highest draft in the queue.
- **Benign?** Yes.
- **Setup→Punchline?** Setup: 24.5°C-weeks, 2× the mortality tier. Second sentence:
  normal state (cold upwelling buffers heat) → mechanism for failure.
- **Named mechanic?** No comic mechanic. The contrast structure (normal → exception)
  is operating, but weakened by conditional framing.
- **Wodehouse rule?** Minor miss. "when that buffer fails, stress accumulates fast" is
  conditional and slightly explanatory where a declarative would land harder. Compare:
  "The Galapagos sits where cold upwelling buffers heat. That buffer has failed." —
  the declarative version would be A- territory.

The signal is the strongest in the queue (88 score, 2× mortality tier, exceptional
geography). The grade falls below the signal's caliber because the second sentence
hedges: "when that buffer fails" frames the buffer's failure as a conditional rather
than stating it as fact. The reader must supply "which it clearly has" to get the
full impact. That gap costs the A-.

#### B-grade

##### [5] Bethel, Maine monthly_low — 28°F (-2.2°C) — **B**

> *Bethel, Maine hit 28°F (-2.2°C) on May 9 — coldest May low in 16 years of
> records, a degree below the 2017 mark. The upper Androscoggin Valley sits in a
> bowl surrounded by the White Mountain foothills; cold air drains into it on still
> nights and holds.*

Created 2026-05-13T21:29Z (114h old; May 9 observation date is historical, not "today").

Humor lens:
- **Violation:** Coldest May low in 16 years. Real signal.
- **Benign?** Yes.
- **Named mechanic?** Topographic mechanism: bowl + cold-air drainage. Load-bearing
  system clause — it explains WHY Bethel gets cold records specifically.
- **Wodehouse rule?** Not violated. "cold air drains into it on still nights and holds"
  is a strong, specific image. No reaching.

16-year archive is short (Mankato's 16-year tied cold record was manually rejected
2026-05-11 by operator). Margin here is 1°F (not tied) — stronger than Mankato but
borderline. The topographic system clause is the draft's strength: causally explaining
the valley bowl as the mechanism is more directly load-bearing than Chuuk's Pacific warm
pool explanation (which was expository geography). B rather than B- because the
mechanism earns its place.

##### [8] Fiji coral bleaching — 10.1°C-weeks — **B**

> *Fiji's reefs have accumulated 10.1°C-weeks of thermal stress — past the 8°C-week
> threshold where mass bleaching is expected. The South Pacific Convergence Zone keeps
> waters here warm; sustained heat above the tolerance ceiling is what turns stress
> into die-off.*

Created 2026-05-15T03:02Z.

Structurally similar to Madagascar (7). The SPCZ context is geographic explanation;
"turns stress into die-off" is a consequence closer. Compared to "persistence is what
kills" (Madagascar), "turns stress into die-off" is more process-y and less flat.
No Wodehouse violations. B rather than B+ because the closer is two-step where one
word would do it.

##### [14] Austral Islands coral bleaching — 8.6°C-weeks — **B**

> *Austral Islands reefs: 8.6°C-weeks of thermal stress — past the 8°C-week threshold
> where mass bleaching is expected. The Austral chain sits at the southern edge of the
> South Pacific Convergence Zone; heat that persists this far from the warm pool
> signals the band has stretched.*

Created 2026-05-15T05:20Z.

Second sentence is the strongest system clause among the at-or-above-threshold coral
drafts (excluding Costa Rica and Madagascar). "heat that persists this far from the warm
pool signals the band has stretched" is interpretive: it reads the Austral Islands'
DHW accumulation as a diagnostic signal about the South Pacific Convergence Zone.
"The band has stretched" is geographic language, not a forced metaphor.
No Wodehouse violations. B because "signals the band has stretched" is interpretive
enough that a reader unfamiliar with SPCZ geography has to supply context.

##### [16] Nooksack, Washington snow extreme — 109.2 mm SWE — **B**

> *Mf Nooksack, Washington: 109.2 mm of snow-water equivalent fell over 3 days —
> more than double the previous blizzard record of 50.8 mm. At 1,515 m on the wet
> side of the Cascades, this station sits where Pacific moisture stalls before the
> range blocks it from the interior.*

Created 2026-05-18T03:27Z (fresh; passed PR #133's tightened snow guards).

Humor lens:
- **Violation:** 109.2 mm SWE in 3 days — more than double the previous record.
  Exceptional margin.
- **Named mechanic?** Topographic mechanism: Cascade barrier stalls Pacific moisture.
  Load-bearing system clause — explains why records accumulate at this station.
- **Wodehouse rule?** Not violated. "stalls before the range blocks it from the
  interior" is precise, physical, specific. Not reaching.

Signal is strong. The "more than double" framing is understated — the margin is
extraordinary. The topographic explanation earns its place (same quality as Bethel's
valley-bowl clause). B rather than A- because the second sentence stops at mechanism
without landing a punchline on the extraordinary 2× margin. The data could carry a
harder stop: "More than double the previous record. In three days." would be A-
territory (period-and-restate on the time window). As written, the mechanism is
good but the exceptional signal is underexploited at the close.

#### B−-grade

##### [9] Nauru coral bleaching — 8.2°C-weeks — **B-**

> *Nauru's reefs have accumulated 8.2°C-weeks of thermal stress — past the 8°C-week
> threshold where mass bleaching is expected. DHW measures heat duration, not just
> intensity; it's persistence above the tolerance ceiling that kills coral.*

Created 2026-05-15T03:04Z.

Third use of the DHW-persistence explanation formula (also in Madagascar 7; Chagos 11
repeats it again). "DHW measures heat duration, not just intensity; it's persistence
above the tolerance ceiling that kills coral" — near-identical structure to Madagascar's
second sentence, but with looser language ("it's persistence" vs. "persistence is what
kills"). Signal barely past threshold (8.2 vs. 8.0). B- rather than B for the
combination of template reuse and marginal signal.

##### [6] British Columbia fire — 426.8 MW — **STALE / excluded**

> *British Columbia has a 426.8 MW fire burning today, satellite-detected at 95%
> confidence — high-intensity tier. The Rocky Mountain Trench funnels downslope winds
> that can accelerate spread before spring humidity builds.*

Created 2026-05-14T21:14Z (90h old). Explicit "burning today" = staleness-positive.
Operator should reject via dashboard. If not stale: C+/B- (Rocky Mountain Trench is
good geographic specificity; "burning today" would be a problem even if timely).

#### C+-grade

##### [10] Great Nicobar, India coral bleaching — 7.2°C-weeks — **C+**

> *Great Nicobar, India: 7.2°C-weeks of thermal stress — Bleaching Alert Level 1,
> closing in on the 8°C-week threshold where mass bleaching is expected. DHW measures
> heat persistence, not just intensity; it is duration above the tolerance ceiling
> that kills coral.*

Created 2026-05-15T03:47Z.

Sub-threshold signal (7.2 < 8.0). "Closing in on" is hedged framing for a signal
that hasn't yet hit the notable threshold. Fourth use of the DHW-persistence formula.
The triage stage (PR #134, now ON) should filter this class in future cycles.

##### [11] Chagos Archipelago coral bleaching — 7.2°C-weeks — **C+**

> *Chagos Archipelago reefs have accumulated 7.2°C-weeks of thermal stress — Bleaching
> Alert Level 1, approaching the 8°C-week threshold where mass bleaching is expected.
> DHW counts how long heat persists above the tolerance ceiling; proximity to 8 is
> what matters.*

Created 2026-05-15T03:48Z.

Same DHW value as Nicobar (7.2). Sub-threshold. "proximity to 8 is what matters" is a
mildly interesting closer — trajectory-framing rather than mechanism — but the sub-
threshold signal undercuts it. C+ over C because "proximity to 8 is what matters" at
least tells the reader what to watch for.

#### C-grade

##### [12] Southern Borneo coral bleaching — 4.4°C-weeks — **C**

> *Southern Borneo's reefs have reached 4.4°C-weeks of thermal stress — crossing the
> 4°C-week floor where bleaching begins. Borneo sits at the heart of the Maritime
> Continent, where warm seas and island topography drive the convection that keeps
> surrounding waters persistently hot.*

Created 2026-05-15T03:55Z.

Weakest signal in the batch. 4.4°C-weeks is the floor of bleaching alert range, not
mass bleaching territory. Second sentence is expository geography (Maritime Continent
context) without consequence. "Persistently hot" is a soft closer. Triage-ON should
eliminate this tier in future cycles.

### Patterns named in this batch

1. **Coral bleaching template convergence.** 8 of 9 coral drafts (7–14) follow the
   same two-sentence structure: (1) "[Location] has accumulated X°C-weeks — [threshold
   relationship]." (2) "[Geographic/system context]; [DHW mechanism OR consequence]."
   Same failure mode as the May 13 fire template convergence (~~P6~~, shipped in PR
   #85), now appearing in a different signal type. The writer defaults to the most-
   reinforced pattern when no explicit structural alternatives are named in the prompt
   for coral bleaching signals.

2. **DHW explanation formula over-deployed.** At least 4 drafts (7, 9, 10, 11) use
   the same DHW-persistence explanation as their second sentence: "DHW measures heat
   [duration/persistence]; [persistence/it is duration] above the tolerance ceiling
   that kills coral." Draft 9 (Nauru) and Draft 10 (Nicobar) are near-verbatim copies
   of each other's second sentences. This is identical-second-sentence convergence —
   a more severe form of template convergence than sentence-1 structure alone.

3. **Declarative closer vs. conditional closer.** The best drafts (15, 7) end on flat
   declarative statements ("heat that builds has nowhere to drain," "persistence is what
   kills"). The second-tier drafts (13, 8, 14) end on conditional or process formulas
   ("when that buffer fails, stress accumulates fast," "turns stress into die-off").
   The Galapagos draft (score 88, strongest signal) loses A-grade status to a single
   conditional phrase. Declarative termination is the A-grade marker in this batch.

4. **F3 critic passes template convergence.** All 9 coral drafts passed Gemini 2.5 Pro
   critic despite 4+ having near-identical second sentences. The critic evaluates
   individual drafts (or cross-draft quality at the batch level) but does not catch
   structural convergence within a signal type. The template issue requires prompt-level
   treatment, not critic-level.

5. **Triage stage (PR #134) now active.** Future coral bleaching signals will be
   triaged before reaching the writer. Sub-threshold coral signals (7.2, 4.4°C-weeks)
   should be filtered. The current batch predates triage-ON; it shows what the
   unfiltered output looked like. Expect fewer but stronger coral drafts in next cycle.

6. **P3 self-kill (writer overcall): not observed.** All 12 new drafts reached pending.
   No writer self-kills logged. Fix confirmed working across second cycle.

7. **P4 Wodehouse rule: no violations.** Galapagos conditional closer is the closest
   call — it's hedging, not Wodehouse-straining. No approximation, no restate-padding,
   no poetry-attempt, no defensive justification observed.

### Followups

1. Add coral-specific structural alternatives to writer_prompt.py: name at least 4
   alternative sentence-1 forms for coral bleaching (lead-with-location-consequence,
   lead-with-ecosystem-context, lead-with-comparison-to-prior-event, lead-with-arc-
   trajectory) and ban the "[Location] reefs: X°C-weeks — [threshold]" formula
   when the signal is sub-threshold.
2. Add declarative-closer discipline to coral bleaching framing: "If the buffer has
   failed, say it has failed. Do not hedge with 'when that buffer fails.'"
3. Ban the DHW-explanation second sentence as a standalone formula: "DHW measures heat
   [duration]; [persistence] is what kills coral" is now a known template and should
   be banned from consecutive drafts in coral bleaching signal type.
4. Operator: manually reject via dashboard — draft_20260512_180320_159 (Mali, 141h),
   draft_20260512_212510_160 (Campeche, 138h), draft_20260513_103313_162 (Mongolia,
   124h), draft_20260514_211447_164 (BC "burning today", 90h). These are fire signals
   with stale real-time framing.
5. Watch: does triage-ON in PR #134 produce a smaller, stronger coral bleaching batch
   in the next cycle? Triage-ON + P5 implementation would together address both
   signal-quality and voice-variety gaps.

### Numbers

- Pending drafts total: 16 (14 carryover, 2 fresh May 18)
- New drafts graded today: 12 (drafts 5–16; drafts 1–4 in May 13 corpus)
- Gradable (excl. 1 stale): 11
- A-rate: 9% (1/11)
- Grade distribution: 1 A- / 2 B+ / 4 B / 2 B- / 2 C+ / 1 C / 0 D-F
- Stale drafts flagged: 4 fire (1 explicit "today"; 3 present-tense "is radiating" >5 days)
- Staleness rejection: skipped — `gh` CLI not available; operator must use dashboard
- New failure mode: coral bleaching template convergence → P6 proposed
- P3, P4: confirmed not observed (positive — fixes holding)

---

## 2026-05-17 — Daily corpus grading (14 drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 14 pending
drafts — 4 carry-overs from May 12-13 (already graded in the May 13 corpus entry, still
pending), plus 10 new: 1 fire (May 14), 1 monthly_low (May 13), 8 coral_bleaching (May 15).
First appearance of coral_bleaching signal type in the corpus. Latest bot commit: `dc25f7b`
(PR #121 — JSON-parse retry for fact_check + critic; post-overnight-wave stack).

**Grade distribution:** 1 A-, 2 B+, 2 B, 3 B-, 3 C+, 3 C. **A-rate: 7% (1/14).**
Gap from resumption bar: 43 points. (New-drafts-only: 1 A-, 3 B+, 1 B, 3 B-, 2 C+, 1 C →
**10% on 10 new drafts**; same gap story.)

**Headline finding:** Galapagos coral [13] is the first clean A- since the May 13 cycle's
0% run — earned by cold-upwelling incongruity deployed as ecosystem-specific deadpan. The
other 7 coral drafts show structural split: 3 of them (Madagascar [7], Austral Islands [14],
Fiji [8]) use location-specific second sentences that do real work; the remaining 4 ([9]-[12])
converge on nearly identical DHW explanation closers, word-for-word synonymous by draft [10].
BC fire [6] shows the fire variety fix (PR #85) working — opener no longer uses the banned
formula — but "burning today" makes it stale. Bethel Maine monthly_low [5] is the first cold
record in the two-bot corpus and grades B-: clean voice, no Wodehouse violations, ecosystem
context (Androscoggin Valley), but 16-year archive and soft margin language.

### A range — strongest (1)

#### [13] Galapagos, Ecuador coral — DHW 24.5°C-weeks — **A-**

> *Galapagos, Ecuador reefs: 24.5°C-weeks of thermal stress — double the 12°C-week tier
> where coral mortality is expected. The Galapagos sits where cold upwelling normally
> buffers heat; when that buffer fails, stress accumulates fast.*

**Score:** 88 (threshold unspecified for coral_bleaching type). Created 2026-05-15T05:16Z.

Humor lens:
- **Violation:** 24.5°C-weeks — double the coral mortality tier. Extraordinary by definition.
- **Benign?** Yes. Calm, no panic.
- **Setup→Punchline?** Setup: location, metric, "double the mortality tier." Second sentence
  establishes expectation ("cold upwelling normally buffers heat"), names the failure ("when
  that buffer fails"), delivers terse consequence ("stress accumulates fast"). Three beats,
  all earning their place.
- **Named mechanic?** Ecosystem specificity deployed as incongruity vehicle: Galapagos
  cold upwelling IS the location's defining ecological fact. Its failure IS the story. The
  draft names the mechanism and the violation simultaneously.
- **Wodehouse rule?** Clean. "Stress accumulates fast" is three-word understatement.

The "normally buffers" → "when that buffer fails" structure is the same setup-then-subvert
move that made the Apr 27 Mali fire A- ("burning season peaks in January…ends by February.
It is April 26."). Galapagos cold upwelling is as specific and iconic as the Mali dry-season
timing. This is the coral equivalent of the Apr 26 fire A- — right location, right mechanism,
right terse closer.

The Darwin/evolutionary specificity (why Galapagos species exist because of the upwelling) is
not deployed and would have pushed this to a solid A. Not deployed here = minor deduction from A.

### B range — shippable (7)

#### [14] Austral Islands coral — DHW 8.6°C-weeks — **B+**

> *Austral Islands reefs: 8.6°C-weeks of thermal stress — past the 8°C-week threshold where
> mass bleaching is expected. The Austral chain sits at the southern edge of the South
> Pacific Convergence Zone; heat that persists this far from the warm pool signals the band
> has stretched.*

**Score:** 80. Created 2026-05-15T05:20Z.

Humor lens:
- **Violation:** 8.6°C-weeks, past mass bleaching threshold. Real signal.
- **Named mechanic?** Geographic incongruity deployed as understated accelerating-warming
  signal: Austral Islands are at the EDGE of the warm pool, not its heart. Heat persisting
  at the southern edge of the SPCZ signals the warm zone is expanding. "The band has
  stretched" is three words of understatement doing climate-argument work.
- **Wodehouse rule?** Clean. No effort signals.

Second-best coral draft. "The band has stretched" is a tighter closer than anything in [8]-[12].
Ranks below Galapagos because the geographic incongruity requires more reader knowledge to feel
the weight — most Twitter readers won't instinctively know the SPCZ's historical southern boundary.

#### [7] Western Madagascar coral — DHW 10.2°C-weeks — **B+**

> *Western Madagascar's reef system has accumulated 10.2°C-weeks of thermal stress — past the
> 8°C-week threshold where mass bleaching is expected. Corals can survive brief spikes; DHW
> measures how long heat persists, and persistence is what kills.*

**Score:** 81. Created 2026-05-15T03:01Z.

Humor lens:
- **Violation:** 10.2°C-weeks, past threshold. Strong.
- **Setup→Punchline?** "Corals can survive brief spikes" establishes one expectation; "DHW
  measures how long heat persists, and persistence is what kills" subverts it — the threat
  is duration, not peak. Three-beat closer: contrast, mechanism, consequence.
- **Named mechanic?** Understated mechanism closer. The closest the coral batch comes to a
  Steven Wright beat: the calm delivery of "persistence is what kills" is the voice move.
- **Wodehouse rule?** Clean.

The DHW explanation is genuinely useful here — it's the first coral draft a reader encounters and
DHW is an unfamiliar metric. The explanation earns its place. By draft [9]-[10] it has outstayed
its welcome. "Western Madagascar's reef system" is slightly bureaucratic; "Western Madagascar's
reefs" is tighter.

#### [3] Chuuk FSM monthly_high — 34.4°C — **B** *(carry-over from May 13 corpus)*

Grade unchanged from May 13 grading. Expository second sentence ("western Pacific warm pool
keeps sea-surface temperatures here among the highest on Earth year-round") rather than a punch.
The Chuuk ceiling fix (PR #85 expository-vs-punch guidance) has not yet produced a revision of
this carry-over draft.

#### [8] Fiji coral — DHW 10.1°C-weeks — **B**

> *Fiji's reefs have accumulated 10.1°C-weeks of thermal stress — past the 8°C-week threshold
> where mass bleaching is expected. The South Pacific Convergence Zone keeps waters here warm;
> sustained heat above the tolerance ceiling is what turns stress into die-off.*

**Score:** 81. Created 2026-05-15T03:02Z.

Second instance of the DHW explanation structure. "The South Pacific Convergence Zone keeps
waters here warm" is geography context, not incongruity. "Sustained heat above the tolerance
ceiling is what turns stress into die-off" is the mechanism closer — same move as [7] but 15
words vs. 6 ("persistence is what kills"). Wordier closer, geography-lesson first clause, second
instance of same structure = B, not B+.

#### [5] Bethel, Maine monthly_low — 28°F (-2.2°C) — **B-**

> *Bethel, Maine hit 28°F (-2.2°C) on May 9 — coldest May low in 16 years of records, a
> degree below the 2017 mark. The upper Androscoggin Valley sits in a bowl surrounded by the
> White Mountain foothills; cold air drains into it on still nights and holds.*

**Score:** 80. Created 2026-05-13T21:29Z.

Humor lens:
- **Violation:** Coldest May low in 16 years. Cold record — less inherent incongruity than
  heat records in a warming world (no benign-violation asymmetry in the reader's favor).
- **Benign?** Yes.
- **Setup→Punchline?** Setup: Bethel, May 9, 28°F, 16-year record. Second sentence:
  Androscoggin Valley topographic mechanism (cold-air drainage). Geography lesson, not punch.
  Valid ecosystem specificity but no kicker.
- **Named mechanic?** Ecosystem specificity (Androscoggin Valley bowl, cold-air drainage).
  Not deployed as humor; deployed as explanation.
- **Wodehouse rule?** "A degree below the 2017 mark" is soft where exact is available. The
  2017 mark would be 29°F — the draft should state it. Mild approximation-where-exact-available
  violation: "29°F (set in 2017)" rather than "a degree below the 2017 mark."

First cold record in the two-bot corpus. Contrast to Andrew's Mankato reject (May 11, 0.1°C
margin, 16yr archive, "A record is a record" closer): Bethel has a larger margin (1°F), same
archive depth, distinctive ecosystem context, and NO Wodehouse defensive closer. Grades above
Mankato. Still B- because 16-year archive is short, cold records need a higher editorial bar,
and the margin language is vague. Not stale — "May 9" is an observation date, not "today."

#### [6] British Columbia fire — 426.8 MW — **B-** *(stale: "today" baked in)*

> *British Columbia has a 426.8 MW fire burning today, satellite-detected at 95% confidence
> — high-intensity tier. The Rocky Mountain Trench funnels downslope winds that can
> accelerate spread before spring humidity builds.*

**Score:** 66. Created 2026-05-14T21:14Z.

Humor lens:
- **Violation:** 426.8 MW, high-intensity tier. Real satellite detection.
- **Setup→Punchline?** Rocky Mountain Trench wind-channeling context. Explanatory but
  location-specific and genuinely distinct (Trench is BC-specific geography).
- **Named mechanic?** Ecosystem specificity (Rocky Mountain Trench). Not a punchline.
- **Wodehouse rule?** Clean. "Before spring humidity builds" is understated timing note.

**Staleness flag.** "Burning today" is baked in — satellite detection from May 14 does not
describe May 17. Reject candidate (gist write not attempted; gh CLI unavailable; operator
should reject via dashboard).

**Fire variety confirmation (PR #85 working).** This draft does NOT use the banned formula
opener ("A fire in [location] is radiating X MW of heat, detected by satellite at N%
confidence"). Instead: "British Columbia has a 426.8 MW fire burning today, satellite-detected."
The province-name lead + "has a fire" construction is one of the PR #85 alternative forms. Also:
"high-intensity tier" label (from FRP intensity tier feature) appears correctly. Positive signal
on the variety fix, undermined by staleness.

#### [9] Nauru coral — DHW 8.2°C-weeks — **B-**

> *Nauru's reefs have accumulated 8.2°C-weeks of thermal stress — past the 8°C-week threshold
> where mass bleaching is expected. DHW measures heat duration, not just intensity; it's
> persistence above the tolerance ceiling that kills coral.*

**Score:** 80. Created 2026-05-15T03:04Z.

Third instance of the DHW explanation structure. Signal barely clears the 8.0 threshold (8.2).
"DHW measures heat duration, not just intensity; it's persistence above the tolerance ceiling
that kills coral" is near-verbatim to [10]'s second sentence (synonyms substituted: "duration"
for "persistence," word order shifted). Third iteration of the same explanation in a single
cycle = template convergence in the explanation closer. Grades below [8] (B) because (a)
weaker signal — barely-over-threshold is less striking than 10+, and (b) third identical
structure in 90 minutes.

### C range — needs work (6)

#### [10] Great Nicobar, India coral — DHW 7.2°C-weeks — **C+**

> *Great Nicobar, India: 7.2°C-weeks of thermal stress — Bleaching Alert Level 1, closing
> in on the 8°C-week threshold where mass bleaching is expected. DHW measures heat
> persistence, not just intensity; it is duration above the tolerance ceiling that kills coral.*

**Score:** 75. Created 2026-05-15T03:47Z.

Below-threshold signal (Alert Level 1 = approaching, not past, the mass bleaching floor).
Second sentence is a near-verbatim repeat of [9]'s — "DHW measures heat persistence, not just
intensity; it is duration above the tolerance ceiling that kills coral" vs. "DHW measures heat
duration, not just intensity; it's persistence above the tolerance ceiling that kills coral."
Fourth DHW explanation in the cycle. The colon-opener ("Great Nicobar, India: 7.2°C-weeks")
introduces variety, but the second sentence erases the gain.

#### [11] Chagos Archipelago coral — DHW 7.2°C-weeks — **C+**

> *Chagos Archipelago reefs have accumulated 7.2°C-weeks of thermal stress — Bleaching Alert
> Level 1, approaching the 8°C-week threshold where mass bleaching is expected. DHW counts
> how long heat persists above the tolerance ceiling; proximity to 8 is what matters.*

**Score:** 75. Created 2026-05-15T03:48Z.

Same threshold tier as [10] (Alert Level 1, 7.2°C-weeks). "Proximity to 8 is what matters"
is slightly fresher than the mortality-mechanism closers of [7]-[10] — it puts the reader's
attention on the threshold distance rather than the death mechanism. Fifth DHW explanation in
the cycle; this variation is the most distinct. Chagos is a significant location (protected
British Indian Ocean Territory marine reserve) — that distinctiveness is unused. Draft is
generic where it could be specific.

#### [1] Mali fire — 309.6 MW — **C+** *(carry-over from May 13 corpus)*

Grade unchanged. Formula opener. Seasonal context as geography lesson, no kicker. Now 5 days
old; present-tense "is radiating" is stale (satellite detection is time-bounded). Staleness
flag — operator should reject via dashboard.

#### [2] Campeche fire — 364.7 MW — **C** *(carry-over from May 13 corpus)*

Grade unchanged. Formula opener. Structural twin of [1]. Also stale (5 days). Operator reject.

#### [4] Mongolia fire — 307.6 MW — **C** *(carry-over from May 13 corpus)*

Grade unchanged. Formula opener. Also stale (4 days). Operator reject.

#### [12] Southern Borneo coral — DHW 4.4°C-weeks — **C**

> *Southern Borneo's reefs have reached 4.4°C-weeks of thermal stress — crossing the
> 4°C-week floor where bleaching begins. Borneo sits at the heart of the Maritime Continent,
> where warm seas and island topography drive the convection that keeps surrounding waters
> persistently hot.*

**Score:** 74. Created 2026-05-15T03:55Z.

Weakest coral signal — bleaching-begins tier (4°C-week floor, well below the 8°C-week mass
bleaching threshold). Second sentence is geography lesson: Maritime Continent as heat engine.
"Persistently hot" is a mild effort signal. No punchline, no mechanism closer, no incongruity
established. The Maritime Continent framing describes a background condition, not a violation
of expectation. C for the same reason fire drafts with generic seasonal context grade C: the
data is real, the second sentence explains it rather than exploiting it.

### Patterns named in this batch

1. **Galapagos upwelling = the A- template for coral bleaching.** "Normally buffers" → "when
   that buffer fails" → terse consequence closer. This is the coral equivalent of the Apr 26
   Mali fire A- structure. It works because Galapagos cold upwelling is specific, famous, and
   the failure is the surprise. Drafts that share this logic (expectation → violation → deadpan
   closer) score B+ or above. Drafts that explain instead of surprise score B- or below.

2. **DHW explanation convergence — new failure mode.** Seven coral drafts appear in one cycle;
   five of them use a nearly identical second sentence explaining what DHW measures. Drafts
   [7], [8], [9], [10], [11] use: "DHW measures how long heat persists / DHW measures heat
   duration / DHW measures heat persistence / DHW counts how long heat persists" — all the
   same sentence with synonyms shuffled. By draft [10] the reader has seen this twice already
   (if they encounter the drafts in sequence). The explanation is useful ONCE per reader; once
   the writer has used it, subsequent coral drafts in the same cycle should trust the reader
   and use the second sentence for location-specific context only.

3. **BC fire confirms PR #85 variety fix is working.** Draft [6] (post-PR#85) uses a province-
   name lead rather than the banned formula opener. "High-intensity tier" label also appears.
   The fire variety guidance (4 alternative sentence-1 forms) is producing different openers.
   Undermined by "today" staleness — but the structural fix is empirically confirmed.

4. **Cold record baseline established.** Bethel, Maine [5] is the first cold-record draft
   graded in the two-bot corpus. Grades B-: clean voice, ecosystem specificity, no Wodehouse
   violations, but 16-year archive and vague margin language ("a degree below the 2017 mark"
   rather than "29°F, set in 2017"). Provides a quality reference point for future cold
   records: the bar is ecosystem context + precise margin + deep archive.

5. **F3 critic architecture note.** PR #120 (second-pass editorial critic) shipped since the
   May 13 corpus. The coral drafts (May 15) may have passed through the critic. If so, their
   B-range quality represents the critic's current ceiling on coral_bleaching type. The A-
   Galapagos draft (also May 15) suggests the critic can identify and pass strong ecosystem-
   specific drafts. The C-range coral drafts suggest it's not yet suppressing template-
   convergence explanation closers.

### Followups

1. **Staleness: operator should reject fire carry-overs [1], [2], [4]** (Mali, Campeche,
   Mongolia — 4-5 days old, present-tense satellite detection) **and [6]** (BC fire — "today"
   baked in, 3 days old). Gist write not attempted: gh CLI unavailable in this environment.
2. **Coral template convergence proposal (P7).** Add to writer_prompt.py: if DHW explanation
   already in used_framings this cycle, skip it in the second sentence and go straight to
   location-specific ecosystem context. Prevents the [9]-[12] explanation-reuse pattern.
3. **Galapagos as coral A- reference draft.** Cold upwelling + "when that buffer fails, stress
   accumulates fast" = the template to match. Add to writer exemplars if the operator implements
   the coral section update.
4. **"A degree below the 2017 mark" is a Wodehouse tell.** In future monthly_low/high drafts,
   writer should state both the old record value AND year: "29°F, set in 2017" not "a degree
   below the 2017 mark." Approximation where exact is available.
5. **Watch the critic's effect on fire drafts.** Next fire drafts from post-PR#121 cron runs
   will tell us whether the F3 critic is improving fire quality above the B- ceiling.

### Numbers

- Pending drafts graded: 14 (4 carry-over fire/record, 1 monthly_low, 1 fire, 8 coral_bleaching)
- A-rate: 7% (1/14)
- New-drafts-only A-rate: 10% (1/10)
- Grade distribution: 1 A- / 7 B-range / 6 C-range / 0 D-F
- Staleness flags: drafts [1], [2], [4], [6] (operator-reject via dashboard; gist write not
  attempted — gh CLI unavailable)
- New failure mode identified: coral DHW explanation convergence → P7 proposal added
- New signal type first appearance: coral_bleaching (8 of 14 drafts)
- PR #85 fire variety fix: confirmed working (draft [6] uses alternative opener form)
- PR #85 Chuuk ceiling fix: partially working (Madagascar, Galapagos, Austral Islands all
  have punchy second sentences; Nauru, Great Nicobar, Chagos, Borneo still explanatory)

---

## 2026-05-16 — First coral_bleaching cycle + carryovers (10 new drafts, 14 total pending)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 14 pending drafts.
Drafts [1]-[4] are carryovers from the 2026-05-13 corpus (already graded there; grades stand).
Drafts [5]-[14] are new since May 13 and are graded here.

**New this cycle:** 8 coral_bleaching drafts from the 2026-05-15 overnight wave (Plans B-F
data source expansion). First time coral Degree Heating Weeks signals reach the pending queue.
One new fire (British Columbia, post-PR #85). One new monthly_low (Bethel, Maine).

**Infra note:** `gh` CLI not available in this execution environment; `gh api` and `gh pr create`
will fail. Gist write (staleness step) skipped — operator should bulk-reject via dashboard if
needed. PR creation will use GitHub MCP tools if available; branch pushed regardless.

**Grade distribution (10 new drafts):** 1 A, 4 B-range, 5 C. **A-rate: 10% (1/10).**
Gap from resumption bar: 40 pp.

**Staleness review:** Drafts [1]-[4] are 72–96 hours old. Present-tense fire framing ("is
radiating") has no "today" or "forecast" language baked in — per the May 13 grading agent's
judgment, these do not trigger the staleness policy. Draft [6] BC fire has "burning today"
baked in (created May 14 21:14 UTC; ~42 hours at grading time) — does not yet meet the 48-hour
threshold. No drafts eligible for bulk-reject today.

---

## 2026-05-15 — First coral bleaching cycle; first A-grade in two-bot corpus (10 new drafts)

**Context:** Gist read via git-clone path (success; REST API rate-limited 403, 0/60 remaining — expected in this env). Queue: 14 pending drafts total — 4 are carryovers from the 2026-05-13 grading session (already graded: draft_20260512_180320_159 through draft_20260513_103313_162; still pending, not rejected). **10 new drafts graded today:** 1 monthly_low (Bethel, Maine, created 2026-05-13T21:29Z, after the May 13 grading session), 1 fire (British Columbia, created 2026-05-14T21:14Z), 8 coral_bleaching (all created 2026-05-15T03:01–05:20Z). The coral_bleaching signal type is new — first graded cycle from the Coral Reef Watch DHW source, shipped in the overnight wave (Plans A-F + F2, merged 2026-05-15). Writer prompt: v3 (PR #91).

**Grade distribution (10 new drafts):** 1 A-, 2 B+, 3 B-, 1 C+, 3 C. **A-rate: 10% (1/10).**
Gap from resumption bar: 40 points.

### Per-draft

#### [5] Bethel, Maine — monthly_low 28°F (-2.2°C) — **B-**

> *Bethel, Maine hit 28°F (-2.2°C) on May 9 — coldest May low in 16 years of records, a degree below the 2017 mark. The upper Androscoggin Valley sits in a bowl surrounded by the White Mountain foothills; cold air drains into it on still nights and holds.*

**Score:** 80 (threshold 76). Created 2026-05-13T21:29Z.

Humor lens:
- **Violation:** Coldest May low in 16 years. Present.
- **Benign?** Yes. Flat register.
- **Setup→Punchline?** Data setup complete: temperature, both units, date, archive depth, prior mark year. Second sentence explains cold-air pooling mechanism. Explanation, not punchline — the May incongruity (freezing in late spring) is present but unnamed.
- **Named mechanic?** None. Ecosystem specificity (topographic cold-air pooling) deployed as geography lesson.
- **Wodehouse rule?** Clean. No restate-padding, no explicit gap math, no defensive framing.

Signal is marginal: 16yr archive, 1°F (0.5°C) margin. Parallel to the Mankato monthly_low Andrew manually rejected 2026-05-11 (0.05°C margin, 16yr archive, "defensive 'A record is a record' closer"). Bethel's margin is larger and the voice is clean. The Androscoggin Valley sentence earns its place — "cold air drains into it on still nights and holds" is specific topographic mechanism. Graded B- rather than C because the mechanism sentence is genuinely good. Graded below B because 16yr archive + cold record in a warming May doesn't name the incongruity, and the second sentence explains rather than lands.

#### [6] British Columbia fire — 426.8 MW, high-intensity — **B-**

> *British Columbia has a 426.8 MW fire burning today, satellite-detected at 95% confidence — high-intensity tier. The Rocky Mountain Trench funnels downslope winds that can accelerate spread before spring humidity builds.*

**Score:** 66 (threshold 64). Created 2026-05-14T21:14Z.

Humor lens:
- **Violation:** 426.8 MW high-intensity fire at 95% satellite confidence. Present.
- **Benign?** Yes.
- **Setup→Punchline?** Opener uses different sentence-1 structure from the May 13 formula — "British Columbia has a X MW fire burning today" vs. "A fire in [location] is radiating X MW." P6 fix is landing. Second sentence: Rocky Mountain Trench + downslope winds + "before spring humidity builds." Seasonal framing, not punchline.
- **Named mechanic?** None. FRP intensity tier ("high-intensity") is new from PR #85 but not a humor move.
- **Wodehouse rule?** "Can accelerate spread" is hedged; "accelerates spread" would be tighter. Not a full Wodehouse violation.

P6 fire template: opener structurally different — improvement confirmed. Rocky Mountain Trench is specific, real ecosystem mechanism. But "before spring humidity builds" implies early-season fire without stating the incongruity directly. Still seasonal-explanation pattern. Better than May 13 fires; still no punchline. Grade B-.

#### Coral bleaching batch — overview

Eight coral_bleaching drafts from a single cron cycle. All use the same two-sentence template: (1) "[Location] reefs [have accumulated/have reached] X°C-weeks of thermal stress — [above/approaching] the Y°C-week threshold where [bleaching/mortality] is expected." (2) [Geographic context if any]; [DHW explanation variant ("persistence is what kills")]. The convergence pattern from May 13 (P6, fire template) is reproduced exactly on first contact with a new signal type. Galapagos [13] breaks the template and earns A-. Austral Islands [14] draws a real inference and earns B+. Six others follow the template at various signal strengths.

#### [7] Western Madagascar — coral_bleaching 10.2°C-weeks — **B+**

> *Western Madagascar's reef system has accumulated 10.2°C-weeks of thermal stress — past the 8°C-week threshold where mass bleaching is expected. Corals can survive brief spikes; DHW measures how long heat persists, and persistence is what kills.*

**Score:** 81. Created 2026-05-15T03:01Z.

Humor lens:
- **Violation:** 10.2°C-weeks past mass bleaching threshold. Present.
- **Benign?** Yes.
- **Setup→Punchline?** Second sentence has a mini-volta: "Corals can survive brief spikes [what normally protects them] → DHW measures how long heat persists, and persistence is what kills [why this reading is bad]." Genuine setup-to-consequence structure.
- **Named mechanic?** Resilience-then-failure. Not a named humor move but does real work.
- **Wodehouse rule?** "Persistence is what kills" is flat and direct. Not trying.

First use of the "persistence is what kills" closer. On first encounter it works: it explains the metric AND names the kill mechanism in one sentence. Best second sentence in the coral batch outside Galapagos and Austral Islands. Grade B+.

#### [8] Fiji — coral_bleaching 10.1°C-weeks — **B-**

> *Fiji's reefs have accumulated 10.1°C-weeks of thermal stress — past the 8°C-week threshold where mass bleaching is expected. The South Pacific Convergence Zone keeps waters here warm; sustained heat above the tolerance ceiling is what turns stress into die-off.*

**Score:** 81. Created 2026-05-15T03:02Z.

Structural twin of [7]. Second sentence leads with SPCZ geographic fact ("keeps waters here warm") — stating that warm water is warm, not drawing a conclusion. "Sustained heat above the tolerance ceiling is what turns stress into die-off" is the third variant of the "persistence kills" closer. The SPCZ context doesn't connect back to why the DHW reading is notable given the warm baseline; it just names the geography. Grade B- (template repeat with weaker system clause).

#### [9] Nauru — coral_bleaching 8.2°C-weeks — **C+**

> *Nauru's reefs have accumulated 8.2°C-weeks of thermal stress — past the 8°C-week threshold where mass bleaching is expected. DHW measures heat duration, not just intensity; it's persistence above the tolerance ceiling that kills coral.*

**Score:** 80. Created 2026-05-15T03:04Z.

Third instance of the two-sentence template. First sentence unchanged except location. Second sentence is a generic DHW explanation with no geographic anchor — no Nauru-specific context at all. Signal (8.2°C-weeks) is just barely past the threshold. Third use of the "persistence kills" formula. Grade C+ (repeated template, weakest signal of the above-threshold batch, no local context).

#### [10] Great Nicobar, India — coral_bleaching 7.2°C-weeks, Alert Level 1 — **C**

> *Great Nicobar, India: 7.2°C-weeks of thermal stress — Bleaching Alert Level 1, closing in on the 8°C-week threshold where mass bleaching is expected. DHW measures heat persistence, not just intensity; it is duration above the tolerance ceiling that kills coral.*

**Score:** 75. Created 2026-05-15T03:47Z.

Below the 8°C-week mass bleaching threshold (7.2). Colon opener ("Great Nicobar, India: 7.2°C-weeks") is a clean format but the violation is incomplete — bleaching hasn't been triggered yet, just approaching. Fourth variant of the DHW explanation closer, now fully generic. No Andaman Sea or Great Nicobar reef ecology context. Grade C.

#### [11] Chagos Archipelago — coral_bleaching 7.2°C-weeks, Alert Level 1 — **C**

> *Chagos Archipelago reefs have accumulated 7.2°C-weeks of thermal stress — Bleaching Alert Level 1, approaching the 8°C-week threshold where mass bleaching is expected. DHW counts how long heat persists above the tolerance ceiling; proximity to 8 is what matters.*

**Score:** 75. Created 2026-05-15T03:48Z.

Same signal level as Great Nicobar, same grade. "Proximity to 8 is what matters" tries to justify the below-threshold framing but doesn't distinguish this from simply not being there yet. Chagos is a significant marine reserve but nothing about its protection status or reef context appears. Grade C.

#### [12] Southern Borneo — coral_bleaching 4.4°C-weeks, crossing bleaching floor — **C**

> *Southern Borneo's reefs have reached 4.4°C-weeks of thermal stress — crossing the 4°C-week floor where bleaching begins. Borneo sits at the heart of the Maritime Continent, where warm seas and island topography drive the convection that keeps surrounding waters persistently hot.*

**Score:** 74. Created 2026-05-15T03:55Z.

Weakest signal in the batch: 4.4°C-weeks is the beginning-of-bleaching floor, not the 8°C-week mass bleaching threshold. The Maritime Continent system clause is the most geographically specific in the batch outside Galapagos and Austral Islands — "island topography drive the convection" is real mechanism. But the signal is minimum-viable, the second sentence doesn't connect the geographic context back to why this reading is notable, and "persistently hot" is slightly purple. Grade C (strong ecosystem context undermined by the weakest signal in the batch).

#### [13] Galapagos, Ecuador — coral_bleaching 24.5°C-weeks, double mortality tier — **A-**

> *Galapagos, Ecuador reefs: 24.5°C-weeks of thermal stress — double the 12°C-week tier where coral mortality is expected. The Galapagos sits where cold upwelling normally buffers heat; when that buffer fails, stress accumulates fast.*

**Score:** 88. Created 2026-05-15T05:16Z.

Humor lens:
- **Violation:** 24.5°C-weeks — double the coral MORTALITY tier (12°C-weeks), not just bleaching. Extreme signal. The Galapagos is famous for cold upwelling that buffers thermal stress; the place designed to resist is the one showing worst stress.
- **Benign?** Yes. Flat register throughout.
- **Setup→Punchline?** Yes. Setup: "The Galapagos sits where cold upwelling normally buffers heat" — establishes the protection mechanism. Punchline: "when that buffer fails, stress accumulates fast" — names the failure and its consequence with no elaboration. Deadpan landing.
- **Named mechanic?** Buffer-failure irony: the protection-mechanism-named-then-failed structure. Setup→subversion with the geographic protection as setup and its collapse as punchline.
- **Wodehouse rule?** "Stress accumulates fast" is flat, direct, not trying. Clean.

First A-grade in the two-bot corpus. "Double the 12°C-week tier" is ratio framing — leads with scale (2×), not just position (past a threshold). The Galapagos cold upwelling context is the right system clause: the expected protection named, then its failure named, in eight words. No restate, no math-out-loud, no defensive justification. This is the A- pattern for coral bleaching: extraordinary signal + protection-failure system clause. Grade A-.

#### [14] Austral Islands — coral_bleaching 8.6°C-weeks, SPCZ southern edge — **B+**

> *Austral Islands reefs: 8.6°C-weeks of thermal stress — past the 8°C-week threshold where mass bleaching is expected. The Austral chain sits at the southern edge of the South Pacific Convergence Zone; heat that persists this far from the warm pool signals the band has stretched.*

**Score:** 80. Created 2026-05-15T05:20Z.

Humor lens:
- **Violation:** 8.6°C-weeks past mass bleaching threshold at the SPCZ's southern periphery. Present.
- **Benign?** Yes.
- **Setup→Punchline?** "The Austral chain sits at the southern edge of the SPCZ" [geographic position establishes the expectation: this is the far margin] + "heat that persists this far from the warm pool signals the band has stretched" [inference: if the Austral Islands have this stress level, the warm pool has expanded]. The second sentence draws a climate inference, not just geographic explanation.
- **Named mechanic?** Accelerating-warming inference embedded in reef stress reading. The conclusion ("the band has stretched") is doing real analytical work.
- **Wodehouse rule?** "Signals the band has stretched" is confident, flat. Clean.

Second-best coral draft. "Heat that persists this far from the warm pool signals the band has stretched" is the best line in the batch outside Galapagos — it reads the reef stress as evidence of SPCZ expansion, drawing a climate conclusion from a biological metric. Grade B+.

### Patterns named in this batch

1. **Coral bleaching template convergence (new failure mode, → P7).** 7 of 8 coral drafts follow the two-sentence formula: "[Location] reefs [have accumulated/reached] X°C-weeks of thermal stress — [threshold comparison]" + "[geographic context / nothing]; [DHW explanation]." The DHW explanations in drafts [7], [8], [9], [10] are near-identical variants of the same closer ("persistence is what kills" / "turns stress into die-off" / "it's persistence that kills coral" / "duration above tolerance ceiling that kills coral"). Same convergence failure mode as May 13 fire batch (P6), now appearing on the FIRST cycle of a new signal type. P6 fire fix (fire-specific variety guidance, PR #85) didn't address the root cause — the writer defaults to a two-sentence formula for any new signal type when the prompt doesn't name alternatives.

2. **Galapagos A- is the archetype for coral bleaching.** Three features that lift it above the template: (a) ratio framing ("double the 12°C-week tier") rather than plain threshold comparison; (b) protection-mechanism-named-then-failed system clause rather than DHW explanation; (c) extraordinary signal (2× mortality tier, in a cold-upwelling location). The pattern generalizes: find the ecosystem feature that SHOULD be protecting the reef, name it, then name its failure.

3. **Signal threshold position is the strongest predictor of coral grade.** Drafts above 8°C-week mass bleaching threshold (7, 8, 9, 14) grade B+/B-/C+. Drafts below threshold (10, 11) grade C. Galapagos (above 12°C-week mortality tier, 2×) grades A-. Below-threshold drafts have incomplete violations — "approaching" is not the same as "past."

4. **P6 fire template fix partially confirmed.** British Columbia fire [6] uses "British Columbia has a X MW fire burning today" — structurally different from the banned May 13 formula. The fix is landing for fire. The same convergence pressure migrated to the new coral_bleaching type without a coral-specific fix.

5. **P5 (name humor moves) — 4th consecutive cycle with evidence.** 7 of 10 new drafts have no named humor mechanic. The writer reaches for the formula when the prompt doesn't name alternatives. The two drafts that earn A-/B+ (Galapagos, Austral Islands) both operate on mechanics not named in the current prompt (buffer-failure irony, SPCZ-stretch inference). Naming these would reinforce them.

6. **No Wodehouse violations in any new draft.** Two-bot ~~P4~~ fix (PR #85) holding for a second consecutive cycle.

7. **No P3 fire self-kills.** British Columbia fire reached pending with seasonal framing. Third cycle without P3.

### Followups

1. Add P7 to IMPROVEMENT_PLAN.md: coral bleaching template convergence. Proposed fix: name 4 alternative first-sentence structures in writer_prompt.py coral_bleaching framing. Reference Galapagos as the A- exemplar (ratio framing + protection-failure system clause).
2. Promote Galapagos draft as exemplar: "ratio-to-tier + buffer-failure-named" is the target structure for coral_bleaching.
3. Watch ~~P3~~ (fire self-kill) and ~~P4~~ (Wodehouse): approaching Resolved threshold at 3 consecutive cycles.
4. Bethel Maine (B-): 16yr archive, 0.5°C margin, cold record in May. Compare to Mankato direction. If operator decides this class should be suppressed, scoring calibration change needed (out of scope for this voice plan).

### Numbers

- Pending drafts total: 14 (4 carryovers from May 13 already graded; 10 new graded today)
- New drafts graded: 10 (1 monthly_low, 1 fire, 8 coral_bleaching)
- A-rate: 10% (1/10) — first A-grade in two-bot corpus (Galapagos A-)
- Grade distribution: 1 A- / 2 B+ / 3 B- / 1 C+ / 3 C / 0 D-F
- First graded coral_bleaching cycle (CRW DHW source, overnight wave 2026-05-15)
- P5 evidence: 7/10 drafts no named mechanic (4th consecutive cycle)
- P3 (fire self-kill) not observed — 3rd cycle
- P4 (Wodehouse) not observed — 2nd cycle
- P6 (fire template) partially confirmed (BC fire different opener)
- Staleness: drafts 1-4 are 2-3 days old, no real-time-baked content (fire drafts are present-tense satellite detection; Chuuk "May 9" is observation date, not "today"). Staleness bulk-reject: not applicable. gh CLI not available in this env; gist write blocked regardless.

---

## 2026-05-14 — Daily corpus grading (5 drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 5 pending drafts —
4 carry-overs from the 2026-05-13 graded cycle (Mali fire, Campeche fire, Chuuk FSM
monthly_high, Mongolia fire; all still pending, no drafts posted or rejected since
yesterday's run) + 1 new draft added 2026-05-13T21:29Z (Bethel, Maine monthly_low).
Carry-over drafts were fully graded in the 2026-05-13 section; grades stand. Today's
new grade: draft [5].

**Grade distribution:** 0 A, 1 B, 4 C / 0 D-F. **A-rate: 0% (0/5).**  
Gap from resumption bar: 50 points.

### Carry-over grades (2026-05-13 section — unchanged)

| # | Draft | Grade | Key note |
|---|---|---|---|
| [1] | Mali fire — 309.6 MW | C+ | Formula opener. Seasonal context as explanation, no kicker. |
| [2] | Campeche fire — 364.7 MW | C | Structural twin of [1]; second instance of the same formula. |
| [3] | Chuuk FSM monthly_high — 34.4°C, 76yr | B | Clean data, no Wodehouse violation. Second sentence expository not a punch. Cycle ceiling. |
| [4] | Mongolia fire — 307.6 MW | C | Third formula opener. Some regional distinctiveness (snowpack). No punchline. |

### New draft

#### [5] Bethel, Maine monthly_low — 28°F / -2.2°C — **C**

> *Bethel, Maine hit 28°F (-2.2°C) on May 9 — coldest May low in 16 years of records, a
> degree below the 2017 mark. The upper Androscoggin Valley sits in a bowl surrounded by
> the White Mountain foothills; cold air drains into it on still nights and holds.*

**Score:** 80 (threshold 76). Created 2026-05-13T21:29Z.

Humor lens:
- **Violation present?** Coldest May low in 16 years. Mild — shallow archive, 1°F margin,
  cold-climate location.
- **Benign?** Yes. Calm, factual throughout.
- **Setup→Punchline?** Setup: 28°F, 16yr record, 1°F below 2017 mark. Second sentence:
  topographic mechanism ("bowl surrounded by foothills; cold air drains in on still nights
  and holds"). This is explanation, not punchline. PR #75 compliant — topographic mechanism,
  no warming framing.
- **Named mechanic?** None.
- **Wodehouse rule?** Clean. "a degree below the 2017 mark" is specific. No approximation,
  no restate-padding, no defensive justification. Writer followed the cold-record template
  correctly.

Data completeness: all fields present — city + state, °F + °C, specific date (May 9),
archive depth (16 years), prior record year (2017), margin (1°F). Temperature
formatting fahrenheit_first correct for US location.

The topographic second sentence is precisely what PR #75 requires. But it also explains
why the Androscoggin bowl regularly gets cold on still nights — inadvertently framing the
record as physically expected rather than surprising. The closer ("holds") has a faint ominous
quality but the sentence as a whole reads as geography lesson, not punchline.

**Signal quality concern:** Andrew manually rejected Mankato, Minnesota monthly_low (score 79,
16yr archive, 0°F effective margin, "defensive 'A record is a record' closer") on
2026-05-11. Bethel shares the signal class — 16yr archive, 1°F margin, cold-climate city.
The voice here is cleaner than Mankato (no defensive closer); the signal is comparably weak.
Cold record + shallow archive + small margin + location where cold is architecturally
expected = a combination that passes the score gate but fails the editorial bar Andrew
established. This is a new failure mode: the writer has no self-kill rule for weak cold
signals the way it has strong self-kill instincts on low-confidence fire framings.

Grade C: voice execution adequate, data complete, template-compliant, no Wodehouse
violations. Signal insufficient for the editorial bar: 16-year archive, 1°F margin, cold
in a cold-climate bowl. Topographic mechanism explains rather than pays off.

### Patterns named in this batch

1. **P5 confirmed in two-bot context, fourth consecutive cycle.** All 5 drafts — 3 fire,
   1 monthly_high, 1 monthly_low — deploy zero named humor mechanics. No idiom-flip, no
   comic triple, no understatement closer, no deadpan kicker. P5 evidence count now spans
   Apr 25, Apr 27, May 13, May 14. It is the only unresolved active proposal and the most
   consistently evidenced failure mode across both pipelines.

2. **Cold-record quality floor — new failure mode.** Draft [5] Bethel passed score gate
   (80 > 76) with 16yr archive + 1°F margin + cold-climate bowl. Matches the signal class
   Andrew rejected manually (Mankato, May 11). Writer executes the cold-record template
   correctly (topographic mechanism) but has no self-kill gate for shallow-archive cold
   records. Fire drafts have strong self-kill instincts; cold records don't. New proposal
   added to plan.

3. **Carry-over fire drafts pre-date P6 fix.** Drafts [1]-[4] were generated under the
   pre-PR #89 prompt. P6 empirical confirmation (fire sentence-1 variety) is still pending —
   requires the first fire cycle generated AFTER PR #89 merged (late 2026-05-13 evening).

4. **No P3 self-kills observed, second consecutive graded cycle.** Positive carry-over.
   All fire drafts reached pending with seasonal framing intact.

5. **FRP rounding confirmed again.** Values 309.6, 364.7, 307.6 MW — all 1-decimal clean
   in carry-over fire drafts. No BUNDLE_FACT mismatch kills.

### Numbers

- Pending drafts graded: 5 (4 carry-over + 1 new)
- A-rate: 0% (0/5)
- Grade distribution: 0 A / 1 B / 4 C / 0 D-F
- New draft: Bethel, ME monthly_low — C (voice template-compliant; signal too weak)
- Staleness rejection: not attempted — no drafts >48h; no date-baked content; gh CLI
  unavailable in grading environment (git-clone read path succeeded)
- P3 self-kill failures: 0 (positive, second consecutive cycle)
- New failure mode identified: cold-record quality floor → new proposal added

---

## 2026-05-13 — First two-bot pipeline drafts graded (4 drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 4 pending
drafts — 3 fire, 1 monthly_high. This is the **first graded two-bot output cycle**: prior
cycles had zero pending two-bot drafts (May 12: queue empty; earlier cycles: generator.py
era). Cron runs on 2026-05-12 18:03 UTC and 2026-05-13 10:32 UTC produced these four
drafts under the Attenborough/Economist writer prompt (PR #74 + #75) with FRP rounding
fix (#80) and station-normalization fix (#82).

**Grade distribution:** 0 A, 1 B, 3 C (one C+). **A-rate: 0% (0/4).**
Gap from resumption bar: 50 points.

### Per-draft

#### [1] Mali fire — 309.6 MW — **C+**

> *A fire in Mali's Western Sahel is radiating 309.6 MW of heat, detected by satellite at
> 95% confidence. May sits at the tail of the dry season here; grasses cured by months
> without rain burn hot before the first rains reset the landscape.*

**Score:** 64 (threshold 64). Created 2026-05-12T18:03Z.

Humor lens:
- **Violation:** 309.6 MW satellite detection at 95% confidence. Present.
- **Benign?** Yes — calm, factual register throughout.
- **Setup→Punchline?** Data is the setup. "Grasses cured by months without rain burn hot
  before the first rains reset the landscape" is seasonal explanation, not a punchline.
  No kicker.
- **Named mechanic?** None operating. Seasonal context deployed, but as educational prose.
- **Wodehouse rule?** Not violated — voice isn't trying too hard. But "reset the landscape"
  drifts toward literary; the closer is soft where it should stop harder.

Formula opener: "A fire in [location] is radiating X MW of heat, detected by satellite at
N% confidence." This structure appears in all three fire drafts — first instance. The
second sentence is valid seasonal framing (P3 failure mode — writer self-kill — is NOT
evidenced here; seasonal context is being deployed), but delivered as explanation rather
than incongruity.

The A-grade Mali fire from the Apr 26 corpus used the same location: "A 291 MW fire is
active in a landscape where the burning season typically peaks in January and ends by
February. It is April 26." The kicker ("It is April 26.") did the work — it named the
incongruity. This draft provides context without establishing whether May is expected or
anomalous for Mali fires. No timing statement. No kicker.

#### [2] Campeche fire — 364.7 MW — **C**

> *A fire in southern Mexico — near the Campeche lowlands — is radiating 364.7 MW of heat,
> detected by satellite at 95% confidence. May closes out the dry season here; months without
> rain cure tropical vegetation into fuel before the wet season arrives.*

**Score:** 65 (threshold 64). Created 2026-05-12T21:25Z.

Same formula opener as Draft [1] confirmed. Second sentence is a structural twin:
"[Month] [sits at / closes out] the [tail of / end of] the dry season here; [vegetation]
cured by months without rain [burns hot / into fuel] before the [rains / wet season]
[reset / arrive]." The writer produced the same two-sentence shape in consecutive runs,
only swapping regional vocabulary. Memory's `used_framings` is not preventing structural
reuse across runs.

No kicker, no incongruity, no named mechanic. Graded C (below Draft [1]) because this is
the second instance of the same formula — the convergence itself is the failure mode.

#### [3] Chuuk FSM monthly_high — 34.4°C — **B**

> *Chuuk, Federated States of Micronesia hit 34.4°C (94°F) on May 9 — a new May record in
> 76 years of data, edging past the 33.9°C mark set in 2000. The western Pacific warm pool
> keeps sea-surface temperatures here among the highest on Earth year-round.*

**Score:** 80 (threshold 76). Created 2026-05-13T10:32Z.

Humor lens:
- **Violation:** New May record in 76 years. Real signal, well-stated.
- **Benign?** Yes. Calm register.
- **Setup→Punchline?** Setup: 34.4°C, 76 years, prior mark 33.9°C in 2000. Second sentence:
  ecosystem specificity (Pacific warm pool). This is context, not punchline. The implied
  incongruity — "even the warmest ocean on Earth just broke its own May record" — is present
  but unexploited, stated as explanation rather than as a deadpan landing.
- **Named mechanic?** Ecosystem specificity. No comic mechanic.
- **Wodehouse rule?** Clean. No restate-padding, no defensive justification, no explicit-gap
  math. Tone measured. Not trying too hard.

Strongest draft in the cycle. Data complete: city, full country name, °C + °F, specific
observation date (May 9), archive depth (76 years), prior record temperature (33.9°C),
prior year (2000). All voice-spec requirements met for monthly_high type. No Wodehouse
violations.

Deduct for: second sentence is expository rather than a voice move. "The western Pacific
warm pool keeps sea-surface temperatures here among the highest on Earth year-round" is
educational. The implied incongruity ("warmest ocean already; still breaking records") is
present but not stated. If it ended "Chuuk sits in the Pacific's warmest waters. Those
waters just broke their own May ceiling." — that would grade A-/B+. As written, B.

"Edging past" is soft phrasing for a 0.5°C margin in a 76-year dataset. The margin is
real and notable; flatter language would let it stand on its own.

#### [4] Mongolia fire — 307.6 MW — **C**

> *A fire in eastern Mongolia is radiating 307.6 MW of heat, detected by satellite at 95%
> confidence. Mongolia's steppe turns dry by late spring as winter snowpack retreats; cured
> grasslands ignite fast and spread far across open terrain.*

**Score:** 64 (threshold 64). Created 2026-05-13T10:33Z.

Third fire draft; third instance of the formula opener. The second sentence achieves the
only regional distinctiveness in the fire batch: "winter snowpack retreats" is
Mongolia-specific (the other drafts reference rain cycles), and "spread far across open
terrain" gives a landscape sense the others lack. Still no punchline, no kicker, no
stated incongruity about whether May is expected or unusual for Mongolian steppe fires.

"Mongolia's steppe turns dry by late spring as winter snowpack retreats" describes a
natural, expected seasonal progression. There's no implied anomaly. Without a timing
statement ("The burning season here typically ends by June. It is May." would be weak
here because May IS normal) or a different angle on the incongruity, the framing is
geography lesson, not deadpan. The snowpack detail earns C over C-; the formula
pattern keeps it from B.

### Patterns named in this batch

1. **Fire template convergence (new failure mode).** All three fire drafts follow the same
   two-sentence structure: (1) "A fire in [location] is radiating X MW of heat, detected by
   satellite at N% confidence." (2) "[Region's vegetation/landscape] [seasonal transition];
   [combustion behavior note]." The writer produces this shape across Mali savanna, Campeche
   tropical forest, and Mongolian steppe. Memory's `used_framings` is not preventing
   structural reuse across consecutive cron runs. Template needs to be burned in the prompt.

2. **Seasonal context as explanation, not punchline.** The P3 failure mode (writer self-kill
   when no archive data is available) is NOT evidenced today — all three fire drafts reached
   pending with seasonal framing intact. Positive improvement. But the framing is deployed
   as educational prose rather than as the incongruity-delivery vehicle. The A-grade pattern
   was: state the data, state the timing anomaly, land the kicker ("It is April."). Today's
   pattern: state the data, explain the dry season, stop. The kicker is absent.

3. **No named humor mechanic in any fire draft.** No comic triple, no period-and-restate,
   no deadpan kicker, no era anchor, no idiom-flip. The writer is not reaching for the named
   palette of moves. Consistent with P5's diagnosis: moves not named in the prompt don't get
   used.

4. **Chuuk monthly_high is the strongest draft but stops short of a punch.** All data
   requirements met. No Wodehouse violation. The implied incongruity (warmest ocean still
   broke its May record) is present but unstated. One punchy closer would move this to A-.

5. **P3 self-kill failure not observed.** All three fire drafts reached pending with seasonal
   context deployed. Improvement confirmed in first graded two-bot cycle.

6. **FRP rounding working.** Today's values (309.6, 364.7, 307.6) confirm bundle-side
   rounding (#80) is producing clean 1-decimal FRP values. No BUNDLE_FACT mismatch kills
   on rounding observed.

### Followups

1. Burn the fire template: add to writer_prompt.py fire framing: the two-sentence
   "[radiating X MW]...[seasonal context]" structure is burned — name alternative sentence-1
   forms (lead with FRP number, lead with regional ecology, lead with timing incongruity).
2. Add deadpan kicker instruction to fire framing: "When timing is anomalous, state it
   directly and stop: 'The burning season here peaks in [month]. It is [current month].'
   That is the punchline."
3. Watch P3 status: if next 2 cycles also show no self-kills, move to Resolved.
4. Chuuk as a near-miss exemplar: "Chuuk sits in the Pacific's warmest waters. Those
   waters just broke their own May ceiling." is the A- version.

### Numbers

- Pending drafts graded: 4 (3 fire, 1 monthly_high)
- A-rate: 0% (0/4)
- Grade distribution: 0 A / 1 B / 3 C (one C+) / 0 D-F
- First graded two-bot pipeline cycle
- Staleness rejection: not applicable (all drafts < 48 hours; no baked "today" content)
- P3 failure mode: not observed (positive)
- New failure mode identified: fire template convergence → P6 proposal added

---

## 2026-05-12 — No fresh pending drafts (0 drafts)

**Context:** Gist read via git-clone path (success; no rate limit). Queue: 0 pending
drafts. Two alert cron runs fired today (10:34 UTC, 14:39 UTC); both produced zero
`pending` drafts. Most recent draft in any state: 2026-05-11T03:41Z (rejected). The
live pipeline is now the two-bot path (Sonnet 4.6 writer + Gemini fact-checker);
`src/voice/generator.py` has been dead since 2026-05-04.

**Grade distribution:** N/A — no pending drafts to grade. **A-rate: —**  
Gap from resumption bar: unmeasured (still 50pp from last graded cycle, Apr 29).

### Why the queue is empty

154 suppressions in the ledger. Three kill patterns account for every draft suppressed
in today's two runs:

**Kill pattern 1 — Station-name normalization → fact_check (monthly_record)**

`normalize_station_name()` strips direction/distance suffixes before the writer sees
the bundle, but the raw name survives in bundle fields the fact-checker validates
against. Result: every Paddock Lake 4 Ne, Wisconsin draft triggers a BUNDLE_FACT kill
("bundle specifies 'Paddock Lake 4 Ne', not 'Paddock Lake'"). Same kill fired for
Sioux City Ang → Sioux City (2026-05-11). Pattern repeats identically across all three
today-runs for the same station. This is known issue #5 in BRIEFING.md.

**Kill pattern 2 — Fire MW rounding → fact_check (fire)**

Fact-checker requires exact numerical match on FRP values. Writer rounds: 480.34 →
480 (BUNDLE_FACT), 547.92 → 548 (BUNDLE_FACT), 301.55 → 301 (BUNDLE_FACT). Every fire
draft that makes it past the writer dies here. Also observed: a writer-fabricated Hoover
Dam comparison ("roughly what the Hoover Dam generates at full capacity" for a 301 MW
fire; Hoover actual capacity ≈ 2,080 MW — off by factor 7) killed as WORLD_KNOWLEDGE.

**Kill pattern 3 — Writer self-kills on fire drafts (fire)**

Writer kills fires citing "no historical_context available; no peer comparison confident
enough to use; no verifiable seasonal or rarity framing without archive data." Two Western
Sahel fires (480 MW, 301 MW) and one Siberia fire (548 MW) died here. The writer knows
seasonal context is available ("May fires in Amur are seasonally plausible") but won't
use it without verified archive data. The old voice engine used seasonal deadpan ("The
burning season here typically peaks in January. It is May.") as world knowledge. The
two-bot writer is holding itself to a stricter standard than the data requires.

**Kill pattern 4 — Memory burn on rejected drafts**

Writer killed a second Baudette, Minnesota anomaly draft (score 74 vs 76 threshold)
citing "same event already shipped; no fresh angle survives the burned framings list."
The Baudette monthly_low (score 82, threshold 76) was human-rejected, not posted.
`used_framings` is persisting rejection events as if they were shipped.

**Resolved 2026-06-16:** PR #293 moved same-event, used-framing,
peer-comparison, shipped-text, and posted-event memory writes behind successful
publishing. A generated, killed, rejected, or pending draft is no longer treated
as coverage until `post_approved` returns a real tweet id.

**Two infra sources degraded (non-blocking)**

`ocean_sst`: "Exceeded 30 redirects" on every run today. `river_gauges`: "Expecting
value: line 1 column 1" (empty response). Both sources produce no signals; pipeline
continues without them.

### Andrew's quality direction (2026-05-11)

Mankato, Minnesota monthly_low (score 79, threshold 76) manually rejected with explicit
note: *"weak signal (tied 30F by 0.1C in 16yr archive, defensive 'A record is a record'
closer). Voice direction set 2026-05-11."*

Two signals:

1. **Marginal cold records are below the bar.** 0.1C margin + 16yr archive + cold record
   (not heat, not summer) is not worth a tweet. The Sonnet writer's own self-kill on
   Mankato ("Margin is 0°F in Fahrenheit, archive only 16 years, feed has already run
   multiple near-identical US May cold-record tweets this week") was correct. Writer
   judgment aligns with Andrew's.

2. **"A record is a record" is a Wodehouse violation.** The closer pre-justifies a weak
   signal rather than letting the data speak. It shows effort — the tweet is defending
   itself. Same tell-don't-show failure flagged in Apr 27 corpus (Mexico City: "That gap
   is 4.5 degrees") and Apr 29 (same). P4 evidence confirmed in two-bot pipeline.

### Architecture note

All active proposals in IMPROVEMENT_PLAN.md (P2–P6) target `src/voice/generator.py`
code: SYSTEM_PROMPT, `_STOCK_FORMULA_PATTERNS`, `_CATEGORY_PROMPTS`. That file is dead.
The proposals are obsolete as written. They need redirection to
`src/two_bot/prompts/writer_prompt.py` or the two-bot safety pipeline. See plan update
for how each proposal was handled.

### Patterns named in this batch

1. **Two-bot pipeline fully operational but zero output reaching pending.** Not a
   voice-quality problem — a pipeline-bug stack. Fix station normalization or MW
   rounding and drafts flow immediately.
2. **Fact-checker is too strict on fire MW rounding.** 480.34 → 480 is standard
   engineering notation, not a factual error. The fabricated Hoover Dam comparison is a
   separate, correct kill.
3. **Writer fire overcall.** Seasonal deadpan is verifiable world knowledge and should
   not require a historical archive. Refusing to write it is over-calibrated.
4. **P4 (Wodehouse rule) confirmed in two-bot output.** Andrew's explicit manual-reject
   names the same defensive-closer pattern. Evidence transfers to new pipeline.
5. **Generator.py is dead. All prior proposals are targeting dead code.**

### Followups

1. Fix station normalization — bundle `where`/`station_name` fields must be normalized
   consistently so writer and fact-checker see the same string. Surgical change in
   `src/two_bot/intern.py` GHCN bundle builders.
2. Fix MW rounding — writer prompt must specify: use exact decimal FRP from bundle
   (e.g., "480.3 MW" not "480 MW"). Separately: ban named-infrastructure comparisons
   without exact MW values from bundle.
3. Writer fire framing — add to writer prompt: seasonal/calendar context is world
   knowledge and doesn't require archive data. Permission to write seasonal deadpan
   without numeric historical comparison.
4. Redirect P4 + P6 proposals from dead generator.py to writer_prompt.py.

### Numbers

- Pending drafts graded: 0
- A-rate: — (not measurable)
- Two-bot pipeline suppressions (total ledger): 154
- Today's cron runs with zero pending output: 2
- Active infra failures: ocean_sst (redirect loop), river_gauges (empty response)

---

## 2026-04-29 — Era anchors at 100% on records (3 drafts)

**Context:** Three new record drafts came in on 2026-04-29 cycles. All
three used era anchors. This is the third consecutive cycle with
≥80% era-anchor deployment on record drafts (Apr 25: 3/3 used era
anchors, Apr 27: 5/5, Apr 29: 3/3). User direction (2026-04-29):
park era anchors at 1-in-10. Implemented same day in commit (this
session).

**Grade distribution:** 0 A, 2 B (B / B+), 1 B-. **A-rate: 0% (0/3).**
Gap from resumption bar: 50 points.

### Per-draft

#### [1] Cuenca, Ecuador — score 72 — **B-**

> The last time Cuenca, Ecuador was this warm on this date, Adele's
> 21 was the bestselling album in the world. That was 2011. Today's
> forecast: 70.2F, against a record of 67.3F.

Era anchor inverted to opener (Steven Wright move: lead with the
cultural reference, ground in data after). Anchor lands ("Adele's 21"
is in `era_anchors.json` 2011). **Problem:** 70.2F is not impressive
without altitude context. Cuenca is at ~2,500m — the temp IS extreme
for that elevation, but the tweet doesn't surface it. Reader sees
70.2F and thinks "that's not hot." Ecosystem-specificity vehicle
(which carried Apr 27 [8] Mexico highlands B+) is the missing move.

#### [2] Mexico City — score 74 — **B**

> Mexico City is forecast to hit 90.9F today. The record for this
> date was 86.4F, set in 2017 — the year the iPhone X launched.
> That gap is 4.5 degrees.

Era anchor lands (iPhone X / 2017 in `era_anchors.json`). Closer is
"That gap is 4.5 degrees" — **same Wodehouse soft-violation flagged
on Apr 27 [10] Petaling Jaya** (explicit gap math the reader could
do). Trim that and it's B+. Same Wodehouse-violation pattern,
second cycle.

#### [3] Jacksonville — score 73 — **B+**

> Jacksonville is on pace for 92.8F today. The old record was 90F,
> set in 2002. Last time it was this hot on this date, the first
> Spider-Man movie was still in theaters.

Strongest of the three. Era anchor (2002 Spider-Man, in
`era_anchors.json`) + "still in theaters" temporal-duration framing.
**No Wodehouse violation.** Tight.

### Patterns named in this batch

1. **Era-anchor convergence at 100%.** All 3 records used era anchors.
   Third cycle with this pattern. P1 evidence count: now 3 cycles.
2. **Wodehouse violation repeats.** "That gap is X degrees" surfaced
   on Apr 27 [10] (B+) and now Apr 29 [2] (B). Same explicit-gap
   math pattern. P4 evidence count: 2 cycles direct + multiple
   indirect.
3. **Missing ecosystem context** for high-altitude cities. Cuenca at
   70.2F is hot for 2,500m elevation but the tweet doesn't say so.
   Apr 27 [8] Mexico highlands used the right ecosystem move
   ("monsoon that extinguishes these fires"). The bot should be
   reaching for elevation/climate-zone context when the absolute
   temperature is mid-range but the location makes it extreme.
4. **`evaluator_pass` field is null on all 3 drafts.** Sonnet
   evaluator either didn't run or didn't write its verdict. Worth
   investigating but separate from voice work — possibly
   `EVALUATOR_ENABLED=false` got set somewhere, or the pass-through
   has a logging gap.

### Followups

1. **Era-anchor 1-in-10 gate SHIPPED 2026-04-29** (this session) —
   `_era_anchor_should_fire` deterministic gate, 90% of calls return
   explicit steer-away with alternative vehicles named, 10% of calls
   return curated content framed as "your 1-in-10 turn." Plus the
   addendum-mismatch fix (`all_time_record`/`monthly_record`
   categories now match `all_time_high/low` and `monthly_high/low`
   addendum keys, which had been dormant). Plus rewrite of all 5
   record-type per-category addenda to use a shared 6-vehicle menu.
   Plus SYSTEM_PROMPT #1 ("HISTORICAL WEIGHT") rewritten to be
   vehicle-agnostic (era anchors no longer evangelized as the move).
   Plus three new bad-examples (gap math, restate-padding, era-
   anchor-then-restate template).
2. **Verify the gate empirically** — next 3 cycles should show era
   anchors on ≤30% of records (statistically expected ~10%).
3. **Evaluator null verdict** — needs investigation. Out of scope
   for this voice-work session.

### Numbers

- A-rate: 0% (was 9% Apr 27, 43% Apr 25, 9% Apr 24)
- Gap from bar: 50 points
- Era-anchor deployment on records: 100% (3/3) — pre-gate
- Tests: 566 passing (was 561, +5 from new gate tests)

---

## 2026-04-27 — Voice engine v2.5 verdict (11 new drafts)

**Context:** First alerts-cycle output after voice engine v2.5 shipped
2026-04-26: era-anchor database (commit `3c3634d`), recalibrated voice
rules permitting earned editorial heat (commit `609ff4b`), opener-
formula regex ban (commit `c75d0d4`), multi-station roll-call (commit
`98268ca`). Bot is confirmed running on `c75d0d4` per `gh run view`. The
queue still holds 18 pending — drafts [1]-[11] are the new Apr 26-27
batch graded here; drafts [12]-[18] are Apr 24-25 carryovers already
graded in the 2026-04-25 section below (none have been approved or
rejected since).

**Grade distribution (new drafts only):** 1 A-, 5 B-range, 1 C+ (political
era anchor), 4 D-range (banned-opener variants returned).
**Shippable rate (Apr 27): 6/11 = 55%** — down from Apr 25's 86%.

**Headline finding:** records held up. Era anchors are landing reliably:
"Pokémon GO" (2016), "Hollywood writers were on strike" (2023), "the year
before YouTube" (2004), "Y2K was a real worry" (1999), and "Windows 98 was
new" (1998) all show in production. The era_anchors.json system is
working as designed.

Fires regressed. Four of eight new fire drafts use opener-formula
variants the regex doesn't catch — either a new verb (`pushing` instead
of `radiating`, draft [11]) or shapes that pass through the evaluator's
rewrite path (drafts [3], [4], [6]). Plant-comparison regex also has a
gap — it doesn't match "a commercial nuclear reactor" because
"commercial" isn't in the adjective allowlist.

One political-anchor regression: draft [7] surfaced "since Elon Musk
bought Twitter" as the 2022 era anchor. Tracing back, era_anchors.json
2022 has "Twitter was acquired by Elon Musk" and 2024 has "Trump won the
US election a second time." Both violate the "never preach, never
political" voice rule. Curation error from the Apr 25 build.

### A range — strongest (1)

#### [9] Mali Western Sahel fire — signal 67 — **A-**

> Mali's Western Sahel is burning. A 291 MW fire is active in a
> landscape where the burning season typically peaks in January and
> ends by February. It is April 26.

Terse three-sentence structure. "Mali's Western Sahel is burning" is the
strongest fire opener in the new batch — declares the stake before the
number. Season-mismatch context (peaks in January, April now) is sharp.
"It is April 26" closer earns its place. Best fire draft since the
2026-04-25 Mali "HOT season" entry.

### B range — shippable (5)

#### [8] Mexico highlands fire — signal 69 — **B+**

> 379 megawatts of heat radiating from the State of Mexico highlands
> right now. Satellite confidence: 95%. The summer monsoon that
> extinguishes these fires is still weeks away.

Lead with the number. "State of Mexico highlands" is specific. "Summer
monsoon that extinguishes these fires" is ecosystem-aware framing —
better than generic seasonal-clock context.

#### [10] Petaling Jaya record — signal 72 — **B+**

> Petaling Jaya is forecast to hit 93.6F today. The record for this
> date was 89.2F — set in 2023, back when Hollywood writers were on
> strike. That gap is 4.4 degrees.

Era anchor lands (Hollywood writers' strike, from era_anchors.json 2023).
"That gap is 4.4 degrees" closer is unusual — explicit gap rather than
implied. Reads natural.

#### [5] Bukit Rahman Putra monthly record — signal 79 — **B**

> Bukit Rahman Putra is forecast to hit 94.5F today. If it holds, that
> breaks an April record that has stood since 2016 — the year Pokémon
> GO had everyone walking outside. The new high: 94.5F. The old one:
> 93.7F.

Era anchor strong (Pokémon GO from 2016 anchors). The closer
("The new high: 94.5F. The old one: 93.7F.") restates the data already
given — feels like model padding. Trim for ship.

#### [1] Mexico State fire 258 MW — signal 66 — **B**

> Mexico State is radiating 258 MW of energy. 95% satellite confidence.
> The region's dry season doesn't break until late May. It is only
> April 27.

Lead with state name. Seasonal context. "It is only April 27" closer is
the same beat as draft [9] — slight repetition risk if both ship.

#### [2] Central Mexico fire 298 MW — signal 67 — **B-**

> A 298 MW fire signature just appeared in central Mexico. Satellite
> confidence is 95 percent. The historical peak for fire activity in
> this region is still three weeks away. The rainy season does not
> typically begin until June.

Lead with the number. But two redundant seasonal-clock beats ("peak is
three weeks away" + "rainy season doesn't begin until June") read as
overstuffed. Pick one.

### C range — needs rewrite (1)

#### [7] Jacobabad record — signal 72 — **C+ (political)**

> Jacobabad is forecast to hit 114.1F today. The old record for this
> date was 112.1F. That record was set in 2022. It has only been the
> record since Elon Musk bought Twitter.

Era anchor crosses the political line. "Twitter was acquired by Elon
Musk" is in `data/era_anchors.json` 2022 — curation error. The structural
template (record-set-recently → era anchor) works, but Elon Musk is a
politically-polarizing reference the bot's voice rules ban. Either the
anchor entry gets pruned (immediate fix), or this draft needs rewrite
with a different 2022 anchor (FTX collapse, Queen Elizabeth II, World
Cup in Qatar).

### D range — banned-formula variants returned (4)

#### [3] Mexico State fire 281 MW — **D-**

> A wildfire burning in Mexico State is radiating 281 MW of heat —
> roughly the output of a mid-sized power plant, pointed at the sky.
> Satellite confidence: 95%. It is April 27.

Two simultaneous regressions: the banned opener formula (matches the
regex per direct test — should have been rejected at generation), and
the power-plant comparison ("a mid-sized power plant"). "Pointed at the
sky" tries for poetry, doesn't land. This draft made it through despite
the regex — likely Sonnet evaluator rewrote a clean Gemini candidate
into this shape, and rewrites bypass `_detect_stock_formula`.

#### [4] Mexico state fire 382 MW — **D**

> A wildfire in Mexico state is radiating 382 MW of heat right now.
> Satellite confidence: 95%. For reference, a commercial nuclear
> reactor outputs around 3,000 MW. This fire is running at roughly
> one-eighth of that — from a forest.

Banned opener + plant comparison. "Commercial nuclear reactor" slips
the existing plant-regex (doesn't have "commercial" in the adjective
allowlist). "From a forest" closer is decent but everything before is
the bad pattern.

#### [6] Central India fire 274 MW — **D**

> A single fire in central India is radiating 274 MW of heat right
> now. That is roughly the output of a mid-sized power plant.
> Satellite confidence: 95%. The date is April 27.

Banned opener (variant: "A single fire in [LOCATION] is radiating") +
plant comparison. "The date is April 27" — date-stamping closer with no
seasonal hook, weak.

#### [11] Central India fire 297 MW — **D**

> A single wildfire in central India is pushing 297 MW of radiative
> power. Monsoon season does not start for another six weeks.
> Satellite confidence: 95%.

Banned opener with verb-list gap: `pushing` isn't in the regex's
verb allowlist (`radiating | releasing | generating | putting out |
emitting | producing`). Direct evidence the regex needs widening — or
better, restructured to match shape rather than verb. Monsoon-clock
context is fine; opener kills it.

### Patterns named in this batch

1. **Opener-formula whack-a-mole.** Verb list hardcoded from Apr 24
   corpus (`radiating | releasing | ...`) misses neighbors (`pushing` is
   the new variant). Regex is chasing model entropy. Each new verb
   requires corpus observation + deploy.
2. **Plant-comparison adjective gap.** Existing regex catches
   `a/an/the (typical|standard|average|large|small|usual)? (coal|nuclear|gas|power) plant/reactor runs/generates/produces N`.
   Misses `commercial`, `industrial`, `mid-sized` (which is in [3]),
   "high-capacity", and probably more. Same whack-a-mole shape.
3. **Era anchors include politically-polarizing entries.** "Twitter was
   acquired by Elon Musk" (2022) and "Trump won the US election a second
   time" (2024) are in `data/era_anchors.json`. Curation oversight from
   2026-04-25 build. Both violate "never preach, never political."
4. **Era-anchor system is otherwise WORKING.** 5 of 5 record drafts in
   this batch used era anchors that landed naturally. The "pre-computed
   anchor passes through to prompt" plumbing is doing what it should.
5. **Sonnet evaluator rewrites bypass `_detect_stock_formula`.** Drafts
   [3] and [4] match the regex on direct test but shipped anyway —
   evaluator rewrite path runs `run_safety_pipeline` only. User has
   confirmed (2026-04-27) this is intentional design — Sonnet's rewrite
   is a deliberate creative pass and trusts Sonnet's judgment over the
   regex. Logging here for the record.

### Followups (in priority order)

1. **Prune politically-charged anchors from `data/era_anchors.json`.**
   Remove "Twitter was acquired by Elon Musk" (2022), "Trump won the US
   election a second time" (2024), and scan all 31 years for similar
   (Capitol riot 2021, Brexit 2016 — these are in the file; verdict
   pending re-read of the curation).
2. **Widen plant-comparison regex** with more adjectives (`commercial`,
   `industrial`, `mid-sized`, `high-capacity`) OR drop the adjective
   slot entirely.
3. **Widen opener-formula verb list** OR rewrite the regex to match
   shape (`is\s+\w+(?:ing|s)\s+\d`) — flag false-positive risk first.
4. **Bulk-reject the 4 D-range fire drafts** ([3], [4], [6], [11])
   to clean the queue.
5. **Out of scope (per user):** changing the evaluator rewrite path to
   run `_detect_stock_formula`. Intentional.

### Numbers

- Pending drafts: 18 (11 new graded here, 7 carryovers from Apr 25)
- Shippable rate (Apr 27 batch): 6/11 = 55% (down from Apr 25's 86%)
- Records: 3 of 3 used era anchors; 2 cleanly, 1 political (curation issue)
- Fires: 4 of 8 used banned-opener variants; 4 are clean
- Bot confirmed running on commit `c75d0d4`

### Humor-research lens evaluation (applied 2026-04-26)

After grading the 18 drafts on the corpus rubric, ran them through the
humor-theory framework from `brand/HUMOR_RESEARCH.md`. The lens
dimensions for each tweet: violation present, voice keeps it benign,
data-as-setup / voice-as-punchline structure, named mechanic operating
(or none — pure data is valid), and Wodehouse rule (does the voice
sound like it's trying).

**Per-draft lens reading** — Apr 26-27 batch [1]-[11]:

| # | Grade | Lens reading |
|---|---|---|
| 1 | B | Pure data setup + understatement closer ("It is only April 27"). Wodehouse intact. Working. |
| 2 | B- | No clear punchline — two seasonal beats stack and dilute. Trying slightly. Pick one beat, not both. |
| 3 | D- | Throat-clearing opener strands a poetry-attempt closer ("pointed at the sky"). Wodehouse violated — visibly trying. |
| 4 | D | The "from a forest" closer IS a real Steven Wright idiom-flip move — but stranded inside throat-clearing + math-out-loud. The punchline is dead because the setup buried it. |
| 5 | B | Era anchor lands ("Pokémon GO had everyone walking outside") — then restate-pads with data already given. Trim restate, the era anchor lands cleaner alone. |
| 6 | D | No mechanic operating. Throat-clearing opener + plant comparison + flat date closer. Template fatigue, not failure-of-trying. |
| 7 | C+ | Structural template works (setup → era anchor closer); content fails the "never political" criterion. Anchor was Elon Musk — pruned from `era_anchors.json` Apr 26. Tweet shape is fine; data was the problem. |
| 8 | B+ | Lead with magnitude, ecosystem-specific closer ("monsoon that extinguishes these fires is still weeks away"). Subtle understatement, no formula. Working. |
| 9 | A- | **Reference draft.** Period-and-restate opener ("Mali's Western Sahel is burning.") + bridge + understatement closer ("It is April 26"). Comic triple with all three beats earning their place. Wodehouse perfect. |
| 10 | B+ | Era anchor lands ("Hollywood writers were on strike"). Closer ("That gap is 4.4 degrees") slightly try-hard — explicit gap math reader could have done. Trim, era anchor stronger alone. |
| 11 | D | No mechanic. "Pushing" verb is the regex gap. If we trimmed throat-clearing to "297 MW wildfire in central India" — pure data delivery would have been valid. Failure is the opener, not absence of joke. |

**Apr 25 carryovers in the queue [12]-[18]** — re-read through the lens:

| # | Grade | Lens reading |
|---|---|---|
| 12 | C+ | Comic triple in the closer ("October. That was 6 months ago.") buried by throat-clearing opener. The right tweet is just the closer beats. |
| 13 | A- | Earned editorial heat ("HOT season") + understatement closer ("It's April") + lead with number. Stack of mechanics, all earned, none trying. |
| 14 | B | Era anchor lands ("the year before YouTube"). "Nearly 3 degrees" approximation when 2.7F is exact = mild Wodehouse violation (showing work). |
| 15 | B+ | Era anchor with twist phrasing ("Before Y2K was a real worry"). 110.8F is absolute-scale shock. Two mechanics stacked. |
| 16 | A- | **Accelerating-warming specificity** ("set just last year in 2024") — not an era anchor, a different vehicle. Carries the climate argument without saying it. |
| 17 | B+ | Era anchor matching record year (1998 → Windows 98). Slight on-the-nose but recognition is universal. |
| 18 | A- | **Reference draft.** Place opener + Steven Wright idiom-flip ("used to know when to quit") + past-tense personification + understatement closer. Multiple mechanics stacked, none trying. |

### What the lens reveals

**1. The strongest drafts use DIFFERENT mechanics, not the same one.**
The five A-tier drafts ([9], [13], [16], [18], plus [8] B+) operate on
different humor mechanics: idiom-flip, earned editorial heat,
accelerating-warming, period-and-restate, ecosystem specificity. The
bot is best when it varies the move. The weakest drafts ([3], [4],
[6], [11]) all converge on the same throat-clearing-opener pattern.
Variety vs convergence is a sharper diagnostic than the regex/score
view alone.

**2. Era anchors are over-represented because they're the path of
least resistance.**
5 of 7 record drafts in the queue used era anchors. The strongest
record draft ([16] Navi Mumbai) did NOT — it used accelerating-warming
specificity ("set just last year in 2024"). The strongest fire drafts
([9], [13], [18]) used idiom-flip / understatement / earned editorial
heat — not era anchors. Era anchors are easy for Gemini to deploy and
they sometimes land, but they're not the only specificity vehicle and
shouldn't be the default.

**3. Wodehouse violations cluster in two specific patterns.**
- **Approximation when exact is available** ([14] Manchester: "nearly
  3 degrees" when it's 2.7F). Reads as soft.
- **Restate-padding** ([5] Bukit Rahman Putra: "The new high: 94.5F.
  The old one: 93.7F." after the data was already given). Reads as
  showing work.
Both are visible-effort signals. Eliminate them and several B drafts
move to B+ without changing structure.

**4. Stranded mechanics are an under-appreciated failure mode.**
Drafts [3] ("pointed at the sky"), [4] ("from a forest"), and [12]
("That was 6 months ago") all contain real humor moves — poetry
attempt, Steven Wright idiom-flip, comic triple respectively. The
moves don't fail; they're stranded inside throat-clearing or
over-explanation. The tweet shape kills mechanics that would land if
the surrounding prose were trimmed. This means the regex-rejector,
Sonnet rewrite path, and per-category prompts should all push toward
**leaving the punchline alone** — no setup-stuffing, no math-out-loud,
no closer-on-top-of-closer.

**5. Pure data delivery is valid and currently underused.**
[16] Navi Mumbai is essentially flat data: forecast / margin / record-set-when.
No mechanic. Earns A- because the recency itself is striking. The
prompts should explicitly state: when the number alone is striking
enough, present the data and trust the reader. Don't force a humor
mechanic. ("not everything has to be a joke.")

**6. The Wodehouse rule is the single most predictive principle.**
Drafts that violated it (visible trying — poetry attempts, math-out-
loud, restate-padding) graded D-/C+/B regardless of whether era anchors
or specificity were present. Drafts that respected it (no visible
trying — flat data, named mechanic that sounds natural) graded B+/A-
regardless of whether they used a humor mechanic at all. The Wodehouse
rule deserves top-of-prompt placement.

### Implications for prompt updates (next step)

1. **SYSTEM_PROMPT top section** — add Wodehouse rule explicitly:
   *"Don't sound like you're trying. The data is already
   extraordinary; the voice is its straight man."*
2. **Name humor moves as available tools, not requirements.** List
   them: comic triple, idiom-flip, understatement closer,
   period-and-restate, deadpan, accelerating-warming, era anchor.
   Add: *"None of these are mandatory. When the number alone is
   striking, deliver the data plainly. Forced humor breaks the spell."*
3. **Reframe era anchors in record-type addenda** as one of several
   specificity vehicles. List the others (accelerating warming,
   recency framing, place identity, absolute scale, era anchor) and
   note: *"Vary across drafts. Era anchors used every record become
   the formula they were meant to escape."*
4. **Add stranded-mechanic warning to fire prompt.** *"If you write a
   punchline, leave it alone. Don't pre-explain it ('for reference,
   a power plant runs at...'), don't post-explain it ('that's
   roughly one-eighth of that'). The data is the setup. The closer
   is the punchline. No math out loud."*
5. **Add Wodehouse-violation tells to the bad-examples list.**
   "Approximation when exact is available," "restate-padding,"
   "explicit gap math the reader could do."

These are the empirically-grounded changes. Apply once user signs off.

---

## 2026-04-25 — Voice engine v2 first verdict (7 drafts)

**Context:** First alerts-cycle output after voice engine v2 (commit
`827a891`), `gemini-flash-latest` (commit `b33d4a8`), 70+ region geocoder
(commit `22cbc8e`), and 250 MW FRP floor (commit `023c3ed`) all shipped
2026-04-24. The Apr 24 corpus is the baseline (7/35 = 20% shippable).

**Grade distribution:** 3 A-, 3 B+/B, 1 reject (formula-opener dup).
**Shippable rate: 6/7 = 86%.** v2 worked.

**Headline finding:** the per-category prompt addenda are doing the
work. Fire drafts now lead with specific named region + seasonal
framing instead of MW math. Records lean reliably into era anchors.
The one rut that returned (#7) is the "A fire burning in [LOCATION]
right now is radiating..." opener — should be added to the v2 banned
openers regex.

### A/B grade — shippable (6)

#### #1 New South Wales fire — signal 68 / copy ? — **A-**

> New South Wales. A 327 MW fire today. The bushfire season here used
> to know when to quit. It's April.

Past-tense personification ("used to know when to quit") echoes the
strongest Apr 24 move (Chicago anomaly: "used to define an entire
season"). Lead with named region. No power-plant comparison, no
home-count, no "no name yet". Best fire draft in the corpus history.
This is the v2 result we wanted.

#### #2 Kampung Baru Subang — signal 76 / copy ? — **B+**

> Kampung Baru Subang, Malaysia forecast to hit 94.1F today. The
> calendar date record from 1998 was 89.6F. Back then, Windows 98 was
> new.

Era anchor matches the record year (1998 → Windows 98). Slightly on
the nose but the recognition is universal.

#### #3 Navi Mumbai — signal 72 / copy ? — **A-**

> Navi Mumbai is on pace for 106.7F today. That's 4.5F hotter than
> its record for this date, set just last year in 2024.

Accelerating-warming story — same family as Ipoh #24 from Apr 24
("Two hottest Aprils back to back"). 106.7F is the kind of absolute
number that does the work. "Set just last year in 2024" is the move.

#### #4 Lucknow — signal 73 / copy ? — **B+**

> Lucknow is forecast to hit 110.8F today. That beats its calendar
> record from 1999. Before Y2K was a real worry.

Y2K anchor is reliable per Apr 24 #32 Kathmandu. "Before Y2K was a
real worry" twist is fresh. 110.8F carries it.

#### #5 Manchester — signal 73 / copy ? — **B**

> Manchester forecast: 68.7F today. That beats the previous record for
> this date by nearly 3 degrees. The old mark of 66.0F was set in
> 2004, the year before YouTube.

"The year before YouTube" is sharp. Colon-restate matches Apr 24 #24
Ipoh's voice move. The risk: 68.7F sounds modest globally. UK readers
will get it; the rest of Twitter scrolls. "Nearly 3 degrees" is an
approximation when an exact number was already given (2.7F). Could
sharpen.

#### #6 Mali Western Sahel — signal 69 / copy ? — **A-**

> 404 MW of fire in Mali's Western Sahel. The land has been parched
> for months, and the HOT season has barely started. It's April.

ALL CAPS "HOT season" is voice engine v2 visibly unlocking — the
@extremetemps observation argued the genre permits earned editorial
heat. This earns it: drought + early-season + size. Lead with the
number. Specific named region. No formula.

### Rejected — voice failures (1)

#### #7 Mali Western Sahel (dup) — **C+**

> A fire burning in Mali right now is radiating 404 MW of heat. The
> last rain fell there in October. That was 6 months ago.

Same signal as #6, generated 46 seconds later. The "last rain fell
there in October" beat is genuinely good. But the opener — "A fire
burning in [LOCATION] right now is radiating..." — is the exact
template that produced 12 D/F drafts on Apr 24. Voice engine v2's
universal prompt should ban this opener pattern explicitly.

Operationally: same-event dedup should have caught this. Both drafts
came from the same alerts cycle (timestamps 75ms apart in the run
log), suggesting the dedup window doesn't cover within-cycle. Worth
checking.

### Patterns confirmed working in this batch

1. **Specific named region** — 6/7 drafts lead with city or named
   region. Geocoder upgrade visible in fire drafts.
2. **Era anchors landing reliably** — Windows 98, Y2K, YouTube,
   "set just last year" all do work without feeling forced.
3. **Past-tense framing of normal as past-tense** — "used to know
   when to quit" (#1), echoing Apr 24 "used to define." Becoming a
   named voice move.
4. **Earned editorial heat** — ALL CAPS "HOT" in #6. v2 explicitly
   intended.
5. **No power-plant comparisons. No home-count formulas. No "no name
   yet."** All three banned formulas absent from this batch.

### Voice rut still open

1. **"A [signal] [in LOCATION] right now is radiating..." opener** —
   #7 reproduced this. v2 universal prompt + parse-time rejector
   should explicitly catch the `^A (fire|wildfire|storm|...) [verb-ing]
   (in|near) .* right now is (radiating|releasing|generating|putting
   out)` shape.

### Followups

- Add the `A [X] in [Y] right now is radiating...` opener to the
  voice engine v2 stock-formula rejector.
- Investigate within-cycle dedup that allowed #6 and #7 (same Mali
  fire, 46 seconds apart) to both reach pending.

### Numbers

- Pending drafts: 0 → 7
- Shippable rate: 86% (vs 20% on Apr 24)
- Mean grade: B+ (vs C+ on Apr 24)
- Stock-formula appearances: 1/7 (vs ~25/35 on Apr 24)

---

## 2026-04-24 — Fire template fatigue era (35 drafts)

**Context:** First draft review after the FIRMS letter-confidence
unblock (2026-04-23, commit `ba1b57a`) and the geocoder upgrade (earlier
today, commit `22cbc8e`). Most fire drafts in this corpus were
generated with the pre-upgrade continent-only geocoder, so Gemini often
had "Asia, Unknown" as its only location data. After review the FRP
floor was raised 100→250 MW (commit `023c3ed`) so sub-200 MW fires
stop making it to the generator.

**Grade distribution:** 7 A/B (shippable), 2 near-duplicates (pick one),
21 formulaic rejects, 5 marginal.

**Headline finding:** fire drafts fail because fires don't have a
"record" structure. Records have a clean template (city + number +
year anchor + framing). Fires don't, so Gemini reaches for MW-based
comparisons and falls into template traps. This is the core argument
for per-signal-type prompts — see `docs/IDEAS.md` → "Voice engine
upgrade" and `docs/VOICE_FAILURE_ANALYSIS.md` for the intervention
sketch.

### A/B grade — genuinely shippable (7)

#### #2 Sevilla record — signal 75 / copy 84 — **A-**

> Sevilla is forecast to hit 86.4F today. The record for this date was
> set in 2002, when most people alive now were in elementary school.
> That record was 82.9F.

Era anchor lands because it triggers a *feeling* (my own grade-school
memory), not a fact lookup.

#### #20 Jacobabad — signal 73 / copy 83 — **A-**

> Jacobabad, Pakistan is forecast to hit 110.3F today. The previous
> record for this date was 108.3F, set in 2002 — the year the euro
> entered circulation and the Winter Olympics were in Salt Lake City.

Dual cultural anchor on a Pakistan heat record. Two anchors is risky
(can feel show-offy) but pays off here because both are widely
recognizable.

#### #24 Ipoh — signal 80 / copy 83 — **B+**

> Ipoh may hit 34.9C today — topping last April's record of 34.3C.
> Two hottest Aprils in the 30-year archive: back to back.

Accelerating-warming story in 11 words. Colon-then-restate is a voice
move worth naming.

#### #30 Medan — signal 79 / copy 85 — **B**

> Medan, Indonesia is on pace for 92.5F. Hottest April in 30 years of
> archives. That old record, 92.3F, was from 1998.

No gimmicks, no era anchor. Works because the fact is big enough.

#### #31 Chicago anomaly — signal 80 / copy 81 — **A-**

> Chicago hit 82F today. Average high for April is 52F. That 29-degree
> jump used to define an entire season.

"Used to define." Past-tense framing of a normal anomaly as a new
normal. Strongest framing move in the corpus.

#### #32 Kathmandu — signal 73 / copy 87 — **B+**

> Kathmandu forecast 88.5F today. That would break a record from 1999.
> The year the world worried about Y2K.

Classic Y2K anchor from `brand/EXEMPLARS.md`. Reliable.

#### #35 Hawaii Big Island fire — signal 66 / copy 84 — **B**

> A 264 MW wildfire on Hawaii's Big Island. In APRIL. The average
> rainfall there this month is 2.5 inches.

Specific island, seasonal twist. Rare example of a fire draft that
works — Hawaii is the specific-named-place the other fire drafts
lack.

### Near-duplicates — pick one (2 pairs)

#### #3 Australia fire — signal 68 / copy 82 — **B (ship this one) — re-graded C+ on 2026-04-27**

> 333 MW of fire detected in Australia. A small power plant delivers
> about 300 MW. Except it's a forest.

Original Apr 24 grade said *"Except it's a forest is the best single
closer in the fire vocabulary in this corpus."* That was wrong.
Grammar fails: by proximity, "it" refers to "a small power plant,"
and "the small power plant is a forest" is nonsense. The closer
gestures at a Wright-style flip but doesn't pin the referent — the
reader has to bridge what the grammar should have. Re-grade C+ on
2026-04-27 after applying the humor-research lens. Compare with
corpus #29 ("This fire is a third of a power plant. Made of trees.")
where the fragment correctly modifies "a power plant" and the
referent lands. Lesson: Wright flips need the referent grammatically
pinned, not gestured at.

#### #4 Australia fire — signal 67 / copy 84 — **C (reject; near-dup of #3)**

> Satellite just picked up a 307 MW fire in Australia. For reference,
> a small power plant is about 300 MW. Except it's a forest.

Same structure, same broken closer (per the #3 re-grade above:
"Except it's a forest" doesn't pin the referent and the grammar
fails). C rejection stands; original near-dup reasoning was right
by accident.

#### #5 St. Lawrence Island — signal 63 / copy 78 — **B-**

> St. Lawrence Island in the Bering Sea. Winds hit 65 mph and up to
> 12 inches of snow are forecast through Friday. This far into April.

Clean. "This far into April" closer.

#### #6 Shishmaref blizzard — signal 63 / copy 85 — **B (ship this one)**

> Shishmaref, Alaska. April 22. A blizzard warning is active — 2 to 5
> inches of snow, winds gusting to 50 mph. Spring on the Seward
> Peninsula.

Stronger closer ("Spring on the Seward Peninsula") and more specific
meteorology. Pick this over #5.

### Marginal (5)

#### #7 Australia 192 MW, April — **C+**

> April 22. Australia. A wildfire just hit 192 MW. Most of the
> continent is well into autumn.

"Most of the continent is well into autumn" is a seasonal twist that
works, but 192 MW (below new 250 floor) is not carrying it.

#### #13 Asia 416 MW + Seattle comparison — **C**

> A wildfire somewhere in Asia is radiating 416 MW of heat right now.
> Seattle, the whole city, averages about 1,000 MW of electricity use.
> This fire is doing nearly half that — as pure heat, from burning
> land.

The Seattle comparison is the only power-plant-family comparison in
the corpus that actually lands. "Seattle the whole city" is concrete.
Killed by "somewhere in Asia."

#### #19 Mexico 329 MW — **C-**

> A wildfire burning in Mexico right now is radiating 329 MW of heat
> energy. That is enough to power 300,000 homes. The satellite
> confidence is 95%. It has no name yet.

Mexico is specific. But "no name yet" closer implies a missing story
beat (most fires never get named).

#### #21 Australia 366 MW, "unplanned" — **C+**

> A wildfire burning in Australia right now is generating 366 MW of
> energy. A coal power plant produces about 1,000 MW. This one is
> unplanned.

"Unplanned" is a dry beat that works. But the coal-plant comparison
is stale and the number is mid.

#### #29 Africa 306 MW, "made of trees" — **B- (but 'Africa' is too broad)**

> A wildfire burning in Africa right now is putting out 306 MW of
> energy. A coal power plant runs at about 1,000 MW. This fire is a
> third of a power plant. Made of trees.

"Made of trees" is the strongest closer of any power-plant-comparison
draft in the corpus. Would be shippable if the location weren't just
"Africa."

### Rejected — voice failures (13, "somewhere in [continent]")

All pre-geocoder-fix drafts. Gemini echoed the weak prompt back.

#### #8 Asia 220 MW — **D**
> A wildfire burning in Asia right now is radiating 220 MW of energy —
> enough to power 220,000 homes. Satellite confidence: 95%.

#### #9 Asia 161 MW — **F**
> A wildfire burning somewhere in Asia is radiating 161 megawatts of
> energy right now. The satellite confidence is 95%. The location is
> unknown. April 22.

Tells the reader the location is unknown. Pure voice failure.

#### #10 Asia 273 MW — **D**
> A wildfire somewhere in Asia is currently releasing 273 MW of
> radiative energy. A typical coal power plant generates around 300
> MW — to power a city. This fire is not generating electricity. It
> is burning.

"It is burning." is trying for aphorism; doesn't land.

#### #11 Australia 251 MW — **D**
> A wildfire burning in Australia right now is putting out 251 MW of
> radiative power — enough to run 250,000 homes. It was just detected.

Home-count formula.

#### #12 Asia 256 MW — **F**
> A wildfire burning somewhere in Asia is radiating 256 megawatts of
> heat — enough to power roughly 200,000 homes. Location still
> unknown. Satellite confidence: 95%.

"Location still unknown." Voice failure.

#### #14 Africa 217 MW — **D**
> A wildfire burning in Africa right now is radiating 217 MW of heat
> energy. A standard nuclear reactor runs at around 1,000 MW. This is
> one fire, detected by satellite this morning.

Nuclear reactor comparison is a stretch.

#### #15 Africa 235 MW, "loose in a field" — **D+**
> A wildfire in Africa is burning at 235 MW right now. Satellite
> confidence: 95%. The average nuclear reactor runs at about 1,000
> MW. This is nearly a quarter of that, loose in a field.

"Loose in a field" tries for poetry, doesn't carry.

#### #16 Africa 225 MW, "burning them" — **D**
> 225 MW. That's the energy radiating from a wildfire in Africa,
> detected today. Enough to power 200,000 homes. Except it's burning
> them.

"Except it's burning them" — broken referent. Them = the homes it's
hypothetically powering? Reader has to do too much work.

#### #17 Africa 138 MW — **F (below new FRP floor too)**
> A wildfire burning in Africa right now is releasing 138 MW of
> radiative power — enough to run roughly 100,000 American homes.
> The satellite confidence: 95%.

#### #18 Africa 185 MW — **F (below new FRP floor)**
> A wildfire burning in Africa right now is radiating 185 MW of
> power. That is enough to run roughly 150,000 average US homes.
> Detected this morning with 95% satellite confidence.

#### #22 Australia 183 MW, "powering nothing" — **D (below FRP floor)**
> A wildfire burning in Australia right now is radiating 183 MW. That
> is enough to power 100,000 homes. It is powering nothing.

#### #23 Australia 183 MW, Southern Hem — **D (below FRP floor)**
> A wildfire in Australia is burning at 183 MW today. That is enough
> radiative power to run roughly 1.8 million homes. It is April 23 —
> the Southern Hemisphere equivalent of late October.

"1.8 million homes" is Gemini inflating the number — doesn't match
183 MW. Math-trust broken.

#### #28 Asia 196 MW — **D (below FRP floor)**
> A wildfire burning in Asia right now is radiating 196 MW of heat
> energy. That is enough to power 130,000 electric heaters
> simultaneously. No structure. No city. Just a forest.

"130,000 electric heaters" is a mid-comparison dressed up. "No
structure. No city. Just a forest." is trying the triplet move but
adding nothing.

#### #33 Australia 238 MW — **D**
> 238 MW of heat radiating off a forest in Australia right now. A
> large coal plant outputs around 1,000 MW. This is a quarter of
> that — from trees.

Echo of #29's "made of trees" without the punch.

#### #34 Asia 190 MW — **D (below FRP floor)**
> A wildfire burning in Asia right now is radiating 190 MW of energy.
> A typical coal plant runs at 600 MW. This fire is one-third of a
> power plant. April 23.

### Rejected — formulaic (8)

#### #1 Kazakhstan steppe 234 MW — **C-**
> 234 MW of fire radiative power detected near the Kazakhstan steppe
> — enough to power roughly 200,000 homes. Satellite confidence: 95%.
> The fire has no name yet.

Location is actually specific (old geocoder got lucky on this one).
Killed by "no name yet" closer + home-count formula.

#### #25 Australia 141 MW — **C+ (below FRP floor)**
> A 141 MW fire detected in Australia. A large power plant runs at
> about 1,000 MW. This is a forest.

Very short, clean voice. But 141 MW doesn't carry a tweet.

#### #26 Australia 136 MW, April — **C (below FRP floor)**
> Australia has a 136 MW wildfire burning today. It is April. The
> continent's main fire season typically begins in November.

Good seasonal context. 136 MW is nothing.

#### #27 Australia 140 MW — **D (below FRP floor)**
> A wildfire burning in Australia right now is radiating 140 MW of
> energy. A coal power plant produces around 150 MW. One is built to
> do that.

"One is built to do that" is trying for deadpan. 140 MW vs 150 MW is
a forced comparison.

### Patterns named in this batch

1. **"Enough to power N homes"** — 7 drafts. Stale formula.
2. **"A coal/nuclear power plant runs at N MW. This fire is X of that."** — 8+ drafts. Plant wattage drifts between 150, 300, 600, 1000 based on what makes the math favorable. Reader loses trust.
3. **"Somewhere in [continent]" / "Location unknown"** — 12 drafts. Pre-geocoder-fix. Should be gone in future corpus.
4. **"It has no name yet"** — 2 drafts. Implies missing story beat.
5. **"It is powering nothing" / "loose in a field" / "made of trees"** — rhetorical subversions of the power-plant comparison. Only "made of trees" (#29) lands.

### Shipped this session as direct response to this corpus

- FRP floor raised 100 → 250 MW (commit `023c3ed`). Kills the sub-200 MW drafts at the source.
- Geocoder upgraded to 70+ named regions (commit `22cbc8e`). Future fire drafts get specific locations instead of "somewhere in Asia."
- Voice engine upgrade is the next lane — see `docs/VOICE_FAILURE_ANALYSIS.md` for the intervention sketch.

---

*Append future sessions above this line as new dated sections.*
