"""Serwis ignorowania problemów SEO."""

from django.db.models import QuerySet

from apps.tracking.services import BaseService

from ..models import SeoIssue


class IgnoreIssuesService(BaseService[int]):
    """Oznacza problemy jako zignorowane (albo przywraca je), np. celowy noindex strony podziękowania.

    Zignorowany problem nie liczy się w podsumowaniu audytu, ale zostaje otwarty: gdy zniknie z witryny,
    zostanie rozwiązany jak każdy inny. Zwraca liczbę zmienionych problemów.

    Attributes:
        issues: Problemy do zmiany.
        ignored: True - ignoruj, False - przywróć.
    """

    def __init__(self, issues: QuerySet[SeoIssue], *, ignored: bool = True) -> None:
        self.issues = issues
        self.ignored = ignored

    def execute(self) -> int:
        """Zmienia flagę problemów i zwraca ich liczbę."""
        return self.issues.exclude(ignored=self.ignored).update(ignored=self.ignored)
