"""Select the exact saved draft twice; a preview never changes state or grants review."""

from copy import deepcopy
import base64
import json
import re
from typing import cast

from src.dashboard_preview.errors import PreviewError
from src.editorial.revisions import decision_revision, draft_identity, fingerprint, has_unresolved_publish
from src.media.air_quality_graphic_adapter import pm25_graphic_spec
from src.media.fire_map_graphic_adapter import fire_map_graphic_spec
from src.media.evidence_graphic_render import render_svg
from src.media.temperature_graphic_adapter import _StoredBundle, temperature_graphic_spec
from src.media.viirs_map_graphic_adapter import PLATFORMS as VIIRS_PRODUCTS, viirs_map_graphic_spec
from src.two_bot.types import StoryBundle

from src.dashboard_preview.delivered_renderer import matches_delivered_descriptor
from src.media import nino12_graphic_adapter as nino12

MAX_RESPONSE = 1024 * 1024
MEDIA_TEMPERATURE = "gist_temperature_comparator_v1"
SHA = re.compile(r"[a-f0-9]{64}")
REQUEST_KEYS = {"draft_id", "expected_revision", "expected_policy_source_sha256", "expected_preview_runtime_sha256"}
REVISION_KEYS = {"content_revision", "text_sha256", "evidence_sha256", "decision_revision"}


def check_request(request, policy_sha, runtime_sha):
    # A retained-input identity (CRW source packet or published asset manifest) is
    # only meaningful for the PNG post image; it is an exact SHA256, never a path/URL.
    if (not isinstance(request, dict)
            or set(request) not in (REQUEST_KEYS, REQUEST_KEYS | {"format"}, REQUEST_KEYS | {"format", "retained_input_sha256"},
                                    REQUEST_KEYS | {"format", "delivered"})
            or ("format" in request and request["format"] not in ("png", "river_png"))
            or (request.get("format") == "river_png" and
                ("retained_input_sha256" in request or "delivered" in request))
            or ("delivered" in request and request["delivered"] is not True)
            or ("retained_input_sha256" in request and not (isinstance(request["retained_input_sha256"], str)
                                                            and SHA.fullmatch(request["retained_input_sha256"])))):
        raise PreviewError("bad_request")
    draft_id, revision = request["draft_id"], request["expected_revision"]
    if (not isinstance(draft_id, str) or not 0 < len(draft_id) <= 200
            or any(ord(c) < 32 for c in draft_id)
            or not isinstance(revision, dict) or set(revision) != REVISION_KEYS):
        raise PreviewError("bad_request")
    for key in ("content_revision", "decision_revision"):
        maximum = 9007199254740991 if key == "content_revision" else 9007199254740990
        if type(revision[key]) is not int or not 0 <= revision[key] <= maximum:
            raise PreviewError("bad_request")
    for value in (revision["text_sha256"], revision["evidence_sha256"],
                  request["expected_policy_source_sha256"], request["expected_preview_runtime_sha256"]):
        if not isinstance(value, str) or not SHA.fullmatch(value):
            raise PreviewError("bad_request")
    if (request["expected_policy_source_sha256"] != policy_sha
            or request["expected_preview_runtime_sha256"] != runtime_sha):
        raise PreviewError("stale_preview")


def _selected(state, request):
    drafts = state.get("drafts")
    if not isinstance(drafts, list):
        raise PreviewError("draft_unavailable")
    matches = [d for d in drafts if isinstance(d, dict) and d.get("id") == request["draft_id"]]
    if len(matches) != 1:
        raise PreviewError("draft_unavailable")
    draft = matches[0]
    if draft.get("status") not in {"pending", "approved"}:
        raise PreviewError("draft_unavailable")
    if draft.get("revision_conflicts") or has_unresolved_publish(draft, state):
        raise PreviewError("conflicted_draft")
    identity = {**draft_identity(draft), "decision_revision": decision_revision(draft)}
    if identity != request["expected_revision"]:
        raise PreviewError("stale_preview")
    return draft


def _retained_bundle_json(bundle, *, code="graphic_unavailable"):
    # Editorial fingerprints deliberately normalize numeric types. The source
    # warrants do not: 500.0 -> 500 can invalidate a selected-record digest.
    encoded = json.dumps(bundle, sort_keys=True, ensure_ascii=False, allow_nan=False)
    if len(encoded.encode("utf-8")) > 1_000_000:
        raise PreviewError(code)
    return encoded


def qualified_spec(bundle, *, synthetic=False, include_viirs=False, include_temperature=False,
                   include_awc=False, include_c3s_daily=False, include_coastal=False, include_imerg=False,
                   nwps_source_capture=None):
    """Shared Python qualification; callers own authentication/currentness.

    VIIRS and temperature comparisons are separately opt-in. The saved-draft
    preview and local editor enable them explicitly while retaining their own
    source-retention, authentication and currentness gates. Dispatch reads the retained
    primary
    product; the selected adapter then validates every row, so a mixed set holds.
    """
    _retained_bundle_json(bundle)
    if include_imerg and bundle["signal_kind"] == "satellite_precipitation_report":
        from src.media import imerg_graphic_adapter
        spec = imerg_graphic_adapter.graphic_spec(bundle, synthetic=synthetic)
        return spec, imerg_graphic_adapter.SOURCE, spec["evidence"]["context"]
    if include_coastal and bundle["signal_kind"] == "coastal_observed_report":
        from src.media import coastal_graphic_adapter
        spec = coastal_graphic_adapter.graphic_spec(bundle, synthetic=synthetic)
        return spec, coastal_graphic_adapter.SOURCE, spec["evidence"]["context"]
    if include_c3s_daily and bundle["signal_kind"] == "c3s_daily_archive_record":
        from src.media import c3s_daily_graphic_adapter

        spec = c3s_daily_graphic_adapter.graphic_spec(bundle, synthetic=synthetic)
        return spec, c3s_daily_graphic_adapter.SOURCE, c3s_daily_graphic_adapter.source_context(spec["evidence"])
    if include_awc and bundle["signal_kind"] == "observed_metar_contrast":
        from src.media import awc_graphic_adapter
        spec = awc_graphic_adapter.awc_graphic_spec(bundle, expected_bundle_sha256=fingerprint(bundle),
                                                   synthetic=synthetic)
        return spec, awc_graphic_adapter.SOURCE, awc_graphic_adapter.source_context(spec["evidence"])
    if bundle["signal_kind"] == "river_flood" and "nwps_index_hint" in bundle.get("raw_signal_dump", {}):
        from src.media.nwps_graphic_adapter import nwps_graphic_spec, source_context
        if nwps_source_capture is None:
            raise PreviewError("graphic_unavailable")
        spec = nwps_graphic_spec(bundle, nwps_source_capture, expected_bundle_sha256=fingerprint(bundle),
                                 expected_capture_sha256=fingerprint(nwps_source_capture))
        return spec, "NOAA/NWS National Water Prediction Service", source_context(spec["evidence"])
    if bundle["signal_kind"] == "fire":
        receipts = [bundle["raw_signal_dump"]["acquisition_provenance"],
                    *[r["acquisition_evidence"] for r in bundle.get("related_signals", [])]]
        options = dict(expected_bundle_sha256=fingerprint(bundle),
                       expected_receipt_sha256=[fingerprint(r) for r in receipts], synthetic=synthetic)
        if include_viirs and receipts[0]["source_product"] in VIIRS_PRODUCTS:
            spec = viirs_map_graphic_spec(_StoredBundle(bundle), **options)
            return spec, "NASA FIRMS · VIIRS", {"kind": "viirs_acquisition", "acquired_at": spec["evidence"]["acquired_at"]}
        spec = fire_map_graphic_spec(_StoredBundle(bundle), **options)
        return spec, "NASA FIRMS · MODIS", {"kind": "modis_acquisition", "acquired_at": spec["evidence"]["acquired_at"]}
    if bundle["signal_kind"] == "air_quality_hazard":
        spec = pm25_graphic_spec(_StoredBundle(bundle), expected_bundle_sha256=fingerprint(bundle),
                                expected_window_sha256=fingerprint(bundle["raw_signal_dump"]["forecast_window"]), synthetic=synthetic)
        evidence = spec["evidence"]
        window = evidence["input_binding"]["bundles"][0]["bundle"]["raw_signal_dump"]["forecast_window"]
        return spec, "CAMS via Open-Meteo", {"kind": "pm25_forecast_day",
            **{key: evidence[key] for key in ("valid_date", "timezone", "valid_start", "valid_end")},
            **{key: window[key] for key in ("requested_at", "retrieved_at")}}
    if bundle["signal_kind"] == "hot10":
        from src.media.hot10_graphic_adapter import hot10_graphic_spec, source_label
        spec = hot10_graphic_spec(bundle, expected_bundle_sha256=fingerprint(bundle), synthetic=synthetic)
        return spec, source_label(spec["evidence"]["baseline_product"]), hot10_source_context(spec["evidence"])
    if include_temperature:
        # The adapter already replays this retained read-only StoryBundle facade;
        # it independently audits every field and warrant before projecting it.
        from src.two_bot.ghcn_readable_warrant import materialize_tree
        # The caller retains wire authority; native calculation independently
        # binds the checked complete materialized source and never labels it wire.
        full = materialize_tree(bundle)
        stored = cast(StoryBundle, _StoredBundle(full))
        spec = temperature_graphic_spec("temperature_comparator", [stored],
            expected_bundle_sha256=[fingerprint(full)], synthetic=synthetic)
        evidence = spec["evidence"]
        return spec, "NOAA GHCN-Daily · station observations", {
            "kind": "ghcn_station_day", "station_id": evidence["station_id"],
            "valid_date": evidence["points"][0]["valid_date"],
            "retrieved_at": evidence["evidence_as_of"],
            "reporting_interval_known": False, "timezone": None}
    raise PreviewError("graphic_unavailable")


def hot10_source_context(evidence):
    """Presentation copy of the ten qualified rows; the PNG and descriptor stay the binding.

    A bulletin ranked against the GHCN-Daily mean daily maximum names that product and
    its wording; the default product's context is unchanged.
    """
    named = ({"baseline_product": evidence["baseline_product"], "baseline_wording": evidence["baseline_wording"]}
             if "baseline_wording" in evidence else {})
    return {"kind": "hot10_bulletin", **named, "local_days": list(evidence["local_days"]),
            "qualified_cities": evidence["qualified_cities"], "sampled_cities": evidence["sampled_cities"],
            "rows": [{"rank": row["rank"], "city": row["city"], "country": row["country"],
                      "valid_date": row["valid_date"], "timezone": row["timezone"],
                      "forecast_high_c": round(row["forecast_high_c"], 1), "normal_high_c": round(row["normal_high_c"], 1),
                      "departure_c": round(row["departure_c"], 1)} for row in evidence["rows"]]}


def _store_backed_result(request, prepared, policy_sha, runtime_sha, bundle):
    """Schema 4 (CRW, a native chart) or schema 5 (published original + derivative)."""
    from src.media.gist_media import NWPS, posting_window
    from src.media.gist_published_media import KINDS as PUBLISHED
    descriptor = prepared["descriptor"]
    common = {"draft_id": request["draft_id"], "revision_identity": deepcopy(request["expected_revision"]),
              "policy_source_sha256": policy_sha, "preview_runtime_sha256": runtime_sha,
              "media_kind": descriptor["kind"], "media_descriptor": descriptor,
              "media_descriptor_sha256": fingerprint(descriptor),
              "png_base64": base64.b64encode(prepared["png"]).decode("ascii"), "title": prepared["title"],
              "delivery_text": prepared["delivery_text"], "expanded_description": prepared["full_text"],
              "scope": prepared["scope"], "posting_window": posting_window(bundle, descriptor=descriptor),
              "publication_approved": False, "attachment": False}
    if descriptor["kind"] == NWPS:
        from src.media.gist_nwps_media import SOURCE
        return {"schema_version": 4, **common, "png_sha256": descriptor["binding"]["png_sha256"],
                "source": SOURCE, "source_context": prepared["source_context"],
                "width": 1200, "height": 1500}
    if descriptor["kind"] in PUBLISHED:
        asset = descriptor["asset"]
        return {"schema_version": 5, **common, "png_sha256": asset["derivative_sha256"],
                "original_base64": base64.b64encode(prepared["original"]).decode("ascii"),
                "original_sha256": asset["original_sha256"], "original_mime": asset["original_mime"],
                "inspection": prepared["inspection"], "width": asset["width"], "height": asset["height"]}
    source = descriptor["source"]
    evidence_as_of = bundle["raw_signal_dump"]["provenance"]["retrieved_at"]
    return {"schema_version": 4, **common, "png_sha256": descriptor["image"]["png_sha256"],
            "source": "NOAA Coral Reef Watch · daily 5 km SST anomaly v3.1",
            "source_context": {"kind": "crw_product_day", "product_date": source["product_date"],
                               "retrieved_at": evidence_as_of, "valid_cells": source["valid_cells"],
                               "total_cells": source["total_cells"]},
            "width": 1200, "height": 1500}


_IDENTITY = ("content_revision", "text_sha256", "evidence_sha256")


def delivered_snapshot(draft, receipt):
    """The exact revision a confirmed receipt names: the draft itself or a retained earlier revision.

    A later edit, replacement or source change never rewrites what was delivered;
    the receipt's identity selects the snapshot, and nothing else qualifies.
    """
    if not (isinstance(receipt, dict) and receipt.get("phase") == "confirmed" and isinstance(receipt.get("tweet_id"), str)
            and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", receipt["tweet_id"])
            and all(key in receipt for key in _IDENTITY)):
        return None
    candidates = [draft]
    history = draft.get("revision_history")
    for row in reversed(history if isinstance(history, list) else []):
        if not isinstance(row, dict) or not all(key in row for key in ("text", *_IDENTITY)):
            continue
        snapshot = {
            key: value for key, value in deepcopy(draft).items()
            if key not in ("media_attachment", "revision_history", "tweet_id")
        }
        snapshot.update(text=row["text"], content_revision=row["content_revision"])
        snapshot["review_context"] = deepcopy(row.get("review_context"))
        if "media_attachment" in row:
            snapshot["media_attachment"] = deepcopy(row["media_attachment"])
        if "tweet_id" in row:
            snapshot["tweet_id"] = row["tweet_id"]
        candidates.append(snapshot)
    for candidate in candidates:
        try:
            if all(draft_identity(candidate)[key] == receipt[key] for key in _IDENTITY):
                event_id = candidate.get("event_id") or candidate.get("id")
                if not isinstance(event_id, str) or not event_id:
                    return None
                resolved = {**candidate, "publish_outcome": "confirmed"}
                return None if has_unresolved_publish(resolved, {"publish_ledger": {event_id: receipt}}) else candidate
        except (ValueError, TypeError):
            continue
    return None


def _delivered_store_backed(request, snapshot, attachment, receipt, *, policy_sha, runtime_sha, store):
    """A delivered CRW chart or published image, rebuilt from the attachment's own immutable identity.

    The same reader as the preview and the sender (W10.4): the retained input named by the
    delivered descriptor, never a newer or caller-chosen one. A missing store or artifact holds
    with its named code; a different rebuilt descriptor holds as a changed renderer.
    """
    from src.media import gist_media
    bundle = deepcopy(snapshot["review_context"]["two_bot"]["bundle"])
    _retained_bundle_json(bundle)
    if nino12.claims(snapshot, bundle):
        raise PreviewError("graphic_unavailable")
    try:
        kind = gist_media.kind_of(attachment)
        if kind == gist_media.NWPS:
            from src.media import gist_nwps_media
            prepared = gist_nwps_media.prepare(bundle, snapshot["review_context"], store)
        else:
            identity = (attachment["source"]["packet_artifact_sha256"] if kind == gist_media.CRW
                        else attachment["asset"]["manifest_sha256"])
            prepared = gist_media.prepare_media(bundle, retained_input_sha256=identity, store=store)
    except ValueError as exc:
        code = getattr(exc, "code", None)
        if isinstance(code, str) and code.startswith("media_"):
            raise PreviewError("media_hold", code) from None
        raise
    if not matches_delivered_descriptor(attachment, prepared["descriptor"]):
        raise PreviewError("media_hold", "media_renderer_changed")
    result = _store_backed_result(request, {**prepared, "descriptor": attachment}, policy_sha, runtime_sha, bundle)
    result.pop("posting_window")
    result["schema_version"] = 6
    result["delivered"] = {"tweet_id": receipt["tweet_id"], "text": snapshot["text"],
                           "content_revision": snapshot["content_revision"],
                           "confirmed_at": receipt.get("confirmed_at") or receipt.get("at")}
    return result


def _delivered_preview(request, *, policy_sha, runtime_sha, read_state, budget, store=None):
    """Rebuild a delivered image byte-for-byte from its retained recipe, or refuse.

    Inspection only: no currentness, approval, attachment or send. The rebuilt
    descriptor must equal the delivered one exactly; a changed renderer holds.
    Store-backed kinds (CRW, published radar/cone) read their own retained identity.
    """
    from src.media import gist_media
    budget.remaining()
    state = read_state()
    drafts = state.get("drafts")
    matches = [d for d in drafts if isinstance(d, dict) and d.get("id") == request["draft_id"]] \
        if isinstance(drafts, list) else []
    if len(matches) != 1:
        raise PreviewError("draft_unavailable")
    draft = matches[0]
    if {**draft_identity(draft), "decision_revision": decision_revision(draft)} != request["expected_revision"]:
        raise PreviewError("stale_preview")
    ledger = state.get("publish_ledger")
    receipt = ledger.get(draft.get("event_id")) if isinstance(ledger, dict) else None
    snapshot = delivered_snapshot(draft, receipt)
    attachment = (snapshot or {}).get("media_attachment")
    if (snapshot is not None and receipt is not None and isinstance(attachment, dict)
            and attachment.get("kind") in gist_media.STORE_KINDS):
        budget.remaining()
        return _delivered_store_backed(request, snapshot, attachment, receipt, policy_sha=policy_sha,
                                       runtime_sha=runtime_sha, store=store)
    if snapshot is None or not isinstance(attachment, dict) or attachment.get("kind") not in gist_media.NATIVE_KINDS:
        raise PreviewError("draft_unavailable")
    bundle = deepcopy(snapshot["review_context"]["two_bot"]["bundle"])
    _retained_bundle_json(bundle)
    if nino12.claims(snapshot, bundle):
        if attachment["kind"] != nino12.MEDIA_KIND or not nino12.caption_matches(snapshot, bundle):
            raise PreviewError("graphic_unavailable")
        spec = nino12.direct_graphic_spec(bundle)
        source, context = nino12.SOURCE_LABEL, nino12.source_context(spec["evidence"])
    else:
        spec, source, context = qualified_spec(bundle, include_viirs=True, include_temperature=True, include_awc=True,
                                               include_c3s_daily=True, include_coastal=True, include_imerg=True)
    budget.remaining()
    from src.media import c3s_daily_graphic_adapter as c3s, gist_hazard_media as hazard

    prior_c3s = attachment["kind"] == hazard.C3S_DAILY and attachment.get("template_version") == c3s.PRIOR_TEMPLATE_VERSION
    prepared = hazard.prepare_prior_c3s_media(bundle) if prior_c3s else gist_media.prepare_media(bundle)
    if not matches_delivered_descriptor(attachment, prepared["descriptor"],
                                        required_profile=c3s.PRIOR_PROFILE if prior_c3s else None):
        raise PreviewError("media_hold", "media_renderer_changed")
    descriptor = attachment
    assert receipt is not None and spec is not None
    # Temperature's existing descriptor binds its PNG and one full alt text;
    # expose those exact fields in the delivered envelope without a new recipe.
    temperature = descriptor["kind"] == MEDIA_TEMPERATURE
    return {"schema_version": 6, "draft_id": request["draft_id"],
            "revision_identity": deepcopy(request["expected_revision"]),
            "policy_source_sha256": policy_sha, "preview_runtime_sha256": runtime_sha,
            "media_kind": descriptor["kind"], "media_descriptor": descriptor,
            "media_descriptor_sha256": fingerprint(descriptor),
            "png_base64": base64.b64encode(prepared["png"]).decode("ascii"),
            "png_sha256": descriptor["png_sha256"] if temperature else descriptor["image"]["png_sha256"],
            "title": prepared["title"],
            "delivery_text": descriptor["alt_text"] if temperature else prepared["delivery_text"],
            "expanded_description": descriptor["alt_text"] if temperature else prepared["full_text"],
            "scope": spec["evidence"]["scope"] if temperature else prepared["scope"],
            "source": source, "source_context": context,
            "delivered": {"tweet_id": receipt["tweet_id"], "text": snapshot["text"],
                          "content_revision": snapshot["content_revision"],
                          "confirmed_at": receipt.get("confirmed_at") or receipt.get("at")},
            "width": 1200, "height": 1500, "publication_approved": False, "attachment": False}


def build_preview(request, *, policy_sha, runtime_sha, read_state, budget, synthetic=False, store=None):
    check_request(request, policy_sha, runtime_sha)
    if request.get("delivered") is True:
        try:
            result = _delivered_preview(request, policy_sha=policy_sha, runtime_sha=runtime_sha,
                                        read_state=read_state, budget=budget, store=store)
        except PreviewError:
            raise
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, RecursionError, OverflowError) as exc:
            raise PreviewError("graphic_unavailable") from exc
        body = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(body) > MAX_RESPONSE:
            raise PreviewError("graphic_unavailable")
        return body
    store_backed = False
    try:
        budget.remaining()
        draft = _selected(read_state(), request)
        original_status = draft["status"]
        bundle = deepcopy(draft["review_context"]["two_bot"]["bundle"])
        nino12_chart = nino12.claims(draft, bundle)
        if nino12_chart and (request.get("format") != "png" or "retained_input_sha256" in request
                             or draft.get("type") != nino12.KIND or bundle.get("signal_kind") != nino12.KIND):
            raise PreviewError("graphic_unavailable")
        if bundle.get("signal_kind") in ("observed_metar_contrast", "c3s_daily_archive_record") and request.get("format") != "png":
            raise PreviewError("graphic_unavailable")
        # Bound the full retained story before canonical hashing and validation.
        retained_bundle = _retained_bundle_json(bundle)
        from src.media import gist_media, gist_nwps_media
        nwps_source_capture = None
        river_png = request.get("format") == "river_png"
        river_attachment = request.get("format") == "png" and gist_nwps_media.claims(bundle)
        if river_attachment and ("retained_input_sha256" in request or synthetic):
            raise PreviewError("bad_request")
        if gist_nwps_media.claims(bundle) and not river_attachment:
            from src.media import gist_assets, nwps_capture
            try:
                nwps_source_capture = nwps_capture.load(bundle, draft["review_context"].get(nwps_capture.CONTEXT_KEY), store)
            except gist_assets.MediaStoreError as exc:
                raise PreviewError("media_hold", exc.code) from None
        elif river_png:
            raise PreviewError("graphic_unavailable")
        store_backed = river_attachment or (request.get("format") == "png" and gist_media.needs_retained_input(bundle))
        if store_backed:
            spec = source = context = None
        else:
            if "retained_input_sha256" in request:
                raise PreviewError("bad_request")
            if nino12_chart:
                spec = nino12.spec_for_saved_nomination(draft, synthetic=synthetic, policy_source_sha256=policy_sha)
                source, context = nino12.SOURCE_LABEL, nino12.source_context(spec["evidence"])
            else:
                spec, source, context = qualified_spec(bundle, synthetic=synthetic, include_viirs=True,
                                                      include_temperature=True, include_awc=True, include_c3s_daily=True,
                                                      include_coastal=request.get("format") == "png",
                                                      include_imerg=request.get("format") == "png",
                                                      nwps_source_capture=nwps_source_capture)
        budget.remaining()
        if river_attachment:
            prepared = gist_nwps_media.prepare(bundle, draft["review_context"], store)
            rendered = None
        elif request.get("format") == "png":
            prepared = gist_media.prepare_media(bundle, synthetic=synthetic, store=store,
                                                retained_input_sha256=request.get("retained_input_sha256"))
            rendered = None
        elif river_png:
            from src.media.nwps_forecast_png import render_nwps_png
            assert spec is not None
            rendered = render_nwps_png(spec, context)
        else:
            assert spec is not None
            rendered = render_svg(**spec)
        budget.remaining()
        current = _selected(read_state(), request)
        if (current["status"] != original_status
                or _retained_bundle_json(current["review_context"]["two_bot"]["bundle"],
                                         code="stale_preview") != retained_bundle):
            raise PreviewError("stale_preview")
        if nino12_chart:
            nino12.spec_for_saved_nomination(current, synthetic=synthetic, policy_source_sha256=policy_sha)
        budget.remaining()
        if store_backed:
            result = _store_backed_result(request, prepared, policy_sha, runtime_sha, bundle)
        elif request.get("format") == "png" and prepared["descriptor"]["kind"] != MEDIA_TEMPERATURE:
            # New families: the bounded description sent to X and the expanded
            # source description stay separate. Posting disclosure is display-only;
            # approval and the sender recheck source time independently.
            from src.media.gist_media import posting_window
            descriptor = prepared["descriptor"]
            result = {"schema_version": 4, "draft_id": request["draft_id"],
                "revision_identity": deepcopy(request["expected_revision"]),
                "policy_source_sha256": policy_sha, "preview_runtime_sha256": runtime_sha,
                "media_kind": descriptor["kind"], "media_descriptor": descriptor,
                "media_descriptor_sha256": fingerprint(descriptor),
                "png_base64": base64.b64encode(prepared["png"]).decode("ascii"),
                "png_sha256": descriptor["image"]["png_sha256"], "title": prepared["title"],
                "delivery_text": prepared["delivery_text"], "expanded_description": prepared["full_text"],
                "scope": prepared["scope"], "source": source, "source_context": context,
                "posting_window": posting_window(bundle), "width": 1200, "height": 1500,
                "publication_approved": False, "attachment": False}
        elif request.get("format") == "png":
            descriptor = prepared["descriptor"]
            assert spec is not None
            result = {"schema_version": 3, "draft_id": request["draft_id"],
                "revision_identity": deepcopy(request["expected_revision"]),
                "policy_source_sha256": policy_sha, "preview_runtime_sha256": runtime_sha,
                "media_descriptor": descriptor, "media_descriptor_sha256": fingerprint(descriptor),
                "png_base64": base64.b64encode(prepared["png"]).decode("ascii"),
                "png_sha256": descriptor["png_sha256"], "title": prepared["title"],
                "alt_text": descriptor["alt_text"], "scope": spec["evidence"]["scope"],
                "source": source, "source_context": context, "width": 1200, "height": 1500,
                "publication_approved": False, "attachment": False}
        elif river_png:
            assert rendered is not None
            result = {"schema_version": 7, "draft_id": request["draft_id"],
                      "revision_identity": deepcopy(request["expected_revision"]),
                      "policy_source_sha256": policy_sha, "preview_runtime_sha256": runtime_sha,
                      "binding": rendered["binding"], "cache_key": rendered["cache_key"],
                      "png_base64": base64.b64encode(rendered["png"]).decode("ascii"),
                      **{key: rendered[key] for key in ("title", "alt_text", "scope", "width", "height")},
                      "source": source, "source_context": context,
                      "publication_approved": False, "attachment": False}
        else:
            assert rendered is not None
            result = {"schema_version": 2, "draft_id": request["draft_id"],
                  "revision_identity": deepcopy(request["expected_revision"]),
                  "policy_source_sha256": policy_sha, "preview_runtime_sha256": runtime_sha,
                  "binding": rendered["binding"], "cache_key": rendered["cache_key"],
                  "svg_sha256": rendered["svg_sha256"], "svg_utf8": rendered["svg"].decode("utf-8"),
                  "title": rendered["title"], "alt_text": rendered["alt_text"], "scope": rendered["scope"],
                  "source": source, "source_context": context,
                  "width": rendered["width"], "height": rendered["height"],
                  "publication_approved": False, "attachment": False}
        body = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(body) > MAX_RESPONSE:
            raise PreviewError("media_hold", "media_preview_too_large") if store_backed else PreviewError("graphic_unavailable")
        return body
    except PreviewError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, RecursionError, OverflowError) as exc:
        # Store-backed lanes name their closed operator outcome; native lanes keep their reply.
        hold = getattr(exc, "code", None) if store_backed else None
        raise PreviewError("media_hold", hold) if hold else PreviewError("graphic_unavailable") from exc
