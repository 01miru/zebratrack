"""Ślady rezerwacji Booksy."""

from django.db import models

from .collected_event import CollectedEvent


class BooksyTrace(CollectedEvent):
    """Ślad przebiegu rezerwacji w Booksy."""

    width = models.PositiveIntegerField()
    trace = models.JSONField(default=list)
    completed = models.BooleanField(null=True, blank=True)
    steps = models.JSONField(default=list)

    class Meta(CollectedEvent.Meta):
        indexes = [
            models.Index(fields=["project", "received_at"]),
            models.Index(fields=["project", "session_id", "received_at"]),
        ]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.session_id} {self.url}"
