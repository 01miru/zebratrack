import pytest

from apps.searchconsole.matching import covers, covers_any, page_origin


@pytest.mark.parametrize(
    ("site_url", "origin", "expected"),
    [
        ("sc-domain:sklep.pl", "https://sklep.pl", True),
        ("sc-domain:sklep.pl", "http://www.sklep.pl", True),
        ("sc-domain:żółw.pl", "https://xn--w-uga1v8h.pl", True),
        ("sc-domain:sklep.pl", "https://mojsklep.pl", False),
        ("sc-domain:www.sklep.pl", "https://sklep.pl", False),
        ("sc-domain:", "https://sklep.pl", False),
        ("https://sklep.pl/", "https://sklep.pl", True),
        ("https://sklep.pl/blog/", "https://sklep.pl", True),
        ("http://sklep.pl/", "https://sklep.pl", False),
        ("https://www.sklep.pl/", "https://sklep.pl", False),
        ("sc-creator-profile:abc", "https://sklep.pl", False),
        ("", "https://sklep.pl", False),
    ],
)
def test_covers(site_url, origin, expected):
    assert covers(site_url, origin) is expected


def test_covers_any():
    assert covers_any("https://b.pl/", ["https://a.pl", "https://b.pl"])
    assert not covers_any("https://b.pl/", [])


@pytest.mark.parametrize(
    ("url", "origin"),
    [
        ("https://sklep.pl/buty?kolor=1#opinie", "https://sklep.pl"),
        ("https://sklep.pl/żółte-buty", "https://sklep.pl"),
        ("nie adres", ""),
    ],
)
def test_page_origin(url, origin):
    assert page_origin(url) == origin
