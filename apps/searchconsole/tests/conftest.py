import time
from datetime import date
from types import SimpleNamespace

import pytest

from apps.searchconsole import client, periods
from apps.searchconsole.models import SearchConsoleProperty
from apps.searchconsole.services import sync_recent
from apps.tracking.models import Project, ProjectOrigin

ORIGIN = "https://www.sklep.example.test"
DOMAIN_SITE = "sc-domain:sklep.example.test"
PREFIX_SITE = "https://www.sklep.example.test/"
FOREIGN_SITE = "sc-domain:obcy.test"
TODAY = date(2026, 12, 29)
EMAIL = "zebratrack@projekt.iam.gserviceaccount.com"


@pytest.fixture
def project(db):
    """Projekt z jedną witryną ORIGIN."""
    project = Project.objects.create(name="Sklep")
    ProjectOrigin.objects.create(project=project, origin=ORIGIN)
    return project


@pytest.fixture
def linked(project):
    """Usługa domenowa podpięta do projektu."""
    return SearchConsoleProperty.objects.create(project=project, site_url=DOMAIN_SITE)


@pytest.fixture
def google(monkeypatch):
    """Lista usług zwracana przez Google (do modyfikacji w teście), bez żądań sieciowych."""
    sites = [
        client.Site(DOMAIN_SITE, "siteFullUser"),
        client.Site(PREFIX_SITE, "siteRestrictedUser"),
        client.Site(FOREIGN_SITE, "siteOwner"),
    ]
    monkeypatch.setattr(client, "list_sites", lambda: sites)
    monkeypatch.setattr(client, "account_email", lambda: EMAIL)
    return sites


@pytest.fixture
def google_error(monkeypatch):
    """Google nie odpowiada."""

    def fail():
        raise client.SearchConsoleError("Google nie odpowiada.")

    monkeypatch.setattr(client, "list_sites", fail)
    monkeypatch.setattr(client, "account_email", lambda: EMAIL)


@pytest.fixture
def analytics(monkeypatch):
    """Podmienia statystyki Google: `data[(usługa, dzień)]` to wiersze (strona, fraza, kliknięcia, wyświetlenia).

    `calls` zapisuje pobrane dni, a usługi z `broken` zgłaszają podany wyjątek.
    """
    state = SimpleNamespace(data={}, calls=[], broken={})

    def search_analytics(site_url, day, dimensions):
        if site_url in state.broken:
            raise state.broken[site_url]
        if dimensions == ["page"]:
            state.calls.append((site_url, day))
        size = len(dimensions)
        return [
            client.AnalyticsRow([page, query][:size], clicks, impressions, 2.5)
            for page, query, clicks, impressions in state.data.get((site_url, day), [])
        ]

    monkeypatch.setattr(client, "search_analytics", search_analytics)
    return state


@pytest.fixture
def today(monkeypatch):
    """Ustala dzisiejszą datę Google na TODAY."""
    monkeypatch.setattr(periods, "google_today", lambda: TODAY)
    monkeypatch.setattr(sync_recent, "google_today", lambda: TODAY)
    return TODAY


@pytest.fixture
def deadline():
    """Limit czasu, który nie upłynie w trakcie testu."""
    return time.monotonic() + 600
