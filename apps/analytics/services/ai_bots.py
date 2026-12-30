"""Wizyty botów AI (zgłaszane z serwera witryny, np. przez wtyczkę WordPress)."""

from collections import Counter
from dataclasses import dataclass

from django.db.models import Count, Q

from apps.tracking.models import BotVisit, Project
from apps.tracking.services import BaseService

from .period import ReportPeriod
from .sessions import page_path
from .summary import ratio


def ranked[K](counts: Counter[K], limit: int | None = None) -> list[tuple[K, int]]:
    """Sortuje malejąco po liczbie wizyt; remisy alfabetycznie, bo baza zwraca grupy w dowolnej kolejności."""
    return sorted(counts.items(), key=lambda item: (-item[1], str(item[0])))[:limit]


@dataclass(frozen=True)
class AiBots:
    """Wizyty botów AI w okresie."""

    total: int
    errors: int
    bots: list[tuple[str, str, str, int]]
    purposes: list[tuple[str, int]]
    pages: list[tuple[str, int]]

    @property
    def error_rate(self) -> float | None:
        """Odsetek odpowiedzi 4xx/5xx."""
        return ratio(self.errors, self.total)


class AiBotsService(BaseService[AiBots]):
    """Liczy wizyty botów AI według bota, celu i strony.

    Wizyty zlicza baza: jeden bot potrafi zgłosić setki tysięcy wizyt tygodniowo na kilkudziesięciu adresach.
    """

    def __init__(self, project: Project, period: ReportPeriod, limit: int = 15) -> None:
        self.project = project
        self.period = period
        self.limit = limit

    def execute(self) -> AiBots:
        """Agreguje wizyty okresu."""
        bots: Counter[tuple[str, str, str]] = Counter()
        purposes: Counter[str] = Counter()
        pages: Counter[str] = Counter()
        errors = 0
        for name, operator, purpose, url, count, failed in self.rows():
            bots[name, operator, purpose] += count
            purposes[purpose] += count
            pages[page_path(url)] += count
            errors += failed
        labels = {value: str(label) for value, label in BotVisit.Purpose.choices}
        return AiBots(
            total=sum(purposes.values()),
            errors=errors,
            bots=[(name, op, labels.get(p, p), n) for (name, op, p), n in ranked(bots, self.limit)],
            purposes=[(labels.get(p, p), n) for p, n in ranked(purposes)],
            pages=ranked(pages, self.limit),
        )

    def rows(self):
        """Zwraca liczbę wizyt i błędów (4xx/5xx) okresu dla każdego bota, celu i adresu."""
        return (
            BotVisit.objects.filter(
                project=self.project,
                received_at__gte=self.period.start,
                received_at__lt=self.period.end,
            )
            .values_list("bot_name", "operator", "purpose", "url")
            .annotate(count=Count("pk"), failed=Count("pk", filter=Q(status_code__gte=400)))
            .order_by()
            .iterator(chunk_size=5000)
        )
