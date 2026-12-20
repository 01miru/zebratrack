from apps.analytics.channels import Channel
from apps.analytics.services import LandingPagesService


def test_aggregates_entries_per_path(sessions, entry):
    data = sessions(
        entry("a", "/oferta", channel=Channel.ORGANIC, pageviews=3, title=""),
        entry("b", "/oferta", title="Oferta"),
        entry("c", "/"),
    )
    pages = LandingPagesService.call(data, {"a"})
    top = pages[0]
    assert (top.path, top.title, top.entries, top.organic_entries) == ("/oferta", "Oferta", 2, 1)
    assert (top.bounces, top.pageviews, top.conversions) == (1, 4, 1)
    assert top.bounce_rate == 0.5
    assert top.pages_per_session == 2
    assert [page.path for page in pages] == ["/oferta", "/"]


def test_limit(sessions, entry):
    data = sessions(*(entry(str(i), f"/p{i}") for i in range(5)))
    assert len(LandingPagesService.call(data, set(), limit=3)) == 3
