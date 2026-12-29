"""Dopasowanie usług Search Console do witryn (Originów) projektu."""

from collections.abc import Iterable
from urllib.parse import urlsplit

from apps.tracking.validation import InputError, clean_url

DOMAIN_PREFIX = "sc-domain:"


def _ascii_host(host: str) -> str:
    """Zwraca host w postaci punycode, jak w zapisanych Originach."""
    try:
        return host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return ""


def page_origin(url: str) -> str:
    """Zwraca Origin strony albo pusty napis dla niepoprawnego adresu."""
    try:
        return clean_url(url)[1]
    except InputError:
        return ""


def covers(site_url: str, origin: str) -> bool:
    """Sprawdza, czy usługa zawiera dane witryny.

    Usługa typu „Domena” obejmuje domenę z subdomenami i oba protokoły, a usługa typu
    „Prefiks URL” tylko dokładnie ten sam protokół i host.
    """
    if site_url.startswith(DOMAIN_PREFIX):
        domain = _ascii_host(site_url.removeprefix(DOMAIN_PREFIX))
        host = urlsplit(origin).hostname or ""
        return bool(domain) and (host == domain or host.endswith(f".{domain}"))
    return page_origin(site_url) == origin


def covers_any(site_url: str, origins: Iterable[str]) -> bool:
    """Sprawdza, czy usługa zawiera dane przynajmniej jednej z witryn."""
    return any(covers(site_url, origin) for origin in origins)
