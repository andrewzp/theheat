#!/usr/bin/env node
// New invented-data journey. Reuses only the established owned-process helpers;
// it does not replay the older media/native/PG/hosted browser cases.
import { createHash, randomBytes } from "node:crypto"
import { existsSync, mkdirSync, readFileSync, realpathSync, symlinkSync, writeFileSync } from "node:fs"
import { createServer } from "node:net"
import { dirname, join, relative, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { options, startOwned, superviseJourney, waitOwnedReady } from "./operator_media_journey.mjs"
const repo = resolve(dirname(fileURLToPath(import.meta.url)), ".."), dashboard = join(repo, "dashboard")
const fixture = join(dashboard, "tests/fixtures/gist-hazard-journey")
const awcOnly = process.env.THEHEAT_GIST_HAZARD_JOURNEY_FAMILIES === "awc"
const c3sOnly = process.env.THEHEAT_GIST_HAZARD_JOURNEY_FAMILIES === "c3s"
const coastalOnly = process.env.THEHEAT_GIST_HAZARD_JOURNEY_FAMILIES === "coastal"
const sourceFactsOnly = process.env.THEHEAT_GIST_HAZARD_SOURCE_FACTS_ONLY === "1"
if (process.env.THEHEAT_GIST_HAZARD_SOURCE_FACTS_ONLY && !sourceFactsOnly) throw new Error("Unsupported source-facts scope")
if (sourceFactsOnly && !awcOnly) throw new Error("Source-facts checks require the explicit AWC scope")
if (process.env.THEHEAT_GIST_HAZARD_JOURNEY_FAMILIES && !awcOnly && !c3sOnly && !coastalOnly)
  throw new Error("Choose the AWC, Copernicus or coastal scope, or leave the scope unset")
const families = awcOnly ? ["awc"] : c3sOnly ? ["c3s"] : coastalOnly ? ["coastal"] : ["pm25", "modis", "viirs", "hot10"]
const selected = options(process.argv.slice(2)), result = selected.result, origin = `http://127.0.0.1:${selected.port}`
if (existsSync(result)) throw new Error("Use a new private result directory")
const probe = createServer()
await new Promise((resolve, reject) => { probe.once("error", reject); probe.listen(selected.port, "127.0.0.1", resolve) })
await new Promise(resolve => probe.close(resolve))
mkdirSync(result, { recursive: true, mode: 0o700 })
for (const dir of ["home", "tmp", "screens"]) mkdirSync(join(result, dir), { mode: 0o700 })
symlinkSync(realpathSync(join(dashboard, "node_modules")), join(result, "node_modules"))
const env = { PATH: `${dirname(process.execPath)}:/usr/bin:/bin`, HOME: join(result, "home"), TMPDIR: join(result, "tmp"),
  LC_ALL: "C", LANG: "C", TZ: "UTC", NETRC: "/dev/null", NEXT_TELEMETRY_DISABLED: "1", NO_PROXY: "*", no_proxy: "*",
  THEHEAT_GIST_HAZARD_JOURNEY_FAMILIES: families.join(","),
  THEHEAT_GIST_HAZARD_JOURNEY_DIST_DIR: relative(fixture, join(result, "next-dist")), THEHEAT_STATE_BACKEND: "gist", GIST_ID: "invented-gist-hazard-journey",
  DASHBOARD_USERNAME: "fixture", DASHBOARD_PASSWORD: "invented", THEHEAT_TEST_PYTHON: process.env.THEHEAT_TEST_PYTHON, THEHEAT_GIST_HAZARD_JOURNEY_ROOT: repo, THEHEAT_GIST_HAZARD_JOURNEY_ORIGIN: origin }
const receipt = { scope: sourceFactsOnly ? "invented_awc_source_facts_only" : c3sOnly ? "invented_c3s_journey"
  : coastalOnly ? "invented_coastal_journey" : "invented_gist_hazard_journey",
  origin, families, node: process.version, playwright: selected.playwright, chromium: selected.chromium, steps: [] }
const next = join(dashboard, "node_modules/next/dist/bin/next"), token = randomBytes(32).toString("hex")
let server, journey
try {
  const build = startOwned({ command: process.execPath, argv: [next, "build", fixture], cwd: dashboard, env, logPath: join(result, "fixture-build.log") })
  const timer = setTimeout(() => build.stop(), 300000)
  let built
  try { built = await build.exited } finally { clearTimeout(timer) }
  receipt.steps.push({ step: "fixture_build", ...built })
  if (built.code !== 0) throw new Error("Invented fixture build failed")
  server = startOwned({ command: process.execPath, argv: [next, "start", fixture, "-H", "127.0.0.1", "-p", String(selected.port)], cwd: dashboard,
    env: { ...env, THEHEAT_OPERATOR_JOURNEY_TOKEN: token }, logPath: join(result, "fixture-server.log") })
  receipt.readiness = await waitOwnedReady({ origin, token, owned: server, deadline: Date.now() + 30000 })
  if (!receipt.readiness.ready) throw new Error("Owned invented fixture not ready")
  const config = join(result, "journey-config.json")
  writeFileSync(config, JSON.stringify({ origin, families, playwright: selected.playwright, chromium: selected.chromium, screens: join(result, "screens"), result: join(result, "journey-result.json") }), { flag: "wx" })
  const testFile = sourceFactsOnly ? "tests/awc-source-facts-journey.test.js" : awcOnly ? "tests/gist-awc-journey.test.js"
    : c3sOnly ? "tests/gist-c3s-journey.test.js" : coastalOnly ? "tests/gist-coastal-journey.test.js"
    : "tests/gist-hazard-journey.test.js"
  journey = startOwned({ command: process.execPath, argv: ["--test", testFile], cwd: dashboard,
    env: { ...env, THEHEAT_GIST_HAZARD_JOURNEY_CONFIG: config }, logPath: join(result, "journey.log") })
  receipt.supervised = await superviseJourney({ journey, server })
  if (!receipt.supervised.success) throw new Error("Invented hazard UI journey failed")
  receipt.passed = true
} catch (error) { receipt.failure = String(error); process.exitCode = 1 }
finally {
  journey?.stop(); server?.stop()
  if (journey) await journey.exited
  if (server) await server.exited
  receipt.logs = Object.fromEntries(["fixture-build.log", "fixture-server.log", "journey.log"].filter(name => existsSync(join(result, name))).map(name => [name, createHash("sha256").update(readFileSync(join(result, name))).digest("hex")]))
  writeFileSync(join(result, "launcher-receipt.json"), JSON.stringify(receipt, null, 2) + "\n", { flag: "wx" })
}
