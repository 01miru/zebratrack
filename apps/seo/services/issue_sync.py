"""Serwis aktualizacji problemów SEO na podstawie wyników reguł."""

from collections.abc import Collection, Iterable
from dataclasses import dataclass

from django.db.models import QuerySet
from django.utils import timezone

from apps.tracking.services import BaseService

from ..models import SeoIssue
from ..rules import Finding


@dataclass(frozen=True)
class IssueSyncResult:
    """Liczba problemów utworzonych i rozwiązanych w jednym przebiegu."""

    created: int
    resolved: int


class IssueSyncService(BaseService[IssueSyncResult]):
    """Uzgadnia otwarte problemy stron z wynikami reguł.

    Dla podanych stron i reguł: problem wykryty ponownie zostaje otwarty (z odświeżonymi szczegółami,
    flaga „zignorowany” się nie zmienia), niewykryty dostaje `resolved_at`, a nowy jest tworzony.
    Problem, który wraca na stronę po rozwiązaniu, dostaje nowy rekord, ale przejmuje decyzję o ignorowaniu
    (np. po chwilowym błędzie pobrania strony użytkownik nie musi ignorować go jeszcze raz).
    Problemy innych reguł nie są ruszane, więc reguły stron i reguły całej witryny działają niezależnie.

    Attributes:
        page_ids: Strony objęte sprawdzeniem (lista id albo QuerySet `values("pk")`).
        rules: Kody reguł, których wyniki przekazano.
        findings: Wyniki reguł według id strony.
    """

    def __init__(
        self,
        *,
        page_ids: Iterable[int] | QuerySet,
        rules: Collection[str],
        findings: dict[int, list[Finding]],
    ) -> None:
        self.page_ids = page_ids
        self.rules = rules
        self.findings = {
            page_id: {finding.rule: finding for finding in items if finding.rule in rules}
            for page_id, items in findings.items()
        }

    def execute(self) -> IssueSyncResult:
        """Aktualizuje problemy i zwraca liczbę utworzonych oraz rozwiązanych."""
        now = timezone.now()
        open_issues = SeoIssue.objects.filter(
            page_id__in=self.page_ids, rule__in=self.rules, resolved_at__isnull=True
        ).only("pk", "page_id", "rule", "severity", "details")
        seen: set[tuple[int, str]] = set()
        resolved: list[int] = []
        changed: list[SeoIssue] = []
        for issue in open_issues:
            finding = self.findings.get(issue.page_id, {}).get(issue.rule)
            if finding is None:
                resolved.append(issue.pk)
                continue
            seen.add((issue.page_id, issue.rule))
            if (issue.severity, issue.details) != (finding.severity, finding.details):
                issue.severity, issue.details = finding.severity, finding.details
                changed.append(issue)
        SeoIssue.objects.filter(pk__in=resolved).update(resolved_at=now)
        SeoIssue.objects.bulk_update(changed, ["severity", "details"])
        created = SeoIssue.objects.bulk_create(self.new_issues(seen))
        return IssueSyncResult(created=len(created), resolved=len(resolved))

    def new_issues(self, seen: set[tuple[int, str]]) -> list[SeoIssue]:
        """Zwraca niezapisane problemy, które nie mają jeszcze otwartego rekordu."""
        new = {
            (page_id, rule): finding
            for page_id, by_rule in self.findings.items()
            for rule, finding in by_rule.items()
            if (page_id, rule) not in seen
        }
        ignored = self.ignored_before(new)
        return [
            SeoIssue(
                page_id=page_id,
                rule=rule,
                severity=finding.severity,
                details=finding.details,
                ignored=(page_id, rule) in ignored,
            )
            for (page_id, rule), finding in new.items()
        ]

    def ignored_before(self, keys: Collection[tuple[int, str]]) -> set[tuple[int, str]]:
        """Zwraca pary (strona, reguła), których ostatni rozwiązany problem był zignorowany."""
        if not keys:
            return set()
        latest: dict[tuple[int, str], bool] = {}
        resolved = (
            SeoIssue.objects.filter(
                page_id__in={page_id for page_id, _ in keys},
                rule__in={rule for _, rule in keys},
                resolved_at__isnull=False,
            )
            .order_by("resolved_at", "pk")
            .values_list("page_id", "rule", "ignored")
        )
        for page_id, rule, was_ignored in resolved:
            latest[(page_id, rule)] = was_ignored  # późniejsze nadpisują wcześniejsze
        return {key for key in keys if latest.get(key)}
