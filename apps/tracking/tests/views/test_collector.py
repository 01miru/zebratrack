"""Warstwa HTTP CollectorView (testowana przez endpoint odsłon)."""

from urllib.parse import urlencode

import pytest
from django.urls import reverse

from apps.tracking.models import PageView

from ..conftest import ORIGIN, OTHER_ORIGIN
from .conftest import FORM

pytestmark = pytest.mark.django_db
URL = "/collect/pageview"


@pytest.mark.parametrize(
    "origin", [None, "null", "https://attacker.example", ORIGIN + "/", "HTTPS://shop.example.test"]
)
def test_requires_known_canonical_origin(send, origin):
    result = send("pageview", origin=origin, event="pageview")
    assert result.status_code == 403
    assert "Access-Control-Allow-Origin" not in result
    assert not PageView.objects.exists()


def test_csrf_exempt_post_saves(send, assert_saved):
    assert_saved(send("pageview", event="pageview"))


def test_preflight(csrf_client, project):
    result = csrf_client.options(URL, HTTP_ORIGIN=ORIGIN, HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
    assert result.status_code == 204
    assert result["Access-Control-Allow-Origin"] == ORIGIN
    assert result["Access-Control-Allow-Methods"] == "POST, OPTIONS"
    assert result["Access-Control-Max-Age"] == "86400"


def test_preflight_unknown_origin(csrf_client, project):
    assert csrf_client.options(URL, HTTP_ORIGIN="https://attacker.example").status_code == 403


def test_only_post_and_options(csrf_client, project):
    result = csrf_client.get(URL, HTTP_ORIGIN=ORIGIN)
    assert result.status_code == 405
    assert result["Allow"] == "POST, OPTIONS"


def test_requires_form_content_type(send):
    assert send("pageview", body="{}", content_type="application/json").status_code == 415


def test_oversized_body(send):
    assert send("pageview", body="a=" + "x" * 140000, content_type=FORM).status_code == 413


@pytest.mark.parametrize(
    ("fields", "status", "cors"),
    [
        ({"project_id": "abc"}, 400, False),  # MalformedRequestError
        ({"project_id": "999999"}, 403, False),  # ProjectAccessError
        ({"url": OTHER_ORIGIN + "/"}, 403, True),  # OriginMismatchError
        ({"event": "invalid"}, 400, True),  # InputError
    ],
)
def test_service_errors_mapped_to_status(send, fields, status, cors):
    result = send("pageview", **{"event": "pageview", **fields})
    assert result.status_code == status
    assert result.json()["ok"] is False
    assert ("Access-Control-Allow-Origin" in result) is cors


def test_duplicate_fields(send, payload):
    result = send("pageview", body=urlencode(payload(event="pageview")) + "&project_id=2")
    assert result.status_code == 400


@pytest.mark.parametrize("name", ["pageview", "ads", "conversion", "booksy"])
def test_all_endpoints_use_collector(csrf_client, name):
    assert csrf_client.post(reverse(f"tracking:{name}"), "", content_type=FORM).status_code == 403
