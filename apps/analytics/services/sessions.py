"""Sesje i ich strony wejścia."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from urllib.parse import urlsplit

from django.db.models import Count, Exists, F, OuterRef, QuerySet, Subquery, Window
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
    """

    def __init__(self, project: Project, period: ReportPeriod) -> None:
        self.project = project
        self.period = period

    def execute(self) -> Sessions:
        """Zwraca sesje okresu."""
        return {row[0]: self.entry(*row) for row in self.rows()}

    def pageviews(self) -> QuerySet[PageView]:
        """Odsłony projektu (bez zdarzeń opuszczenia strony)."""
        return PageView.objects.filter(project=self.project, event=PageView.Event.PAGEVIEW).order_by()

    def same_session(self) -> QuerySet[PageView]:
        """Odsłony sesji z zapytania zewnętrznego."""
        return self.pageviews().filter(session_id=OuterRef("session_id"))

    def started_earlier(self) -> Exists:
        """Czy sesja ma odsłonę sprzed początku okresu (zaczęła się wcześniej)."""
        return Exists(self.same_session().filter(received_at__lt=self.period.start))

    def pageview_count(self) -> Subquery:
        """Liczba odsłon sesji od początku okresu (bez górnej granicy)."""
        counts = (
            self.same_session()
            .filter(received_at__gte=self.period.start)
            .values("session_id")
            .annotate(count=Count("pk"))
            .values("count")
        )
        return Subquery(counts)

    def first_pageviews(self) -> QuerySet[PageView, dict[str, Any]]:
        """Identyfikatory pierwszych w okresie odsłon każdej sesji."""
        first = Window(
            RowNumber(),
            partition_by=F("session_id"),
            order_by=(F("received_at").asc(), F("pk").asc()),
        )
        return (
            self.pageviews()
            .filter(received_at__gte=self.period.start, received_at__lt=self.period.end)
            .annotate(rank=first)
            .filter(rank=1)
            .values("pk")
        )

    def rows(self):
        """Zwraca pierwsze odsłony sesji rozpoczętych w okresie wraz z liczbą odsłon sesji.

        Podzapytania skorelowane liczone są tylko dla pierwszych odsłon (jeden wiersz na sesję).
        """
        return (
            self.pageviews()
            .filter(pk__in=self.first_pageviews())
            .exclude(self.started_earlier())
            .annotate(session_pageviews=self.pageview_count())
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
