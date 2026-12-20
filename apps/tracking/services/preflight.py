"""Serwis weryfikacji żądań CORS preflight."""

from ..helpers import origin_allowed
from .base import BaseService
from .exceptions import ProjectAccessError


class PreflightService(BaseService[None]):
    """Sprawdza, czy Origin należy do dowolnego aktywnego projektu."""

    def __init__(self, origin: str) -> None:
        self.origin = origin

    def execute(self) -> None:
        """Zgłasza ProjectAccessError, gdy Origin jest niedozwolony."""
        if not origin_allowed(self.origin):
            raise ProjectAccessError("Origin niedozwolony.")
