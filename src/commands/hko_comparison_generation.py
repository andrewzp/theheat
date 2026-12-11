"""Enroll a current two-source Observatory comparison for checked local writing."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from posixpath import normpath
import re
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from src.commands.hko_daily_generation import completed_day_low
from src.commands.preview_ingress import safe_environment
from src.commands.schema import CommandError, utc_datetime, utc_text
from src.data.hko_daily_capture import (
    DAILY_URL, NORMALS_BYTES, NORMALS_URL, OBSERVATION_BYTES, OPEN_BASELINE, OPEN_CREDIT,
    OPEN_MAXIMA_BYTES, OPEN_MAXIMA_URL, REVIEW_WINDOW, SOURCE_KEY, ZONE, reference_maximum,
)
from src.editorial.revisions import fingerprint
from src.storage import postgres_projection as p
from src.storage.retained_reports import TIME_KEYS, RetainedReportSession, hold_current_report_heads, require, sha
from src.two_bot.sourced_generation import refuse
from src.two_bot.types import StoryBundle

KIND = "hko_daily_warm_low"
REFERENCE_KEY = "hko_warm_low_report"
LINEAGE_PREFIX = "hko:warm-low:"
EVENT_PREFIX = "hko-hq-warm-low:"
EXPIRY = "hko_comparison_review_expired"
CHANGED = "hko_comparison_evidence_changed"
COPY_HOLD = "hko_comparison_copy_scope"
STATION = "Hong Kong Observatory"
NORMAL_SCOPE = "1991–2020 five-day window centered on this date at the same station"
MONTHS = ("Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")
OBSERVATION_METHOD = "Date and Observatory minimum parsed from the retained RYES JSON"
NORMAL_METHOD = "Station and calendar-day mean maximum parsed from the retained climate normals table"
OPEN_NORMAL_METHOD = "Station daily highs averaged over the five-day windows centered in 1991–2020"


def validate_reference(value):
    refuse(isinstance(value, dict) and set(value) == {"lineage_id", "report_sha256"}, "hko_comparison_reference")
    try:
        lineage = value["lineage_id"]
        day = date.fromisoformat(lineage.removeprefix(LINEAGE_PREFIX))
        require(lineage == LINEAGE_PREFIX + day.isoformat(), "hko_comparison_reference")
        sha(value["report_sha256"])
    except (ValueError, TypeError, AttributeError):
        raise CommandError("hko_comparison_reference", "Open the exact retained comparison") from None
    return value


def comparison_family(bundle: dict) -> bool:
    raw = bundle.get("raw_signal_dump")
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    if (bundle.get("signal_kind") == KIND or str(bundle.get("event_id", "")).startswith(EVENT_PREFIX)
            or isinstance(evidence, dict) and evidence.get("source_product") == SOURCE_KEY):
        return True
    urls = [raw.get("source")] if isinstance(raw, dict) else []
    facts = bundle.get("current_facts")
    if isinstance(facts, list):
        urls.extend(fact.get("value") for fact in facts if isinstance(fact, dict)
                    and fact.get("label") in {"public_source_url", "public_advisory_url", "source_url"})
    for url in urls:
        if not isinstance(url, str):
            continue
        try:
            parts = urlsplit(url.strip())
            path = normpath("/" + unquote(parts.path, errors="strict").lstrip("/"))
            host = (parts.hostname or "").rstrip(".")
            if host == "data.weather.gov.hk" and path == urlsplit(DAILY_URL).path:
                query = parse_qs(parts.query)
                product = query.get("dataType", [])
                if "RYES" in product or ("CLMMAXT" in product and "HKO" in query.get("station", [])):
                    return True
            if (host in {"www.weather.gov.hk", "www.hko.gov.hk"}
                    and re.fullmatch(r"/en/cis/normal/1991_2020/dnormal(?:0[1-9]|1[0-2])\.htm", path)):
                return True
        except ValueError:
            continue
    return False


def expected_copy(bundle: StoryBundle) -> str | None:
    try:
        day = date.fromisoformat(bundle.when)
        evidence = bundle.raw_signal_dump["evidence"]
        low = Decimal(evidence["observed_low_c"])
        high = Decimal(evidence["normal_daily_max_c"])
        difference = Decimal(evidence["difference_c"])
        normal_url = evidence["normals_url"]
        derived = normal_url == OPEN_MAXIMA_URL
        expected_scope = OPEN_BASELINE if derived else NORMAL_SCOPE
        scopes = [fact.get("value") for fact in bundle.current_facts if fact.get("label") == "normal_scope"]
        if (bundle.signal_kind != KIND or bundle.event_id != EVENT_PREFIX + day.isoformat()
                or bundle.raw_signal_dump["source"] != f"{DAILY_URL}{day:%Y%m%d}"
                or evidence["source_product"] != SOURCE_KEY
                or normal_url not in (OPEN_MAXIMA_URL, f"{NORMALS_URL}{day.month:02d}.htm")
                or scopes != [expected_scope]
                or any(not item.is_finite() or abs(item) >= 100 for item in (low, high, difference))
                or difference <= 0 or low - high != difference):
            return None
        if derived:
            return (f"HKO’s provisional {low:.1f}°C low on {MONTHS[day.month-1]} {day.day} was {difference:.1f}°C "
                    f"above its derived 1991–2020 daytime baseline. Data from {OPEN_CREDIT}.")
        return (f"Hong Kong Observatory’s provisional low on {MONTHS[day.month-1]} {day.day} was {low:.1f}°C, "
                f"{difference:.1f}°C above the usual daytime high for that date.")
    except (ValueError, ArithmeticError, AttributeError, KeyError, TypeError):
        return None


def copy_hold(text: str, bundle: StoryBundle) -> str | None:
    expected = expected_copy(bundle)
    if expected is None or text != f'{expected}\n{bundle.raw_signal_dump["source"]}':
        return COPY_HOLD
    return None


def normal_anchor_text(day: str, high: str, normal_url: str) -> tuple[str, str]:
    if normal_url == OPEN_MAXIMA_URL:
        return f"{day[5:]} · Derived daily maximum baseline: {high} °C", OPEN_NORMAL_METHOD
    return f"{day[5:]} · Normal daily maximum: {high} °C", NORMAL_METHOD


def retained_document(winner, observed, normal, refs, *, expected_head, captured_at):
    day = winner["day"]
    bulletin_at = winner["bulletin_at"]
    issued = dict(original=utc_datetime(bulletin_at).astimezone(ZONE).isoformat(), utc=bulletin_at,
                  date=None, precision="instant", timezone=ZONE.key)
    unknown_times = dict.fromkeys(TIME_KEYS)
    day_times = unknown_times | dict(event_end=dict(original=day, utc=None, date=day, precision="calendar", timezone=ZONE.key))
    common: dict[str, Any] = dict(original_language="en", attribution=STATION,
        geography=dict(reported_scope=STATION, role="unknown", map_marker=None, geometry=None),
        translation=dict(text=None, status="not_needed", decision_ref=None),
        source_review=dict(status="pending", decision_ref=None), identity_reference=None, holds=[])
    derived = winner.get("normal_source", {}).get("url") == OPEN_MAXIMA_URL
    claims = [
        dict(common, claim_id="observed-low", kind="source_reported_observation", summary="Provisional daily minimum",
             times=day_times | dict(issued_at=issued), anchors=[observed],
             quantity=dict(value=winner["observed_low_c"], unit="°C", operator="reported", scope="unknown")),
        dict(common, claim_id="normal-high", kind="unclassified",
             summary="Derived daily maximum baseline for this calendar date" if derived else "Normal daily maximum for this calendar date",
             times=unknown_times, anchors=[normal],
             quantity=dict(value=winner["normal_daily_max_c"], unit="°C", operator="mean maximum", scope="unknown")),
        dict(common, claim_id="low-above-normal-high", kind="unclassified",
             summary="Daily low above the derived daytime baseline" if derived else "Daily low above the normal daytime high",
             times=day_times, anchors=[observed, normal],
             quantity=dict(value=winner["difference_c"], unit="°C", operator="difference", scope="unknown")),
    ]
    baseline_note = f"{OPEN_BASELINE}. Data: {OPEN_CREDIT}." if derived else "1991–2020 normal uses a five-day window centred on this date."
    return dict(schema_version=1, lineage_id=LINEAGE_PREFIX + day, previous_report_sha256=expected_head,
        publisher=STATION, source_url=winner["observed_source"]["url"], hazards=["temperature"],
        original_language="en", artifact_refs=refs, upstream_lineage_refs=[], claims=claims, legacy_metadata=None,
        captured_at=captured_at,
        limits=["Provisional observation at one station.", baseline_note,
                f'Current comparison review ends {winner["review_until"]}.'],
        reference_review=dict(candidate_id=None, adjudication="pending_human_and_source_review",
                              benchmark_eligible=False, importance=None, detection_deadline=None, bot_match="not_evaluated"))


def _replay(authority, connection, reference, *, deadline: str, now: datetime):
    ref = validate_reference(reference)
    refuse(authority.environment == "local", "hko_comparison_local_only")
    lineage = ref["lineage_id"]
    day = date.fromisoformat(lineage.removeprefix(LINEAGE_PREFIX))
    observed_url = f"{DAILY_URL}{day:%Y%m%d}"
    normals_url = f"{NORMALS_URL}{day.month:02d}.htm"
    session = RetainedReportSession(authority.projections)
    try:
        hold_current_report_heads(connection, lineage)
        head = session._head(connection, lineage)
        require(head is not None and head[0].canonical_sha256 == ref["report_sha256"], CHANGED)
        assert head is not None
        report = head[1]["document"]
        require(report["publisher"] == STATION and report["source_url"] == observed_url, CHANGED)
        captured = utc_datetime(report["captured_at"])
        allowed = {observed_url: ("application/json", OBSERVATION_BYTES), normals_url: ("text/html", NORMALS_BYTES),
                   OPEN_MAXIMA_URL: ("text/csv", OPEN_MAXIMA_BYTES)}
        originals, extracts = {}, {}
        require(len(report["artifact_refs"]) == 4, CHANGED)
        for artifact in report["artifact_refs"]:
            _, wrapper, body = session.read_artifact(artifact, _connection=connection)
            meta = wrapper["metadata"]
            if meta["original_artifact_id"] is not None:
                parent = meta["original_artifact_id"]
                require(parent not in extracts, CHANGED)
                extracts[parent] = artifact, meta, body
                continue
            url = meta["source_url"]
            mime, limit = allowed[url]
            retrieved = utc_datetime(meta["retrieved_at"])
            require(url not in originals and meta["media_type"] == mime and 0 < len(body) <= limit
                    and retrieved <= now, CHANGED)
            originals[url] = body, retrieved, artifact
        require(observed_url in originals and len(originals) == 2
                and captured == max(row[1] for row in originals.values()), CHANGED)
        observed, retrieved, observed_id = originals[observed_url]
        normals_url = OPEN_MAXIMA_URL if OPEN_MAXIMA_URL in originals else normals_url
        normals, normal_at, normal_id = originals[normals_url]
        low, issued = completed_day_low(observed, day=day, retrieved_at=retrieved)
        high = reference_maximum(normals, day, normals_url)
        require(low > high, CHANGED)
        def anchor(parent, url, at, method, line):
            artifact, metadata, body = extracts[parent]
            excerpt = line.encode("utf-8")
            require(metadata == dict(source_url=url, retrieved_at=utc_text(at), media_type="text/plain",
                    original_artifact_id=parent, extraction=dict(method=method, version="1", section=day.isoformat()))
                    and body == excerpt, CHANGED)
            return dict(artifact_id=artifact, content_sha256=sha256(excerpt).hexdigest(), start=0,
                        end=len(excerpt), text=line)
        observation_anchor = anchor(observed_id, observed_url, retrieved, OBSERVATION_METHOD,
            f"{day.isoformat()} · Observatory daily minimum: {low} °C")
        normal_text, method = normal_anchor_text(day.isoformat(), str(high), normals_url)
        normal_anchor = anchor(normal_id, normals_url, normal_at, method, normal_text)
        expected = retained_document(dict(day=day.isoformat(), observed_source={"url": observed_url},
            normal_source={"url": normals_url},
            bulletin_at=utc_text(issued), review_until=utc_text(issued + REVIEW_WINDOW),
            observed_low_c=str(low), normal_daily_max_c=str(high), difference_c=str(low-high)),
            observation_anchor, normal_anchor,
            [observed_id, observation_anchor["artifact_id"], normal_id, normal_anchor["artifact_id"]],
            expected_head=report["previous_report_sha256"], captured_at=utc_text(captured))
        require(report == expected, CHANGED)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        raise CommandError(CHANGED, "Reopen the current Observatory comparison") from None
    refuse(issued <= captured <= now < utc_datetime(deadline) <= issued + REVIEW_WINDOW, EXPIRY)
    evidence = {
        "source_product": SOURCE_KEY, "report_sha256": ref["report_sha256"], "observed_sha256": sha256(observed).hexdigest(),
        "normals_sha256": sha256(normals).hexdigest(), "observed_low_c": str(low), "normal_daily_max_c": str(high),
        "difference_c": str(low - high), "observation_issued_at": utc_text(issued), "normals_url": normals_url,
    }
    event = EVENT_PREFIX + day.isoformat()
    bundle = StoryBundle(signal_kind=KIND, event_id=event, when=day.isoformat(),
        where="Hong Kong Observatory, Hong Kong", country="HK",
        headline_metric=dict(label="observed_daily_minimum_temperature", value=float(low), unit="°C"),
        current_facts=[dict(label=key, value=value) for key, value in {
            "local_date": day.isoformat(), "timezone": "Asia/Hong_Kong", "observed_value_provisional": True,
            "normal_daily_maximum_c": float(high), "above_normal_daily_maximum_c": float(low - high),
            "normal_scope": OPEN_BASELINE if normals_url == OPEN_MAXIMA_URL else NORMAL_SCOPE,
            "public_source_url": observed_url,
        }.items()], raw_signal_dump={"source": observed_url, "evidence": evidence})
    # Repeated equivalent comparisons share a purchase key. Replay still checks both full bodies.
    if normals_url == OPEN_MAXIMA_URL:
        revision = fingerprint({"day": day.isoformat(), "issued_at": utc_text(issued), "minimum_c": str(low),
                                "baseline": OPEN_BASELINE, "maximum_c": str(high)})
    else:
        revision = fingerprint({"day": day.isoformat(), "observation": evidence["observed_sha256"],
                                "normal": evidence["normals_sha256"]})
    return dict(schema_version=1, source_key=SOURCE_KEY, source_revision=revision, captured_at=utc_text(captured),
        useful_until=deadline, urgent=True, bundle=bundle.to_dict(), save=dict(legacy_type=KIND, event_id=event,
            score=None, city="", tweet_date="", cooldown_exempt=False,
            review_context={REFERENCE_KEY: ref}, evaluator_metadata=None))


def assert_current(authority, connection, value, now):
    from src.commands import postgres_sourced_generation as generation

    actual = _replay(authority, connection, value["save"]["review_context"][REFERENCE_KEY],
                     deadline=value["useful_until"], now=now)
    refuse(actual == value, CHANGED)
    generation.hold_retained_deadline(connection, actual, code="hko_comparison_deadline_extension")


def review_target(draft: dict) -> bool:
    review = draft.get("review_context")
    writer = review.get("two_bot") if isinstance(review, dict) else None
    bundle = writer.get("bundle") if isinstance(writer, dict) else None
    raw = bundle.get("raw_signal_dump") if isinstance(bundle, dict) else None
    evidence = raw.get("evidence") if isinstance(raw, dict) else None
    return (draft.get("type") == KIND or str(draft.get("event_id", "")).startswith(EVENT_PREFIX)
            or isinstance(review, dict) and REFERENCE_KEY in review
            or isinstance(bundle, dict) and (bundle.get("signal_kind") == KIND
                or str(bundle.get("event_id", "")).startswith(EVENT_PREFIX))
            or isinstance(evidence, dict) and evidence.get("source_product") == SOURCE_KEY)


def verify_draft_review(authority, connection, draft: dict, *, now: datetime) -> datetime:
    from src.commands import postgres_revision_checks as revisions, postgres_sourced_generation as generation

    try:
        _, retained, captured = revisions.source(connection, draft)
        brief = generation.document(generation.read(connection, generation.INPUT, retained["brief_id"]))
        require(brief["source_key"] == SOURCE_KEY and draft["type"] == KIND
                and draft["review_context"][REFERENCE_KEY] == brief["save"]["review_context"][REFERENCE_KEY], CHANGED)
        deadline = min(utc_datetime(retained["source_useful_until"]), utc_datetime(retained["provenance_useful_until"]))
        bundle = StoryBundle(**captured["bundle"])
    except (ValueError, TypeError, KeyError, AttributeError):
        raise CommandError(CHANGED, "Reopen the current Observatory comparison") from None
    refuse(now < deadline, EXPIRY)
    assert_current(authority, connection, brief, now)
    refuse(copy_hold(draft["text"], bundle) is None, COPY_HOLD)
    return deadline


def enroll(authority, reference, *, useful_until: str, clock: Callable[[], datetime]):
    from src.commands import postgres_sourced_generation as generation

    safe_environment()
    refuse(authority.environment == "local", "hko_comparison_local_only")
    deadline = utc_text(utc_datetime(useful_until))
    with authority.projections._connection(writing=True) as connection:
        authority._validate(connection)
        _, state = authority._state(connection, lock=True)
        refuse((state.get("publication_control") or {}).get("enabled") is not True, "candidate_publication_must_be_paused")
        now = clock()
        refuse(utc_datetime(deadline) - now > timedelta(minutes=10), "generation_window_or_request_invalid")
        value = generation.document(_replay(authority, connection, reference, deadline=deadline, now=now))
        brief = p._sha(p._canonical(value))
        retained = generation.hold_retained_deadline(connection, value, code="hko_comparison_deadline_extension")
        refuse(brief in retained or len(retained) < generation.REVISION_INPUT_LOOKUP_LIMIT, "generation_purchase_lookup_bound")
        finished = clock()
        refuse(now <= finished < utc_datetime(deadline), EXPIRY)
        generation.record(connection, generation.INPUT, brief, value)
    return dict(brief_id=brief, brief_sha256=brief, useful_until=deadline, required_checks="pending",
                publication_approved=False)
