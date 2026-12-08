"""SNGR intake uses explicit incident scope and preserves unknown release clocks."""

from datetime import datetime
import json
from subprocess import CompletedProcess

import pytest

from scripts import sngr_report_review as report

PLACE = ("Litoral", "Puerto Uno", "Las Palmas")
ONSET = datetime(2026, 8, 4, 4, 35)
TITLE = "SitRep 81 – Lluvias\nINFORME DE SITUACIÓN NACIONAL\n"
ISSUED = "Fecha y Hora de publicación: martes, 4 de agosto de 2026 – 14:11 / Página 1 de 1\n"
CUTOFF = "Este informe cubre el período desde el 01/08/2026 hasta el 04/08/2026, 13:00\n"
BODY = (
    "• Litoral / Puerto Uno / Las Palmas / Zona ribereña.\n"
    "    Inundación • 2026-08-04 04:35\n"
    "    - 6 viviendas destruidas.\n"
    "    - 1 puente destruido.\n"
    "    - 1,305 personas afectadas directamente.\n"
)
OTHER = BODY.replace("04:35", "01:00").replace("6 viviendas", "75 viviendas")


def look(body=BODY, clock=ISSUED):
    return report.inspect_text(TITLE + clock + CUTOFF + body + "\f", PLACE, "Inundación", ONSET)


def test_exact_place_and_time_keep_count_rows_from_other_incidents_out():
    out = look(
        OTHER + BODY + "• Unstructured regional label\n    - 98 viviendas destruidas.\n"
        + BODY.replace("Puerto Uno", "Puerto Dos") + BODY.replace("Inundación", "Deslizamiento")
    )
    assert out["printed_publication_local"] == "2026-08-04T14:11"
    assert out["printed_cutoff_local"] == "2026-08-04T13:00"
    assert out["incident"] == {
        "page": 1, "place": list(PLACE), "hazard": "Inundación", "onset_local": "2026-08-04T04:35",
        "reported_quantities": {"homes_destroyed": 6, "bridges_destroyed": 1, "people_directly_affected": 1305},
        "excerpt": BODY.strip(),
    }


def test_missing_publication_or_exact_incident_remains_unknown():
    incomplete = look(OTHER, clock="")
    assert incomplete["printed_publication_local"] is None
    assert incomplete["printed_cutoff_local"] == "2026-08-04T13:00"
    assert incomplete["incident"] is None


@pytest.mark.parametrize(
    ("body", "error"),
    [(BODY + BODY, "sngr_incident_ambiguous"),
     (BODY + "    - 8 viviendas destruidas.\n", "sngr_impact_ambiguous"),
     (BODY + "    Deslizamiento • 2026-08-04 04:36\n", "sngr_event_scope_ambiguous")],
)
def test_conflicts_never_choose_a_row(body, error):
    with pytest.raises(ValueError, match=error):
        look(body)


def test_incomplete_extract_refuses_a_declared_page_mismatch():
    with pytest.raises(ValueError, match="sngr_extract_page_count"):
        look(clock=ISSUED.replace("1 de 1", "1 de 2"))


def test_distinct_report_clocks_cannot_reverse_chronology():
    with pytest.raises(ValueError, match="sngr_publication_precedes_cutoff"):
        look(clock=ISSUED.replace("14:11", "12:59"))
    with pytest.raises(ValueError, match="sngr_onset_after_cutoff"):
        report.inspect_text(TITLE + CUTOFF.replace("13:00", "04:00") + BODY, PLACE, "Inundación", ONSET)


def test_review_cli_requires_exact_pdf_bytes_and_passes_only_local_input(tmp_path, monkeypatch, capsys):
    from hashlib import sha256

    path = tmp_path / "report.pdf"
    body = b"%PDF-1.4\ninvented stand-in\n%%EOF"
    path.write_bytes(body)
    calls = []

    def convert(command, *, input, capture_output, timeout, check):
        assert command[-2:] == ["-", "-"] and input == body
        assert capture_output and timeout == 20 and check
        calls.append(command)
        return CompletedProcess(command, 0, (TITLE + ISSUED + BODY + "\f").encode(), b"")

    monkeypatch.setattr(report.subprocess, "run", convert)
    args = [str(path.resolve()), "--place", *PLACE, "--hazard", "Inundación", "--onset-local", ONSET.isoformat()]
    assert report.main([*args, "--sha256", "0" * 64]) == 2
    assert json.loads(capsys.readouterr().out) == {"refused": "sngr_pdf_identity"}
    assert calls == []
    digest = sha256(body).hexdigest()
    assert report.main([*args, "--sha256", digest]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["source_sha256"] == digest and data["incident"]["reported_quantities"]["homes_destroyed"] == 6
    assert len(calls) == 1
