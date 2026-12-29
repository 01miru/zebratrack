"""Serwis pobrania historycznych statystyk usługi."""

import time

from apps.tracking.services import BaseService

from ..models import SearchConsoleProperty
from ..periods import DAY, history_start
from .sync_day import SyncDayService


class SyncHistoryService(BaseService[int]):
    """Pobiera historię dzień po dniu wstecz, aż do granicy 16 miesięcy.

    Postęp (`synced_from`) jest zapisywany po każdym dniu, więc przerwane pobieranie
    kontynuuje następne uruchomienie.

    Attributes:
        linked: Podpięta usługa po co najmniej jednej pełnej synchronizacji ostatnich dni.
        deadline: Chwila (`time.monotonic()`), po której nie zaczynamy kolejnego dnia.
    """

    def __init__(self, linked: SearchConsoleProperty, *, deadline: float) -> None:
        self.linked = linked
        self.deadline = deadline

    def execute(self) -> int:
        """Zwraca liczbę zapisanych wierszy."""
        rows = 0
        while (
            self.linked.synced_from
            and self.linked.synced_from > history_start()
            and self.linked.synced_origins
            and time.monotonic() < self.deadline
        ):
            day = self.linked.synced_from - DAY
            rows += SyncDayService.call(self.linked, day, self.linked.synced_origins)
            self.linked.update_sync(synced_from=day, last_error="")
        return rows
