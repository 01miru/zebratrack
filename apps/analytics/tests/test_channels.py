import pytest

from apps.analytics.channels import Channel, channel_of, is_social, search_engine_name


@pytest.mark.parametrize(
    ("host", "name"),
    [
        ("www.google.pl", "Google"),
        ("google.com", "Google"),
        ("www.google.co.uk", "Google"),
        ("www.google.com.br", "Google"),
        ("www.bing.com", "Bing"),
        ("duckduckgo.com", "DuckDuckGo"),
        ("search.brave.com", "Brave Search"),
        ("WWW.GOOGLE.PL", "Google"),
        ("search.yahoo.com", "Yahoo"),
        ("uk.search.yahoo.com", "Yahoo"),
        ("yandex.ru", "Yandex"),
        ("mail.google.com", ""),
        ("docs.google.com", ""),
        ("mail.yahoo.com", ""),
        ("email.seznam.cz", ""),
        ("notgoogle.com", ""),
        ("google.example.com", ""),
        ("", ""),
    ],
)
def test_search_engine_name(host, name):
    assert search_engine_name(host) == name


@pytest.mark.parametrize(
    ("host", "expected"),
    [("m.facebook.com", True), ("t.co", True), ("facebook.com.evil.pl", False), ("notx.com", False)],
)
def test_is_social(host, expected):
    assert is_social(host) is expected


@pytest.mark.parametrize(
    ("kind", "host", "channel"),
    [
        ("referral", "www.google.pl", Channel.ORGANIC),
        ("referral", "mail.google.com", Channel.REFERRAL),
        ("referral", "m.facebook.com", Channel.SOCIAL),
        ("referral", "blog.example.org", Channel.REFERRAL),
        ("ai", "gemini.google.com", Channel.AI),
        ("campaign", "www.google.pl", Channel.CAMPAIGN),
        ("ad_signal", "www.google.pl", Channel.CAMPAIGN),
        ("merchant", "www.google.pl", Channel.MERCHANT),
        ("merchant", "", Channel.MERCHANT),
        ("direct", "", Channel.DIRECT),
        ("internal", "sklep.pl", Channel.INTERNAL),
        ("dziwne", "", Channel.UNKNOWN),
    ],
)
def test_channel_of(kind, host, channel):
    assert channel_of(kind, host) == channel
