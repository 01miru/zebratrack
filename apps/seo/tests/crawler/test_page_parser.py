import pytest

from apps.seo.crawler import PageData, parse_page, robots_noindex

BASE = "https://x.test/kategoria/buty"


def test_reads_seo_fields():
    html = """<!doctype html><html lang="pl-PL"><head>
        <title> Buty  do &amp; biegania </title>
        <meta name="Description" content="Opis &quot;butów&quot;">
        <meta name="robots" content="index, follow">
        <link rel="canonical" href="/kategoria/buty/">
        <script>var words = "nie liczyć tych słów";</script>
        </head><body>
        <header><nav>Menu sklepu z wieloma słowami</nav></header>
        <h1>Buty <em>biegowe</em></h1>
        <main><p>Jeden dwa trzy</p><img src="a.jpg" alt="But"><img src="b.jpg"><img src="c.jpg" alt=" ">
        <img src="pixel.gif" width="1" height="1"><svg><title>ikona</title><text>svg tekst</text></svg></main>
        <h1>Drugi</h1>
        <footer>Stopka sklepu</footer></body></html>"""
    assert parse_page(html, BASE) == PageData(
        title="Buty do & biegania",
        meta_description='Opis "butów"',
        noindex=False,
        canonical="https://x.test/kategoria/buty/",
        lang="pl-PL",
        h1="Buty biegowe",
        h1_count=2,
        word_count=6,
        images_total=3,
        images_missing_alt=1,
    )


@pytest.mark.parametrize(
    "meta",
    ['<meta name="robots" content="noindex, follow">', '<meta name="googlebot" content="NONE">'],
)
def test_detects_noindex(meta):
    assert parse_page(f"<head>{meta}</head>", BASE).noindex is True


def test_empty_and_broken_html():
    assert parse_page("", BASE) == PageData()
    data = parse_page("<div><h1>Niezamknięty nagłówek<p>tekst", BASE)
    assert (data.h1_count, data.h1, data.word_count) == (1, "Niezamknięty nagłówek tekst", 3)


def test_self_closing_tags():
    data = parse_page('<head><link rel="canonical" href="https://x.test/a"/></head><img src="a.jpg" />', BASE)
    assert (data.canonical, data.images_total, data.images_missing_alt) == ("https://x.test/a", 1, 1)


@pytest.mark.parametrize(
    ("img", "missing"),
    [('<img src="a.jpg">', 1), ('<img src="a.jpg" alt="">', 0), ('<img src="a.jpg" alt>', 0), ('<img alt="But">', 0)],
)
def test_only_images_without_alt_attribute_are_missing_alt(img, missing):
    """Pusty alt oznacza obraz dekoracyjny, więc nie jest problemem."""
    assert parse_page(img, BASE).images_missing_alt == missing


def test_first_title_and_description_win():
    data = parse_page(
        '<title>Pierwszy</title><title>Drugi</title><meta name="description" content="A">'
        '<meta name="description" content="B">',
        BASE,
    )
    assert (data.title, data.meta_description) == ("Pierwszy", "A")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("noindex", True),
        ("NoIndex, nofollow", True),
        ("none", True),
        ("googlebot: noindex", True),
        ("index", False),
        ("", False),
    ],
)
def test_robots_noindex(value, expected):
    assert robots_noindex(value) is expected
