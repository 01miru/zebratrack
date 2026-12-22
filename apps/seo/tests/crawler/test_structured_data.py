import json

import pytest

from apps.seo.crawler import StructuredData, parse_structured_data

OFFERS_FIELD = "offers/review/aggregateRating"


def script(data):
    text = data if isinstance(data, str) else json.dumps(data)
    return f'<script type="application/ld+json">{text}</script>'


def test_page_without_structured_data():
    assert parse_structured_data("<html><body><p>Tekst</p></body></html>") == StructuredData()


@pytest.mark.parametrize("html", ["", "  ", "<!-- komentarz -->"])
def test_empty_document(html):
    assert parse_structured_data(html) == StructuredData()


def test_jsonld_types_are_unique_nested_and_without_schema_prefix():
    data = {
        "@context": {"@vocab": "https://schema.org/", "url": {"@type": "@id"}},
        "@graph": [
            {"@type": "https://schema.org/WebPage", "breadcrumb": {"@type": "schema:BreadcrumbList"}},
            {"@type": ["Article", "http://schema.org/NewsArticle", 5, None]},
            {"@type": "WebPage"},
        ],
    }
    assert parse_structured_data(script(data)).jsonld_types == ["WebPage", "BreadcrumbList", "Article", "NewsArticle"]


def test_invalid_block_does_not_hide_valid_ones():
    data = parse_structured_data(script('{"@type": }') + script({"@type": "Article"}) + script("{") + script("  "))
    assert (data.jsonld_types, data.jsonld_invalid) == (["Article"], 2)
    assert data.jsonld_error.startswith("Expecting value")


@pytest.mark.parametrize(
    "text",
    [
        '{"@type": "Product", "name": "a",}',
        '{"@type": "Product"} // komentarz',
        '/* komentarz */ {"@type": "Product"}',
        '{"@type": "Product", "name": "a\nb"}',
        '{"@type": "Product", "price": NaN}',
    ],
)
def test_syntax_is_checked_strictly(text):
    data = parse_structured_data(script(text))
    assert (data.jsonld_types, data.jsonld_invalid) == ([], 1)
    assert data.jsonld_error


@pytest.mark.parametrize(
    "mime", ["application/ld+json; charset=utf-8", "application/LD+JSON", " application/ld+json ;charset=utf-8"]
)
def test_script_type_variants(mime):
    html = f'<script type="{mime}">{{"@type": "Article"}}</script><script>var a = {{</script>'
    data = parse_structured_data(html)
    assert (data.jsonld_types, data.jsonld_invalid) == (["Article"], 0)


def test_deeply_nested_jsonld():
    text = '{"a":' * 2000 + '{"@type": "Article"}' + "}" * 2000
    data = parse_structured_data(script(text))
    assert (data.jsonld_types, data.jsonld_invalid) == (["Article"], 0)


def test_unreadable_microdata_keeps_jsonld():
    html = script({"@type": "Article"}) + '<div itemscope itemprop="a" itemtype="https://schema.org/Thing">' * 500
    data = parse_structured_data(html)
    assert (data.jsonld_types, data.microdata_types, data.structured_incomplete) == (["Article"], [], True)


@pytest.mark.parametrize("cut", ['{"@type": "Product", "name": "a', '{"@type": "Product"}</scr'])
def test_block_cut_by_size_limit_is_not_an_error(cut):
    html = "<html><body>" + script("{") + f'<p>a</p><script type="application/ld+json">{cut}'
    data = parse_structured_data(html, truncated=True)
    assert (data.jsonld_invalid, data.structured_incomplete) == (1, True)  # tylko pierwszy, cały blok
    data = parse_structured_data(html)
    assert (data.jsonld_invalid, data.structured_incomplete) == (2, False)


def test_microdata_types_include_nested_items():
    html = """<div itemscope itemtype="https://schema.org/Product">
        <span itemprop="name">But</span><span itemprop="type">Offer?</span><a itemprop="url" href="http://[zły">x</a>
        <div itemprop="offers" itemscope itemtype="https://schema.org/Offer"><b itemprop="price">1</b></div>
        <div itemprop="offers" itemscope itemtype="https://schema.org/AggregateOffer"><b itemprop="price">1</b></div>
        </div><div itemscope><p>bez typu</p></div>"""
    data = parse_structured_data(html)
    assert data.microdata_types == ["Product", "Offer", "AggregateOffer"]
    assert (data.jsonld_types, data.product_missing) == ([], [])


def test_document_with_xml_declaration():
    html = '<?xml version="1.0" encoding="iso-8859-2"?><html><head>' + script('{"@type": "Żółty"}') + "</head></html>"
    assert parse_structured_data(html).jsonld_types == ["Żółty"]


def test_types_are_safe_to_save():
    data = parse_structured_data(script([{"@type": "A\x00B"}, {"@type": "C\ud800"}, {"@type": "x" * 500}, "tekst"]))
    assert data.jsonld_types == ["AB", "C", "x" * 100]


def test_number_of_types_is_limited():
    assert len(parse_structured_data(script([{"@type": f"T{i}"} for i in range(100)])).jsonld_types) == 30


@pytest.mark.parametrize(
    ("data", "missing"),
    [
        ({"@type": "Product", "name": "But", "offers": {"@type": "Offer"}}, []),
        ({"@type": "Product", "name": "But", "aggregateRating": {"ratingValue": 5}}, []),
        ({"@type": "Product", "name": "But"}, [OFFERS_FIELD]),
        ({"@type": "Product", "name": "", "review": [{}]}, ["name"]),
        ({"@graph": [{"@type": ["Product", "Thing"]}]}, ["name", OFFERS_FIELD]),
        ({"@graph": {"@type": "Product", "name": "But"}}, [OFFERS_FIELD]),
        ({"@type": "Review", "itemReviewed": {"@type": "Product"}}, []),
        ({"@type": "Article"}, []),
        ([{"@type": "Product", "@id": "#p", "name": "But"}, {"@type": "Product", "@id": "#p", "offers": {"a": 1}}], []),
        (
            [{"@type": "Product", "@id": "#p", "name": "But"}, {"@type": "Product", "@id": "#q", "offers": {"a": 1}}],
            ["name", OFFERS_FIELD],
        ),
        ([{"@type": "Product", "name": "But"}, {"@type": "Product", "offers": {"a": 1}}], ["name", OFFERS_FIELD]),
    ],
)
def test_missing_product_fields(data, missing):
    assert parse_structured_data(script(data)).product_missing == missing
