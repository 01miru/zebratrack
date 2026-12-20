from apps.analytics.channels import Channel
from apps.analytics.services import TrafficSourcesService


def test_groups_sources(sessions, entry):
    data = sessions(
        entry("a", channel=Channel.ORGANIC, host="www.google.pl"),
        entry("b", channel=Channel.ORGANIC, host="www.google.com"),
        entry("c", channel=Channel.ORGANIC, host="www.bing.com"),
        entry("d", channel=Channel.AI, host="chatgpt.com"),
        entry("e", channel=Channel.SOCIAL, host="m.facebook.com"),
        entry("f", channel=Channel.REFERRAL, host="blog.example.org"),
        entry("g"),
    )
    sources = TrafficSourcesService.call(data)
    assert sources.channels[0] == (Channel.ORGANIC, 3)
    assert sources.search_engines == [("Google", 2), ("Bing", 1)]
    assert sources.ai_assistants == [("chatgpt.com", 1)]
    assert {host for host, _, _ in sources.referrers} == {"m.facebook.com", "blog.example.org"}


def test_referrer_limit(sessions, entry):
    data = sessions(*(entry(str(i), channel=Channel.REFERRAL, host=f"site{i}.pl") for i in range(5)))
    assert len(TrafficSourcesService.call(data, limit=2).referrers) == 2
