"""Wizyty z kampanii reklamowych."""

from django.db import models

from .collected_event import CollectedEvent


class AdVisit(CollectedEvent):
    """Wizyta z kampanii reklamowej (parametry UTM i identyfikatory kliknięć)."""

    # U trackera pole session_id w tym endpointcie to AD_SESSION_ID,
    # nie zwykły identyfikator sesji. Zachowujemy je bez zmiany.
    referrer = models.TextField(blank=True)
    utm_source = models.CharField(max_length=500, blank=True)
    utm_medium = models.CharField(max_length=500, blank=True)
    utm_campaign = models.CharField(max_length=500, blank=True)
    utm_content = models.CharField(max_length=500, blank=True)
    utm_term = models.CharField(max_length=500, blank=True)
    utm_id = models.CharField(max_length=500, blank=True)
    gclid = models.CharField(max_length=500, blank=True)
    fbclid = models.CharField(max_length=500, blank=True)
    msclkid = models.CharField(max_length=500, blank=True)
    ttclid = models.CharField(max_length=500, blank=True)
    dclid = models.CharField(max_length=500, blank=True)
    twclid = models.CharField(max_length=500, blank=True)
    # Automatyczne tagowanie Merchant Center (bezpłatne wpisy produktów w Google).
    srsltid = models.CharField(max_length=500, blank=True)

    class Meta(CollectedEvent.Meta):
        indexes = [
            models.Index(fields=["project", "received_at"]),
            models.Index(fields=["project", "session_id", "received_at"]),
        ]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.session_id} {self.url}"
