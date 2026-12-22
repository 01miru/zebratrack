import pytest
from django.urls import reverse

from apps.seo.helpers import describe_details, file_lock, issues_url


@pytest.mark.parametrize(
    ("details", "text"),
    [
        ({}, ""),
        ({"length": 74, "max": 60}, "74 zn., maks. 60"),
        ({"missing": 2, "total": 5}, "bez alt: 2, obrazów: 5"),
        ({"status": 301, "location": "https://x.test/a"}, "HTTP 301, → https://x.test/a"),
        ({"invalid": 1, "error": "Expecting value"}, "błędne bloki: 1, Expecting value"),
        ({"fields": "name"}, "brakuje: name"),
        ({"unknown": 1}, "unknown: 1"),
    ],
)
def test_describe_details(details, text):
    assert describe_details(details) == text


def test_issues_url_filters_project_and_rule():
    base = reverse("admin:seo_seoissue_changelist")
    assert issues_url(3) == f"{base}?page__project__id__exact=3"
    assert issues_url(3, "noindex") == f"{base}?page__project__id__exact=3&rule__exact=noindex"


def test_file_lock_is_exclusive_and_released(tmp_path):
    path = str(tmp_path / "crawl.lock")
    with file_lock(path) as first:
        assert first is True
        with file_lock(path) as second:
            assert second is False
    with file_lock(path) as again:
        assert again is True
