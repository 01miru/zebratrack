"""Klient API Google Search Console działający jako konto usługi (service account)."""

import json
import logging
import os
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from typing import Any
from urllib.parse import quote

import requests
from django.conf import settings
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]
SITES_URL = "https://www.googleapis.com/webmasters/v3/sites"
INSPECTION_URL = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
TIMEOUT = 10  # sekundy
ANALYTICS_TIMEOUT = 60  # sekundy; zapytania o frazy i sprawdzanie stron bywają wolne
PAGE_SIZE = 25_000  # najwięcej wierszy w jednej odpowiedzi Google


class SearchConsoleError(Exception):
    """Nie udało się pobrać danych z Google; komunikat jest przeznaczony do panelu.

    Attributes:
        status: Kod HTTP odpowiedzi (None, gdy odpowiedzi nie było).
    """

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class NotConfiguredError(SearchConsoleError):
    """Brak poprawnego klucza konta usługi."""


@dataclass(frozen=True)
class Site:
    """Usługa Search Console widoczna dla konta usługi.

    Attributes:
        site_url: Identyfikator Google: `sc-domain:example.pl` albo prefiks adresu `https://example.pl/`.
        permission: Poziom uprawnień konta (np. `siteFullUser`).
    """

    site_url: str
    permission: str

    @property
    def is_verified(self) -> bool:
        """Czy konto ma dostęp do danych usługi."""
        return self.permission in {"siteOwner", "siteFullUser", "siteRestrictedUser"}

    @property
    def is_restricted(self) -> bool:
        """Czy uprawnienia są ograniczone (może zabraknąć danych o indeksowaniu)."""
        return self.permission == "siteRestrictedUser"


@dataclass(frozen=True)
class AnalyticsRow:
    """Wiersz statystyk wyszukiwania; `keys` to wartości wymiarów w kolejności z zapytania."""

    keys: list[str]
    clicks: int
    impressions: int
    position: float


@dataclass(frozen=True)
class Inspection:
    """Stan strony w indeksie Google; `is_indexed` to None, gdy Google go nie określił."""

    is_indexed: bool | None
    coverage_state: str = ""
    robots_txt_state: str = ""
    indexing_state: str = ""
    page_fetch_state: str = ""
    last_crawl_time: datetime | None = None
    google_canonical: str = ""
    user_canonical: str = ""


@lru_cache(maxsize=1)
def _load_credentials(path: str, modified: float) -> service_account.Credentials:
    """Wczytuje klucz raz na wersję pliku, żeby kolejne zapytania używały tego samego tokenu dostępu."""
    return service_account.Credentials.from_service_account_file(path, scopes=SCOPES)


def _credentials() -> service_account.Credentials:
    path = settings.GSC_CREDENTIALS_FILE
    if not path:
        raise NotConfiguredError("Integracja nie jest skonfigurowana: ustaw GSC_CREDENTIALS_FILE w pliku .env.")
    try:
        return _load_credentials(path, os.path.getmtime(path))
    except (OSError, ValueError, GoogleAuthError) as exc:
        logger.error("Nie można odczytać klucza konta usługi Google: %s", type(exc).__name__)
        raise NotConfiguredError("Nie można odczytać klucza konta usługi z GSC_CREDENTIALS_FILE.") from exc


def _error_reason(response: requests.Response) -> str:
    """Zwraca opis błędu z odpowiedzi Google (do logów)."""
    try:
        return str(response.json()["error"]["message"])[:500]
    except ValueError, KeyError, TypeError:
        return ""


def _rejection(status: int) -> str:
    """Zwraca komunikat o odrzuconym zapytaniu."""
    if status == requests.codes.too_many_requests:
        return "Przekroczono limit zapytań Google (HTTP 429). Kolejna próba przy następnej synchronizacji."
    return (
        f"Google odrzucił zapytanie (HTTP {status}). Sprawdź, czy konto ma dostęp do usługi "
        "i czy w projekcie Google Cloud włączono Google Search Console API."
    )


def _request(method: str, url: str, *, body: dict[str, Any] | None = None, timeout: int = TIMEOUT) -> dict[str, Any]:
    try:
        with AuthorizedSession(_credentials()) as session:
            response = session.request(method, url, json=body, timeout=timeout)
        if response.status_code != requests.codes.ok:
            logger.error("Search Console API: HTTP %s %s", response.status_code, _error_reason(response))
            raise SearchConsoleError(_rejection(response.status_code), response.status_code)
        data = response.json()
    except (requests.RequestException, GoogleAuthError, json.JSONDecodeError) as exc:
        logger.error("Search Console API: %s", exc)
        raise SearchConsoleError("Nie udało się połączyć z Google. Spróbuj ponownie za chwilę.") from exc
    return data if isinstance(data, dict) else {}


def account_email() -> str:
    """Zwraca adres e-mail konta usługi, który dodaje się jako użytkownika w Search Console."""
    return _credentials().service_account_email


def list_sites() -> list[Site]:
    """Zwraca usługi Search Console, do których dodano konto usługi."""
    return [
        Site(entry["siteUrl"], entry.get("permissionLevel", ""))
        for entry in _request("GET", SITES_URL).get("siteEntry", [])
        if entry.get("siteUrl")
    ]


def search_analytics(site_url: str, day: date, dimensions: list[str]) -> list[AnalyticsRow]:
    """Zwraca statystyki wyszukiwania (typ „Sieć”) z jednego dnia, tylko z opracowanych już danych.

    Google zwraca najwyżej 50 tys. wierszy na dzień, od największej liczby kliknięć.
    """
    url = f"{SITES_URL}/{quote(site_url, safe='')}/searchAnalytics/query"
    body = {"startDate": day.isoformat(), "endDate": day.isoformat(), "dimensions": dimensions, "rowLimit": PAGE_SIZE}
    rows: list[AnalyticsRow] = []
    while True:
        data = _request("POST", url, body={**body, "startRow": len(rows)}, timeout=ANALYTICS_TIMEOUT)
        batch = data.get("rows", [])
        rows += [
            AnalyticsRow(row["keys"], int(row["clicks"]), int(row["impressions"]), float(row["position"]))
            for row in batch
        ]
        if len(batch) < PAGE_SIZE:
            return rows


def _timestamp(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def inspect_url(site_url: str, url: str) -> Inspection:
    """Zwraca stan strony w indeksie Google (z ostatniego pobrania, a nie z testu na żywo)."""
    body = {"inspectionUrl": url, "siteUrl": site_url, "languageCode": "pl"}
    data = _request("POST", INSPECTION_URL, body=body, timeout=ANALYTICS_TIMEOUT)
    status = data.get("inspectionResult", {}).get("indexStatusResult", {})
    return Inspection(
        is_indexed={"PASS": True, "PARTIAL": True, "FAIL": False, "NEUTRAL": False}.get(status.get("verdict", "")),
        coverage_state=status.get("coverageState", ""),
        robots_txt_state=status.get("robotsTxtState", ""),
        indexing_state=status.get("indexingState", ""),
        page_fetch_state=status.get("pageFetchState", ""),
        last_crawl_time=_timestamp(status.get("lastCrawlTime", "")),
        google_canonical=status.get("googleCanonical", ""),
        user_canonical=status.get("userCanonical", ""),
    )
