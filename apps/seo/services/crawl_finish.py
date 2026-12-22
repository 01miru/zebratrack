"""Serwis zakończenia crawla."""

from django.db import transaction
from django.utils import timezone

from apps.tracking.services import BaseService

from ..models import SeoCrawl, SeoIssue, SeoPage, SeoPageQuerySet
from ..rules import SITE_RULES, Finding
from .issue_sync import IssueSyncService

ALL_RULE_CODES = frozenset(SeoIssue.Rule.values)
SITE_RULE_CODES = frozenset(rule.rule for rule in SITE_RULES)


class FinishCrawlService(BaseService[SeoCrawl]):
    """Kończy crawl witryny.

    Strony nieobecne już w mapie witryny są oznaczane jako usunięte (ich problemy - rozwiązane), a na
    pozostałych uruchamiane są reguły całej witryny (duplikaty tytułów i opisów w obrębie języka).
    Gdy części mapy nie udało się odczytać (`sitemaps_incomplete`), strony nie są oznaczane jako usunięte.

    Attributes:
        crawl: Crawl, którego wszystkie strony zostały pobrane.
    """

    def __init__(self, crawl: SeoCrawl) -> None:
        self.crawl = crawl

    def execute(self) -> SeoCrawl:
        """Zamyka crawl i zwraca go."""
        with transaction.atomic():
            # Zapytanie leniwe: po oznaczeniu usuniętych stron reguły witryny widzą już tylko obecne.
            site_pages = SeoPage.objects.active().filter(project=self.crawl.project, origin=self.crawl.origin)
            if not self.crawl.sitemaps_incomplete:
                self.remove_missing(site_pages)
            self.check_site(site_pages)
            self.crawl.status = SeoCrawl.Status.FINISHED
            self.crawl.finished_at = timezone.now()
            self.crawl.save(update_fields=["status", "finished_at"])
        return self.crawl

    def remove_missing(self, site_pages: SeoPageQuerySet) -> None:
        """Oznacza obecne dotąd strony spoza mapy witryny jako usunięte i rozwiązuje ich problemy."""
        missing = list(site_pages.exclude(last_crawl=self.crawl).values_list("pk", flat=True))
        if not missing:
            return
        SeoPage.objects.filter(pk__in=missing).update(is_removed=True)
        IssueSyncService.call(page_ids=missing, rules=ALL_RULE_CODES, findings={})

    def check_site(self, pages: SeoPageQuerySet) -> None:
        """Uruchamia reguły całej witryny na stronach z treścią."""
        findings: dict[int, list[Finding]] = {}
        for rule in SITE_RULES:
            rows = list(pages.with_content().values_list("pk", "lang", rule.field_name))
            for page_id, finding in rule.check_all(rows).items():
                findings.setdefault(page_id, []).append(finding)
        IssueSyncService.call(page_ids=pages.values("pk"), rules=SITE_RULE_CODES, findings=findings)
