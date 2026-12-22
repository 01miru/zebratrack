"""Dozwolony Origin witryny projektu."""

from django.core.exceptions import ValidationError
from django.db import models

from ..validation import normalize_origin
from .project import Project


class ProjectOrigin(models.Model):
    """Dozwolony adres Origin witryny należącej do projektu."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="origins")
    origin = models.CharField(max_length=255, db_index=True, help_text="np. https://sklep.example.pl (bez ścieżki)")

    # Kolumna klucza obcego tworzona przez Django (deklaracja dla pyright).
    project_id: int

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
