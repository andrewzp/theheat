"""Retain the dated CHIRPS source in the existing local media artifact store."""

from __future__ import annotations

import argparse
import json

from src.commands import fews_seasonal_generation as fews, postgres_media as media
from src.commands.media_journal import MediaJournalError
from src.commands.preview_ingress import safe_environment
from src.commands.schema import CommandError
from src.evaluation.file_boundary import read_regular
from src.media import fews_rank_map as rank

RASTER_BOUND = 2_000_000
LOG_BOUND = 64_000


def retain(authority, raw: bytes, log: bytes) -> dict:
    safe_environment()
    fews.refuse(authority.environment == "local", "fews_rank_local_only")
    rank.crop_raster(raw, log)
    with authority.projections._connection(writing=True) as c:
        authority._validate(c)
        media.validate(c, authority.environment)
        raster_sha = media._artifact(c, raw)
        log_sha = media._artifact(c, log)
    return dict(raster_sha256=raster_sha, producer_log_sha256=log_sha, publication_approved=False)


def current(authority, c, draft, brief, bundle, now):
    fews.assert_current(authority, c, brief, now)
    fews.refuse(brief["bundle"] == bundle and draft["review_context"].get(fews.REFERENCE_KEY)
                == brief["save"]["review_context"][fews.REFERENCE_KEY], "fews_rank_map_source_changed")
    try:
        raw = media._raw(c, rank.RASTER_SHA, RASTER_BOUND)
        log = media._raw(c, rank.LOG_SHA, LOG_BOUND)
        spec = rank.graphic_spec(bundle, raw, log)
    except (MediaJournalError, ValueError, KeyError, TypeError, OSError):
        raise CommandError("fews_rank_map_unavailable", "The exact CHIRPS archive raster and producer log are required") from None
    fews.refuse(rank.caption_matches(draft["text"], spec["evidence"]), "fews_rank_map_copy_scope")
    return spec


def main() -> int:
    from src.commands.postgres_authority import PostgresCommandAuthority

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("socket-directory", "database", "user", "raster", "producer-log"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--database-port", required=True, type=int)
    args = parser.parse_args()
    try:
        safe_environment()
        authority = PostgresCommandAuthority(socket_directory=args.socket_directory, database=args.database,
                                             user=args.user, port=args.database_port, environment="local")
        result = retain(authority, read_regular(args.raster, RASTER_BOUND), read_regular(args.producer_log, LOG_BOUND))
    except (OSError, ValueError):
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
