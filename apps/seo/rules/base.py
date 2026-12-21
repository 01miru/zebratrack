"""Klasy bazowe reguł audytu SEO."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..models import SeoIssue, SeoPage


@dataclass(frozen=True)
class Finding:
    """Wynik reguły dla jednej strony: kod reguły, priorytet i szczegóły (np. długość tytułu)."""

    rule: str
    severity: str
    details: dict[str, Any] = field(default_factory=dict)


class PageRule(ABC):
    """Reguła sprawdzana na pojedynczej stronie (od razu po odebraniu paczki).

    Podklasy ustawiają `rule` i `severity` oraz implementują `details`, które zwraca szczegóły problemu
    albo None, gdy strona jest w porządku. Reguły z `requires_content` (domyślnie) pomijają strony,
    które nie są HTML-em pobranym z kodem 200 - ich problemem jest sam kod odpowiedzi.
    """

    rule: SeoIssue.Rule
    severity: SeoIssue.Severity
    requires_content = True

    def check(self, page: SeoPage) -> Finding | None:
        """Zwraca problem wykryty na stronie albo None."""
        if self.requires_content and not page.has_content:
            return None
        details = self.details(page)
        return None if details is None else Finding(self.rule, self.severity, details)

    @abstractmethod
    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca szczegóły problemu (pusty słownik, gdy nie ma czego dodać) albo None."""


class LengthRule(PageRule):
    """Reguła długości pola tekstowego: niepuste pole krótsze niż `minimum` albo dłuższe niż `maximum`."""

    field_name: str
    minimum: int = 0
    maximum: int | None = None

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca długość pola i przekroczony próg albo None."""
        length = len(getattr(page, self.field_name).strip())
        if not length:
            return None
        if self.maximum is not None and length > self.maximum:
            return {"length": length, "max": self.maximum}
        if length < self.minimum:
            return {"length": length, "min": self.minimum}
        return None


class MissingRule(PageRule):
    """Reguła pustego pola tekstowego."""

    field_name: str

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca pusty słownik, gdy pole jest puste."""
        return None if getattr(page, self.field_name).strip() else {}


class DuplicateRule:
    """Reguła obejmująca wszystkie strony witryny: ta sama wartość pola na kilku stronach w jednym języku.

    Wartości porównujemy bez wielkości liter i nadmiarowych spacji.
    """

    rule: SeoIssue.Rule
    severity: SeoIssue.Severity
    field_name: str

    def check_all(self, pages: list[tuple[int, str, str]]) -> dict[int, Finding]:
        """Zwraca problemy według id strony dla listy krotek (id, język, wartość pola)."""
        groups: dict[tuple[str, str], list[int]] = {}
        for page_id, lang, value in pages:
            key = " ".join(value.split()).casefold()
            if key:
                groups.setdefault((lang, key), []).append(page_id)
        return {
            page_id: Finding(self.rule, self.severity, {"count": len(ids)})
            for ids in groups.values()
            if len(ids) > 1
            for page_id in ids
        }
