import gzip

import pytest

from apps.seo.crawler import SitemapError, parse_sitemap, robots_sitemaps, same_site_url
from apps.seo.crawler import sitemap

NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
IMAGE_NS = 'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"'


def test_parses_urlset_without_extension_locs():
    xml = (
        f"<urlset {NS} {IMAGE_NS}>"
        "<url><loc> https://x.test/a </loc><image:image><image:loc>https://x.test/a.jpg</image:loc></image:image></url>"
        "<url><loc>https://x.test/b</loc></url><url><loc></loc></url>"
        "</urlset>"
    )
    assert parse_sitemap(xml.encode()) == (["https://x.test/a", "https://x.test/b"], [])


def test_parses_sitemap_index():
    xml = f"<sitemapindex {NS}><sitemap><loc>https://x.test/post-sitemap.xml</loc></sitemap></sitemapindex>"
    assert parse_sitemap(xml.encode()) == ([], ["https://x.test/post-sitemap.xml"])


def test_parses_gzipped_sitemap():
    xml = f"<urlset {NS}><url><loc>https://x.test/a</loc></url></urlset>"
    assert parse_sitemap(gzip.compress(xml.encode())) == (["https://x.test/a"], [])


@pytest.mark.parametrize(
    "body",
    [
        b"<html><body>404</body></html>",
        b"not xml",
        b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><urlset><url><loc>&a;</loc></url></urlset>',
        b"\x1f\x8b broken gzip",
    ],
)
def test_rejects_invalid_sitemaps(body):
    with pytest.raises(SitemapError):
        parse_sitemap(body)


def test_rejects_too_large_gzip(monkeypatch):
    monkeypatch.setattr(sitemap, "MAX_SITEMAP_BYTES", 10)
    with pytest.raises(SitemapError):
        parse_sitemap(gzip.compress(b"<urlset>" + b" " * 100 + b"</urlset>"))


def test_robots_sitemaps():
    text = "User-agent: *\nDisallow: /admin\nSitemap: https://x.test/sitemap_index.xml\nsitemap:https://x.test/b.xml\n"
    assert robots_sitemaps(text) == ["https://x.test/sitemap_index.xml", "https://x.test/b.xml"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://x.test/a#top", "https://x.test/a"),
        (" https://X.test/a?b=1 ", "https://X.test/a?b=1"),
        ("https://x.test:443/a", "https://x.test:443/a"),
        ("http://x.test/a", None),
        ("https://cdn.x.test/a", None),
        ("https://x.test.evil.test/a", None),
        ("/relative", None),
        ("https://x.test/a b", None),
        ("https://x.test/" + "a" * 2048, None),
    ],
)
def test_same_site_url(raw, expected):
    assert same_site_url(raw, "https://x.test") == expected
