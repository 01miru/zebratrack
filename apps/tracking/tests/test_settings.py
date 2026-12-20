import pytest

from config.settings import public_url


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", ""),
        ("  ", ""),
        ("https://api.example.test", "https://api.example.test"),
        (" https://api.example.test/ ", "https://api.example.test"),
        ("https://api.example.test:8443/zt/", "https://api.example.test:8443/zt"),
    ],
)
def test_public_url_accepts_https(value, expected):
    assert public_url(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://api.example.test",
        "api.example.test",
        "https://",
        "https://user:pass@api.example.test",
        "https://api.example.test/?x=1",
        "https://api.example.test/#frag",
    ],
)
def test_public_url_rejects_invalid(value):
    with pytest.raises(RuntimeError):
        public_url(value)
