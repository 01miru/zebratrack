"""Usługa Google Search Console podpięta do projektu."""

from typing import Any

from django.db import models

from apps.tracking.models import Project

from ..periods import history_start


class SearchConsoleProperty(models.Model):
    """Powiązanie projektu z usługą Search Console, z której pobierane są jego dane.

    Pola `synced_*` to postęp synchronizacji: zakres pobranych dni i witryny, których dotyczy.
    """

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="search_console_properties")
    site_url = models.CharField(
        "usługa", max_length=255, help_text="Identyfikator Google, np. sc-domain:example.pl albo https://example.pl/"
    )
    created_at = models.DateTimeField("podpięta", auto_now_add=True)
    synced_origins = models.JSONField("pobierane witryny", default=list, blank=True, editable=False)
    synced_from = models.DateField("dane od", null=True, blank=True, editable=False)
    synced_until = models.DateField("dane do", null=True, blank=True, editable=False)
    last_synced_at = models.DateTimeField("ostatnia synchronizacja", null=True, blank=True, editable=False)
    last_error = models.CharField("błąd synchronizacji", max_length=500, blank=True, editable=False)

    class Meta:
        ordering = ["site_url"]
        verbose_name = "usługa Search Console"
        verbose_name_plural = "usługi Search Console"
        constraints = [
            models.UniqueConstraint(fields=["project", "site_url"], name="gsc_unique_property"),
        ]

    def __str__(self):
        """Zwraca identyfikator usługi."""
        return self.site_url

    @property
    def history_complete(self) -> bool:
        """Czy pobrano całą historię dostępną w Google."""
        return self.synced_from is not None and self.synced_from <= history_start()

    def update_sync(self, **values: Any) -> None:
        """Zapisuje postęp synchronizacji (bez błędu, gdy usługa została w międzyczasie odpięta)."""
        for name, value in values.items():
            setattr(self, name, value)
        type(self).objects.filter(pk=self.pk).update(**values)
