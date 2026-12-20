"""Bazowy serwis zapisu zdarzeń z publicznych kolektorów."""

from abc import abstractmethod
from typing import Any

from django.db import models
from django.http import QueryDict

from ..helpers import project_allowed
from ..validation import InputError, clean_url, identifier, integer, string
from .base import BaseService
from .exceptions import MalformedRequestError, OriginMismatchError, ProjectAccessError


class CollectorService[M: models.Model](BaseService[M]):
    """Wspólna logika kolektorów: autoryzacja projektu, walidacja URL i sesji.

    Podklasy implementują wyłącznie `create`, otrzymując gotowe wspólne pola rekordu.
    """

    def __init__(self, data: QueryDict, origin: str) -> None:
        self.data = data
        self.origin = origin

    def execute(self) -> M:
        """Autoryzuje projekt, waliduje wspólne pola i tworzy rekord."""
        project_id = self.authorize()
        return self.create(self.common_fields(project_id))

    def authorize(self) -> int:
        """Zwraca id projektu, jeśli projekt jest aktywny i dopuszcza Origin."""
        try:
            if any(len(values) != 1 for _, values in self.data.lists()):
                raise InputError("Powtórzone pola formularza.")
            project_id = integer(string(self.data, "project_id", 19, True), "project_id", 1, 2**63 - 1)
        except InputError as exc:
            raise MalformedRequestError("Nieprawidłowe dane żądania.") from exc
        if not project_allowed(project_id, self.origin):
            raise ProjectAccessError("Nieznany lub nieaktywny projekt / niedozwolony Origin.")
        return project_id

    def common_fields(self, project_id: int) -> dict[str, Any]:
        """Waliduje URL strony i identyfikator sesji, zwraca wspólne pola rekordu."""
        url, page_origin = clean_url(string(self.data, "url", 4096, True), required=True)
        if page_origin != self.origin:
            raise OriginMismatchError("Origin nie odpowiada URL strony.")
        return {
            "project_id": project_id,
            "origin": self.origin,
            "url": url,
            "session_id": identifier(self.data, "session_id", required=True),
        }

    @abstractmethod
    def create(self, common: dict[str, Any]) -> M:
        """Tworzy rekord zdarzenia na podstawie `self.data` i wspólnych pól."""
