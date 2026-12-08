// W05: the Sources reader names each held national service and keeps denominators
// as supplied (named stations, never national coverage). Invented run row.
import test from "node:test"
import assert from "node:assert/strict"
import { coverageRow, sourceOutcome } from "../lib/live-content-status.js"

const row = {
  source: "regional_observed", status: "degraded", promoted: 0, observed: 2,
  details: { regional_observed: { regions: {
    aemet: { status: "processed", requested_stations: 3, returned_stations: 3, qualified_station_days: 2, candidates_admitted: 0 },
    imd: { status: "held", hold: "schema_contract_unverified", text: "No owner-supplied schema contract accompanies this packet." },
    saws: { status: "held", hold: "access_unavailable", text: "SAWS station-data access and its column/QC/day-definition contract have not been supplied." },
  } } },
}

test("held services are named one by one; supplied regions keep their own denominators", () => {
  const outcome = sourceOutcome(row)
  assert.equal(outcome.state, "regional_hold")
  assert.match(outcome.detail, /imd: No owner-supplied schema contract/)
  assert.match(outcome.detail, /saws: SAWS station-data access/)
  assert.doesNotMatch(outcome.detail, /aemet/)
  const coverage = coverageRow(row)
  assert.deepEqual(coverage.universe, { checked: 3, usable: 2, label: "named stations in supplied packets" })
})

test("a supplying region is reported as supplying, not hidden behind other holds", () => {
  assert.equal(sourceOutcome({ ...row, promoted: 2 }).state, "supplying")
})

test("reconciled packets use station-days and explain a conflict beside a qualified peer", () => {
  const source = structuredClone(row)
  source.promoted = 1
  source.drafted = 1
  const regional = source.details.regional_observed
  regional.coverage_unit = "station_reporting_day"
  Object.assign(regional.regions.aemet, {
    requested_stations: 1, returned_stations: 1, requested_station_days: 3,
    returned_station_days: 2, qualified_station_days: 1, candidates_admitted: 1,
    exclusions: { conflicting_station_day_across_packets: 1 },
  })
  assert.deepEqual(coverageRow(source).universe, {
    checked: 3, usable: 1, label: "station-days in supplied packets",
  })
  assert.equal(sourceOutcome(source).state, "supplying")
  assert.match(sourceOutcome(source).detail, /1 station-day held before writing because retained packets conflict/)
  source.promoted = 0
  assert.match(sourceOutcome(source).detail, /1 station-day held before writing/)
  regional.regions.aemet.qualified_station_days = 3
  assert.deepEqual(coverageRow(source).universe, {
    checked: null, usable: null, label: "station-days in supplied packets",
  })
  assert.doesNotMatch(sourceOutcome(source).detail ?? "", /packets conflict/)
})
