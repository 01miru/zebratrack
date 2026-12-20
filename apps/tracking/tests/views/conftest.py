from urllib.parse import urlencode

import pytest
from django.test import Client
from django.urls import reverse

from ..conftest import ORIGIN

FORM = "application/x-www-form-urlencoded"


@pytest.fixture
def csrf_client():
    """Klient z włączoną kontrolą CSRF — kolektory muszą być z niej zwolnione."""
    return Client(enforce_csrf_checks=True)


@pytest.fixture
def send(csrf_client, payload):
    """Wysyła POST formularza do endpointu kolektora z nagłówkiem Origin (None = bez nagłówka)."""

    def post(endpoint, *, origin=ORIGIN, body=None, content_type=FORM, **fields):
        headers = {} if origin is None else {"HTTP_ORIGIN": origin}
        data = urlencode(payload(**fields)) if body is None else body
        return csrf_client.post(reverse(f"tracking:{endpoint}"), data, content_type=content_type, **headers)

    return post


@pytest.fixture
def assert_saved():
    """Sprawdza odpowiedź 201 z nagłówkami CORS i cache."""

    def check(result):
        assert result.status_code == 201, result.content
        assert result.json()["ok"] is True
        assert result["Access-Control-Allow-Origin"] == ORIGIN
        assert result["Cache-Control"] == "no-store"
        assert "Access-Control-Allow-Credentials" not in result

    return check
