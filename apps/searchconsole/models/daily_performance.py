"""Abstrakcyjna baza dziennych statystyk z wyników wyszukiwania."""

from django.db import models

from .search_console_property import SearchConsoleProperty


class DailyPerformance(models.Model):
    """Statystyki strony z jednego dnia (dzień według czasu pacyficznego, jak w Search Console).

    Unikalności nie pilnuje baza (adres i fraza bywają za długie na indeks), tylko synchronizacja:
    zastępuje cały dzień usługi w jednej transakcji.
    """

    property = models.ForeignKey(SearchConsoleProperty, on_delete=models.CASCADE, verbose_name="usługa")
    date = models.DateField("dzień")
    page = models.TextField("strona")
    clicks = models.PositiveIntegerField("kliknięcia")
    impressions = models.PositiveIntegerField("wyświetlenia")
    position = models.FloatField("średnia pozycja")

    class Meta:
        abstract = True
        ordering = ["-date", "-clicks", "-impressions"]
        indexes = [models.Index(fields=["property", "date"], name="gsc_%(class)s_date")]
