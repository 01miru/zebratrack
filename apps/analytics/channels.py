"""Klasyfikacja kanałów ruchu na potrzeby raportów.

Kolektor zapisuje `source_kind` (direct, referral, internal, ai, campaign, ad_signal, merchant). Raport
rozbija `referral` na wyszukiwarki, media społecznościowe i pozostałe odesłania na podstawie hosta;
`merchant` to bezpłatne wpisy produktów z Google Merchant Center (parametr `srsltid`).
"""

import re

from django.db import models


class Channel(models.TextChoices):
    """Kanał ruchu w raportach."""

    ORGANIC = "organic", "Wyszukiwarki"
    AI = "ai", "Asystenci AI"
    SOCIAL = "social", "Social media"
    REFERRAL = "referral", "Odesłania"
    MERCHANT = "merchant", "Bezpłatne wpisy Google"
    CAMPAIGN = "campaign", "Kampanie i reklamy"
    DIRECT = "direct", "Bezpośrednie"
    INTERNAL = "internal", "Wewnętrzne"
    UNKNOWN = "unknown", "Nieznany"


# Etykieta wyszukiwarki → wzorzec hosta (dopasowanie do pełnej nazwy hosta). Wzorce obejmują tylko hosty
# wyszukiwania, a nie całe portale: mail.google.com, docs.google.com czy mail.yahoo.com to odesłania.
SEARCH_ENGINES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Google", re.compile(r"^(?:www\.)?google\.[a-z]{2,3}(?:\.[a-z]{2})?$")),
    ("Bing", re.compile(r"^(?:www\.|cn\.)?bing\.com$")),
    ("DuckDuckGo", re.compile(r"^(?:www\.|html\.|lite\.)?duckduckgo\.com$")),
    ("Yahoo", re.compile(r"^(?:[a-z]{2}\.)?search\.yahoo\.[a-z]{2,3}(?:\.[a-z]{2})?$")),
    ("Yandex", re.compile(r"^(?:www\.)?(?:yandex\.[a-z]{2,3}|ya\.ru)$")),
    ("Ecosia", re.compile(r"^(?:www\.)?ecosia\.org$")),
    ("Seznam", re.compile(r"^(?:www\.|search\.)?seznam\.cz$")),
    ("Qwant", re.compile(r"^(?:www\.)?qwant\.com$")),
    ("Brave Search", re.compile(r"^search\.brave\.com$")),
    ("Startpage", re.compile(r"^(?:www\.)?startpage\.com$")),
    ("Baidu", re.compile(r"^(?:www\.|m\.)?baidu\.com$")),
)

SOCIAL_DOMAINS = (
    "facebook.com",
    "fb.com",
    "instagram.com",
    "linkedin.com",
    "lnkd.in",
    "t.co",
    "x.com",
    "twitter.com",
    "youtube.com",
    "pinterest.com",
    "tiktok.com",
    "reddit.com",
    "threads.net",
    "wykop.pl",
)

DIRECT_KINDS = {
    "ai": Channel.AI,
    "campaign": Channel.CAMPAIGN,
    "ad_signal": Channel.CAMPAIGN,
    "merchant": Channel.MERCHANT,
    "direct": Channel.DIRECT,
    "internal": Channel.INTERNAL,
}


def search_engine_name(host: str) -> str:
    """Zwraca nazwę wyszukiwarki dla hosta lub pusty napis."""
    host = host.lower()
    for name, pattern in SEARCH_ENGINES:
        if pattern.match(host):
            return name
    return ""


def is_social(host: str) -> bool:
    """Sprawdza, czy host należy do serwisu społecznościowego."""
    host = host.lower()
    return any(host == domain or host.endswith("." + domain) for domain in SOCIAL_DOMAINS)


def channel_of(source_kind: str, host: str) -> Channel:
    """Wyznacza kanał ruchu na podstawie `source_kind` i hosta odsyłającego."""
    if source_kind in DIRECT_KINDS:
        return DIRECT_KINDS[source_kind]
    if source_kind != "referral":
        return Channel.UNKNOWN
    if search_engine_name(host):
        return Channel.ORGANIC
    if is_social(host):
        return Channel.SOCIAL
    return Channel.REFERRAL
