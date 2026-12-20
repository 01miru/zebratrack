"""Widok wizyt z kampanii reklamowych."""

from ..models import AdVisit
from ..validation import CAMPAIGN_KEYS, InputError, clean_url, string
from .collector import CollectorView


class AdsView(CollectorView):
    """Zapisuje wizytę z kampanii reklamowej."""

    def save(self, data, common):
        """Tworzy rekord AdVisit."""
        campaign = {key: string(data, key, 500) for key in CAMPAIGN_KEYS}
        if not any(campaign.values()):
            raise InputError("Brak parametrów kampanii.")
        referrer, _ = clean_url(string(data, "referrer", 4096))
        return AdVisit.objects.create(**common, **campaign, referrer=referrer)
