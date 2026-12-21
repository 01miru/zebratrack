import pytest
from django.test import RequestFactory

from apps.tracking.helpers import SCRIPT_STUB, bot_endpoint, public_base_url, script_tag, script_url


def test_public_base_url_prefers_setting(settings):
    settings.ZEBRATRACK_PUBLIC_URL = "https://api.example.test"
    assert public_base_url(RequestFactory().get("/")) == "https://api.example.test"


@pytest.mark.parametrize("secure", [True, False])
def test_public_base_url_falls_back_to_https_request_host(settings, secure):
    settings.ZEBRATRACK_PUBLIC_URL = ""
    assert public_base_url(RequestFactory().get("/", secure=secure)) == "https://testserver"


def test_script_url():
    key = "Xk3v9QpL2mTzR8wYb1Nc0A"
    assert script_url("https://api.example.test", key) == f"https://api.example.test/collect/zebratrack/{key}.js"


def test_script_tag_escapes_url():
    assert script_tag('https://x.test/"a.js').endswith('<script async src="https://x.test/&quot;a.js"></script>')


def test_script_tag_starts_with_api_stub():
    tag = script_tag("https://x.test/a.js")
    assert tag.startswith(SCRIPT_STUB)
    for name in ("Consent", "Purchase", "AddToCart"):
        assert f'"{name}"' in SCRIPT_STUB


def test_bot_endpoint():
    assert bot_endpoint("https://api.example.test") == "https://api.example.test/collect/bot"
