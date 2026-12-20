"""Źródła ruchu: kanały, wyszukiwarki, asystenci AI i domeny odsyłające."""

from collections import Counter
from dataclasses import dataclass

from apps.tracking.services import BaseService

from ..channels import Channel, search_engine_name
from .sessions import Sessions


@dataclass(frozen=True)
class TrafficSources:
    """Liczby sesji wg źródła (listy posortowane malejąco)."""

    channels: list[tuple[Channel, int]]
    search_engines: list[tuple[str, int]]
    ai_assistants: list[tuple[str, int]]
    referrers: list[tuple[str, Channel, int]]


class TrafficSourcesService(BaseService[TrafficSources]):
    """Grupuje sesje po źródle wejścia."""

    def __init__(self, sessions: Sessions, limit: int = 15) -> None:
        self.sessions = sessions
        self.limit = limit

    def execute(self) -> TrafficSources:
        """Zwraca zestawienia źródeł."""
        entries = list(self.sessions.values())
        channels = Counter(entry.channel for entry in entries)
        engines = Counter(search_engine_name(e.host) for e in entries if e.channel == Channel.ORGANIC)
        assistants = Counter(e.host or "(brak hosta)" for e in entries if e.channel == Channel.AI)
        referrers = Counter((e.host, e.channel) for e in entries if e.channel in {Channel.REFERRAL, Channel.SOCIAL})
        return TrafficSources(
            channels=channels.most_common(),
            search_engines=engines.most_common(),
            ai_assistants=assistants.most_common(self.limit),
            referrers=[(host, channel, count) for (host, channel), count in referrers.most_common(self.limit)],
        )
