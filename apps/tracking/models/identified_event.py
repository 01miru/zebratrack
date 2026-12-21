"""Abstrakcyjna baza zdarzeń z identyfikatorami odwiedzającego."""

from django.db import models

from .collected_event import CollectedEvent


class IdentifiedEvent(CollectedEvent):
    """Abstrakcyjna baza zdarzeń z identyfikatorami odwiedzającego i sesji reklamowej."""

    visitor_id = models.CharField(max_length=128, blank=True, db_index=True)
    ad_session_id = models.CharField(max_length=128, blank=True, db_index=True)

    class Meta(CollectedEvent.Meta):
        abstract = True
