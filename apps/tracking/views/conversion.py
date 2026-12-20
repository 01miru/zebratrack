"""Widok konwersji."""

from ..services import ConversionService
from .collector import CollectorView


class ConversionView(CollectorView):
    """Endpoint obsługiwany przez ConversionService."""

    service_class = ConversionService
