"""Odsłony stron."""

from django.db import models

from .identified_event import IdentifiedEvent


class PageView(IdentifiedEvent):
    """Odsłona lub opuszczenie strony."""

    class Event(models.TextChoices):
        PAGEVIEW = "pageview", "Odsłona"
        LEAVE = "leave", "Opuszczenie / ukrycie strony"

    event = models.CharField(max_length=16, choices=Event.choices)
    referrer = models.TextField(blank=True)
    title = models.CharField(max_length=300, blank=True)
    source_host = models.CharField(max_length=255, blank=True, db_index=True)
    source_kind = models.CharField(max_length=20, db_index=True)

    class Meta(IdentifiedEvent.Meta):
        indexes = [
            models.Index(fields=["project", "received_at"]),
            models.Index(fields=["project", "session_id", "received_at"]),
            models.Index(fields=["project", "visitor_id", "received_at"]),
        ]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.event} {self.url}"
