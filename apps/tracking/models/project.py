"""Projekt analityczny."""

import secrets
from typing import TYPE_CHECKING

from django.db import models

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager

    from .project_origin import ProjectOrigin


def generate_ingest_key() -> str:
    """Zwraca losowy klucz do zapisu zdarzeń z serwera (np. wtyczki WordPress)."""
    return secrets.token_urlsafe(32)


def generate_public_key() -> str:
    """Zwraca losowy, niezgadywalny klucz w adresie skryptu (22 znaki base64url)."""
    return secrets.token_urlsafe(16)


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
    ingest_key = models.CharField(
        "klucz serwerowy",
        max_length=64,
        unique=True,
        default=generate_ingest_key,
        editable=False,
        help_text="Sekret wtyczki serwerowej (boty AI). Nie umieszczaj go w kodzie strony.",
    )
    public_key = models.CharField(
        "klucz publiczny skryptu",
        max_length=32,
        unique=True,
        default=generate_public_key,
        editable=False,
        help_text="Identyfikuje projekt w adresie zebratrack.js. Nie jest sekretem (widać go w kodzie strony).",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # Relacja odwrotna tworzona przez Django (deklaracja dla pyright).
    origins: RelatedManager[ProjectOrigin]

    class Meta:
        ordering = ["name"]

    def __str__(self):
        """Zwraca nazwę projektu z identyfikatorem."""
        return f"{self.name} (#{self.pk})"
