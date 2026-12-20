"""Serwis zapisu wizyt z kampanii reklamowych."""

from typing import Any

from ..models import AdVisit
from ..validation import CAMPAIGN_KEYS, InputError, clean_url, string
from .collector import CollectorService


class AdVisitService(CollectorService[AdVisit]):
    """Zapisuje wizytę z kampanii reklamowej."""

    def create(self, common: dict[str, Any]) -> AdVisit:
        """Tworzy rekord AdVisit."""
        campaign = {key: string(self.data, key, 500) for key in CAMPAIGN_KEYS}
        if not any(campaign.values()):
            raise InputError("Brak parametrów kampanii.")
        referrer, _ = clean_url(string(self.data, "referrer", 4096))
        return AdVisit.objects.create(**common, **campaign, referrer=referrer)
