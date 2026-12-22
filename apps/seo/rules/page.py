"""Reguły audytu sprawdzane na pojedynczej stronie."""

from typing import Any
from urllib.parse import urlsplit

from ..models import SeoIssue, SeoPage
from . import thresholds
from .base import LengthRule, MissingRule, PageRule

Rule = SeoIssue.Rule
Severity = SeoIssue.Severity


class FetchError(PageRule):
    """Strony nie udało się pobrać (przekroczony czas, błąd TLS, brak połączenia)."""

    rule = Rule.FETCH_ERROR
    severity = Severity.HIGH
    requires_content = False

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca opis błędu połączenia."""
        return {"error": page.fetch_error} if page.status_code == 0 else None


class HttpError(PageRule):
    """Adres z sitemapy odpowiada błędem 4xx/5xx."""

    rule = Rule.HTTP_ERROR
    severity = Severity.HIGH
    requires_content = False

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca kod odpowiedzi."""
        return {"status": page.status_code} if (page.status_code or 0) >= 400 else None


class Redirect(PageRule):
    """Adres z sitemapy przekierowuje - sitemapa powinna zawierać adresy docelowe."""

    rule = Rule.REDIRECT
    severity = Severity.MEDIUM
    requires_content = False

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca kod odpowiedzi i adres docelowy."""
        if not 300 <= (page.status_code or 0) < 400:
            return None
        return {"status": page.status_code, "location": page.redirect_to}


class Noindex(PageRule):
    """Strona w sitemapie wykluczona z indeksowania (sprzeczne sygnały; często przez pomyłkę)."""

    rule = Rule.NOINDEX
    severity = Severity.HIGH

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca pusty słownik dla strony z noindex."""
        return {} if page.noindex else None


class TitleMissing(MissingRule):
    """Strona bez znacznika <title>."""

    rule = Rule.TITLE_MISSING
    severity = Severity.HIGH
    field_name = "title"


class TitleTooLong(LengthRule):
    """Tytuł dłuższy niż mieści się w wynikach wyszukiwania."""

    rule = Rule.TITLE_TOO_LONG
    severity = Severity.MEDIUM
    field_name = "title"
    maximum = thresholds.TITLE_MAX


class TitleTooShort(LengthRule):
    """Tytuł zbyt krótki, by opisać stronę."""

    rule = Rule.TITLE_TOO_SHORT
    severity = Severity.LOW
    field_name = "title"
    minimum = thresholds.TITLE_MIN


class MetaMissing(MissingRule):
    """Strona bez meta description (Google wybiera wtedy dowolny fragment treści)."""

    rule = Rule.META_MISSING
    severity = Severity.HIGH
    field_name = "meta_description"


class MetaTooLong(LengthRule):
    """Meta description przycinany w wynikach wyszukiwania."""

    rule = Rule.META_TOO_LONG
    severity = Severity.MEDIUM
    field_name = "meta_description"
    maximum = thresholds.META_MAX


class MetaTooShort(LengthRule):
    """Meta description zbyt krótki, by zachęcić do kliknięcia."""

    rule = Rule.META_TOO_SHORT
    severity = Severity.LOW
    field_name = "meta_description"
    minimum = thresholds.META_MIN


class H1Missing(PageRule):
    """Strona bez nagłówka H1."""

    rule = Rule.H1_MISSING
    severity = Severity.MEDIUM

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca pusty słownik dla strony bez H1."""
        return {} if page.h1_count == 0 else None


class H1Multiple(PageRule):
    """Kilka nagłówków H1 na stronie (rozmyty główny temat)."""

    rule = Rule.H1_MULTIPLE
    severity = Severity.LOW

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca liczbę nagłówków H1."""
        return {"h1": page.h1_count} if page.h1_count > 1 else None


class CanonicalOther(PageRule):
    """Canonical wskazuje inny adres - strona z sitemapy prosi o indeksowanie innej (sprzeczne sygnały)."""

    rule = Rule.CANONICAL_OTHER
    severity = Severity.MEDIUM

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca adres canonical różny od adresu strony (pomija różnicę w końcowym ukośniku)."""
        if not page.canonical or page.canonical.rstrip("/") == page.url.rstrip("/"):
            return None
        return {"canonical": page.canonical}


class ImagesMissingAlt(PageRule):
    """Obrazy na stronie bez tekstu alternatywnego."""

    rule = Rule.IMAGES_MISSING_ALT
    severity = Severity.MEDIUM

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca liczbę obrazów bez alt i wszystkich obrazów."""
        if not page.images_missing_alt:
            return None
        return {"missing": page.images_missing_alt, "total": page.images_total}


class ThinContent(PageRule):
    """Za mało treści na stronie (liczone bez nagłówka, menu, stopki i skryptów)."""

    rule = Rule.THIN_CONTENT
    severity = Severity.LOW

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca liczbę słów i wymagane minimum."""
        if page.word_count >= thresholds.MIN_WORDS:
            return None
        return {"words": page.word_count, "min": thresholds.MIN_WORDS}


class UrlTooLong(PageRule):
    """Za długa ścieżka adresu."""

    rule = Rule.URL_TOO_LONG
    severity = Severity.LOW
    requires_content = False

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca długość ścieżki i próg."""
        length = len(urlsplit(page.url).path)
        return {"length": length, "max": thresholds.URL_PATH_MAX} if length > thresholds.URL_PATH_MAX else None


class StructuredDataMissing(PageRule):
    """Strona bez danych strukturalnych (JSON-LD ani mikrodanych); błędny JSON-LD zgłasza `JsonLdInvalid`.

    Pomija strony, których danych nie udało się odczytać w całości, bo mogą je mieć w niesprawdzonej części.
    """

    rule = Rule.STRUCTURED_DATA_MISSING
    severity = Severity.LOW

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca pusty słownik dla strony bez danych strukturalnych."""
        found = page.jsonld_types or page.microdata_types or page.jsonld_invalid
        return None if found or page.structured_incomplete else {}


class JsonLdInvalid(PageRule):
    """Blok JSON-LD z błędem składni - wyszukiwarka pomija go w całości."""

    rule = Rule.JSONLD_INVALID
    severity = Severity.MEDIUM

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca liczbę błędnych bloków i opis pierwszego błędu."""
        return {"invalid": page.jsonld_invalid, "error": page.jsonld_error} if page.jsonld_invalid else None


class ProductIncomplete(PageRule):
    """Produkt w JSON-LD bez pól wymaganych do wyników rozszerzonych Google."""

    rule = Rule.PRODUCT_INCOMPLETE
    severity = Severity.MEDIUM

    def details(self, page: SeoPage) -> dict[str, Any] | None:
        """Zwraca listę brakujących pól."""
        return {"fields": ", ".join(page.product_missing)} if page.product_missing else None
