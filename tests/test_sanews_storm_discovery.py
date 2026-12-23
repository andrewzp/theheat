"""Public-report replay, with the ordinary alerts run and no provider access."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from html import escape
from importlib import import_module
import json

from freezegun import freeze_time
import pytest

from src.data import sanews_storms as source
from src.data._bulletin_http import BulletinReadError, _validate
from src.orchestrator.sources.sanews_storms import ENABLE_FLAG, SOURCE
from tests.test_awc_observed_automatic import world as world

NOW = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Article:
    key: int
    title: str
    body: str
    issued: datetime

    @property
    def url(self):
        return f"{source.SANEWS_INDEX}/test-report-{self.key}"

    def rss(self):
        description = f'<div><p>{self.body}</p></div><span><span><time datetime="{self.issued.isoformat()}">'
        return (
            f"<item><title>{escape(self.title)}</title><link>{self.url}</link>"
            f"<guid>{self.key} at {source.SANEWS_HOST}</guid>"
            f"<pubDate>{format_datetime(self.issued, usegmt=True)}</pubDate>"
            f"<description>{escape(description)}</description></item>"
        )

    def html(self):
        stamp = self.issued.isoformat()
        return (
            f'<link rel="canonical" href="{self.url}"><link rel="shortlink" href="{source.SANEWS_HOST}/node/{self.key}">'
            f'<meta property="article:published_time" content="{stamp}">'
            f'<meta property="article:modified_time" content="{stamp}">'
            f"<title>{escape(self.title)} | SAnews</title>"
            f'<article class="node node-detail test"><div><p>{self.body}</p></div><div class="share-icons"></article>'
        ).encode()

    def index_row(self):
        day = self.issued.astimezone(timezone(timedelta(hours=2))).date()
        return (
            f'<div class="views-row"><article><h2><a href="{self.url.removeprefix(source.SANEWS_HOST)}" rel="bookmark">'
            f"<span>{escape(self.title)}</span></a></h2>"
            f'<time datetime="{day.isoformat()}T12:00:00Z">{day:%d %b %Y}</time></article>'
        )


def _rss(articles):
    return (
        f"<rss><channel><link>{source.SANEWS_HOST}/</link>" + "".join(row.rss() for row in articles) + "</channel></rss>"
    ).encode()


def _listing(articles, page):
    return (
        f'<link rel="canonical" href="{source.SANEWS_INDEX}">'
        f'<a href="?page={page}" title="Current page" aria-current="page">'
        f'<a href="?page={page + 1}" title="Go to page {page + 2}">'
        + "".join(row.index_row() for row in articles[page * 15:(page + 1) * 15])
    ).encode()


@pytest.fixture
def capture(monkeypatch):
    articles = [Article(i, f"Local government meeting {i}", "Routine agenda.", NOW - timedelta(minutes=2 * i))
                for i in range(1, 46)]
    # One report needs the older post page and must keep its exact issue time.
    articles[24] = replace(articles[24], title="Relief after flooding in Testville",
                           body="Heavy rain damaged homes in Testville.")
    articles[7] = replace(articles[7], title="Test region prepares ahead of storms",
                          body="Storms are forecast to affect Testville. Previously some homes were damaged by storms.")
    articles[32] = replace(articles[32], title="Rain update from Testville", body="The city discussed its water plan.")
    articles[38] = replace(articles[38], title="Storm update from Testville", body="The city met.")
    responses = {source.SANEWS_FEED: [_rss(articles[:10])]}
    for index in range(3):
        url = source.SANEWS_INDEX + (f"?page={index}" if index else "")
        responses[url] = [_listing(articles, index)] * (2 if index == 0 else 1)
    responses.update({article.url: [article.html()] for article in articles})
    calls = []

    def fetch(url, *, deadline, media_type, limit):
        _validate(url, media_type, limit, None)
        calls.append((url, deadline))
        if not responses.get(url):
            raise BulletinReadError("unavailable")
        return responses[url].pop(0)

    monkeypatch.setattr(source, "fetch_page", fetch)
    return articles, responses, calls


def test_bounded_paging_finds_an_impact_report_outside_rss(capture):
    articles, _, calls = capture
    result = source.discover(lambda: NOW)
    assert result.index_entries == 45 and result.rss_entries == 10 and result.deferred == 1
    assert [report.decision for report in result.reports] == [
        "reported_impact_lead", "no_clear_observed_impact", "no_clear_observed_impact",
    ]
    report = result.reports[0]
    assert (report.url, report.published) == (articles[24].url, articles[24].issued.isoformat())
    assert len(calls) == 8 and len({deadline for _, deadline in calls[5:]}) == 1
    assert calls[1][1] <= calls[5][1]


@pytest.mark.parametrize(("headline", "body", "decision"), [
    ("Lightning strikes claim two more lives in Testville",
     "Lightning killed two people in Testville.", "reported_impact_lead"),
    ("Six killed in a lightning strike in Testville",
     "Six people were killed by lightning in Testville.", "reported_impact_lead"),
    ("Lightning strikes claim two lives in Testville",
     "Lightning killed two people in Testville. Another storm is forecast to affect Testville.",
     "forecast_or_mixed"),
    ("Lightning strikes claim two lives in Testville",
     "No residents were killed by lightning in Testville.", "no_clear_observed_impact"),
    ("Lightning strikes claim two lives in Testville",
     "Two residents may have been killed by lightning in Testville.", "no_clear_observed_impact"),
    ("Lightning strikes claim two lives in Testville",
     "Lightning killed two people here last week.", "no_clear_observed_impact"),
    ("Lightning strikes claim two lives in Testville",
     "Lightning killed nobody in Testville.", "no_clear_observed_impact"),
    ("Lightning strikes claim two lives in Testville",
     "Lightning killed two people in Testville. More lightning is expected tomorrow.",
     "forecast_or_mixed"),
    ("Lightning strikes claim no lives in Testville",
     "The storm moved away without causing injuries.", None),
    ("Two killed in crash as lightning lights up sky",
     "Two people died in a collision unrelated to the weather.", None),
    ("Lightning strikes claim another trophy",
     "The team won its local league.", None),
])
def test_lightning_casualty_headlines_reach_bounded_editorial_discovery(capture, headline, body, decision):
    articles, responses, calls = capture
    article = replace(articles[0], title=headline, body=body)
    articles[0] = article
    responses[source.SANEWS_FEED] = [_rss(articles[:10])]
    responses[source.SANEWS_INDEX] = [_listing(articles, 0)] * 2
    responses[article.url] = [article.html()]
    result = source.discover(lambda: NOW)
    expected = [] if decision is None else [decision]
    assert [report.decision for report in result.reports if report.url == article.url] == expected
    assert sum(url == article.url for url, _ in calls) == len(expected)
    assert len(calls) == 8


@pytest.mark.parametrize("failure", ["prefix", "duplicate", "moved_head", "index_unavailable"])
def test_uncertain_index_retains_only_the_rss_fallback(capture, failure):
    articles, responses, calls = capture
    if failure == "prefix":
        responses[source.SANEWS_FEED] = [_rss([replace(articles[0], title="Moved"), *articles[1:10]])]
    elif failure == "duplicate":
        duplicates = [*articles[:20], articles[19], *articles[21:]]
        responses[source.SANEWS_INDEX + "?page=1"] = [_listing(duplicates, 1)]
    elif failure == "moved_head":
        responses[source.SANEWS_INDEX][-1] = _listing([replace(articles[0], title="New"), *articles[1:]], 0)
    else:
        responses[source.SANEWS_INDEX] = []
    result = source.discover(lambda: NOW)
    assert result.index_entries == 0 and result.held[0].startswith("sanews_")
    assert [(lead.url, lead.decision) for lead in result.reports] == [(articles[7].url, "forecast_or_mixed")]
    assert articles[24].url not in {url for url, _ in calls}


@pytest.mark.parametrize("change,reason", [
    ("guid", "sanews_article_identity"),
    ("canonical", "sanews_article_identity"),
    ("time", "sanews_article_recency"),
    ("content", "sanews_feed_article_disagree"),
])
def test_changed_rss_article_is_held(capture, change, reason):
    articles, responses, _ = capture
    article = articles[7]
    responses[source.SANEWS_INDEX] = []
    raw = article.html()
    if change == "guid":
        raw = raw.replace(b"/node/8", b"/node/0")
    elif change == "canonical":
        raw = raw.replace(b"/test-report-8", b"/test-report-80")
    elif change == "time":
        raw = raw.replace(article.issued.isoformat().encode(), (NOW + timedelta(hours=1)).isoformat().encode())
    else:
        raw = raw.replace(b"Previously", b"Historically")
    responses[article.url] = [raw]
    result = source.discover(lambda: NOW)
    assert not result.reports and reason in result.held


def test_index_only_report_cannot_reuse_an_id_assigned_to_another_rss_url(capture):
    articles, responses, _ = capture
    article = articles[24]
    responses[article.url] = [article.html().replace(b"/node/25", b"/node/1")]
    result = source.discover(lambda: NOW)
    assert "sanews_article_alias" in result.held
    assert article.url not in {report.url for report in result.reports}


@pytest.mark.parametrize("text, expected", [
    ("No homes were damaged by the storm.", "no_clear_observed_impact"),
    ("The storm hit Testville. Homes were damaged in a road accident.", "no_clear_observed_impact"),
    ("Storms will return tomorrow. Last year, floods damaged homes.", "forecast_or_mixed"),
    ("Last year, floods damaged homes in Testville.", "no_clear_observed_impact"),
    ("The storm flooded homes in Testville.", "reported_impact_lead"),
    ("Floods damaged homes on 12 May in Testville.", "reported_impact_lead"),
])
def test_impact_leads_need_affirmative_weather_linked_reporting(capture, text, expected):
    articles, responses, _ = capture
    article = replace(articles[24], body=text)
    responses[article.url] = [article.html()]
    result = source.discover(lambda: NOW)
    assert result.reports[0].decision == expected


@pytest.mark.parametrize("bad_rss", [
    b"<!DOCTYPE rss><rss/>", b"<rss>",
    b'<?xml version="1.0" encoding="unknown-charset"?><rss/>',
    b"<rss><channel><link>elsewhere</link></channel></rss>",
])
def test_bad_rss_never_fans_out(capture, bad_rss):
    _, responses, calls = capture
    responses[source.SANEWS_FEED] = [bad_rss]
    with pytest.raises(source.ReportHeld):
        source.discover(lambda: NOW)
    assert [url for url, _ in calls] == [source.SANEWS_FEED]


@pytest.mark.parametrize("url", [
    source.SANEWS_INDEX + "?page=3",
    source.SANEWS_INDEX + "/test-report-8?scope=all",
    source.SANEWS_INDEX + "/test-report-8/#anchor",
    source.SANEWS_HOST + ".example/south-africa/test-report-8",
    source.SANEWS_HOST + "/node/8",
])
def test_egress_refuses_undeclared_routes(url):
    with pytest.raises(BulletinReadError):
        _validate(url, "text/html", 96_000, None)


@pytest.mark.parametrize("concurrent", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_ordinary_alerts_record_leads_without_starting_a_writer(monkeypatch, world, capture, concurrent, enabled):
    transport, state, run, called, _ = world
    alerts = import_module("src.orchestrator.run_alerts")
    kept = {"run_alerts", "run_sanews_storm_discovery", "run_stage1_then_synthesis"}
    for name in vars(alerts):
        if name.startswith("run_") and name not in kept:
            monkeypatch.setattr(alerts, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(alerts, "_process_cyclone_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(alerts.open_meteo, "load_cities", lambda: [])
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setenv("THEHEAT_CONCURRENT_SOURCES", "1" if concurrent else "0")
    monkeypatch.setenv("THEHEAT_TRIAGE_ENABLED", "1")
    monkeypatch.setenv(ENABLE_FLAG, "1" if enabled else "0")
    run.update(mode="alerts", id="invented-ordinary-sanews-alerts")
    with freeze_time(NOW, tick=True):
        assert alerts.run_alerts(state, run) is state
    rows = [row for row in run["sources"] if row["source"] == SOURCE]
    _, _, calls = capture
    if enabled:
        assert len(rows) == 1 and len(calls) == 8
        row = rows[0]
        assert row["observed"] == 3 and row["promoted"] == row["drafted"] == row["writer_attempted"] == 0
        assert row["details"]["source_credit"] == "SAnews.gov.za"
        assert row["details"]["reports"][0]["decision"] == "reported_impact_lead"
        assert "Heavy rain damaged" not in json.dumps(row)
    else:
        assert not rows and not calls
    assert not called and state["drafts"] == [] and transport.x_posts == []
