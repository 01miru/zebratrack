"""Funkcje pomocnicze aplikacji seo."""

import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from django.urls import reverse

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


def describe_details(details: dict[str, Any]) -> str:
    """Zwraca czytelny opis szczegółów problemu, np. „74 zn., maks. 60”."""
    return ", ".join(DETAIL_LABELS.get(key, f"{key}: {{}}").format(value) for key, value in details.items())


def issues_url(project_id: int, rule: str = "") -> str:
    """Zwraca adres listy otwartych problemów projektu (opcjonalnie jednej reguły) w panelu."""
    url = f"{reverse('admin:seo_seoissue_changelist')}?page__project__id__exact={project_id}"
    return f"{url}&rule__exact={rule}" if rule else url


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
