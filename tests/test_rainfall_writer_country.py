"""Invented provider answers through the actual point writer/check/save path."""
import json

import pytest

from src.data import gpm_imerg as gpm
from src.two_bot import critic, fact_check, writer
from src.voice import safety
from tests import live_content_harness as h
from tests.test_rainfall_observed_automatic import collect, world  # noqa: F401
from tests.test_rainfall_observed_report import TEXT

REAL_WRITER = writer.write_tweet
REAL_FACT_CHECK = fact_check.fact_check
REAL_CRITIC = critic.critic_review
REAL_SAFETY = safety.check_llm


@pytest.mark.parametrize("country_named,factual_pass", [(False, True), (True, False), (True, True)])
@pytest.mark.parametrize("city,country,wrong_label", [
    ("Seattle", "US", "WA"), ("Paris", "France", "FR"), ("Ahmedabad", "India", "IN"),
])
def test_required_country_instruction_reaches_writer_without_bypassing_checks(
    monkeypatch, world, country_named, factual_pass, city, country, wrong_label,  # noqa: F811
):
    transport, state, _run, _old_calls, _old_stages, _module = world
    transport.rows = [next(row for row in gpm.load_cities()
                           if row["city"] == city and row["country"] == country)]
    place = f"{city}, {country if country_named else wrong_label}"
    body = TEXT.split("\n")[0].replace("Paris, France", place)
    monkeypatch.setattr(writer, "write_tweet", REAL_WRITER)
    monkeypatch.setattr(fact_check, "fact_check", REAL_FACT_CHECK)
    monkeypatch.setattr(critic, "critic_review", REAL_CRITIC)
    monkeypatch.setattr(safety, "check_llm", REAL_SAFETY)
    monkeypatch.setattr(safety, "_SAFETY_CACHE", type(safety._SAFETY_CACHE)())
    models = h.ModelScript(copy=body, fact_passed=factual_pass)
    models.install(monkeypatch.setattr)
    collect(world)
    [request] = [request for stage, request in models.requests if stage == "writer"]
    prompt = json.dumps(request["messages"])
    assert "current_facts entry labelled 'country' beside the place" in prompt
    assert "identity code, not a substitute for that display value" in prompt
    assert "A US state or region cannot replace that country" in prompt
    assert "Do not infer or add an unsupplied state or country" in prompt
    assert "in 24 hours on <source_date_utc> UTC" in prompt
    assert "use the source_date_utc value in current_facts" in prompt
    assert "The when and accumulation_end values mark midnight after that day" in prompt
    assert "Leave that next-day date out of the copy" in prompt
    reference_line = next(line for line in request["messages"][0]["content"].splitlines()
                          if line.startswith("observed_rainfall_compact_reference: "))
    reference = json.loads(reference_line.split(": ", 1)[1])
    assert f"over one grid cell near {city}, {country} in 24 hours on 15 Nov UTC" in reference["body"]
    assert reference["body_scalars"] == len(reference["body"])
    assert len(reference["body"] + "\n" + gpm_public_url()) <= 200
    if not country_named:
        assert models.stages() == ["writer"]
        assert state["drafts"] == []
        assert any("rainfall_country_required" in row.get("reasons", [])
                   for row in state["suppressions"])
    elif not factual_pass:
        assert models.stages() == ["writer", "safety", "fact_check"]
        assert state["drafts"] == []
    else:
        assert models.stages() == ["writer", "safety", "fact_check", "critic"]
        [draft] = state["drafts"]
        assert draft["text"] == body + "\n" + gpm_public_url()
        assert draft["approval_binding"]["mode"] == "auto"
        assert draft["review_binding"]["kind"] == "model"
    assert transport.x_posts == []


def gpm_public_url():
    from src.data.rainfall_observed import SOURCE_URL
    return SOURCE_URL
