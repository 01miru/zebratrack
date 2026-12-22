"""Strona witryny z danymi SEO odczytanymi z HTML."""

from django.db import models

from apps.tracking.models import Project

from .seo_crawl import SeoCrawl

HTTP_OK = 200


class SeoPageQuerySet(models.QuerySet["SeoPage"]):
    """Zapytania o strony SEO."""

    def active(self) -> SeoPageQuerySet:
        """Strony obecne w sitemapie ostatniego crawla (bez usuniętych z witryny)."""
        return self.filter(is_removed=False)

    def with_content(self) -> SeoPageQuerySet:
        """Strony HTML pobrane z kodem 200 (tylko na nich działają reguły treści)."""
        return self.filter(status_code=HTTP_OK, is_html=True)


class SeoPageManager(models.Manager["SeoPage"]):
    """Manager stron SEO z metodami `SeoPageQuerySet`."""

    def get_queryset(self) -> SeoPageQuerySet:
        """Zwraca `SeoPageQuerySet`."""
        return SeoPageQuerySet(self.model, using=self._db)

    def active(self) -> SeoPageQuerySet:
        """Strony obecne w sitemapie ostatniego crawla."""
        return self.get_queryset().active()


class SeoPage(models.Model):
    """Adres z sitemapy witryny i dane SEO odczytane z jego HTML przez crawler.

    Pola treści (tytuł, opis, nagłówki) mają sens tylko dla stron HTML pobranych z kodem 200;
    dla przekierowań i błędów zapisany jest kod odpowiedzi (0 - błąd połączenia).
    """

    class FetchState(models.TextChoices):
        PENDING = "pending", "Do pobrania"
        DONE = "done", "Pobrana"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="seo_pages")
    origin = models.CharField("witryna", max_length=255)
    url = models.CharField("adres", max_length=2048)
    last_crawl = models.ForeignKey(
        SeoCrawl, on_delete=models.SET_NULL, null=True, blank=True, related_name="pages", verbose_name="crawl"
    )
    fetch_state = models.CharField(
        "stan pobrania", max_length=8, choices=FetchState.choices, default=FetchState.PENDING
    )
    status_code = models.PositiveSmallIntegerField("kod HTTP", null=True, blank=True)
    fetch_error = models.CharField("błąd pobrania", max_length=200, blank=True)
    redirect_to = models.CharField("przekierowanie do", max_length=2048, blank=True)
    is_html = models.BooleanField("HTML", default=False)
    lang = models.CharField("język", max_length=16, blank=True)
    title = models.CharField("tytuł", max_length=500, blank=True)
    meta_description = models.CharField("meta description", max_length=1000, blank=True)
    h1 = models.CharField("pierwszy H1", max_length=500, blank=True)
    h1_count = models.PositiveSmallIntegerField("liczba H1", default=0)
    canonical = models.CharField("canonical", max_length=2048, blank=True)
    noindex = models.BooleanField("noindex", default=False)
    word_count = models.PositiveIntegerField("liczba słów", default=0)
    images_total = models.PositiveIntegerField("obrazy", default=0)
    images_missing_alt = models.PositiveIntegerField("obrazy bez alt", default=0)
    jsonld_types = models.JSONField("typy JSON-LD", default=list, blank=True)
    microdata_types = models.JSONField("typy mikrodanych", default=list, blank=True)
    jsonld_invalid = models.PositiveIntegerField("błędne bloki JSON-LD", default=0)
    jsonld_error = models.CharField("błąd JSON-LD", max_length=200, blank=True)
    product_missing = models.JSONField("brakujące pola produktu", default=list, blank=True)
    structured_incomplete = models.BooleanField("niepełny odczyt danych strukturalnych", default=False)
    fetched_at = models.DateTimeField("pobrana", null=True, blank=True)
    is_removed = models.BooleanField("usunięta", default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = SeoPageManager()

    class Meta:
        ordering = ["url"]
        verbose_name = "strona SEO"
        verbose_name_plural = "strony SEO"
        constraints = [
            models.UniqueConstraint(fields=["project", "origin", "url"], name="seo_unique_page"),
        ]
        indexes = [models.Index(fields=["last_crawl", "fetch_state"])]

    def __str__(self):
        """Zwraca adres strony."""
        return self.url

    @property
    def has_content(self) -> bool:
        """Czy strona to HTML pobrany z kodem 200."""
        return self.status_code == HTTP_OK and self.is_html
