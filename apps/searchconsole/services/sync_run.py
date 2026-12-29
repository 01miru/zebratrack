"""Serwis synchronizacji wszystkich podpiętych usług."""

import logging
import time
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import timedelta

from django.db.models import F, Q
from django.utils import timezone

from apps.tracking.services import BaseService

from ..client import NotConfiguredError, SearchConsoleError
from ..models import SearchConsoleProperty
from ..periods import history_start
from .exceptions import PropertyRemovedError
from .inspect_pages import InspectPagesService
from .sync_history import SyncHistoryService
from .sync_recent import SyncRecentService

logger = logging.getLogger(__name__)

# Krócej niż doba, żeby synchronizacja nie przesuwała się codziennie o odstęp crona.
SYNC_INTERVAL = timedelta(hours=20)


@dataclass
class SyncOutcome:
    """Wynik synchronizacji jednej usługi: zapisane wiersze statystyk, sprawdzone strony i ewentualny błąd."""

    property: SearchConsoleProperty
    rows: int = 0
    inspected: int = 0
    error: str = ""


class RunSyncService(BaseService[list[SyncOutcome]]):
    """Najpierw pobiera najnowsze dane usług, które na to czekają, potem historię i stan stron w indeksie.

    Błąd jednej usługi trafia do jej `last_error` i nie zatrzymuje pozostałych. Brak klucza Google
    (`NotConfiguredError`) przerywa całość.

    Attributes:
        deadline: Chwila (`time.monotonic()`), po której kończymy pracę.
    """

    def __init__(self, *, deadline: float) -> None:
        self.deadline = deadline
        self.outcomes: dict[int, SyncOutcome] = {}

    def execute(self) -> list[SyncOutcome]:
        """Zwraca wyniki usług, przy których coś zrobiono."""
        active = SearchConsoleProperty.objects.filter(project__is_active=True).select_related("project")
        due = active.filter(Q(last_synced_at=None) | Q(last_synced_at__lt=timezone.now() - SYNC_INTERVAL))
        self.sync(due.order_by(F("last_synced_at").asc(nulls_first=True), "pk"), SyncRecentService)
        # Zapytanie wykona się dopiero teraz, więc obejmie też usługi zsynchronizowane przed chwilą.
        synced = active.filter(last_synced_at__isnull=False).order_by("pk")
        self.sync(synced.filter(synced_from__gt=history_start()).exclude(pk__in=self.failed()), SyncHistoryService)
        self.sync(synced.exclude(pk__in=self.failed()), InspectPagesService)
        return list(self.outcomes.values())

    def failed(self) -> list[int]:
        """Zwraca usługi, przy których wystąpił błąd (kolejne etapy je pomijają)."""
        return [pk for pk, outcome in self.outcomes.items() if outcome.error]

    def sync(
        self,
        properties: Iterable[SearchConsoleProperty],
        service: type[SyncRecentService] | type[SyncHistoryService] | type[InspectPagesService],
    ) -> None:
        """Wykonuje etap synchronizacji dla kolejnych usług, aż skończy się czas."""
        for linked in properties:
            if time.monotonic() >= self.deadline:
                return
            outcome = self.outcomes.get(linked.pk) or SyncOutcome(linked)
            try:
                count = service.call(linked, deadline=self.deadline)
                if service is InspectPagesService:
                    outcome.inspected += count
                else:
                    outcome.rows += count
                # Usługa bez stron do sprawdzenia nie trafia do wyników.
                if count or service is not InspectPagesService:
                    self.outcomes[linked.pk] = outcome
            except NotConfiguredError:
                raise
            except (SearchConsoleError, PropertyRemovedError) as exc:
                self.fail(outcome, str(exc))
            except Exception as exc:
                logger.exception("Synchronizacja Search Console %s przerwana nieoczekiwanym błędem", linked.site_url)
                self.fail(outcome, f"Nieoczekiwany błąd synchronizacji ({type(exc).__name__}).")

    def fail(self, outcome: SyncOutcome, message: str) -> None:
        """Zapisuje błąd usługi do pokazania w panelu."""
        outcome.error = message
        self.outcomes[outcome.property.pk] = outcome
        outcome.property.update_sync(last_error=message[:500])
