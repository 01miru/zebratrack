"""Wiersz raportu Linki."""

from django.db import models

from .link_import import LinkImport


class LinkRow(models.Model):
    """Wiersz zaimportowanego pliku; które kolumny są wypełnione, zależy od rodzaju importu."""

    link_import = models.ForeignKey(LinkImport, on_delete=models.CASCADE, related_name="rows", verbose_name="import")
    value = models.TextField("adres", help_text="Domena, strona docelowa albo strona linkująca.")
    links = models.PositiveIntegerField("linki", null=True, blank=True)
    related = models.PositiveIntegerField(
        "strony docelowe / witryny linkujące",
        null=True,
        blank=True,
        help_text="Dla witryn: liczba stron docelowych. Dla stron: liczba linkujących witryn.",
    )
    crawled_on = models.DateField("ostatnie pobranie", null=True, blank=True)

    class Meta:
        # Kolejność z pliku (Google sortuje go od najważniejszych albo najnowszych).
        ordering = ["pk"]
        verbose_name = "link z Search Console"
        verbose_name_plural = "linki z Search Console"

    def __str__(self):
        """Zwraca adres."""
        return self.value
