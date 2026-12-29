from datetime import timedelta

import pytest

from apps.searchconsole.models import PagePerformance, QueryPerformance

from ..conftest import ORIGIN, TODAY


@pytest.fixture
def add(linked):
    """Funkcja zapisująca statystyki sprzed `age` dni; bez frazy zapisuje statystyki strony."""
    linked.update_sync(synced_from=TODAY - timedelta(days=400), synced_origins=[ORIGIN])

    def create(age, clicks, impressions, *, query="", page="/", position=5.0):
        values = {
            "property": linked,
            "date": TODAY - timedelta(days=age),
            "page": f"{ORIGIN}{page}",
            "clicks": clicks,
            "impressions": impressions,
            "position": position,
        }
        if query:
            return QueryPerformance.objects.create(**values, query=query)
        return PagePerformance.objects.create(**values)

    return create
