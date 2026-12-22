import pytest

from apps.seo.models import SeoIssue, SeoPage
from apps.seo.rules import PAGE_RULES, SITE_RULES
from apps.seo.rules.duplicates import MetaDuplicate, TitleDuplicate
from apps.seo.rules.page import (
    CanonicalOther,
    FetchError,
    H1Missing,
    H1Multiple,
    HttpError,
    ImagesMissingAlt,
    JsonLdInvalid,
    MetaMissing,
    MetaTooLong,
    MetaTooShort,
    Noindex,
    ProductIncomplete,
    Redirect,
    StructuredDataMissing,
    ThinContent,
    TitleMissing,
    TitleTooLong,
    TitleTooShort,
    UrlTooLong,
)

Rule = SeoIssue.Rule
URL = "https://sklep.example.test/buty"


def page(**fields):
    """Niezapisana, pobrana strona HTML bez problemów, nadpisywalna argumentami."""
    defaults = {
        "url": URL,
        "status_code": 200,
        "is_html": True,
        "title": "x" * 45,
        "meta_description": "y" * 120,
        "h1_count": 1,
        "word_count": 800,
        "jsonld_types": ["WebPage"],
    }
    return SeoPage(**{**defaults, **fields})


def test_clean_page_has_no_findings():
    assert [rule.check(page()) for rule in PAGE_RULES] == [None] * len(PAGE_RULES)


def test_every_rule_code_has_exactly_one_rule():
    codes = [rule.rule for rule in (*PAGE_RULES, *SITE_RULES)]
    assert sorted(codes) == sorted(Rule.values)


@pytest.mark.parametrize(
    ("rule", "fields", "details"),
    [
        (
            FetchError(),
            {"status_code": 0, "fetch_error": "Przekroczony czas odpowiedzi."},
            {"error": "Przekroczony czas odpowiedzi."},
        ),
        (HttpError(), {"status_code": 404}, {"status": 404}),
        (HttpError(), {"status_code": 503}, {"status": 503}),
        (Redirect(), {"status_code": 301, "redirect_to": URL + "/"}, {"status": 301, "location": URL + "/"}),
        (Noindex(), {"noindex": True}, {}),
        (TitleMissing(), {"title": "  "}, {}),
        (TitleTooLong(), {"title": "t" * 61}, {"length": 61, "max": 60}),
        (TitleTooShort(), {"title": "t" * 29}, {"length": 29, "min": 30}),
        (MetaMissing(), {"meta_description": ""}, {}),
        (MetaTooLong(), {"meta_description": "m" * 161}, {"length": 161, "max": 160}),
        (MetaTooShort(), {"meta_description": "m" * 69}, {"length": 69, "min": 70}),
        (H1Missing(), {"h1_count": 0}, {}),
        (H1Multiple(), {"h1_count": 3}, {"h1": 3}),
        (CanonicalOther(), {"canonical": URL + "-inne"}, {"canonical": URL + "-inne"}),
        (ImagesMissingAlt(), {"images_total": 5, "images_missing_alt": 2}, {"missing": 2, "total": 5}),
        (ThinContent(), {"word_count": 149}, {"words": 149, "min": 150}),
        (UrlTooLong(), {"url": "https://sklep.example.test/" + "a" * 115}, {"length": 116, "max": 115}),
        (StructuredDataMissing(), {"jsonld_types": []}, {}),
        (
            JsonLdInvalid(),
            {"jsonld_invalid": 2, "jsonld_error": "Expecting value"},
            {"invalid": 2, "error": "Expecting value"},
        ),
        (ProductIncomplete(), {"product_missing": ["name", "offers"]}, {"fields": "name, offers"}),
    ],
)
def test_rule_finds_problem(rule, fields, details):
    finding = rule.check(page(**fields))
    assert finding is not None
    assert (finding.rule, finding.severity, finding.details) == (rule.rule, rule.severity, details)


@pytest.mark.parametrize(
    ("rule", "fields"),
    [
        (HttpError(), {"status_code": 399}),
        (Redirect(), {"status_code": 200}),
        (TitleTooLong(), {"title": "t" * 60}),
        (TitleTooShort(), {"title": "t" * 30}),
        (TitleTooShort(), {"title": ""}),
        (MetaTooLong(), {"meta_description": "m" * 160}),
        (MetaTooShort(), {"meta_description": "m" * 70}),
        (MetaTooShort(), {"meta_description": ""}),
        (H1Multiple(), {"h1_count": 1}),
        (CanonicalOther(), {"canonical": URL + "/"}),
        (CanonicalOther(), {"canonical": ""}),
        (ThinContent(), {"word_count": 150}),
        (UrlTooLong(), {"url": "https://sklep.example.test/" + "a" * 114}),
        (StructuredDataMissing(), {"jsonld_types": [], "microdata_types": ["Product"]}),
        (StructuredDataMissing(), {"jsonld_types": [], "jsonld_invalid": 1}),
    ],
)
def test_rule_accepts_boundary_values(rule, fields):
    assert rule.check(page(**fields)) is None


@pytest.mark.parametrize(
    "fields",
    [{"status_code": 404, "title": ""}, {"status_code": 301, "title": ""}, {"is_html": False, "title": ""}],
)
def test_content_rules_skip_pages_without_html_content(fields):
    assert TitleMissing().check(page(**fields)) is None
    assert H1Missing().check(page(h1_count=0, **fields)) is None


def test_status_rules_skip_content_requirement():
    assert HttpError().check(page(status_code=404, is_html=False)) is not None
    assert FetchError().check(page(status_code=0, is_html=False)) is not None


def test_length_counts_stripped_value():
    assert TitleTooLong().check(page(title=" " + "t" * 60 + " ")) is None


def test_duplicates_grouped_by_language_ignoring_case_and_spaces():
    rows = [
        (1, "pl", "Buty  do biegania"),
        (2, "pl", "buty do biegania "),
        (3, "en", "Buty do biegania"),
        (4, "pl", "Inny tytuł"),
        (5, "pl", ""),
        (6, "pl", ""),
    ]
    findings = TitleDuplicate().check_all(rows)
    assert set(findings) == {1, 2}
    assert findings[1].details == {"count": 2}
    assert findings[1].rule == Rule.TITLE_DUPLICATE


def test_meta_duplicate_rule_uses_meta_field():
    assert MetaDuplicate().field_name == "meta_description"
    assert MetaDuplicate().severity == SeoIssue.Severity.MEDIUM
