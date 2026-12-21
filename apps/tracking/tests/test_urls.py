import pytest
from django.urls import reverse


# Te ścieżki są wpisane w CONFIG.endpoints wdrożonych skryptów: zmiana wymaga migracji snippetów.
@pytest.mark.parametrize(
    ("name", "path"),
    [
        ("pageview", "/collect/pageview"),
        ("ads", "/collect/ads"),
        ("conversion", "/collect/conversion"),
        ("booksy", "/collect/booksy"),
        ("bot", "/collect/bot"),
    ],
)
def test_public_endpoint_paths(name, path):
    assert reverse(f"tracking:{name}") == path


def test_script_path():
    assert reverse("tracking:script", args=[1]) == "/collect/zebratrack/1.js"
