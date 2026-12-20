import pytest

from apps.tracking.models import Conversion

pytestmark = pytest.mark.django_db


def test_saves(send, assert_saved):
    result = send("conversion", event_type="purchase", event_value="10", items='[{"price": 10}]')
    assert_saved(result)
    assert Conversion.objects.get().pk == result.json()["id"]


def test_invalid(send):
    assert send("conversion", event_type="purchase", event_value="Infinity").status_code == 400
