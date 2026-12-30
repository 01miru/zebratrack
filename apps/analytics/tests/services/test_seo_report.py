from decimal import Decimal

import pytest

from apps.analytics.channels import Channel
from apps.analytics.services import SeoReportService
from apps.tracking.models import Conversion

from ..conftest import NOW

pytestmark = pytest.mark.django_db


def test_assembles_all_sections(project, make_pageview, make_conversion):
    make_pageview("s1", "/oferta", kind="referral", host="www.google.pl")
    make_conversion("s1", Conversion.Kind.PURCHASE, amount=Decimal(10))
    report = SeoReportService.call(project=project, days=7, now=NOW)
    assert report.period.days == 7
    assert report.summary.organic_sessions == 1
    assert report.landing_pages[0].conversions == 1
    assert report.sources.search_engines == [("Google", 1)]
    assert report.conversions.by_channel[Channel.ORGANIC].purchases == 1
    assert report.titles.pages == 1
    assert sum(report.trend.series[Channel.ORGANIC]) == 1


def test_previous_period_summary(project, make_pageview):
    make_pageview("now", days_ago=1)
    make_pageview("before1", days_ago=8)
    make_pageview("before2", days_ago=9)
    make_pageview("too_old", days_ago=15)
    report = SeoReportService.call(project=project, days=7, now=NOW)
    assert (report.summary.sessions, report.previous_summary.sessions) == (1, 2)


def test_session_crossing_periods_counted_once(project, make_pageview):
    make_pageview("cross", "/oferta", days_ago=7, minutes=11 * 60 + 50)
    make_pageview("cross", "/koszyk", days_ago=6, minutes=-12 * 60 + 5, kind="internal")
    report = SeoReportService.call(project=project, days=7, now=NOW)
    assert (report.summary.sessions, report.previous_summary.sessions) == (0, 1)
    assert report.previous_summary.bounced_sessions == 0


def test_query_count_does_not_grow_with_pageviews(project, make_pageview, django_assert_max_num_queries):
    for index in range(20):
        make_pageview(f"s{index % 4}", f"/p{index}", minutes=index)
    # 8 stałych zapytań + po jednym o wcześniejsze sesje na każdy z dwóch okresów (na 5000 sesji).
    with django_assert_max_num_queries(10):
        SeoReportService.call(project=project, days=7, now=NOW)


def test_empty_project(project):
    report = SeoReportService.call(project=project, days=28, now=NOW)
    assert report.summary.sessions == 0
    assert report.landing_pages == []
    assert report.trend.series == {}
