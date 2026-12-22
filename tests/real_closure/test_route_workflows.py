"""P00c workflow wiring: offline shape checks, not a GitHub expression interpreter.

Exact-head CI establishes GitHub syntax. These tests recognise only the narrow approved
expression shape ``${{ vars.THEHEAT_GIST_WRITE_ROUTE == 'serialized' && A || B }}`` and
evaluate it for both variable values; they prove legacy keeps every existing default.

Explicit credential selection: mutating Gist/X jobs choose names by configured mode,
without value fallback. Route-only drains never receive a legacy token. Deferred
Bluesky behavior remains unchanged. Consume/drain jobs retain credential-name and legacy-name-presence booleans and the seal key;
bot.yml titles manual_tweet runs by publish intent; admission refusal markers use an exact name.
"""
from __future__ import annotations

from pathlib import Path
import json
import re
import subprocess

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
# Released .51 main: the comparison point for "no existing default changed".
BASE = "7d3ad7ce57cd021d7b3919dad42ec402b5c742c2"
WF = ROOT / ".github/workflows"
ROUTE = re.compile(r"\$\{\{ (?:vars\.THEHEAT_GIST_WRITE_ROUTE|steps\.route-mode\.outputs\.mode) == 'serialized' && (.+?) \|\| (.+?) \}\}")
# Legacy secret name -> its route-era name (ROUTE-CONTRACT-v2 §6).
RENAMED = {"GH_GIST_TOKEN": "THEHEAT_GIST_WRITER_TOKEN", "TWITTER_API_KEY": "THEHEAT_X_API_KEY",
           "TWITTER_API_SECRET": "THEHEAT_X_API_SECRET", "TWITTER_ACCESS_TOKEN": "THEHEAT_X_ACCESS_TOKEN",
           "TWITTER_ACCESS_SECRET": "THEHEAT_X_ACCESS_SECRET", "BLUESKY_HANDLE": "THEHEAT_BLUESKY_HANDLE",
           "BLUESKY_APP_PASSWORD": "THEHEAT_BLUESKY_APP_PASSWORD"}
PRESENCE = "${{ " + " || ".join(f"secrets.{name} != ''" for name in RENAMED) + " }}"
ROUTE_DRAIN_ENV = {
    "GITHUB_TOKEN": "${{ steps.route-mode.outputs.mode != '' && secrets.THEHEAT_GIST_WRITER_TOKEN || '' }}",
    "THEHEAT_GIST_CREDENTIAL": "${{ steps.route-mode.outputs.mode != '' && secrets.THEHEAT_GIST_WRITER_TOKEN != '' && 'route' || '' }}",
    "THEHEAT_LEGACY_CREDENTIALS_PRESENT": PRESENCE,
    "THEHEAT_COMMAND_SEAL_KEY": "${{ secrets.THEHEAT_COMMAND_SEAL_KEY }}",
    "THEHEAT_ROUTE_CONTROL_KEY": "${{ secrets.THEHEAT_ROUTE_CONTROL_KEY }}",
}


def load(text: str) -> dict:
    return yaml.load(text, Loader=yaml.BaseLoader)


def evaluate(expression: str, variable: str) -> str:
    match = ROUTE.fullmatch(expression)
    assert match, f"unexpected route expression shape: {expression}"
    chosen = match[1] if variable == "serialized" else match[2]
    literal = re.fullmatch(r"'([^']*)'", chosen)
    return literal[1] if literal else chosen


def base(path: str) -> dict:
    shown = subprocess.run(["git", "show", f"{BASE}:{path}"], cwd=ROOT, capture_output=True, text=True)
    if shown.returncode:
        pytest.skip("released base commit is not in this checkout's history (scratch regeneration copy)")
    return load(shown.stdout)


def test_gist_commands_admits_outside_the_group_and_consumes_inside_it():
    doc = load((WF / "gist-commands.yml").read_text())
    assert set(doc["on"]) == {"workflow_dispatch"} and set(doc["on"]["workflow_dispatch"]["inputs"]) == {"command"}
    assert "concurrency" not in doc and doc["permissions"] == {"contents": "read"}
    admit, consume = doc["jobs"]["admit"], doc["jobs"]["consume"]
    assert "concurrency" not in admit, "admission must never be a cancellable pending group entry"
    step = next(s for s in admit["steps"] if s.get("id") == "admit")
    # Review P3-1/P2-1: admission also receives the configured key ids (non-secret variables).
    assert step["env"] == {"THEHEAT_COMMAND_INPUT": "${{ inputs.command }}", "THEHEAT_COMMAND_SEAL_KID": "${{ vars.THEHEAT_COMMAND_SEAL_KID }}",
                           "THEHEAT_ROUTE_CONTROL_KID": "${{ vars.THEHEAT_ROUTE_CONTROL_KID }}"} and "inputs." not in step["run"]
    upload = next(s for s in admit["steps"] if s.get("name") == "Upload the immutable admitted command")
    assert upload["with"]["name"] == "theheat-command-${{ steps.admit.outputs.command_id }}"
    marker = next(s for s in admit["steps"] if s.get("name") == "Upload the admission refusal marker")
    assert marker["with"]["name"] == "theheat-admission-refused-${{ steps.admit.outputs.command_id }}", "exact-name status lookup"
    assert all("secrets." not in str(step) for step in admit["steps"]), "admission holds no key or token"
    assert upload["with"]["retention-days"] == "2" and upload["if"] == "steps.admit.outputs.admitted == 'true'"
    assert consume["needs"] == "admit"
    assert consume["concurrency"] == {"group": "theheat-bot", "cancel-in-progress": "false", "queue": "max"}
    assert consume["permissions"] == {"contents": "read", "actions": "write"}
    fetch = next(s for s in consume["steps"] if s.get("name") == "Fetch every admitted command artifact")
    # Root checkpoint R1 (deliberate): the inbox reads the consumer's settled-run continuation (read only).
    assert fetch["env"] == {"GH_TOKEN": "${{ github.token }}", "THEHEAT_REPOSITORY": "${{ github.repository }}",
                            "GIST_ID": "${{ secrets.GIST_ID }}",
                            "THEHEAT_GIST_READ_TOKEN": "${{ steps.route-mode.outputs.mode != '' && secrets.THEHEAT_GIST_WRITER_TOKEN || '' }}"}
    run = next(s for s in consume["steps"] if s.get("name") == "Consume serially inside theheat-bot")
    assert run["env"]["THEHEAT_SERIALIZED_WRITER"] == "${{ github.run_id }}:consume"
    assert {key: run["env"][key] for key in ROUTE_DRAIN_ENV} == ROUTE_DRAIN_ENV and run["env"]["GIST_ID"] == "${{ secrets.GIST_ID }}"
    assert run["run"].startswith("node scripts/consume-gist-commands.mjs")
    assert "schedule" not in doc["on"]


def test_bot_drains_only_in_route_mode_and_keeps_every_existing_default():
    doc, old = load((WF / "bot.yml").read_text()), base(".github/workflows/bot.yml")
    for name in ("commands-before", "commands-after"):
        job = doc["jobs"][name]
        assert "vars.THEHEAT_GIST_WRITE_ROUTE == 'serialized'" in job["if"] and "github.event_name != 'pull_request'" in job["if"]
        assert job["permissions"] == {"contents": "read", "actions": "write"}
        assert "concurrency" not in job, "inside bot.yml's workflow-level theheat-bot group"
        drain = job["steps"][-1]
        assert drain["run"].startswith("node scripts/consume-gist-commands.mjs")
        assert {key: drain["env"][key] for key in ROUTE_DRAIN_ENV} == ROUTE_DRAIN_ENV
    assert doc["jobs"]["commands-after"]["needs"] == ["commands-before", "run", "automatic-catchup-proof"]
    # The additional metadata-only role cannot mutate Gist or receive sender keys.
    assert doc["jobs"]["run"]["needs"] == ["test", "commands-before", "automatic-catchup-proof"]
    proof = doc["jobs"]["automatic-catchup-proof"]
    assert proof["permissions"] == {"contents": "read", "actions": "read"}
    assert "secrets." not in json.dumps(proof)
    assert doc["jobs"]["run"]["if"].startswith("always()")
    # Preserve the three original staggered slots plus the reviewed queue-only
    # redundancy slot. The latter predates this pending-preservation change.
    expected_schedules = [
        {**entry, "cron": f"{minute} {entry['cron'].split(' ', 1)[1]}"}
        for entry, minute in zip(old["on"]["schedule"], ("41", "11", "11"), strict=True)
    ]
    expected_schedules.append({"cron": "11 1,2,3,5,6,7,9,10,11,13,14,15,17,18,19,21,22,23 * * *"})
    assert doc["on"]["schedule"] == expected_schedules
    assert doc["concurrency"] == {
        **old["concurrency"], "queue": "${{ github.event_name == 'pull_request' && 'single' || 'max' }}",
    }
    assert doc["jobs"]["run"]["permissions"] == old["jobs"]["run"]["permissions"]
    step = next(s for s in doc["jobs"]["run"]["steps"] if s.get("name") == "Run bot")
    old_step = next(s for s in old["jobs"]["run"]["steps"] if s.get("name") == "Run bot")
    # Gist/X choose names by route; unset/legacy keeps the exact old name even
    # during partial provisioning. Deferred Bluesky keeps its existing behavior.
    renamed = {"GITHUB_TOKEN": "GH_GIST_TOKEN", **{name: name for name in RENAMED if name != "GH_GIST_TOKEN"}}
    for env_key, legacy in renamed.items():
        assert old_step["env"][env_key] == "${{ secrets.%s }}" % legacy
        if env_key == "GITHUB_TOKEN" or env_key.startswith("TWITTER_"):
            mode = "steps.route-mode.outputs.mode"
            expected = "${{ (" + mode + " == 'serialized' && secrets." + RENAMED[legacy] + ") || (" + mode + " == 'legacy' && secrets." + legacy + ") || '' }}"
        else:
            expected = "${{ secrets.%s || secrets.%s }}" % (RENAMED[legacy], legacy)
        assert step["env"][env_key] == expected
    # The opt-in station selector retains the exact old default.
    assert old_step["env"]["THEHEAT_SIGNALS_PROVIDER"] == "both"
    assert step["env"]["THEHEAT_SIGNALS_PROVIDER"] == "${{ vars.THEHEAT_SIGNALS_PROVIDER || 'both' }}"
    # The released metrics fence deliberately stopped old producers reading the
    # legacy flag. Check that exact approved exception instead of treating it as
    # a route-default regression against the older .51 comparison point.
    assert old_step["env"]["THEHEAT_METRICS_ENABLED"] == "${{ vars.THEHEAT_METRICS_ENABLED || '0' }}"
    assert step["env"]["THEHEAT_METRICS_ENABLED"] == "${{ vars.THEHEAT_METRICS_V2_ENABLED == '1' && '1' || '0' }}"
    checked = {*renamed, "THEHEAT_SIGNALS_PROVIDER", "THEHEAT_MEDIA_WRITER_STORE", "THEHEAT_MEDIA_WRITER_DSN",
               "THEHEAT_METRICS_ENABLED"}
    assert {k: v for k, v in step["env"].items() if k in old_step["env"] and k not in checked} == \
        {k: v for k, v in old_step["env"].items() if k not in checked}
    assert doc["run-name"] == ("${{ github.event_name == 'workflow_dispatch' && inputs.mode == 'manual_tweet' && "
                               "format('theheat-bot manual_tweet {0}', inputs.publish_intent_id) || ' ' }}") and "run-name" not in old
    # Exact cumulative additions since the frozen .51 comparison: route ownership,
    # source opt-ins, automatic-only selection, and the nominated observed report.
    # Root checkpoint R2 (deliberate): + the route sender's text source (references-only dispatch).
    default_off_sources = {
        "THEHEAT_ASUNCION_OBSERVED_STAGE_ENABLED", "THEHEAT_GHCN_AUTOMATIC_GRAPHIC",
        "THEHEAT_GWIS_WILDFIRE_AREA_ENABLED", "THEHEAT_IMERG_AUTOMATIC_GRAPHIC",
        "THEHEAT_JMA_SNOW_RECORD_ENABLED", "THEHEAT_MATO_GROSSO_FLOOD_ENABLED",
        "THEHEAT_NWPS_ASTOR_AUTOMATIC", "THEHEAT_NWPS_OBSERVED_STAGE_REVIEW",
        "THEHEAT_NWS_RAIN_STATEMENT_ENABLED", "THEHEAT_NWS_SNOW_RECORD_ENABLED",
        "THEHEAT_USGS_WATER_DATA_V1", "THEHEAT_WIS2_FRENCH_SYNOP_ENABLED",
        "THEHEAT_ECCC_PRESSURE_RECORDS_ENABLED", "THEHEAT_ECCC_PRESSURE_AUTOMATIC_TEXT",
        "THEHEAT_ECCC_PRESSURE_AUTOMATIC_GRAPHIC",
    }
    assert set(step["env"]) - set(old_step["env"]) == {"THEHEAT_GIST_WRITE_ROUTE", "THEHEAT_SERIALIZED_WRITER",
                                                       "THEHEAT_HOT10_NORMALS_PRODUCT", "THEHEAT_SENDER_TEXT_SOURCE",
                                                       "THEHEAT_NWPS_MAJOR_FORECASTS", "THEHEAT_NWPS_PACKET_RETENTION",
                                                       "THEHEAT_AUTOMATIC_SELECTION_ONLY", "THEHEAT_OBSERVED_WEATHER_ONLY",
                                                       "THEHEAT_OBSERVED_REPORT_MONTH", "THEHEAT_AWC_OBSERVED_CONTRAST",
                                                       "THEHEAT_AWC_OBSERVED_GUST",
                                                       "THEHEAT_POST_COLLECTION_SENDER", "THEHEAT_GPM_OBSERVED_REPORT",
                                                       "THEHEAT_METRICS_MAX_IDS", "THEHEAT_INA_RIVER_ENABLED",
                                                       "THEHEAT_ECCC_AREA_RECORDS_ENABLED",
                                                       "THEHEAT_ECCC_AUTOMATIC_GRAPHIC",
                                                       "THEHEAT_CGE_SAO_PAULO_ENABLED", *default_off_sources}
    assert step["env"]["THEHEAT_METRICS_MAX_IDS"] == "${{ vars.THEHEAT_METRICS_MAX_IDS || '10' }}"
    assert step["env"]["THEHEAT_GPM_OBSERVED_REPORT"] == "${{ vars.THEHEAT_GPM_OBSERVED_REPORT || '0' }}"
    assert step["env"]["THEHEAT_INA_RIVER_ENABLED"] == "${{ vars.THEHEAT_INA_RIVER_ENABLED || '0' }}"
    for flag in ("THEHEAT_AWC_OBSERVED_CONTRAST", "THEHEAT_POST_COLLECTION_SENDER",
                 "THEHEAT_ECCC_AREA_RECORDS_ENABLED", "THEHEAT_ECCC_AUTOMATIC_GRAPHIC",
                 "THEHEAT_CGE_SAO_PAULO_ENABLED", *sorted(default_off_sources)):
        assert step["env"][flag] == "${{ vars." + flag + " || '0' }}"
    assert step["env"]["THEHEAT_SENDER_TEXT_SOURCE"] == "${{ github.event.inputs.text_source }}"
    assert set(doc["on"]["workflow_dispatch"]["inputs"]) - set(old["on"]["workflow_dispatch"]["inputs"]) == {
        "text_source", "automatic_only", "report_month", "automatic_catchup_run_id"}
    assert step["env"]["THEHEAT_HOT10_NORMALS_PRODUCT"] == "${{ vars.THEHEAT_HOT10_NORMALS_PRODUCT || 'meteostat-normals-point-v1' }}"
    assert step["env"]["THEHEAT_NWPS_MAJOR_FORECASTS"] == "${{ vars.THEHEAT_NWPS_MAJOR_FORECASTS || '0' }}"
    assert step["env"]["THEHEAT_OBSERVED_WEATHER_ONLY"] == "${{ vars.THEHEAT_OBSERVED_WEATHER_ONLY || '0' }}"
    assert step["env"]["THEHEAT_OBSERVED_REPORT_MONTH"] == "${{ inputs.report_month }}"
    assert step["env"]["THEHEAT_AUTOMATIC_SELECTION_ONLY"] == "${{ github.event_name == 'workflow_dispatch' && inputs.automatic_only && '1' || '0' }}"
    marker = step["env"]["THEHEAT_SERIALIZED_WRITER"]
    assert evaluate(marker, "") == "" and evaluate(marker, "serialized") == "format('{0}:run', github.run_id)"
    assert set(old["jobs"]) == set(doc["jobs"]) - {
        "commands-before", "commands-after", "test-dashboard", "automatic-catchup-proof"}


def test_other_gist_writer_workflows_join_the_group_only_in_route_mode():
    reject, old = load((WF / "reject-all-drafts.yml").read_text()), base(".github/workflows/reject-all-drafts.yml")
    group = reject["concurrency"]["group"]
    assert evaluate(group, "") == old["concurrency"]["group"] == "reject-all-drafts"
    assert evaluate(group, "serialized") == "theheat-bot" and reject["concurrency"]["cancel-in-progress"] == "false"
    assert reject["on"] == old["on"] and reject["jobs"]["reject"]["if"] == old["jobs"]["reject"]["if"]
    from scripts import gen_runtime_report_workflow as generator
    rendered = load(generator.render())
    assert evaluate(rendered["concurrency"]["group"], "") == "theheat-runtime-report"
    assert evaluate(rendered["concurrency"]["group"], "serialized") == "theheat-bot"
    assert rendered["permissions"] == {"contents": "read"}
    # The NHC trial reads the Gist only (no import/PATCH step); it needs no group change.
    trial = (WF / "nhc-advisory-trial.yml").read_text()
    assert "nhc_advisory_import" not in trial and "PATCH" not in trial and "gist edit" not in trial


def test_new_secret_names_are_exactly_the_approved_names():
    secrets = re.compile(r"secrets\.([A-Z0-9_]+)")
    workflows = {path.name: path.read_text() for path in WF.glob("*.yml")}
    now = set().union(*(set(secrets.findall(text)) for text in workflows.values()))
    listed = subprocess.run(["git", "ls-tree", "--name-only", BASE, ".github/workflows/"], cwd=ROOT, capture_output=True, text=True)
    if listed.returncode:
        pytest.skip("released base commit is not in this checkout's history (scratch regeneration copy)")
    before = set()
    for name in listed.stdout.split():
        before |= set(secrets.findall(subprocess.run(["git", "show", f"{BASE}:{name}"], cwd=ROOT, capture_output=True, text=True).stdout))
    checkpoint = "THEHEAT_THRESHOLD_CHECKPOINT_KEY"
    assert now - before == {
        "THEHEAT_FEEDBACK_GIST_ID", "THEHEAT_COMMAND_SEAL_KEY", "THEHEAT_ROUTE_CONTROL_KEY",
        *RENAMED.values(), checkpoint,
    }
    assert before <= now
    reference = f"secrets.{checkpoint}"
    assert {name: text.count(reference) for name, text in workflows.items() if reference in text} == {
        "refresh-thresholds.yml": 3,
    }
    refresh = load(workflows["refresh-thresholds.yml"])["jobs"]["refresh"]
    assert refresh["environment"] == "threshold-maintenance"
    assert refresh["if"] == "vars.THEHEAT_PRODUCTION_PAUSED != '1' && github.ref == 'refs/heads/main'"
    expression = "${{ " + reference + " }}"
    assert [(step["name"], step["env"][checkpoint]) for step in refresh["steps"] if checkpoint in step.get("env", {})] == [
        ("Select private checkpoint mode", expression),
        ("Verify and open the private checkpoint", expression),
        ("Seal interrupted progress", expression),
    ]
    # Mutating Gist/X jobs choose exact names by mode; unchanged read-only jobs
    # and deferred Bluesky keep their old fallback. Presence checks grant no token.
    for path in WF.glob("*.yml"):
        if path.name == "runtime-report.yml":
            continue
        for line in path.read_text().splitlines():
            for name in RENAMED:
                if f"secrets.{name}" in line:
                    mode = "steps.route-mode.outputs.mode"
                    explicit = (f"({mode} == 'serialized' && secrets.{RENAMED[name]})" in line
                                and f"({mode} == 'legacy' && secrets.{name}) || ''" in line)
                    assert explicit or f"secrets.{RENAMED[name]} || secrets.{name}" in line or f"secrets.{name} != ''" in line, (path.name, line)
