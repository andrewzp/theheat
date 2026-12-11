"""A retained JMA review cannot be replaced with an older capture."""

from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.data import jma_completed_highs as jma
from src.data.bounded_http import Response
from tests.test_jma_completed_highs import DAY, NOW, capture
from tests.test_postgres_projection import cluster as cluster, database as database, repository as repository


def test_jma_review_head_refuses_an_older_or_equal_time_capture(repository):
    from src.commands.retain_jma_completed_highs import retain
    from src.storage.retained_reports import ReportError, RetainedReportSession

    _, runtime, _ = repository
    authority = SimpleNamespace(environment="local", projections=runtime)
    session = RetainedReportSession(runtime)
    url = jma.source_url(DAY)

    def submit(raw, captured, previous, operation):
        _, details = jma.capture_current(clock=lambda: captured, get=lambda *_: Response(
            url, url, 200, {"content-type": "text/csv"}, raw, len(raw),
        ))
        receipt = dict(source=jma.SOURCE_KEY, status="success", observed=details["normal_observations"],
                       promoted=0, writer_attempted=0, drafted=0, details={jma.SOURCE_KEY: details})
        return retain(authority, raw, receipt, expected_head=previous, operation_id=operation, clock=lambda: NOW)

    first_raw, revised_raw = capture(), capture(second_value="24.6")
    first_time, revised_time = NOW - timedelta(hours=2), NOW - timedelta(hours=1)
    first_id = str(uuid4())
    first = submit(first_raw, first_time, None, first_id)
    revised = submit(revised_raw, revised_time, first["report_sha256"], str(uuid4()))
    lineage, current_head = revised["lineage_id"], revised["report_sha256"]
    _, current = session.read_current(lineage, current_head)
    assert revised["sequence"] == 2 and current["claims"][0]["quantity"]["value"] == "2"

    # A fresh operation with the current predecessor still cannot roll
    # evidence back to either an older capture or a clock-tied variant.
    for stale_time in (first_time, revised_time):
        with pytest.raises(ReportError, match="^report_capture_not_newer$"):
            submit(first_raw, stale_time, current_head, str(uuid4()))
        assert session.read_current(lineage, current_head)[1] == current

    # A retry retrieves its existing receipt even after a later revision.
    assert submit(first_raw, first_time, None, first_id) == first
    assert session.read_current(lineage, current_head)[1] == current

    # A later actual capture can advance the same lineage.
    newest = submit(revised_raw, NOW, current_head, str(uuid4()))
    assert newest["sequence"] == 3
