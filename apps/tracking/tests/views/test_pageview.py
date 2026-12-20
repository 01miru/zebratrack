import pytest

from apps.tracking.models import PageView

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("event", ["pageview", "leave"])
def test_saves(send, assert_saved, event):
    result = send("pageview", event=event)
    assert_saved(result)
    assert PageView.objects.get().pk == result.json()["id"]


def test_invalid(send):
    assert send("pageview", event="invalid").status_code == 400
