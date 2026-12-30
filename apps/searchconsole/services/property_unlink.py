"""Serwis odpięcia usługi Search Console od projektu."""

from apps.tracking.services import BaseService

from ..models import SearchConsoleProperty


class UnlinkPropertyService(BaseService[None]):
    """Usuwa powiązanie projektu z usługą razem z pobranymi statystykami (dostępu w samym Google nie zmienia).

    Attributes:
        linked: Powiązanie do usunięcia.
    """

    def __init__(self, linked: SearchConsoleProperty) -> None:
        self.linked = linked

    def execute(self) -> None:
        """Usuwa powiązanie."""
        self.linked.delete()
