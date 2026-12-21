"""Wizyty botów AI."""

from django.db import models

from .collected_event import CollectedEvent


class BotVisit(CollectedEvent):
    """Wizyta bota AI zgłoszona z serwera witryny (boty nie uruchamiają JS)."""

    class Purpose(models.TextChoices):
        TRAINING = "training", "Trening modeli"
        SEARCH = "search", "Indeks wyszukiwarki AI"
        USER = "user", "Pobranie na prośbę użytkownika"

    user_agent = models.TextField()
    bot_name = models.CharField(max_length=64, db_index=True)
    operator = models.CharField(max_length=64)
    purpose = models.CharField(max_length=16, choices=Purpose.choices)
    status_code = models.PositiveSmallIntegerField()

    class Meta(CollectedEvent.Meta):
        indexes = [models.Index(fields=["project", "received_at"])]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.bot_name} {self.url}"
