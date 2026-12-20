"""Widok śladów rezerwacji Booksy."""

from ..models import BooksyTrace
from ..validation import InputError, integer, string
from .collector import CollectorView


class BooksyView(CollectorView):
    """Zapisuje ślad rezerwacji Booksy."""

    def save(self, data, common):
        """Tworzy rekord BooksyTrace."""
        width = integer(string(data, "w", 10, True), "w", 0, 100000)
        heights = string(data, "trace", 600, True).split(",")
        if len(heights) > 80:
            raise InputError("Przekroczono limit 80 pomiarów Booksy.")
        heights = [integer(h, "trace", 1, 100000) for h in heights]
        done = string(data, "done", 1)
        if done not in ("", "0", "1"):
            raise InputError("done musi być puste, 0 lub 1.")
        raw_steps = string(data, "steps", 100)
        steps = raw_steps.split(",") if raw_steps else []
        if len(steps) != len(set(steps)) or any(s not in ("time", "login") for s in steps):
            raise InputError("Nieznany lub powtórzony etap Booksy.")
        return BooksyTrace.objects.create(
            **common,
            width=width,
            trace=heights,
            completed=None if done == "" else done == "1",
            steps=steps,
        )
