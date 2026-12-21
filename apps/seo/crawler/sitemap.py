"""Odczyt map witryny (sitemap.xml, indeks map, wersje .gz) i wpisów Sitemap z robots.txt."""

import gzip
import io
from urllib.parse import urlsplit
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

# Limit rozmiaru jednej mapy po rozpakowaniu (protokół sitemaps dopuszcza 50 MB).
MAX_SITEMAP_BYTES = 50 * 1024 * 1024
MAX_URL_LENGTH = 2048
DEFAULT_SITEMAPS = ("/sitemap.xml", "/sitemap_index.xml", "/wp-sitemap.xml")


class SitemapError(Exception):
    """Treść nie jest poprawną mapą witryny."""


def local_name(element: Element) -> str:
    """Nazwa znacznika bez przestrzeni nazw XML."""
    return element.tag.rsplit("}", 1)[-1]


def gunzip(body: bytes) -> bytes:
    """Rozpakowuje mapę .gz z limitem rozmiaru (ochrona przed „bombą” gzip)."""
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(body)) as archive:
            data = archive.read(MAX_SITEMAP_BYTES + 1)
    except (OSError, EOFError) as exc:
        raise SitemapError("Uszkodzone archiwum mapy witryny.") from exc
    if len(data) > MAX_SITEMAP_BYTES:
        raise SitemapError("Mapa witryny jest za duża.")
    return data


def parse_sitemap(body: bytes) -> tuple[list[str], list[str]]:
    """Zwraca (adresy stron, adresy map podrzędnych) z mapy witryny albo indeksu map.

    Bierze tylko `<loc>` bezpośrednio w `<url>`/`<sitemap>`, więc pomija rozszerzenia (np. `image:loc`).
    """
    if body[:2] == b"\x1f\x8b":
        body = gunzip(body)
    try:
        root = fromstring(body)
    except (ParseError, DefusedXmlException) as exc:
        raise SitemapError("Nieprawidłowy XML mapy witryny.") from exc
    kind = local_name(root)
    if kind not in ("urlset", "sitemapindex"):
        raise SitemapError("To nie jest mapa witryny.")
    locs = [
        child.text.strip()
        for entry in root
        for child in entry
        if local_name(child) == "loc" and child.text and child.text.strip()
    ]
    return (locs, []) if kind == "urlset" else ([], locs)


def robots_sitemaps(text: str) -> list[str]:
    """Adresy map z wierszy `Sitemap:` w robots.txt."""
    result = []
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key.strip().lower() == "sitemap" and value.strip():
            result.append(value.strip())
    return result


def same_site_url(raw: str, origin: str) -> str | None:
    """Zwraca adres bez fragmentu, jeśli należy do witryny `origin` (protokół i host), w przeciwnym razie None."""
    url = raw.strip().split("#", 1)[0]
    if not url or len(url) > MAX_URL_LENGTH or any(ord(c) < 33 for c in url):
        return None
    try:
        parts = urlsplit(url)
        host = f"{parts.scheme.lower()}://{(parts.hostname or '').lower()}"
        if parts.port and parts.port not in (80, 443):
            host += f":{parts.port}"
    except ValueError:
        return None
    return url if host == origin and parts.scheme.lower() in ("http", "https") else None
