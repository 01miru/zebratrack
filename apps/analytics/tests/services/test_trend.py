from datetime import date

from apps.analytics.channels import Channel
from apps.analytics.services import TrafficTrendService


def test_daily_series_per_channel(period, sessions, entry):
    data = sessions(
        entry("a", channel=Channel.ORGANIC, day=date(2026, 12, 20)),
        entry("b", channel=Channel.ORGANIC, day=date(2026, 12, 20)),
        entry("c", channel=Channel.DIRECT, day=date(2026, 12, 14)),
    )
    trend = TrafficTrendService.call(period, data)
    assert trend.days[0] == date(2026, 12, 14)
    assert trend.series[Channel.ORGANIC] == [0, 0, 0, 0, 0, 0, 2]
    assert trend.series[Channel.DIRECT] == [1, 0, 0, 0, 0, 0, 0]
    assert list(trend.series) == [Channel.ORGANIC, Channel.DIRECT]  # kolejność kanałów, tylko z danymi


def test_empty(period, sessions):
    assert TrafficTrendService.call(period, sessions()).series == {}
