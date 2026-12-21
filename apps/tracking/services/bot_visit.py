"""Serwis zapisu wizyt botów AI zgłaszanych z serwera witryny."""

import hmac
from typing import Any

from ..models import BotVisit, Project
from ..validation import classify_bot, integer, string
from .collector import CollectorService
from .exceptions import ProjectAccessError


class BotVisitService(CollectorService[BotVisit]):
    """Zapisuje wizytę bota AI.

    Zgłoszenie wysyła serwer (wtyczka WordPress), który może podać dowolny Origin, dlatego oprócz
    zwykłej autoryzacji projektu wymagany jest sekretny `ingest_key` projektu.
    """

    def authorize(self) -> int:
        """Autoryzuje projekt i sprawdza klucz serwerowy."""
        project_id = super().authorize()
        expected = Project.objects.filter(pk=project_id).values_list("ingest_key", flat=True).first() or ""
        given = self.data.get("ingest_key", "")
        if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
            raise ProjectAccessError("Nieprawidłowy klucz serwerowy projektu.")
        return project_id

    def create(self, common: dict[str, Any]) -> BotVisit:
        """Tworzy rekord BotVisit."""
        user_agent = string(self.data, "user_agent", 1024, True)
        name, operator, purpose = classify_bot(user_agent)
        return BotVisit.objects.create(
            **common,
            user_agent=user_agent,
            bot_name=name,
            operator=operator,
            purpose=purpose,
            status_code=integer(string(self.data, "status_code", 3, True), "status_code", 100, 599),
        )
