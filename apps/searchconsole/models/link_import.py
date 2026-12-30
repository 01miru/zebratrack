"""Import raportu Linki z Search Console."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from django.db import models

from .search_console_property import SearchConsoleProperty

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager

    from .link_row import LinkRow


class LinkImport(models.Model):
    """Plik CSV z raportu Linki; nowy import tego samego rodzaju zastępuje poprzedni."""

    class Kind(models.TextChoices):
        SITES = "sites", "Linki zewnętrzne: najczęściej linkujące witryny"
        PAGES = "pages", "Linki zewnętrzne: najczęściej linkowane strony"
        LATEST = "latest", "Linki zewnętrzne: najnowsze linki"
        SAMPLE = "sample", "Linki zewnętrzne: więcej przykładowych linków"
        INTERNAL = "internal", "Linki wewnętrzne: najczęściej linkowane strony"

    property = models.ForeignKey(
        SearchConsoleProperty, on_delete=models.CASCADE, related_name="link_imports", verbose_name="usługa"
    )
    kind = models.CharField("rodzaj", max_length=16, choices=Kind.choices)
    row_count = models.PositiveIntegerField("wiersze", default=0)
    skipped_count = models.PositiveIntegerField("pominięte wiersze", default=0)
    imported_at = models.DateTimeField("zaimportowano", auto_now_add=True)

    # Atrybuty tworzone przez Django (deklaracje dla pyright).
    get_kind_display: Callable[[], str]
    rows: RelatedManager[LinkRow]

    class Meta:
        ordering = ["property", "kind"]
        verbose_name = "import linków"
        verbose_name_plural = "importy linków"
        constraints = [models.UniqueConstraint(fields=["property", "kind"], name="gsc_unique_link_import")]

    def __str__(self):
        """Zwraca usługę i rodzaj raportu."""
        return f"{self.property} - {self.get_kind_display()}"
