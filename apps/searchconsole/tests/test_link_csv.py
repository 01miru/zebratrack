from datetime import date

import pytest

from apps.searchconsole.link_csv import LinkCsvError, ParsedLink, parse_links


@pytest.mark.parametrize(
    ("kind", "text", "expected"),
    [
        ("sites", "Site,Linking pages,Target pages\nblog.pl,120,3\n", ParsedLink("blog.pl", 120, 3)),
        ("sites", "Witryna;Strony linkujące\r\nblog.pl;1 200\r\n", ParsedLink("blog.pl", 1200)),
        ("sites", 'blog.pl,"1,200",3', ParsedLink("blog.pl", 1200, 3)),
        ("pages", "\ufeffStrona,Linki,Witryny\nhttps://a.pl/x,~,2\n", ParsedLink("https://a.pl/x", 0, 2)),
        ("internal", "Strona\tLinki\nhttps://a.pl/x\t7\n", ParsedLink("https://a.pl/x", 7)),
        (
            "latest",
            "Strona,Data\nhttps://b.pl/y,2026-12-01\n",
            ParsedLink("https://b.pl/y", crawled_on=date(2026, 12, 1)),
        ),
        ("sample", "Strona\nhttps://b.pl/y\n\n", ParsedLink("https://b.pl/y")),
    ],
)
def test_parses_report(kind, text, expected):
    assert parse_links(text.encode(), kind) == ([expected], 0)


def test_counts_skipped_rows():
    text = "Site,Links,Pages\nblog.pl,1,1\nandroid-app://com.app/,1,1\ninny.pl,2,2\n"
    links, skipped = parse_links(text.encode(), "sites")
    assert [link.value for link in links] == ["blog.pl", "inny.pl"]
    assert skipped == 1


@pytest.mark.parametrize(
    ("kind", "content", "message"),
    [
        ("sites", b"", "nie zawiera danych"),
        ("sites", b"Site,Links\n", "nie zawiera danych"),
        ("sites", b"Page,Links\nhttps://a.pl/,3\n", "nie zawiera danych"),
        ("pages", b"Page,Internal links\nhttps://a.pl/,3\n", "nie zawiera danych"),
        ("latest", b"Link\njavascript:alert(1)\n", "nie zawiera danych"),
        ("sites", b"PK\x03\x04", "rozpakuj"),
        ("sites", "żółw".encode("cp1250"), "UTF-8"),
        ("sites", b'a.pl,"' + b"x" * 200_000, "uszkodzony"),
    ],
)
def test_rejects_wrong_file(kind, content, message):
    with pytest.raises(LinkCsvError, match=message):
        parse_links(content, kind)
