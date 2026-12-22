"""Wizyty botów AI (zgłaszane z serwera witryny, np. przez wtyczkę WordPress)."""

from collections import Counter
from dataclasses import dataclass

from apps.tracking.models import BotVisit, Project
from apps.tracking.services import BaseService

from .period import ReportPeriod
from .sessions import page_path
from .summary import ratio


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
    """Liczy wizyty botów AI według bota, celu i strony."""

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
        for name, operator, purpose, url, status in self.rows():
            bots[name, operator, purpose] += 1
            purposes[purpose] += 1
            pages[page_path(url)] += 1
            errors += status >= 400
        labels = {value: str(label) for value, label in BotVisit.Purpose.choices}
        return AiBots(
            total=sum(purposes.values()),
            errors=errors,
            bots=[(name, op, labels.get(p, p), n) for (name, op, p), n in bots.most_common(self.limit)],
            purposes=[(labels.get(p, p), n) for p, n in purposes.most_common()],
            pages=pages.most_common(self.limit),
        )

    def rows(self):
        """Zwraca wizyty botów z okresu."""
        return (
            BotVisit.objects.filter(
                project=self.project,
                received_at__gte=self.period.start,
                received_at__lt=self.period.end,
            )
            .values_list("bot_name", "operator", "purpose", "url", "status_code")
            .iterator(chunk_size=5000)
        )
