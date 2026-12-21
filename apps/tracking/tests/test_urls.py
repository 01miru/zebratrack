import pytest
from django.urls import NoReverseMatch, reverse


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
    key = "Xk3v9QpL2mTzR8wYb1Nc0A"
    assert reverse("tracking:script", args=[key]) == f"/collect/zebratrack/{key}.js"


def test_legacy_script_path():
    assert reverse("tracking:script_legacy", args=[1]) == "/collect/zebratrack/1.js"


@pytest.mark.parametrize("key", ["1", "krotki", "a" * 33, "zly.klucz-abcdefghij"])
def test_script_path_rejects_invalid_keys(key):
    with pytest.raises(NoReverseMatch):
        reverse("tracking:script", args=[key])
