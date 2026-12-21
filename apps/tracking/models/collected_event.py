"""Abstrakcyjna baza zdarzeń trackera."""

from django.db import models

from .project import Project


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
