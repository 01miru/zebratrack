"""Problem SEO wykryty na stronie."""

from collections.abc import Callable

from django.db import models

from .seo_page import SeoPage


class SeoIssue(models.Model):
    """Problem wykryty przez regułę audytu na stronie.

    Strona ma najwyżej jeden otwarty problem danej reguły. Gdy kolejny crawl go nie potwierdzi,
    problem dostaje `resolved_at` (zostaje w historii), a jeśli wróci, powstaje nowy rekord
    (z flagą `ignored` przejętą z ostatniego rozwiązanego).
    """

    class Rule(models.TextChoices):
        FETCH_ERROR = "fetch_error", "Błąd pobrania strony"
        HTTP_ERROR = "http_error", "Błąd HTTP (4xx/5xx)"
        REDIRECT = "redirect", "Przekierowanie w sitemapie"
        NOINDEX = "noindex", "Strona z noindex w sitemapie"
        TITLE_MISSING = "title_missing", "Brak tytułu"
        TITLE_TOO_LONG = "title_too_long", "Za długi tytuł"
        TITLE_TOO_SHORT = "title_too_short", "Za krótki tytuł"
        TITLE_DUPLICATE = "title_duplicate", "Powielony tytuł"
        META_MISSING = "meta_missing", "Brak meta description"
        META_TOO_LONG = "meta_too_long", "Za długi meta description"
        META_TOO_SHORT = "meta_too_short", "Za krótki meta description"
        META_DUPLICATE = "meta_duplicate", "Powielony meta description"
        H1_MISSING = "h1_missing", "Brak nagłówka H1"
        H1_MULTIPLE = "h1_multiple", "Kilka nagłówków H1"
        CANONICAL_OTHER = "canonical_other", "Canonical wskazuje inny adres"
        IMAGES_MISSING_ALT = "images_missing_alt", "Obrazy bez tekstu alternatywnego"
        THIN_CONTENT = "thin_content", "Mało treści"
        URL_TOO_LONG = "url_too_long", "Za długi adres"
        STRUCTURED_DATA_MISSING = "structured_data_missing", "Brak danych strukturalnych"
        JSONLD_INVALID = "jsonld_invalid", "Niepoprawny JSON-LD"
        PRODUCT_INCOMPLETE = "product_incomplete", "Niepełne dane produktu (JSON-LD)"

    class Severity(models.TextChoices):
        HIGH = "high", "Wysoki"
        MEDIUM = "medium", "Średni"
        LOW = "low", "Niski"

    page = models.ForeignKey(SeoPage, on_delete=models.CASCADE, related_name="issues", verbose_name="strona")
    rule = models.CharField("problem", max_length=32, choices=Rule.choices, db_index=True)
    severity = models.CharField("priorytet", max_length=8, choices=Severity.choices)
    details = models.JSONField("szczegóły", default=dict, blank=True)
    ignored = models.BooleanField("zignorowany", default=False)
    first_seen_at = models.DateTimeField("wykryty", auto_now_add=True)
    resolved_at = models.DateTimeField("rozwiązany", null=True, blank=True, db_index=True)

    # Atrybuty tworzone przez Django w czasie działania (deklaracje dla pyright).
    page_id: int
    get_rule_display: Callable[[], str]
    get_severity_display: Callable[[], str]

    class Meta:
        ordering = ["-first_seen_at"]
        verbose_name = "problem SEO"
        verbose_name_plural = "problemy SEO"
        constraints = [
            models.UniqueConstraint(
                fields=["page", "rule"], condition=models.Q(resolved_at__isnull=True), name="seo_unique_open_issue"
            ),
        ]

    def __str__(self):
        """Zwraca nazwę reguły i adres strony."""
        return f"{self.get_rule_display()}: {self.page.url}"
