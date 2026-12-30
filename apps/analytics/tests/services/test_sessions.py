import pytest

from apps.analytics.channels import Channel
from apps.analytics.services import SessionEntriesService
from apps.analytics.services.sessions import page_path
from apps.tracking.models import PageView

pytestmark = pytest.mark.django_db


def test_first_pageview_is_entry(project, period, make_pageview):
    make_pageview("s1", "/oferta?utm_source=x", kind="referral", host="www.google.pl", title="Oferta")
    make_pageview("s1", "/kontakt", kind="internal", host="sklep.example.pl", minutes=5)
    entry = SessionEntriesService.call(project, period)["s1"]
    assert (entry.path, entry.title, entry.channel, entry.host) == (
        "/oferta",
        "Oferta",
        Channel.ORGANIC,
        "www.google.pl",
    )
    assert entry.pageviews == 2
    assert not entry.bounced


def test_skips_other_projects_periods_and_leave_events(project, other_project, period, make_pageview):
    make_pageview("in", "/")
    make_pageview("old", "/", days_ago=30)
    make_pageview("other", "/", project=other_project)
    make_pageview("in", "/", minutes=1, event=PageView.Event.LEAVE)
    sessions = SessionEntriesService.call(project, period)
    assert list(sessions) == ["in"]
    assert sessions["in"].bounced


def test_entry_is_chronologically_first_regardless_of_insert_order(project, period, make_pageview):
    make_pageview("s1", "/kontakt", kind="internal", minutes=5)
    make_pageview("s1", "/oferta", kind="referral", host="www.bing.com")
    entry = SessionEntriesService.call(project, period)["s1"]
    assert (entry.path, entry.channel, entry.pageviews) == ("/oferta", Channel.ORGANIC, 2)


def test_session_started_before_period_is_excluded(project, period, make_pageview):
    # Okres zaczyna się 14.12 o północy: wejście o 23:50 dzień wcześniej, klik o 00:05.
    make_pageview("cross", "/oferta", days_ago=7, minutes=11 * 60 + 50, kind="referral", host="www.google.pl")
    make_pageview("cross", "/koszyk", days_ago=6, minutes=-12 * 60 + 5, kind="internal")
    assert SessionEntriesService.call(project, period) == {}


def test_session_counts_pageviews_after_period_end(project, period, make_pageview):
    make_pageview("cross", "/oferta", days_ago=7, minutes=11 * 60 + 50, kind="referral", host="www.google.pl")
    make_pageview("cross", "/koszyk", days_ago=6, minutes=-12 * 60 + 5, kind="internal")
    entry = SessionEntriesService.call(project, period.previous())["cross"]
    assert (entry.path, entry.channel, entry.pageviews) == ("/oferta", Channel.ORGANIC, 2)
    assert not entry.bounced


def test_earlier_sessions_are_excluded_across_batches(project, period, make_pageview, monkeypatch):
    monkeypatch.setattr(SessionEntriesService, "batch_size", 1)
    for session_id in ("old1", "old2"):
        make_pageview(session_id, "/", days_ago=30)
        make_pageview(session_id, "/koszyk")
    make_pageview("new", "/")
    assert list(SessionEntriesService.call(project, period)) == ["new"]


@pytest.mark.parametrize(
    ("url", "path"),
    [("https://a.pl/x?utm_source=y", "/x"), ("https://a.pl", "/"), ("https://a.pl/", "/")],
)
def test_page_path(url, path):
    assert page_path(url) == path
