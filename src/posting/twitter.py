from __future__ import annotations

"""X/Twitter posting via tweepy."""

import json
import os
from io import BytesIO

import tweepy

from src.posting.x_media import XMediaAPI

API_KEY = os.environ.get("TWITTER_API_KEY", "")
API_SECRET = os.environ.get("TWITTER_API_SECRET", "")
ACCESS_TOKEN = os.environ.get("TWITTER_ACCESS_TOKEN", "")
ACCESS_SECRET = os.environ.get("TWITTER_ACCESS_SECRET", "")
FORBIDDEN_PROBLEM_TYPES = {
    f"https://{host}/2/problems/{problem}": problem
    for host in ("api.x.com", "api.twitter.com")
    for problem in ("client-forbidden", "not-authorized-for-resource", "missing-scopes", "unsupported-authentication")
}


def sender_text_source() -> str:
    """The shared mode used for the manual sender and its transport diagnostics."""
    return os.environ.get("THEHEAT_SENDER_TEXT_SOURCE", "").strip()


def _get_client() -> tweepy.Client | None:
    if not all([API_KEY, API_SECRET, ACCESS_TOKEN, ACCESS_SECRET]):
        return None
    return tweepy.Client(
        consumer_key=API_KEY,
        consumer_secret=API_SECRET,
        access_token=ACCESS_TOKEN,
        access_token_secret=ACCESS_SECRET,
    )


def _get_upload_api() -> XMediaAPI | None:
    if not all([API_KEY, API_SECRET, ACCESS_TOKEN, ACCESS_SECRET]):
        return None
    return XMediaAPI(
        API_KEY,
        API_SECRET,
        ACCESS_TOKEN,
        ACCESS_SECRET,
    )


def _declared(send, stage=None):
    """Each X SDK phase consumes the declared platform stage before egress."""
    from src.posting import outbox_outcome
    from src.two_bot.call_inventory import consume
    ticket = consume("x_publish", provider="x")
    entry = outbox_outcome.begin(stage) if stage else None
    try:
        response = send()
    except BaseException as exc:
        outbox_outcome.finish(entry, exc)
        ticket.settle("unknown")
        raise
    outbox_outcome.finish(entry)
    ticket.settle("returned")
    return response


def upload_png(api, png: bytes, **options):
    """One SDK phase; authorization and durable effects belong to its caller."""
    if isinstance(api, XMediaAPI):
        try:
            api.validate_png(png)
        except tweepy.TweepyException:
            from src.posting.outbox_outcome import refuse_before_egress
            refuse_before_egress("media_preflight_invalid")
            raise
    return _declared(lambda: api.media_upload(filename="hot10.png", file=BytesIO(png), **options), "upload")


def set_alt_text(api, media_id: str, alt_text: str, **options):
    if isinstance(api, XMediaAPI):
        try:
            api.validate_metadata(media_id, alt_text)
        except tweepy.TweepyException:
            from src.posting.outbox_outcome import refuse_before_egress
            refuse_before_egress("media_metadata_preflight_invalid")
            raise
    return _declared(lambda: api.create_media_metadata(media_id, alt_text, **options), "alt")


def create_post(client, text: str, media_ids=None, **options):
    if media_ids is not None:
        options["media_ids"] = media_ids
    return _declared(lambda: client.create_tweet(text=text, **options), "create")


def _forbidden_problem(error: tweepy.TweepyException) -> str | None:
    if not isinstance(error, tweepy.Forbidden):
        return None
    # Tweepy has already read the create response. Keep only a documented type.
    raw = getattr(error.response, "content", None)
    if not isinstance(raw, bytes) or not 0 < len(raw) <= 16384:
        return None
    try:
        fields = json.loads(raw, object_pairs_hook=tuple)
    except (ValueError, RecursionError):
        return None
    if not isinstance(fields, tuple):
        return None
    types = [value for key, value in fields if key == "type"]
    if len(types) == 1 and isinstance(types[0], str):
        return FORBIDDEN_PROBLEM_TYPES.get(types[0])
    return None


def post_tweet(
    text: str,
    media_png: bytes | None = None,
    alt_text: str | None = None,
) -> dict | None:
    """Post a tweet. Returns response dict, rate-limit sentinel, or None on failure.

    Returns ``{"error": "rate_limited"}`` on 429 so callers can distinguish
    transient rate limits from permanent failures.
    """
    from src.posting.outbox_outcome import refuse_before_egress, write_allowed
    private_logs = sender_text_source() == "state"
    client = _get_client()
    if not client:
        print("[twitter] No credentials configured, skipping post")
        refuse_before_egress("credentials_unavailable")
        return None

    try:
        media_ids = None
        if media_png is not None:
            upload_api = _get_upload_api()
            if upload_api is None:
                print("[twitter] No upload API credentials configured, skipping post")
                refuse_before_egress("upload_credentials_unavailable")
                return None
            if not write_allowed("upload"):
                return None
            media = upload_png(upload_api, media_png)
            media_id = str(media.media_id)
            if alt_text:
                if not write_allowed("alt"):
                    return None
                set_alt_text(upload_api, media_id, alt_text)
            media_ids = [media_id]

        if not write_allowed("create"):
            return None
        response = create_post(client, text, media_ids)
        tweet_id = response.data["id"]
        if private_logs:
            # Leave the exact receipt recoverable if the final state save fails.
            if isinstance(tweet_id, str) and 1 <= len(tweet_id) <= 24 and tweet_id.isascii() and tweet_id.isdecimal():
                print(f"[twitter] X post ID {tweet_id}")
            else:
                print("[twitter] X create acknowledged")
        else:
            print(f"[twitter] Posted tweet {tweet_id}: {text[:60]}...")
        return {"id": tweet_id, "text": text}
    except tweepy.TooManyRequests:
        print("[twitter] Rate limited (429), tweet will stay in drafts for retry")
        return {"error": "rate_limited"}
    except tweepy.Unauthorized:
        print("[twitter] Auth failure (401)")
        return None
    except tweepy.TweepyException as e:
        status = getattr(getattr(e, "response", None), "status_code", None)
        if type(status) is int and status == 403:
            problem = _forbidden_problem(e)
            detail = f", {problem}" if problem else ""
            print(f"[twitter] X publish request failed (HTTP 403{detail})")
        elif private_logs:
            detail = f" (HTTP {status})" if type(status) is int and 400 <= status <= 599 else ""
            print(f"[twitter] X publish request failed{detail}")
        else:
            print(f"[twitter] Error: {e}")
        return None
