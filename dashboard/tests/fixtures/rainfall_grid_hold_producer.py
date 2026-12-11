"""Invented HDF5/HTTP through real collector and zero-eliding telemetry.

The Node consumer exercises the same serialized rows, not handwritten health data.
Every external connection is refused; only the in-process fixture HTTP responds.
"""
from copy import deepcopy
from datetime import timedelta
from functools import lru_cache
import io
import json
import os
import socket
import sys
from unittest.mock import patch

from freezegun import freeze_time
import h5py
import pytest

from src.data import gpm_imerg as gpm
from src.orchestrator.sources import gpm_imerg as source
from src.state import DEFAULT_STATE
from tests import live_content_harness as h
from tests.test_rainfall_grid_pipeline import COPY, GridTransport, NOW, nasa_frame

CASES = {
    "time": "rainfall_grid_time_invalid",
    "units": "rainfall_grid_units_invalid",
    "axes": "rainfall_grid_axes_invalid",
    "counts": "rainfall_grid_dataset_invalid",
    "scaling": "rainfall_grid_packed_data_unsupported",
    "city": "rainfall_grid_time_invalid",
}
WINDOW_CASES = {"short-window": -30, "expired-window": 1, "autoship-window": 1}
WINDOW_REREADS = {"writer-window": 2, "save-window": 3}
ENV = {
    "EARTHDATA_TOKEN": "invented-not-a-credential", "THEHEAT_GPM_SOURCE": "datapool",
    "THEHEAT_GPM_OBSERVED_REPORT": "1", "THEHEAT_OBSERVED_WEATHER_ONLY": "1",
    "THEHEAT_AUTOMATIC_PUBLICATION_ENABLED": "1", "THEHEAT_AUTOMATIC_PUBLICATION_EPOCH": "invented-grid-held",
    "THEHEAT_AUTOSHIP_ON_CRITIC_PASS": "1", "THEHEAT_MAX_DRAFTS_PER_CYCLE": "1",
    "THEHEAT_WRITER_SAMPLES": "1", "THEHEAT_CRITIC_ENABLED": "1",
    "THEHEAT_CRITIC_REVISE_ENABLED": "0", "THEHEAT_REFILL_ENABLED": "0",
    "THEHEAT_PRODUCTION_PAUSED": "0", "THEHEAT_RAINFALL_REGIONAL_SCAN": "0",
}


@lru_cache(maxsize=1)
def original_frame():
    return nasa_frame()


def forbidden(*args, **kwargs):
    raise AssertionError("Fixture refuses external network")


def produce(name):
    assert name in CASES or name in WINDOW_CASES or name in WINDOW_REREADS or name in {"qualified", "recheck", "save"}
    city = next(row for row in gpm.load_cities() if row["city"] == "Paris" and row["country"] == "France")
    buffer = io.BytesIO(original_frame())
    with h5py.File(buffer, "r+") as handle:
        handle["precipitation"][0, gpm._lon_index(float(city["lon"])), gpm._lat_index(float(city["lat"]))] = 180 if name == "city" else 20
        if name in {"time", "city"}:
            handle["time"].attrs["calendar"] = "360_day"
        elif name == "units":
            handle["precipitation"].attrs["units"] = "mm/hour"
        elif name == "axes":
            handle["lon"][0] = -179.9
        elif name == "counts":
            del handle["precipitation_cnt"]
        elif name == "scaling":
            handle["precipitation"].attrs["scale_factor"] = .1
    transport = GridTransport(buffer.getvalue())
    refusal_at = {"recheck": 2, "save": 3}.get(name)
    if refusal_at is not None:
        transport.on_request = lambda count: setattr(transport, "failure", 401) if count == refusal_at else None
    state = deepcopy(DEFAULT_STATE)
    run = {"id": "invented-held-" + name, "mode": "alerts", "sources": [],
           "started_at": (NOW - timedelta(minutes=1)).isoformat(),
           "ended_at": (NOW + timedelta(minutes=1)).isoformat()}
    with pytest.MonkeyPatch.context() as mp, patch.dict(os.environ, ENV), freeze_time(NOW) as clock:
        for owner, attr in [(socket.socket, "connect"), (socket, "create_connection"), (socket, "getaddrinfo")]:
            mp.setattr(owner, attr, forbidden)
        transport.install(mp.setattr)
        # The collector's own progress text is never part of the JSON transport.
        with patch("builtins.print"):
            source.run_gpm_imerg(state, run, [city])
            if refusal_at is not None or name in WINDOW_CASES or name in WINDOW_REREADS:
                from src.orchestrator.suppression import _activate_suppression_ctx, _clear_suppression_ctx
                from src.orchestrator.triage_queue import _drain_and_write_triage_queue
                from src.voice import safety

                mp.setenv("THEHEAT_TRIAGE_ENABLED", "1")
                if name in WINDOW_CASES:
                    # Retain the collector's real frame. Advance only the
                    # selection clock through its exact completed-day horizon.
                    selection_at = NOW.replace(hour=0) + timedelta(hours=36, seconds=WINDOW_CASES[name])
                    clock.move_to(selection_at)
                    run["ended_at"] = (selection_at + timedelta(seconds=1)).isoformat()
                    mp.setenv("GITHUB_EVENT_NAME", "schedule")
                    mp.setenv("GITHUB_REF", "refs/heads/main")
                    mp.setenv("THEHEAT_AUTOSHIP_MAX_AGE_H", "48" if name == "expired-window" else "36")
                if name in WINDOW_REREADS:
                    expires = NOW.replace(hour=0) + timedelta(hours=36)
                    clock.move_to(expires - timedelta(minutes=2))
                    run["ended_at"] = expires.isoformat()

                    def finish_late(count):
                        if count == WINDOW_REREADS[name]:
                            clock.move_to(expires - timedelta(seconds=30))

                    transport.on_request = finish_late
                    mp.setenv("GITHUB_EVENT_NAME", "schedule")
                    mp.setenv("GITHUB_REF", "refs/heads/main")
                models = h.ModelScript(copy=COPY)
                if name in {"save", "save-window"}:
                    for key, value in h.MODEL_ENV.items():
                        mp.setenv(key, value)
                    mp.setattr(safety, "GEMINI_API_KEY", h.INVENTED_TOKEN)
                    mp.setattr(safety, "_SAFETY_CACHE", type(safety._SAFETY_CACHE)())
                    models.install(mp.setattr)
                _activate_suppression_ctx(state, source="alerts", run_id=run["id"])
                try:
                    assert _drain_and_write_triage_queue(state, run) == 0
                finally:
                    _clear_suppression_ctx()
                if name in {"save", "save-window"}:
                    assert models.stages() == ["writer", "safety", "fact_check", "critic"]
    assert len(transport.nasa_calls) == (refusal_at or WINDOW_REREADS.get(name, 1)) and transport.x_posts == []
    assert state["drafts"] == []
    # Real telemetry already rebuilds and elides zero source-health fields.
    return json.loads(json.dumps({"source_health": state["source_health"], "run_history": [run], "drafts": [],
                                  "suppressions": state.get("suppressions", [])}))


if __name__ == "__main__":
    sys.stdout.write(json.dumps({name: produce(name) for name in (*CASES, *WINDOW_CASES, *WINDOW_REREADS, "qualified", "recheck", "save")}, sort_keys=True) + "\n")
