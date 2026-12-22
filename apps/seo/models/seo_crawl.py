"""Crawl witryny projektu: element kolejki komendy `crawl_seo`."""

from collections.abc import Callable

from django.db import models

from apps.tracking.models import Project


class SeoCrawlQuerySet(models.QuerySet["SeoCrawl"]):
    """Zapytania o crawle."""

    def pending(self) -> SeoCrawlQuerySet:
        """Crawle czekające w kolejce albo przerwane w trakcie (do dokończenia)."""
        return self.filter(status__in=[SeoCrawl.Status.QUEUED, SeoCrawl.Status.RUNNING])


class SeoCrawlManager(models.Manager["SeoCrawl"]):
    """Manager crawli z metodami `SeoCrawlQuerySet`."""

    def get_queryset(self) -> SeoCrawlQuerySet:
        """Zwraca `SeoCrawlQuerySet`."""
        return SeoCrawlQuerySet(self.model, using=self._db)

    def pending(self) -> SeoCrawlQuerySet:
        """Crawle czekające w kolejce albo przerwane w trakcie."""
        return self.get_queryset().pending()


class SeoCrawl(models.Model):
    """Jeden przebieg crawlera po witrynie: odczyt sitemapy, pobranie stron i sprawdzenie reguł.

    Tabela pełni rolę kolejki: panel albo harmonogram dodaje crawl w stanie `queued`, a komenda `crawl_seo`
    (uruchamiana z crona, z blokadą) przetwarza go porcjami. Crawl przerwany limitem czasu zostaje w stanie
    `running` i jest kontynuowany przy kolejnym uruchomieniu komendy.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", "W kolejce"
        RUNNING = "running", "W trakcie"
        FINISHED = "finished", "Zakończony"
        FAILED = "failed", "Nieudany"

    class Trigger(models.TextChoices):
        MANUAL = "manual", "Ręcznie"
        SCHEDULED = "scheduled", "Harmonogram"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="seo_crawls")
    origin = models.CharField("witryna", max_length=255)
    status = models.CharField("status", max_length=16, choices=Status.choices, default=Status.QUEUED)
    trigger = models.CharField("uruchomienie", max_length=16, choices=Trigger.choices, default=Trigger.MANUAL)
    discovered = models.BooleanField("sitemapa odczytana", default=False)
    pages_found = models.PositiveIntegerField("adresy w sitemapie", default=0)
    sitemaps_incomplete = models.BooleanField(
        "sitemapa niepełna",
        default=False,
        help_text="Części map witryny nie udało się odczytać, więc strony spoza crawla nie są oznaczane jako usunięte.",
    )
    pages_crawled = models.PositiveIntegerField("pobrane strony", default=0)
    error = models.CharField("błąd", max_length=500, blank=True)
    created_at = models.DateTimeField("dodany", auto_now_add=True)
    started_at = models.DateTimeField("rozpoczęty", null=True, blank=True)
    finished_at = models.DateTimeField("zakończony", null=True, blank=True)

    # Atrybuty tworzone przez Django w czasie działania (deklaracje dla pyright).
    get_status_display: Callable[[], str]

    objects = SeoCrawlManager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "crawl SEO"
        verbose_name_plural = "crawle SEO"
        indexes = [models.Index(fields=["project", "origin", "status"])]

    def __str__(self):
        """Zwraca witrynę i datę dodania."""
        return f"{self.origin} {self.created_at:%Y-%m-%d %H:%M}"
