from decimal import Decimal

import pytest

from apps.analytics.channels import Channel
from apps.analytics.services import ConversionsByChannelService
from apps.tracking.models import Conversion

pytestmark = pytest.mark.django_db


def test_assigns_conversions_to_session_channel(project, period, sessions, entry, make_conversion):
    data = sessions(entry("s1", channel=Channel.ORGANIC), entry("s2"))
    make_conversion("s1", Conversion.Kind.PURCHASE, amount=Decimal("99.50"), currency="PLN")
    make_conversion("s1", Conversion.Kind.PHONE)
    make_conversion("s2", Conversion.Kind.ADD_TO_CART)
    make_conversion("ghost", Conversion.Kind.FORM_SUBMIT)

    report = ConversionsByChannelService.call(project, period, data)

    organic = report.by_channel[Channel.ORGANIC]
    assert (organic.goals, organic.micro, organic.purchases, organic.revenue) == (2, 0, 1, Decimal("99.50"))
    assert report.by_channel[Channel.DIRECT].micro == 1
    assert report.by_channel[Channel.UNKNOWN].goals == 1
    assert (report.total, report.goals) == (4, 3)
    assert report.converting_sessions == {"s1"}
    assert report.currencies == {"PLN"}
    assert report.by_kind[Conversion.Kind.PURCHASE] == 1


def test_ignores_conversions_outside_period(project, period, sessions, make_conversion):
    make_conversion("s1", Conversion.Kind.PURCHASE, days_ago=30)
    assert ConversionsByChannelService.call(project, period, sessions()).total == 0
