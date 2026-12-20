import pytest

from apps.tracking.services import AdVisitService
from apps.tracking.validation import CAMPAIGN_KEYS, InputError

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db


def test_saves_all_campaign_fields(form):
    campaign = {key: key + "_value" for key in CAMPAIGN_KEYS}
    record = AdVisitService.call(form(referrer="https://google.com/?q=x", **campaign), ORIGIN)
    for key, value in campaign.items():
        assert getattr(record, key) == value
    assert record.referrer == "https://google.com/"


def test_requires_campaign_parameter(form):
    with pytest.raises(InputError):
        AdVisitService.call(form(), ORIGIN)
