import pytest

from apps.tracking.models import PageView
from apps.tracking.services import PageViewService
from apps.tracking.validation import InputError

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("event", ["pageview", "leave"])
def test_saves_event(form, event):
    record = PageViewService.call(form(event=event, title="Produkt"), ORIGIN)
    assert record.event == event
    assert record.title == "Produkt"
    assert (record.visitor_id, record.ad_session_id) == ("v_abc123", "ad_abc123")


def test_referrer_is_sanitized_and_classified(form):
    record = PageViewService.call(form(event="pageview", referrer="https://chatgpt.com/?token=secret"), ORIGIN)
    assert record.referrer == "https://chatgpt.com/"
    assert record.source_host == "chatgpt.com"
    assert record.source_kind == "campaign"  # URL strony ma utm_source


def test_ai_referrer_without_campaign(form):
    record = PageViewService.call(form(event="pageview", referrer="https://chatgpt.com/", url=ORIGIN + "/"), ORIGIN)
    assert record.source_kind == "ai"


@pytest.mark.parametrize("event", ["", "invalid"])
def test_unknown_event(form, event):
    with pytest.raises(InputError):
        PageViewService.call(form(event=event), ORIGIN)
    assert not PageView.objects.exists()
