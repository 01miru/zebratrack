"""Widok statusu usługi."""

from django.http import HttpRequest, JsonResponse
from django.views import View


class HealthView(View):
    """Zwraca prosty status działania usługi."""

    def get(self, request: HttpRequest) -> JsonResponse:
        """Zwraca status ok."""
        return JsonResponse({"service": "ZebraTrack", "status": "ok"})
