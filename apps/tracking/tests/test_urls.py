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
    ],
)
def test_public_endpoint_paths(name, path):
    assert reverse(f"tracking:{name}") == path
