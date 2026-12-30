"""Sesje i ich strony wejścia."""

from dataclasses import dataclass
from datetime import date, datetime
from itertools import batched
from urllib.parse import urlsplit

from django.db.models import Count, F, Min, QuerySet, Window
from django.db.models.functions import RowNumber
from django.utils import timezone

from apps.tracking.models import PageView, Project
from apps.tracking.services import BaseService

from ..channels import Channel, channel_of
from .period import ReportPeriod


def page_path(url: str) -> str:
    """Zwraca ścieżkę adresu bez parametrów (np. UTM) — jednostkę raportów stron."""
    return urlsplit(url).path or "/"


@dataclass
class SessionEntry:
    """Sesja opisana przez pierwszą odsłonę (stronę wejścia) i liczbę odsłon."""

    session_id: str
    path: str
    title: str
    channel: Channel
    host: str
    day: date
    pageviews: int = 1

    @property
    def bounced(self) -> bool:
        """Sesja z jedną odsłoną."""
        return self.pageviews == 1


type Sessions = dict[str, SessionEntry]


class SessionEntriesService(BaseService[Sessions]):
    """Buduje mapę sesji rozpoczętych w okresie: identyfikator → strona wejścia i liczba odsłon.

    Sesja należy do okresu, w którym ma pierwszą odsłonę; jej odsłony liczone są także po końcu okresu.
    Agregacja odbywa się w bazie: do Pythona trafia jeden wiersz na sesję.

    Zapytania celowo nie mają podzapytań skorelowanych ani złączeń tabeli z samą sobą: przy nieaktualnych
    statystykach (np. nowy projekt) PostgreSQL wykonywał je pętlami o koszcie rosnącym z kwadratem ruchu.
    """

    # Ile identyfikatorów sesji trafia do jednego zapytania o wcześniejsze odsłony.
    batch_size = 5000

    def __init__(self, project: Project, period: ReportPeriod) -> None:
        self.project = project
        self.period = period

    def execute(self) -> Sessions:
        """Zwraca sesje okresu."""
        sessions = {row[0]: self.entry(*row) for row in self.rows()}
        for session_id in self.started_earlier(list(sessions)):
            del sessions[session_id]
        return sessions

    def pageviews(self) -> QuerySet[PageView]:
        """Odsłony projektu (bez zdarzeń opuszczenia strony)."""
        return PageView.objects.filter(project=self.project, event=PageView.Event.PAGEVIEW).order_by()

    def started_earlier(self, session_ids: list[str]) -> set[str]:
        """Zwraca te z podanych sesji, które mają odsłonę sprzed początku okresu."""
        earlier = self.pageviews().filter(received_at__lt=self.period.start)
        found: set[str] = set()
        for batch in batched(session_ids, self.batch_size, strict=False):
            found.update(earlier.filter(session_id__in=batch).values_list("session_id", flat=True).distinct())
        return found

    def rows(self):
        """Zwraca pierwsze odsłony sesji od początku okresu wraz z liczbą odsłon sesji (jeden przebieg tabeli).

        Koniec okresu sprawdza funkcja okna (`first_at`), a nie zwykły filtr `received_at`: ten zadziałałby
        przed zliczeniem i pominął odsłony sesji po końcu okresu.
        """
        session = F("session_id")
        return (
            self.pageviews()
            .filter(received_at__gte=self.period.start)
            .annotate(
                rank=Window(RowNumber(), partition_by=session, order_by=(F("received_at").asc(), F("pk").asc())),
                first_at=Window(Min("received_at"), partition_by=session),
                session_pageviews=Window(Count("pk"), partition_by=session),
            )
            .filter(rank=1, first_at__lt=self.period.end)
            .values_list("session_id", "url", "title", "source_kind", "source_host", "received_at", "session_pageviews")
            .iterator(chunk_size=5000)
        )

    @staticmethod
    def entry(
        session_id: str, url: str, title: str, source_kind: str, host: str, received_at: datetime, pageviews: int
    ) -> SessionEntry:
        """Tworzy wpis sesji na podstawie jej pierwszej odsłony."""
        return SessionEntry(
            session_id=session_id,
            path=page_path(url),
            title=title,
            channel=channel_of(source_kind, host),
            host=host,
            day=timezone.localtime(received_at).date(),
            pageviews=pageviews,
        )
