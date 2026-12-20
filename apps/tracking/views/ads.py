"""Widok wizyt z kampanii reklamowych."""

from ..services import AdVisitService
from .collector import CollectorView


class AdsView(CollectorView):
    """Endpoint obsługiwany przez AdVisitService."""

    service_class = AdVisitService
