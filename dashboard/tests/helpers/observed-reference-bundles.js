import assert from "node:assert/strict"
import { spawnFixtureWithFileInput } from "./fixture-file-input.js"

export function observedBundles() {
  const result = spawnFixtureWithFileInput(process.env.THEHEAT_TEST_PYTHON || "python3", ["-c", `
import json, socket
socket.socket.connect = lambda *a, **kw: (_ for _ in ()).throw(AssertionError("external connection trapped"))
from src.data import coastal_observed, rainfall_grid, rainfall_observed, water_levels
from tests.test_coastal_observed_provenance import NOW as COASTAL_NOW, STATION, payloads
from tests.test_rainfall_observed_report import NOW as RAIN_NOW, reading
from tests.test_rainfall_grid_contract import evidence
water_levels.STATIONS = [STATION]
observed, predicted = payloads()
finding = water_levels._pair(*STATION, observed, predicted, now=COASTAL_NOW,
                            observed_sha256="1"*64, predicted_sha256="2"*64)
finding.evidence["source_requests"] = coastal_observed._queries(
    STATION[0], coastal_observed._time(finding.evidence["valid_time"]))
point = rainfall_observed.evidence_for(reading.__wrapped__(), now=RAIN_NOW)
result = {
    "coast": coastal_observed.build_bundle(finding.evidence, now=COASTAL_NOW),
    "point": rainfall_observed.build_bundle(point, now=RAIN_NOW),
    "cell": rainfall_grid.build_bundle(evidence.__wrapped__(), now=RAIN_NOW),
}
print(json.dumps({key: bundle.to_dict() for key, bundle in result.items()}))
`], { cwd: new URL("../../..", import.meta.url), input: "", encoding: "utf8", timeout: 15000,
    env: { PATH: process.env.PATH, LC_ALL: "C", PYTHON_DOTENV_DISABLED: "1", no_proxy: "*" } })
  assert.equal(result.status, 0, result.stderr)
  return JSON.parse(result.stdout)
}

export const referenceUnit = {
  coast: { type: "Preliminary NOAA gauge observation", fact: "difference_m", scope: "One gauge compared with the astronomical tide prediction at the same time", start: "2026-11-13T07:24:00Z", end: "2026-11-13T07:24:00Z" },
  point: { type: "NASA satellite precipitation estimate", fact: "precipitation_mm", scope: "One satellite grid cell near the named place", start: "2026-11-15T00:00:00Z", end: "2026-11-16T00:00:00Z" },
  cell: { type: "NASA satellite precipitation estimate", fact: "precipitation_mm", scope: "One satellite grid cell", start: "2026-11-15T00:00:00Z", end: "2026-11-16T00:00:00Z" },
}
