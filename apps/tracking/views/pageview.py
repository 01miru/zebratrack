"""Widok odsłon."""

from ..services import PageViewService
from .collector import CollectorView


class PageViewView(CollectorView):
    """Endpoint obsługiwany przez PageViewService."""

    service_class = PageViewService
