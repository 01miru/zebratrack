"""Dzienne statystyki strony w wyszukiwarce."""

from .daily_performance import DailyPerformance


class PagePerformance(DailyPerformance):
    """Suma dnia dla strony, razem z frazami, które Google ukrywa ze względu na prywatność."""

    class Meta(DailyPerformance.Meta):
        verbose_name = "statystyka strony"
        verbose_name_plural = "statystyki stron"

    def __str__(self):
        """Zwraca dzień i stronę."""
        return f"{self.date} {self.page}"
