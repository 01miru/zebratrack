"""Serwis zapisu odsłon."""

from typing import Any

from ..helpers import identifying
from ..models import PageView
from ..validation import InputError, classify_source, clean_url, string
from .collector import CollectorService


class PageViewService(CollectorService[PageView]):
    """Zapisuje odsłonę lub opuszczenie strony."""

    def create(self, common: dict[str, Any]) -> PageView:
        """Tworzy rekord PageView."""
        event = string(self.data, "event", 16, True)
        if event not in PageView.Event.values:
            raise InputError("Nieznane zdarzenie odsłony.")
        referrer, _ = clean_url(string(self.data, "referrer", 4096))
        host, source_kind = classify_source(referrer, common["url"])
        return PageView.objects.create(
            **common,
            **identifying(self.data),
            event=event,
            referrer=referrer,
            title=string(self.data, "title", 300),
            source_host=host,
            source_kind=source_kind,
        )
