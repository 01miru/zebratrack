"""Dzienne statystyki frazy na stronie."""

from django.db import models

from .daily_performance import DailyPerformance


class QueryPerformance(DailyPerformance):
    """Statystyki frazy, po której strona pojawiła się w wynikach (bez fraz ukrywanych przez Google)."""

    query = models.TextField("fraza")

    class Meta(DailyPerformance.Meta):
        verbose_name = "statystyka frazy"
        verbose_name_plural = "statystyki fraz"

    def __str__(self):
        """Zwraca dzień, frazę i stronę."""
        return f"{self.date} {self.query} {self.page}"
