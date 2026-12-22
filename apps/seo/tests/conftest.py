from types import SimpleNamespace

import pytest

from apps.seo import crawler
from apps.seo.models import SeoCrawl, SeoPage
from apps.tracking.models import Project, ProjectOrigin

ORIGIN = "https://sklep.example.test"
OTHER_ORIGIN = "https://blog.example.test"
JSONLD = '<script type="application/ld+json">{"@type": "WebPage", "name": "Buty"}</script>'
WORDS = " ".join(["słowo"] * 200)


def html(title="Poradnik - jak dobrać buty do biegania w terenie", description="d" * 120, body=None, head=JSONLD):
    """Dokument HTML bez problemów SEO (tytuł, opis, jeden H1, dość treści, JSON-LD), nadpisywalny argumentami."""
    body = f"<h1>Buty do biegania</h1><p>{WORDS}</p>" if body is None else body
    return (
        f'<html lang="pl"><head><title>{title}</title>'
        f'<meta name="description" content="{description}">{head}</head><body>{body}</body></html>'
    )


def response(
    url,
    body: str | bytes = "",
    *,
    status=200,
    content_type="text/html",
    location="",
    robots="",
    error="",
    truncated=False,
):
    """Wynik pobrania adresu (jak z `crawler.fetch`)."""
    data = body.encode() if isinstance(body, str) else body
    return crawler.FetchResult(
        url,
        status,
        content_type=content_type,
        body=data,
        location=location,
        robots=robots,
        error=error,
        truncated=truncated,
    )


@pytest.fixture
def project(db):
    """Projekt z dwiema dozwolonymi witrynami: ORIGIN i OTHER_ORIGIN."""
    project = Project.objects.create(name="Sklep")
    ProjectOrigin.objects.create(project=project, origin=ORIGIN)
    ProjectOrigin.objects.create(project=project, origin=OTHER_ORIGIN)
    return project


@pytest.fixture
def other_project(db):
    """Inny projekt bez witryn."""
    return Project.objects.create(name="Inny")


@pytest.fixture
def crawl(project):
    """Trwający crawl witryny ORIGIN (przed odczytem mapy witryny)."""
    return SeoCrawl.objects.create(project=project, origin=ORIGIN, status=SeoCrawl.Status.RUNNING)


@pytest.fixture
def site(monkeypatch):
    """Fałszywa witryna: słownik adres → wynik pobrania; brakujący adres odpowiada 404.

    Podmienia `crawler.fetch`, więc serwisy nie wykonują żadnych żądań sieciowych.
    """
    pages: dict[str, crawler.FetchResult] = {}
    requested: list[str] = []

    def fake_fetch(url, *, max_bytes=crawler.fetcher.MAX_BYTES):
        requested.append(url)
        return pages.get(url) or response(url, status=404)

    monkeypatch.setattr(crawler, "fetch", fake_fetch)
    return SimpleNamespace(pages=pages, requested=requested)


@pytest.fixture
def make_page(project):
    """Fabryka pobranych stron witryny ORIGIN bez problemów SEO, zapisanych bezpośrednio w bazie."""

    def make(number=1, **fields):
        defaults = {
            "project": project,
            "origin": ORIGIN,
            "url": f"{ORIGIN}/strona-{number}",
            "fetch_state": SeoPage.FetchState.DONE,
            "status_code": 200,
            "is_html": True,
            "lang": "pl",
            "title": f"Poradnik numer {number} - jak dobrać buty do biegania",
            "meta_description": f"Opis strony {number} " + "x" * 100,
            "h1_count": 1,
            "word_count": 800,
            "jsonld_types": ["WebPage"],
        }
        return SeoPage.objects.create(**{**defaults, **fields})

    return make
