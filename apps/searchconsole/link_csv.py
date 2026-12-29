"""Odczyt plików CSV wyeksportowanych z raportu Linki w Search Console.

Google nie dokumentuje nagłówków tych plików (a mogą zależeć od języka konta), więc kolumny są
rozpoznawane po zawartości: pierwsza to adres albo domena, następne to liczby lub data.
"""

import csv
import io
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime

from .models import LinkImport

DOMAIN_RE = re.compile(r"^[^\s/:]+\.[^\s/:]+$")
# Liczba z opcjonalnym separatorem tysięcy; „~” i „-” to w Search Console brak dokładnej wartości.
NUMBER_RE = re.compile(r"^\d{1,3}(?:[ \u00a0\u202f,.]\d{3})+$|^\d+$|^[~-]$")
MAX_NUMBER = 2_147_483_647
# Liczba kolumn z liczbami w każdym rodzaju raportu.
NUMBER_COLUMNS = {
    LinkImport.Kind.SITES: 2,
    LinkImport.Kind.PAGES: 2,
    LinkImport.Kind.INTERNAL: 1,
    LinkImport.Kind.LATEST: 0,
    LinkImport.Kind.SAMPLE: 0,
}


class LinkCsvError(ValueError):
    """Pliku nie da się odczytać jako wybranego raportu; komunikat jest przeznaczony do panelu."""


@dataclass(frozen=True)
class ParsedLink:
    """Wiersz pliku."""

    value: str
    links: int | None = None
    related: int | None = None
    crawled_on: date | None = None


def _decode(content: bytes) -> str:
    if content.startswith(b"PK"):
        raise LinkCsvError("To nie jest plik CSV. Archiwum ZIP najpierw rozpakuj, a arkusz zapisz jako CSV.")
    try:
        return content.decode("utf-8-sig").replace("\x00", "")
    except UnicodeDecodeError as exc:
        raise LinkCsvError("Plik nie jest zapisany w UTF-8. Użyj pliku CSV pobranego prosto z Google.") from exc


def _rows(text: str) -> Iterator[list[str]]:
    header = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=header.count)
    try:
        for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter):
            cells = [cell.strip() for cell in row]
            if any(cells):
                yield cells
    except csv.Error as exc:
        raise LinkCsvError("Plik CSV jest uszkodzony.") from exc


def _number(cell: str) -> int:
    digits = re.sub(r"\D", "", cell)
    return min(int(digits), MAX_NUMBER) if digits else 0


def _date(cells: list[str]) -> date | None:
    for cell in cells:
        try:
            return datetime.fromisoformat(cell).date()
        except ValueError:
            continue
    return None


def _parse_row(cells: list[str], kind: str) -> ParsedLink | None:
    """Zwraca wiersz danych albo None, gdy nie pasuje do rodzaju raportu (np. nagłówek)."""
    value, *rest = cells
    is_url = value.lower().startswith(("http://", "https://"))
    if not (DOMAIN_RE.match(value) if kind == LinkImport.Kind.SITES else is_url):
        return None
    numbers = [_number(cell) for cell in rest if NUMBER_RE.match(cell)]
    expected = NUMBER_COLUMNS[LinkImport.Kind(kind)]
    # Układ kolumn witryn nie jest udokumentowany, więc wystarczy sama liczba linków.
    if len(numbers) != expected and not (kind == LinkImport.Kind.SITES and numbers):
        return None
    links, related = (*numbers, None, None)[:2]
    return ParsedLink(value, links, related, None if expected else _date(rest))


def parse_links(content: bytes, kind: str) -> tuple[list[ParsedLink], int]:
    """Odczytuje plik CSV raportu danego rodzaju.

    Pojedyncze nietypowe wiersze (np. linki z aplikacji) są pomijane, ale gdy nie pasuje większość,
    wybrano zły rodzaj raportu.

    Returns:
        Wiersze i liczba pominiętych (bez nagłówka).
    """
    rows = list(_rows(_decode(content)))
    parsed = [_parse_row(row, kind) for row in rows]
    if parsed and parsed[0] is None:
        parsed = parsed[1:]
    links = [row for row in parsed if row is not None]
    skipped = len(parsed) - len(links)
    if len(links) <= skipped:
        raise LinkCsvError("Plik nie zawiera danych wybranego raportu. Sprawdź, czy wybrano właściwy rodzaj.")
    return links, skipped
