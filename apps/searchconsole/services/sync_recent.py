"""Serwis pobrania najnowszych statystyk usługi."""

import time

from django.utils import timezone

from apps.tracking.services import BaseService

from ..models import SearchConsoleProperty
from ..periods import DAY, google_today, recent_start
from .property_origins import PropertyOriginsService
from .sync_day import SyncDayService

NO_ORIGINS = "Usługa nie obejmuje żadnej witryny projektu albo te same dane pobiera już inna podpięta usługa."


class SyncRecentService(BaseService[int]):
    """Pobiera ostatnie dni oraz wszystkie dni od poprzedniej synchronizacji.

    Gdy usłudze przybyła witryna, zeruje zakres pobranych dni, żeby historia została pobrana od nowa
    razem z nią. Przerwane limitem czasu pobieranie nie ustawia `last_synced_at`, więc następne
    uruchomienie je dokończy.

    Attributes:
        linked: Podpięta usługa.
        deadline: Chwila (`time.monotonic()`), po której nie zaczynamy kolejnego dnia.
    """

    def __init__(self, linked: SearchConsoleProperty, *, deadline: float) -> None:
        self.linked = linked
        self.deadline = deadline

    def execute(self) -> int:
        """Zwraca liczbę zapisanych wierszy."""
        origins = self.update_origins()
        if not origins:
            self.linked.update_sync(last_synced_at=timezone.now(), last_error=NO_ORIGINS)
            return 0
        start = recent_start()
        if self.linked.synced_until:
            start = min(start, self.linked.synced_until + DAY)
        rows = 0
        day = start
        while day < google_today():
            if time.monotonic() >= self.deadline:
                return rows
            rows += SyncDayService.call(self.linked, day, origins)
            self.linked.update_sync(synced_until=max(day, self.linked.synced_until or day))
            day += DAY
        self.linked.update_sync(
            synced_from=self.linked.synced_from or start, last_synced_at=timezone.now(), last_error=""
        )
        return rows

    def update_origins(self) -> list[str]:
        """Zapisuje i zwraca witryny usługi; nowa witryna zeruje zakres pobranych dni."""
        origins = PropertyOriginsService.call(self.linked)
        if not set(origins) <= set(self.linked.synced_origins):
            self.linked.update_sync(synced_from=None, synced_until=None)
        self.linked.update_sync(synced_origins=origins)
        return origins
