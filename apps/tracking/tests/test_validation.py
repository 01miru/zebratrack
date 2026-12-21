from decimal import Decimal

import pytest

from apps.tracking.validation import (
    InputError,
    classify_bot,
    classify_source,
    clean_url,
    integer,
    normalize_origin,
    number,
)

PAGE = "https://shop.example.test/p"


@pytest.mark.parametrize(
    ("referrer", "url", "expected"),
    [
        ("", PAGE, ("", "direct")),
        ("https://shop.example.test/a", PAGE, ("shop.example.test", "internal")),
        ("https://chatgpt.com/", PAGE, ("chatgpt.com", "ai")),
        ("https://chat.perplexity.ai/", PAGE, ("chat.perplexity.ai", "ai")),
        ("https://www.google.pl/", PAGE, ("www.google.pl", "referral")),
        ("https://www.google.pl/", PAGE + "?utm_source=x", ("www.google.pl", "campaign")),
        ("https://www.google.pl/", PAGE + "?gclid=1", ("www.google.pl", "ad_signal")),
        ("https://www.google.pl/", PAGE + "?srsltid=AfmBOo1", ("www.google.pl", "merchant")),
        ("", PAGE + "?srsltid=AfmBOo1", ("", "merchant")),
        ("https://www.google.pl/", PAGE + "?srsltid=AfmBOo1&utm_source=x", ("www.google.pl", "merchant")),
        ("https://www.google.pl/", PAGE + "?srsltid=AfmBOo1&gclid=1", ("www.google.pl", "ad_signal")),
    ],
)
def test_classify_source(referrer, url, expected):
    assert classify_source(referrer, url) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://EXAMPLE.test:443/", "https://example.test"),
        ("http://example.test:80", "http://example.test"),
        ("https://example.test:8443", "https://example.test:8443"),
        ("  https://example.test  ", "https://example.test"),
    ],
)
def test_normalize_origin(value, expected):
    assert normalize_origin(value) == expected


@pytest.mark.parametrize(
    "value",
    ["ftp://example.test", "https://example.test/path", "https://example.test/?q=1", "https://u:p@example.test", ""],
)
def test_normalize_origin_rejects(value):
    with pytest.raises(InputError):
        normalize_origin(value)


def test_clean_url_keeps_merchant_param():
    url, _ = clean_url("https://shop.example.test/p?srsltid=AfmBOo1&sid=secret")
    assert url == "https://shop.example.test/p?srsltid=AfmBOo1"


def test_clean_url_keeps_only_campaign_params():
    url, origin = clean_url("https://shop.example.test/a?utm_source=g&key=secret&gclid=1#frag")
    assert url == "https://shop.example.test/a?utm_source=g&gclid=1"
    assert origin == "https://shop.example.test"


@pytest.mark.parametrize(("value", "required"), [("", False)])
def test_clean_url_optional_empty(value, required):
    assert clean_url(value, required=required) == ("", "")


@pytest.mark.parametrize("value", ["javascript:alert(1)", "https://a b.test/", "https://x.test\\a"])
def test_clean_url_rejects(value):
    with pytest.raises(InputError):
        clean_url(value)


@pytest.mark.parametrize(("value", "expected"), [("10.5", Decimal("10.5000")), (2, Decimal("2.0000"))])
def test_number(value, expected):
    assert number(value, "f") == expected


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-1", True, "1e100", "abc"])
def test_number_rejects(value):
    with pytest.raises(InputError):
        number(value, "f")


@pytest.mark.parametrize("value", ["-1", "1.5", "", "1000001"])
def test_integer_rejects(value):
    with pytest.raises(InputError):
        integer(value, "f")


@pytest.mark.parametrize(
    ("user_agent", "expected"),
    [
        ("Mozilla/5.0 (compatible; GPTBot/1.2; +https://openai.com/gptbot)", ("GPTBot", "OpenAI", "training")),
        ("Mozilla/5.0 (compatible; OAI-SearchBot/1.0)", ("OAI-SearchBot", "OpenAI", "search")),
        ("Mozilla/5.0 (compatible; ChatGPT-User/1.0)", ("ChatGPT-User", "OpenAI", "user")),
        ("Mozilla/5.0 (compatible; ClaudeBot/1.0; +claudebot@anthropic.com)", ("ClaudeBot", "Anthropic", "training")),
        ("Claude-User/1.0", ("Claude-User", "Anthropic", "user")),
        ("Mozilla/5.0 (compatible; PerplexityBot/1.0)", ("PerplexityBot", "Perplexity", "search")),
        ("meta-externalagent/1.1", ("meta-externalagent", "Meta", "training")),
        ("cohere-training-data-crawler", ("cohere-training-data-crawler", "Cohere", "training")),
        ("CCBOT/2.0", ("CCBot", "Common Crawl", "training")),
    ],
)
def test_classify_bot(user_agent, expected):
    assert classify_bot(user_agent) == expected


@pytest.mark.parametrize("user_agent", ["Mozilla/5.0 (Windows NT 10.0) Chrome/120.0", "Googlebot/2.1", ""])
def test_classify_bot_rejects_unknown(user_agent):
    with pytest.raises(InputError):
        classify_bot(user_agent)
