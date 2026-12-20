"""Widok odsłon."""

from ..helpers import identifying
from ..models import PageView
from ..validation import InputError, classify_source, clean_url, string
from .collector import CollectorView


class PageViewView(CollectorView):
    """Zapisuje odsłonę lub opuszczenie strony."""

    def save(self, data, common):
        """Tworzy rekord PageView."""
        event = string(data, "event", 16, True)
        if event not in PageView.Event.values:
            raise InputError("Nieznane zdarzenie odsłony.")
        referrer, _ = clean_url(string(data, "referrer", 4096))
        host, source_kind = classify_source(referrer, common["url"])
        return PageView.objects.create(
            **common,
            **identifying(data),
            event=event,
            referrer=referrer,
            title=string(data, "title", 300),
            source_host=host,
            source_kind=source_kind,
        )
