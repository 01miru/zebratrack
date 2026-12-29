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
from .sync_history import SyncHistoryService
from .sync_recent import SyncRecentService

logger = logging.getLogger(__name__)

# Krócej niż doba, żeby synchronizacja nie przesuwała się codziennie o odstęp crona.
SYNC_INTERVAL = timedelta(hours=20)


@dataclass
class SyncOutcome:
    """Wynik synchronizacji jednej usługi: liczba zapisanych wierszy i ewentualny błąd."""

    property: SearchConsoleProperty
    rows: int = 0
    error: str = ""


class RunSyncService(BaseService[list[SyncOutcome]]):
    """Najpierw pobiera najnowsze dane usług, które na to czekają, a w pozostałym czasie historię.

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
        failed = [pk for pk, outcome in self.outcomes.items() if outcome.error]
        history = active.filter(synced_from__gt=history_start(), last_synced_at__isnull=False).exclude(pk__in=failed)
        self.sync(history.order_by("pk"), SyncHistoryService)
        return list(self.outcomes.values())

    def sync(
        self,
        properties: Iterable[SearchConsoleProperty],
        service: type[SyncRecentService] | type[SyncHistoryService],
    ) -> None:
        """Wykonuje etap synchronizacji dla kolejnych usług, aż skończy się czas."""
        for linked in properties:
            if time.monotonic() >= self.deadline:
                return
            outcome = self.outcomes.setdefault(linked.pk, SyncOutcome(linked))
            try:
                outcome.rows += service.call(linked, deadline=self.deadline)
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
        outcome.property.update_sync(last_error=message[:500])
