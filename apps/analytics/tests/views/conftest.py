import pytest
from django.utils import timezone

from ..conftest import NOW


@pytest.fixture(autouse=True)
def frozen_now(monkeypatch):
    """Widok liczy okres od bieżącego czasu — zamrażamy go na NOW, jak dane z fabryk."""
    monkeypatch.setattr(timezone, "now", lambda: NOW)
