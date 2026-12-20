"""Serwis zapisu śladów rezerwacji Booksy."""

from typing import Any

from ..models import BooksyTrace
from ..validation import InputError, integer, string
from .collector import CollectorService


class BooksyTraceService(CollectorService[BooksyTrace]):
    """Zapisuje ślad rezerwacji Booksy."""

    STEPS = ("time", "login")
    MAX_TRACE = 80

    def create(self, common: dict[str, Any]) -> BooksyTrace:
        """Tworzy rekord BooksyTrace."""
        return BooksyTrace.objects.create(
            **common,
            width=integer(string(self.data, "w", 10, True), "w", 0, 100000),
            trace=self.trace(),
            completed=self.completed(),
            steps=self.steps(),
        )

    def trace(self) -> list[int]:
        """Zwraca listę zmierzonych wysokości."""
        heights = string(self.data, "trace", 600, True).split(",")
        if len(heights) > self.MAX_TRACE:
            raise InputError(f"Przekroczono limit {self.MAX_TRACE} pomiarów Booksy.")
        return [integer(h, "trace", 1, 100000) for h in heights]

    def completed(self) -> bool | None:
        """Zwraca status ukończenia rezerwacji (None = nieznany)."""
        done = string(self.data, "done", 1)
        if done not in ("", "0", "1"):
            raise InputError("done musi być puste, 0 lub 1.")
        return None if done == "" else done == "1"

    def steps(self) -> list[str]:
        """Zwraca listę ukończonych etapów rezerwacji."""
        raw = string(self.data, "steps", 100)
        steps = raw.split(",") if raw else []
        if len(steps) != len(set(steps)) or any(s not in self.STEPS for s in steps):
            raise InputError("Nieznany lub powtórzony etap Booksy.")
        return steps
