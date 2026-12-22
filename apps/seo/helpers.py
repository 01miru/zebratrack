"""Funkcje pomocnicze aplikacji seo."""

import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from django.urls import reverse

from .models import SeoCrawl, SeoIssue
from .services import SeoAuditReport

# Opisy szczegółów problemów w panelu (klucz z `SeoIssue.details` → szablon tekstu).
DETAIL_LABELS = {
    "status": "HTTP {}",
    "location": "→ {}",
    "canonical": "→ {}",
    "error": "{}",
    "length": "{} zn.",
    "max": "maks. {}",
    "min": "min. {}",
    "missing": "bez alt: {}",
    "total": "obrazów: {}",
    "words": "słów: {}",
    "count": "stron: {}",
    "h1": "H1: {}",
    "invalid": "błędne bloki: {}",
    "fields": "brakuje: {}",
}

# Wygląd priorytetów i stanów crawla: (ikona Material Symbols, końcówka klasy `zt-tone-*`).
SEVERITY_STYLES: dict[str, tuple[str, str]] = {
    SeoIssue.Severity.HIGH: ("error", "red"),
    SeoIssue.Severity.MEDIUM: ("warning", "orange"),
    SeoIssue.Severity.LOW: ("info", "blue"),
}
CRAWL_STYLES: dict[str, tuple[str, str]] = {
    SeoCrawl.Status.QUEUED: ("schedule", "blue"),
    SeoCrawl.Status.RUNNING: ("sync", "primary"),
    SeoCrawl.Status.FINISHED: ("check_circle", "green"),
    SeoCrawl.Status.FAILED: ("error", "red"),
}


def describe_details(details: dict[str, Any]) -> str:
    """Zwraca czytelny opis szczegółów problemu, np. „74 zn., maks. 60”."""
    return ", ".join(DETAIL_LABELS.get(key, f"{key}: {{}}").format(value) for key, value in details.items())


def issues_url(project_id: int, rule: str = "") -> str:
    """Zwraca adres listy otwartych problemów projektu (opcjonalnie jednej reguły) w panelu."""
    url = f"{reverse('admin:seo_seoissue_changelist')}?page__project__id__exact={project_id}"
    return f"{url}&rule__exact={rule}" if rule else url


def share(value: int, maximum: int) -> int:
    """Zwraca szerokość paska w procentach (0-100)."""
    return min(100, round(value / maximum * 100)) if maximum else 0


def summary_cards(report: SeoAuditReport) -> list[dict[str, Any]]:
    """Karty podsumowania: liczba stron i problemy według priorytetu."""
    cards: list[dict[str, Any]] = [{"label": "Strony", "value": report.pages, "icon": "description", "tone": "primary"}]
    for severity, (label, count) in zip(report.by_severity, report.severities, strict=True):
        icon, tone = SEVERITY_STYLES[severity]
        cards.append({"label": f"Problemy - priorytet {label.lower()}", "value": count, "icon": icon, "tone": tone})
    return cards


def site_rows(report: SeoAuditReport) -> list[dict[str, Any]]:
    """Witryny z wyglądem stanu najnowszego crawla i jego postępem."""
    rows = []
    for site in report.sites:
        row: dict[str, Any] = {"site": site}
        if site.latest is not None:
            row["icon"], row["tone"] = CRAWL_STYLES[site.latest.status]
            row["progress"] = share(site.latest.pages_crawled, site.latest.pages_found)
        rows.append(row)
    return rows


def rule_rows(report: SeoAuditReport) -> list[dict[str, Any]]:
    """Reguły z linkiem do listy problemów, wyglądem priorytetu i paskiem względem największej liczby stron."""
    maximum = max((summary.pages for summary in report.rules), default=0)
    rows = []
    for summary in report.rules:
        icon, tone = SEVERITY_STYLES[summary.severity]
        rows.append(
            {
                "summary": summary,
                "url": issues_url(report.project.pk, summary.rule),
                "icon": icon,
                "tone": tone,
                "width": share(summary.pages, maximum),
            }
        )
    return rows


@contextmanager
def file_lock(path: str) -> Iterator[bool]:
    """Nieblokująca blokada pliku (flock): zwraca True, gdy udało się ją założyć.

    System zwalnia blokadę także po awaryjnym zakończeniu procesu, więc nie zostaje „martwa” blokada.
    """
    with open(path, "a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
