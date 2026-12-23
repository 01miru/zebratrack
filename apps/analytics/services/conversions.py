"""Konwersje przypisane do kanału wejścia sesji."""

from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal

from apps.tracking.models import Conversion, Project
from apps.tracking.services import BaseService

from ..channels import Channel
from .period import ReportPeriod
from .sessions import Sessions

# Zdarzenia pośrednie (mikrokonwersje) nie liczą się do współczynnika konwersji.
MICRO_KINDS = frozenset(
    {
        Conversion.Kind.ADD_TO_CART,
        Conversion.Kind.BOOKING_STEP,
        Conversion.Kind.CHECKOUT,
        Conversion.Kind.ACCOUNT,
    }
)


@dataclass
class ChannelConversions:
    """Konwersje jednego kanału."""

    channel: Channel
    goals: int = 0
    micro: int = 0
    purchases: int = 0
    revenue: Decimal = Decimal(0)


@dataclass
class ConversionsReport:
    """Konwersje okresu w podziale na kanały i typy."""

    total: int = 0
    goals: int = 0
    by_channel: dict[Channel, ChannelConversions] = field(default_factory=dict)
    by_kind: Counter[str] = field(default_factory=Counter)
    converting_sessions: set[str] = field(default_factory=set)
    currencies: set[str] = field(default_factory=set)

    def goals_by_kind(self) -> list[tuple[str, int]]:
        """Zwraca cele od najczęstszych, bez zdarzeń pośrednich."""
        return [(kind, n) for kind, n in self.by_kind.most_common() if kind not in MICRO_KINDS]

    def channel(self, channel: Channel) -> ChannelConversions:
        """Zwraca (tworząc w razie potrzeby) wpis kanału."""
        if channel not in self.by_channel:
            self.by_channel[channel] = ChannelConversions(channel)
        return self.by_channel[channel]


class ConversionsByChannelService(BaseService[ConversionsReport]):
    """Łączy konwersje z sesjami po `session_id` i przypisuje je do kanału wejścia sesji."""

    def __init__(self, project: Project, period: ReportPeriod, sessions: Sessions) -> None:
        self.project = project
        self.period = period
        self.sessions = sessions

    def execute(self) -> ConversionsReport:
        """Agreguje konwersje okresu."""
        report = ConversionsReport()
        for session_id, kind, amount, currency in self.rows():
            entry = self.sessions.get(session_id)
            channel = entry.channel if entry else Channel.UNKNOWN
            self.add(report, report.channel(channel), kind, amount, currency)
            if kind not in MICRO_KINDS and entry:
                report.converting_sessions.add(session_id)
        return report

    def rows(self):
        """Zwraca konwersje okresu."""
        return (
            Conversion.objects.filter(
                project=self.project,
                received_at__gte=self.period.start,
                received_at__lt=self.period.end,
            )
            .values_list("session_id", "event_type", "amount", "currency")
            .iterator(chunk_size=5000)
        )

    @staticmethod
    def add(
        report: ConversionsReport, row: ChannelConversions, kind: str, amount: Decimal | None, currency: str
    ) -> None:
        """Dolicza jedną konwersję do raportu i wiersza kanału."""
        report.total += 1
        report.by_kind[kind] += 1
        if kind in MICRO_KINDS:
            row.micro += 1
            return
        report.goals += 1
        row.goals += 1
        if kind == Conversion.Kind.PURCHASE:
            row.purchases += 1
            row.revenue += amount or 0
            if currency:
                report.currencies.add(currency)
