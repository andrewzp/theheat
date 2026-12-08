#!/usr/bin/env python3
"""Find one incident in an already retained Ecuador SNGR national rainfall bulletin.

This local review tool reads the exact PDF identified by its SHA-256. It does
not fetch files, judge translations, open the database or request a draft.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MAX_PDF_BYTES = 8 * 1024 * 1024
MAX_EXTRACT_BYTES = 2 * 1024 * 1024
MAX_PAGES = 80
MAX_EXCERPT_BYTES = 16 * 1024

TITLE = re.compile(r"(?m)^\s*SitRep (\d{1,5})\s+[–-]\s+Lluvias\b")
PUBLICATION = re.compile(
    r"Fecha y hora de publicación:\s+\w+,\s+(\d{1,2}) de (\w+) de (\d{4})\s*[–-]\s*"
    r"(\d{2}:\d{2}(?::\d{2})?)\s*/\s*página 1 de (\d{1,3})\b",
    re.IGNORECASE,
)
CUTOFF = re.compile(
    r"Este informe cubre el período desde[^\n]+?hasta el\s+(\d{2}/\d{2}/\d{4})[,\s–-]+"
    r"(\d{2}:\d{2}(?::\d{2})?)\b",
    re.IGNORECASE,
)
MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)
BULLET = re.compile(r"(?m)^[ \t]*•[ \t]+")
ENTRY = re.compile(r"([^/\n]{1,120}) / ([^/\n]{1,120}) / ([^/\n]{1,120}) / ")
EVENT = re.compile(r"(?m)^[ \t]*([^•\n]{1,80}?)\s+•\s+(\d{4}-\d{2}-\d{2} \d{2}:\d{2})[ \t]*$")
RESPONSE = re.compile(r"(?mi)^\s*Acciones de respuesta:\s*$")
COUNTS = {
    "homes_destroyed": r"viviendas destruidas",
    "bridges_destroyed": r"puentes? destruidos?",
    "people_directly_affected": r"personas afectadas directamente",
    "people_injured": r"personas heridas",
}


def _clock(day: date, clock: str) -> str:
    return datetime.fromisoformat(f"{day}T{clock}").isoformat(
        timespec="minutes" if len(clock) == 5 else "seconds"
    )


def inspect_text(text: str, place: tuple[str, str, str], hazard: str, onset: datetime) -> dict:
    """Scope the original extract to one explicit place, hazard and onset."""
    if len(text.encode("utf-8")) > MAX_EXTRACT_BYTES:
        raise ValueError("sngr_extract_bound")
    if onset.tzinfo is not None or onset.second or onset.microsecond:
        raise ValueError("sngr_onset_requires_source_local_minute")
    pages = text.removesuffix("\f").split("\f")
    if not 1 <= len(pages) <= MAX_PAGES or any(not page.strip() for page in pages):
        raise ValueError("sngr_extract_page_count")
    first = pages[0]
    titles = TITLE.findall(first)
    if len(titles) != 1 or "INFORME DE SITUACIÓN NACIONAL" not in first:
        raise ValueError("sngr_national_report")

    publication = PUBLICATION.search(first)
    published_at = None
    if publication:
        day, month, year, clock, page_count = publication.groups()
        if int(page_count) != len(pages):
            raise ValueError("sngr_extract_page_count")
        issued_day = date(int(year), MONTHS.index(month.lower()) + 1, int(day))
        published_at = _clock(issued_day, clock)
    elif re.search(r"fecha y hora de publicación", first, re.IGNORECASE):
        raise ValueError("sngr_publication_label_unparsed")
    cutoff = CUTOFF.search(first)
    report_through = None
    if cutoff:
        cutoff_day, clock = cutoff.groups()
        day = datetime.strptime(cutoff_day, "%d/%m/%Y").date()
        report_through = _clock(day, clock)
    if published_at and report_through and datetime.fromisoformat(published_at) < datetime.fromisoformat(report_through):
        raise ValueError("sngr_publication_precedes_cutoff")

    target_clock = onset.strftime("%Y-%m-%d %H:%M")
    matches = []
    for page_number, page in enumerate(pages, 1):
        bullets = list(BULLET.finditer(page))
        for index, bullet in enumerate(bullets):
            heading = ENTRY.match(page, bullet.end())
            if not heading or tuple(value.strip() for value in heading.groups()) != place:
                continue
            stop = bullets[index + 1].start() if index + 1 < len(bullets) else len(page)
            raw = page[bullet.start():stop]
            excerpt = RESPONSE.split(raw, maxsplit=1)[0].strip()
            events = EVENT.findall(excerpt)
            if (hazard, target_clock) not in events:
                continue
            if events != [(hazard, target_clock)]:
                raise ValueError("sngr_event_scope_ambiguous")
            matches.append((page_number, excerpt))
    if len(matches) > 1:
        raise ValueError("sngr_incident_ambiguous")

    incident = None
    if matches:
        if report_through and onset > datetime.fromisoformat(report_through):
            raise ValueError("sngr_onset_after_cutoff")
        [(page_number, excerpt)] = matches
        if len(excerpt.encode("utf-8")) > MAX_EXCERPT_BYTES:
            raise ValueError("sngr_incident_excerpt_bound")
        quantities = {}
        for name, label in COUNTS.items():
            rows = re.findall(rf"(?m)^[ \t]*- (\d{{1,9}}|\d{{1,3}}(?:,\d{{3}})+) {label}\.?[ \t]*$", excerpt)
            if len(rows) > 1:
                raise ValueError("sngr_impact_ambiguous")
            if rows:
                quantities[name] = int(rows[0].replace(",", ""))
        incident = {"page": page_number, "place": list(place), "hazard": hazard,
                    "onset_local": onset.isoformat(timespec="minutes"),
                    "reported_quantities": quantities, "excerpt": excerpt}
    return {"edition": int(titles[0]), "printed_publication_local": published_at,
            "printed_cutoff_local": report_through, "incident": incident}


def main(argv: list[str] | None = None) -> int:
    from src.evaluation.file_boundary import read_regular

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", help="An explicitly retained SNGR national rainfall PDF")
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--place", nargs=3, required=True, metavar=("PROVINCE", "CANTON", "PARISH"))
    parser.add_argument("--hazard", required=True, help="The literal source hazard label")
    parser.add_argument("--onset-local", required=True, help="The literal local onset, YYYY-MM-DDTHH:MM")
    options = parser.parse_args(argv)
    try:
        pdf = read_regular(options.pdf, MAX_PDF_BYTES)
        content_sha = sha256(pdf).hexdigest()
        if (content_sha != options.sha256 or not pdf.startswith(b"%PDF")
                or not pdf.rstrip().endswith(b"%%EOF")):
            raise ValueError("sngr_pdf_identity")
        extracted = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", "-f", "1", "-l", str(MAX_PAGES + 1), "-", "-"],
            input=pdf, capture_output=True, timeout=20, check=True,
        ).stdout.decode("utf-8", errors="strict")
        province, canton, parish = options.place
        receipt = inspect_text(
            extracted, (province, canton, parish), options.hazard, datetime.fromisoformat(options.onset_local)
        )
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        code = str(exc)
        safe_code = code if re.fullmatch(r"[a-z_]{1,60}", code) else "sngr_report_unavailable"
        print(json.dumps({"refused": safe_code}))
        return 2
    print(json.dumps({"source_sha256": content_sha, **receipt}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
