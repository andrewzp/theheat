"""One explicitly invoked transfer from NOAA CPC's public monthly OISST table."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
import re
import shutil
import subprocess

from src.commands.schema import utc_text
from src.data.nino12_monthly_contract import SOURCE as SOURCE
from src.two_bot.call_inventory import consume

MAX_BYTES = 128 * 1024
_RESPONSE_TRAILER = "\n%{http_code}\n%{content_type}\n%{url_effective}\n%header{content-encoding}\n"


class SourceCaptureError(ValueError):
    """A stable disposition, without remote or shell-provided text."""


@dataclass(frozen=True)
class Capture:
    raw: bytes = field(repr=False)
    captured_at: str


def capture_monthly_table() -> Capture:
    executable = shutil.which("curl")
    if executable is None:
        raise SourceCaptureError("nino12_curl_unavailable")
    env = {"LC_ALL": "C"}
    try:
        version = subprocess.run([executable, "--disable", "--version"], env=env,
                                 capture_output=True, check=True, timeout=2).stdout
        match = re.match(rb"curl ([0-9]{1,3})\.([0-9]{1,3})\.", version)
        # Older curl only checks --max-filesize when size is advertised.
        if match is None or (int(match[1]), int(match[2])) < (8, 4):
            raise SourceCaptureError("nino12_curl_requires_8_4")

        consume("source_http_get", join=False)
        fetched = subprocess.run(
            [executable, "--disable", "--silent", "--proto", "=https", "--http1.1", "--noproxy", "*",
             "--connect-timeout", "5", "--max-time", "15", "--max-filesize", str(MAX_BYTES),
             "--header", "Accept: text/plain", "--header", "Accept-Encoding: identity",
             "--user-agent", "(theheat-bot, contact@theheat.app)",
             "--write-out", _RESPONSE_TRAILER, SOURCE],
            env=env, capture_output=True, timeout=17,
        )
    except subprocess.TimeoutExpired as exc:
        raise SourceCaptureError("nino12_source_timeout") from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SourceCaptureError("nino12_transport_unavailable") from exc

    if fetched.returncode == 28:
        raise SourceCaptureError("nino12_source_timeout")
    if fetched.returncode == 63:
        raise SourceCaptureError("nino12_source_size_refused")
    if fetched.returncode != 0:
        raise SourceCaptureError("nino12_transport_unavailable")
    fields = fetched.stdout.rsplit(b"\n", 5)
    if len(fields) != 6 or fields[1] != b"200" or fields[3] != SOURCE.encode("ascii"):
        raise SourceCaptureError("nino12_source_response_refused")
    raw, _, mime, _, encoding, trailing = fields
    if trailing != b"":
        raise SourceCaptureError("nino12_source_response_refused")
    # The pinned CPC endpoint can omit Content-Type. The complete table
    # still has to pass the separate ASCII schema and record checks.
    if mime.split(b";", 1)[0].strip().lower() not in {b"", b"text/plain"}:
        raise SourceCaptureError("nino12_source_media_type_refused")
    if encoding.strip().lower() not in {b"", b"identity"}:
        raise SourceCaptureError("nino12_source_encoding_refused")
    if not 0 < len(raw) <= MAX_BYTES:
        raise SourceCaptureError("nino12_source_size_refused")
    return Capture(raw, utc_text(datetime.now(UTC)))
