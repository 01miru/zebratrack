"""Widok wizyt botów AI."""

from ..services import BotVisitService
from .collector import CollectorView


class BotVisitView(CollectorView):
    """Endpoint obsługiwany przez BotVisitService (wywoływany z serwera witryny)."""

    service_class = BotVisitService
