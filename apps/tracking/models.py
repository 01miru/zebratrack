from django.core.exceptions import ValidationError
from django.db import models

from .validation import normalize_origin


class Project(models.Model):
    """Projekt analityczny przypisany do jednej lub wielu witryn."""

    class PrivacyMode(models.TextChoices):
        CONSENT = "consent", "Po zgodzie (consent)"
        COOKIELESS = "cookieless", "Bez trwałych identyfikatorów (cookieless)"
        STANDARD = "standard", "Standardowy (bez czekania na zgodę)"

    name = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True)
    privacy_mode = models.CharField(
        "tryb prywatności",
        max_length=16,
        choices=PrivacyMode.choices,
        default=PrivacyMode.CONSENT,
        help_text="Tryb standard włączaj tylko po zweryfikowaniu wymagań prywatności witryny.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        """Zwraca nazwę projektu z identyfikatorem."""
        return f"{self.name} (#{self.pk})"


class ProjectOrigin(models.Model):
    """Dozwolony adres Origin witryny należącej do projektu."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="origins")
    origin = models.CharField(max_length=255, db_index=True, help_text="np. https://sklep.example.pl (bez ścieżki)")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "origin"], name="zt_unique_origin"),
        ]

    def __str__(self):
        """Zwraca adres Origin."""
        return self.origin

    def save(self, *args, **kwargs):
        """Zapisuje Origin w postaci znormalizowanej."""
        self.origin = normalize_origin(self.origin)
        return super().save(*args, **kwargs)

    def clean(self):
        """Normalizuje Origin i zgłasza błąd walidacji dla niepoprawnego adresu."""
        super().clean()
        try:
            self.origin = normalize_origin(self.origin)
        except ValueError as exc:
            raise ValidationError({"origin": str(exc)}) from exc


class CollectedEvent(models.Model):
    """Abstrakcyjna baza zdarzeń zbieranych przez tracker."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    received_at = models.DateTimeField(auto_now_add=True, db_index=True)
    origin = models.CharField(max_length=255)
    url = models.TextField()
    session_id = models.CharField(max_length=128, db_index=True)

    class Meta:
        abstract = True
        ordering = ["-received_at", "-pk"]


class IdentifiedEvent(CollectedEvent):
    """Abstrakcyjna baza zdarzeń z identyfikatorami odwiedzającego i sesji reklamowej."""

    visitor_id = models.CharField(max_length=128, blank=True, db_index=True)
    ad_session_id = models.CharField(max_length=128, blank=True, db_index=True)

    class Meta(CollectedEvent.Meta):
        abstract = True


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

    class Meta(CollectedEvent.Meta):
        indexes = [
            models.Index(fields=["project", "received_at"]),
            models.Index(fields=["project", "session_id", "received_at"]),
        ]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.session_id} {self.url}"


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


class ConversionItem(models.Model):
    """Pozycja produktowa powiązana z konwersją."""

    conversion = models.ForeignKey(Conversion, on_delete=models.CASCADE, related_name="items")
    position = models.PositiveSmallIntegerField()
    product_id = models.CharField(max_length=128, blank=True)
    variant_id = models.CharField(max_length=128, blank=True)
    name = models.CharField(max_length=300, blank=True)
    variant = models.CharField(max_length=300, blank=True)
    price = models.DecimalField(max_digits=18, decimal_places=4)
    quantity = models.DecimalField(max_digits=18, decimal_places=4)
    url = models.TextField(blank=True)

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["conversion", "position"], name="zt_unique_item_position")]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.name or self.product_id} x {self.quantity}"


class BooksyTrace(CollectedEvent):
    """Ślad przebiegu rezerwacji w Booksy."""

    width = models.PositiveIntegerField()
    trace = models.JSONField(default=list)
    completed = models.BooleanField(null=True, blank=True)
    steps = models.JSONField(default=list)

    class Meta(CollectedEvent.Meta):
        indexes = [
            models.Index(fields=["project", "received_at"]),
            models.Index(fields=["project", "session_id", "received_at"]),
        ]

    def __str__(self):
        """Zwraca krótki opis rekordu."""
        return f"{self.session_id} {self.url}"
