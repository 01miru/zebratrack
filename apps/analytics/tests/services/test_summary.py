import pytest

from apps.analytics.channels import Channel
from apps.analytics.services import ConversionsReport, TrafficSummary, TrafficSummaryService

pytestmark = pytest.mark.django_db


def test_kpis(project, period, sessions, entry, make_pageview):
    for session in ("s1", "s2"):
        make_pageview(session)  # odwiedzający liczeni z bazy
    data = sessions(
        entry("s1", channel=Channel.ORGANIC, pageviews=3),
        entry("s2", channel=Channel.AI),
        entry("s3"),
    )
    conversions = ConversionsReport(goals=2, converting_sessions={"s1"})

    summary = TrafficSummaryService.call(project, period, data, conversions)

    assert (summary.sessions, summary.pageviews, summary.visitors) == (3, 5, 2)
    assert (summary.organic_sessions, summary.ai_sessions, summary.bounced_sessions) == (1, 1, 2)
    assert (summary.conversions, summary.converting_sessions) == (2, 1)
    assert summary.organic_share == pytest.approx(1 / 3)
    assert summary.bounce_rate == pytest.approx(2 / 3)
    assert summary.pages_per_session == pytest.approx(5 / 3)
    assert summary.conversion_rate == pytest.approx(1 / 3)


def test_rates_are_none_without_sessions():
    summary = TrafficSummary(0, 0, 0, 0, 0, 0, 0, 0)
    assert summary.bounce_rate is None
    assert summary.organic_share is None
    assert summary.conversion_rate is None
