"""Serwis zapisu konwersji."""

import re
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import transaction

from ..helpers import identifying
from ..models import Conversion, ConversionItem
from ..validation import InputError, clean_url, number, parse_items, string
from .collector import CollectorService


class ConversionService(CollectorService[Conversion]):
    """Zapisuje konwersję wraz z pozycjami produktów."""

    URL_EVENTS = (
        Conversion.Kind.BOOKING_CLICK,
        Conversion.Kind.BOOKING_COMPLETE,
        Conversion.Kind.SOCIAL,
        Conversion.Kind.EXTERNAL,
    )
    AMOUNT_EVENTS = (Conversion.Kind.PURCHASE, Conversion.Kind.ADD_TO_CART)

    @transaction.atomic
    def create(self, common: dict[str, Any]) -> Conversion:
        """Tworzy rekord Conversion i jego pozycje."""
        event = string(self.data, "event_type", 32, True)
        if event not in Conversion.Kind.values:
            raise InputError("Nieznany typ konwersji.")
        value = string(self.data, "event_value", 4096)
        label = string(self.data, "event_label", 1000)
        amount = self.amount(event, value)
        currency, order_reference = self.purchase_details(event, label)
        if event in self.URL_EVENTS and value:
            value, _ = clean_url(value)
        items = parse_items(string(self.data, "items", settings.ZEBRATRACK_MAX_BODY))
        record = Conversion.objects.create(
            **common,
            **identifying(self.data),
            event_type=event,
            event_value=value,
            event_label=label,
            amount=amount,
            currency=currency,
            order_reference=order_reference,
        )
        if items:
            ConversionItem.objects.bulk_create([ConversionItem(conversion=record, **item) for item in items])
        return record

    @classmethod
    def amount(cls, event: str, value: str) -> Decimal | None:
        """Zwraca kwotę dla zakupu i dodania do koszyka."""
        if event in cls.AMOUNT_EVENTS and value:
            return number(value, "event_value")
        return None

    @staticmethod
    def purchase_details(event: str, label: str) -> tuple[str, str]:
        """Wyciąga walutę i numer zamówienia z etykiety zakupu."""
        if event != Conversion.Kind.PURCHASE:
            return "", ""
        cur = re.match(r"^([A-Z]{3})(?:\s|$)", label)
        order = re.search(r"#([A-Za-z0-9_-]{1,200})(?:\s|$)", label)
        return (cur.group(1) if cur else ""), (order.group(1) if order else "")
