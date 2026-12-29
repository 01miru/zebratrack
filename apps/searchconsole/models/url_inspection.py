"""Stan strony w indeksie Google."""

from django.db import models

from apps.seo.models import SeoPage


class UrlInspection(models.Model):
    """Wynik ostatniego sprawdzenia strony z mapy witryny w URL Inspection API.

    `is_indexed` to None, gdy Google nie podał wyniku (np. odrzucił adres).
    """

    page = models.OneToOneField(SeoPage, on_delete=models.CASCADE, related_name="inspection", verbose_name="strona")
    is_indexed = models.BooleanField("zindeksowana", null=True)
    coverage_state = models.CharField("stan w Google", max_length=255, blank=True)
    robots_txt_state = models.CharField("robots.txt", max_length=64, blank=True)
    indexing_state = models.CharField("zgoda na indeksowanie", max_length=64, blank=True)
    page_fetch_state = models.CharField("pobranie przez Google", max_length=64, blank=True)
    last_crawl_time = models.DateTimeField("ostatnie pobranie przez Google", null=True, blank=True)
    google_canonical = models.TextField("canonical wybrany przez Google", blank=True)
    user_canonical = models.TextField("canonical strony", blank=True)
    inspected_at = models.DateTimeField("sprawdzono", db_index=True)

    class Meta:
        ordering = ["page__url"]
        verbose_name = "stan strony w Google"
        verbose_name_plural = "stan stron w Google"

    def __str__(self):
        """Zwraca adres strony."""
        return self.page.url
