from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from src.data.cge_flood_bulletin import BulletinHeld, parse_latest_bulletin

DAY = date(2026, 12, 16)
NOW = datetime(2026, 12, 17, 12, tzinfo=UTC)
OBSERVED = (
    "Conforme dados do CGE da Prefeitura de São Paulo, a cidade acumulou "
    "72,0mm de média de chuva até às 18h. O mês já acumulou 180,0mm, "
    "este valor é 20,0% acima da média de dezembro que é de 150,0mm."
)
REGIONS = "A capital paulista registrou nesta quarta-feira (16) os seguintes valores por região: 100mm"
IMPACTS = (
    "Transbordamento do Córrego Único Ponto 2 - Rua Um;",
    "Transbordamento do Rio Novo, Vila Exemplo;",
)
PARTIAL = "Conforme dados parciais do CGE da Prefeitura de São Paulo, a cidade acumulou cerca de 60,0mm de média."


def _card(*blocks, article_id=100, time="22:10", stamp="16/12/2026", weekday="Quarta-feira",
          title="Observações publicadas"):
    return (
        f'<div class="noticia"><a href="noticias.jsp?id={article_id}">'
        f'<h1>{title}</h1><h2>{stamp} {time} - {weekday}</h2></a>'
        + "".join(f"<p><strong>{block}</strong></p>" for block in blocks)
        + '<div class="barra-compartilhamento"></div></div>'
    )


def _parse(*cards, local_day=DAY, now=NOW):
    return parse_latest_bulletin("".join(cards).encode("utf-8"), local_day=local_day, now=now)


def test_bound_city_average_and_explicit_overflows_exclude_forecasts_and_point_gauges():
    report = _parse(_card(
        *IMPACTS,
        "Transbordamento do Córrego Único Ponto 3 - Rua Dois;",
        "Iminência de transbordamento do Rio Distante",
        "Vila Distante, Zona Leste - não houve transbordamento",
        OBSERVED,
        REGIONS,
        "Radar mostra potencial para alagamentos. Rio do Interior: 400,0mm",
    ))
    assert report.source_url.endswith("?id=100")
    assert report.observed_through.isoformat() == "2026-12-16T18:00:00-03:00"
    assert report.issued_at.isoformat() == "2026-12-16T22:10:00-03:00"
    assert (report.citywide_mm, report.monthly_normal_mm, report.usual_month_percent) == (
        Decimal("72.0"), Decimal("150.0"), 48,
    )
    assert report.confirmed_waterways == ("Rio Novo", "Córrego Único")


def test_only_latest_article_counts_and_never_reverts_to_an_earlier_comparison():
    previous = _card(OBSERVED, REGIONS, *IMPACTS, time="21:10", article_id=101)
    latest = _card(PARTIAL, *IMPACTS, time="22:15", article_id=102)
    for index in ((previous, latest), (latest, previous)):
        with pytest.raises(BulletinHeld, match="cge_missing_scoped_observation"):
            _parse(*index)


def test_date_index_permalink_and_decoration_share_one_edition_identity():
    edition = _card(OBSERVED, REGIONS, *IMPACTS)
    earlier = _card(PARTIAL, article_id=99, time="20:10")
    assert _parse(earlier, edition) == _parse('<aside>Navigation changes</aside>' + edition)
    new = OBSERVED.replace("72,0mm", "73,0mm")
    initial = _parse(edition)
    assert _parse(_card(new, REGIONS, *IMPACTS)).article_sha256 != initial.article_sha256
    assert _parse(_card(OBSERVED, REGIONS, *IMPACTS, title="Boletim atualizado")).article_sha256 != initial.article_sha256


@pytest.mark.parametrize(("blocks", "reason"), [
    ((PARTIAL, REGIONS, *IMPACTS), "missing_scoped_observation"),
    ((OBSERVED.replace("cidade", "estação"), REGIONS, *IMPACTS), "missing_scoped_observation"),
    ((OBSERVED, OBSERVED, REGIONS, *IMPACTS), "missing_scoped_observation"),
    ((OBSERVED, REGIONS.replace("(16)", "(15)"), *IMPACTS), "observation_date_changed"),
    ((OBSERVED.replace("dezembro", "novembro"), REGIONS, *IMPACTS), "observation_date_changed"),
    ((OBSERVED.replace("18h", "23h"), REGIONS, *IMPACTS), "observation_stale_or_future"),
    ((OBSERVED.replace("18h", "25h"), REGIONS, *IMPACTS), "invalid_cutoff"),
    ((OBSERVED.replace("20,0%", "10,0%"), REGIONS, *IMPACTS), "inconsistent_comparison"),
    ((OBSERVED.replace("150,0mm", "0,0mm"), REGIONS, *IMPACTS), "inconsistent_comparison"),
    ((OBSERVED.replace("72,0mm", "30,0mm"), REGIONS, *IMPACTS), "below_editorial_gate"),
    ((OBSERVED, REGIONS, IMPACTS[0], "Iminência de transbordamento do Rio Novo"), "below_editorial_gate"),
    ((OBSERVED, REGIONS, *IMPACTS, "Não houve transbordamento do Rio Novo"), "conflicting_overflow"),
    ((OBSERVED, REGIONS, *IMPACTS, "Retificação de texto"), "correction_requires_review"),
    ((OBSERVED, REGIONS, *IMPACTS, "<script>malformed</script>"), "unexpected_article_markup"),
])
def test_refuses_when_the_exact_claim_is_missing_weak_or_contradictory(blocks, reason):
    with pytest.raises(BulletinHeld, match=f"cge_{reason}"):
        _parse(_card(*blocks))


def test_local_saturday_and_issue_date_are_bound():
    blocks = (OBSERVED, REGIONS.replace("quarta-feira (16)", "sábado (19)"), *IMPACTS)
    report = _parse(_card(*blocks, stamp="19/12/2026", weekday="Sábado"),
                    local_day=date(2026, 12, 19), now=NOW + timedelta(days=3))
    assert report.observed_through.date() == date(2026, 12, 19)
    with pytest.raises(BulletinHeld, match="cge_observation_date_changed"):
        _parse(_card(*blocks))
    with pytest.raises(BulletinHeld, match="cge_invalid_issue"):
        _parse(_card(*blocks, weekday="Sábado"))


def test_rejects_stale_wrong_day_invalid_edition_and_shared_latest_timestamp():
    edition = _card(OBSERVED, REGIONS, *IMPACTS)
    with pytest.raises(BulletinHeld, match="cge_observation_stale_or_future"):
        _parse(edition, now=NOW + timedelta(days=1))
    with pytest.raises(BulletinHeld, match="cge_invalid_issue"):
        _parse(edition, now=NOW - timedelta(days=1))
    with pytest.raises(BulletinHeld, match="cge_invalid_issue"):
        _parse(edition, local_day=date(2026, 12, 17))
    with pytest.raises(BulletinHeld, match="cge_duplicate_article"):
        _parse(edition, edition)
    with pytest.raises(BulletinHeld, match="cge_conflicting_latest_articles"):
        _parse(edition, _card(OBSERVED, REGIONS, *IMPACTS, article_id=101))


@pytest.mark.parametrize(("start", "end"), [("<!--", "-->"), ("<script>", "</script>"), ("<template>", "</template>")])
def test_hidden_markup_cannot_supply_an_article(start, end):
    with pytest.raises(BulletinHeld, match="cge_unrecognized_day_index"):
        _parse(start + _card(OBSERVED, REGIONS, *IMPACTS) + end)


def test_partial_real_boundary_with_decoy_comment_refuses():
    edition = _card(OBSERVED, REGIONS, *IMPACTS)
    incomplete = edition.replace('<div class="barra-compartilhamento">', '<div class="not-article">')
    decoy = '<!-- <div class="barra-compartilhamento"> -->'
    with pytest.raises(BulletinHeld, match="cge_unrecognized_day_index"):
        _parse(incomplete + decoy)


def test_shared_controls_must_close_the_article_that_owns_the_evidence():
    edition = _card(OBSERVED, REGIONS, *IMPACTS)
    with pytest.raises(BulletinHeld, match="cge_unrecognized_article"):
        _parse(edition.replace("</a>", "</a></div>", 1))
    with pytest.raises(BulletinHeld, match="cge_unexpected_article_markup"):
        _parse(edition.replace("<p>", "<p hidden>", 1))
    with pytest.raises(BulletinHeld, match="cge_unrecognized_day_index"):
        _parse('<div class="d-none">' + edition + '</div>')


@pytest.mark.parametrize(("blocks", "reason"), [
    (("Dados de terça-feira (15):", OBSERVED, "Dados de quarta-feira (16):", REGIONS, *IMPACTS),
     "observation_date_changed"),
    ((OBSERVED, REGIONS, *IMPACTS, "O valor de 72,0mm refere-se a ontem."), "observation_date_changed"),
    ((OBSERVED, REGIONS, IMPACTS[0], "Transbordamento do Rio Novo - descartado;"), "below_editorial_gate"),
    ((OBSERVED, REGIONS, IMPACTS[0], "Previsão para quinta-feira (17):", IMPACTS[1]), "below_editorial_gate"),
    ((OBSERVED, REGIONS, IMPACTS[0], "Transbordamento do Córrego Único Ponto três - Rua Dois;"),
     "below_editorial_gate"),
])
def test_cannot_borrow_another_day_or_use_negated_forecast_or_duplicate_impacts(blocks, reason):
    with pytest.raises(BulletinHeld, match=f"cge_{reason}"):
        _parse(_card(*blocks))


def test_redirect_refuses_oversized_body_without_reading_or_following(monkeypatch):
    from io import BytesIO
    import requests

    from src.data import cge_flood_bulletin as cge
    from tests.live_content_harness import _reply, trap_network

    urls = []
    reads = []

    class CountReads(BytesIO):
        def read(self, count=-1):
            data = super().read(count)
            reads.append(len(data))
            return data

    def adapter_send(_adapter, request, **_options):
        urls.append(request.url)
        assert "authorization" not in request.headers
        response = _reply(request, 302, b"", {"content-type": "text/html", "location": "https://example.invalid/"})
        response.raw = CountReads(b"x" * (cge.MAX_BYTES + 8192))
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", adapter_send)
    trap_network(monkeypatch.setattr)
    with pytest.raises(BulletinHeld, match="cge_unexpected_source_response"):
        cge._request_inprocess("2026-12-16", 1.0)
    assert urls == [f"{cge.DAY_INDEX_URL}?data=2026-12-16"]
    assert reads == []


def test_owned_read_process_is_terminated_after_timeout(monkeypatch):
    import subprocess
    import sys

    from src.data import cge_flood_bulletin as cge

    run = subprocess.run

    def trickling_candidate(command, **kwargs):
        assert command[-1] == "2026-12-16"
        assert kwargs["timeout"] == 0.2 and "HTTP_PROXY" not in kwargs["env"]
        return run([sys.executable, "-I", "-c", "import time;time.sleep(10)"], **kwargs)

    monkeypatch.setattr(subprocess, "run", trickling_candidate)
    with pytest.raises(BulletinHeld, match="cge_read_limit"):
        cge._request_page("2026-12-16", 0.2)
