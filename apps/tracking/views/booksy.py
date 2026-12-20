"""Widok śladów rezerwacji Booksy."""

from ..services import BooksyTraceService
from .collector import CollectorView


class BooksyView(CollectorView):
    """Endpoint obsługiwany przez BooksyTraceService."""

    service_class = BooksyTraceService
