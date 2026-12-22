"""Konwersje."""

from typing import TYPE_CHECKING

from django.db import models

from .identified_event import IdentifiedEvent

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager

    from .conversion_item import ConversionItem


class Conversion(IdentifiedEvent):
    """Konwersja zgłoszona przez tracker."""

    class Kind(models.TextChoices):
        PHONE = "phone_click", "Kliknięcie telefonu"
        EMAIL = "email_click", "Kliknięcie e-mail"
        AI = "ai_button", "Przycisk AI"
        EXTERNAL = "external_link", "Link zewnętrzny"
        SOCIAL = "social_exit", "Social media"
        BOOKING_CLICK = "booking_click", "Otwarcie rezerwacji"
        BOOKING_COMPLETE = "booking_complete", "Potwierdzenie rezerwacji"
        BOOKING_STEP = "booking_step", "Etap rezerwacji"
        ADD_TO_CART = "add_to_cart", "Dodanie do koszyka"
        PURCHASE = "purchase", "Zakup zgłoszony przez przeglądarkę"
        FORM_SUBMIT = "form_submit", "Formularz kontaktowy"
        CHECKOUT = "checkout_step", "Krok kasy"
        ACCOUNT = "account_form", "Formularz konta"

    event_type = models.CharField(max_length=32, choices=Kind.choices)
    event_value = models.TextField(blank=True)
    event_label = models.CharField(max_length=1000, blank=True)
    # Oryginalny event_value pozostaje niezmieniony; pola pomocnicze do raportów.
    amount = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    currency = models.CharField(max_length=3, blank=True)
    order_reference = models.CharField(max_length=200, blank=True, db_index=True)

    # Relacja odwrotna tworzona przez Django (deklaracja dla pyright).
    items: RelatedManager[ConversionItem]

    class Meta(IdentifiedEvent.Meta):
        indexes = [
            models.Index(fields=["project", "event_type", "received_at"]),
            models.Index(fields=["project", "visitor_id", "received_at"]),
            models.Index(fields=["project", "ad_session_id", "received_at"]),
            models.Index(fields=["project", "session_id", "received_at"]),
        ]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.event_type} {self.url}"
