"""Strony docelowe (wejścia sesji)."""

from dataclasses import dataclass

from apps.tracking.services import BaseService

from ..channels import Channel
from .sessions import SessionEntry, Sessions
from .summary import ratio


@dataclass
class LandingPage:
    """Statystyki strony, na której zaczynały się sesje."""

    path: str
    title: str = ""
    entries: int = 0
    organic_entries: int = 0
    bounces: int = 0
    pageviews: int = 0
    conversions: int = 0

    @property
    def bounce_rate(self) -> float | None:
        """Odsetek sesji z jedną odsłoną."""
        return ratio(self.bounces, self.entries)

    @property
    def pages_per_session(self) -> float | None:
        """Średnia liczba odsłon sesji rozpoczętych na stronie."""
        return ratio(self.pageviews, self.entries)

    def add(self, entry: SessionEntry, converted: bool) -> None:
        """Dolicza sesję rozpoczętą na tej stronie."""
        self.title = self.title or entry.title
        self.entries += 1
        self.organic_entries += entry.channel == Channel.ORGANIC
        self.bounces += entry.bounced
        self.pageviews += entry.pageviews
        self.conversions += converted


class LandingPagesService(BaseService[list[LandingPage]]):
    """Zwraca najczęstsze strony wejścia."""

    def __init__(self, sessions: Sessions, converting_sessions: set[str], limit: int = 25) -> None:
        self.sessions = sessions
        self.converting_sessions = converting_sessions
        self.limit = limit

    def execute(self) -> list[LandingPage]:
        """Agreguje sesje po stronie wejścia i sortuje malejąco po liczbie wejść."""
        pages: dict[str, LandingPage] = {}
        for entry in self.sessions.values():
            page = pages.setdefault(entry.path, LandingPage(entry.path))
            page.add(entry, entry.session_id in self.converting_sessions)
        ranked = sorted(pages.values(), key=lambda page: (-page.entries, -page.organic_entries, page.path))
        return ranked[: self.limit]
