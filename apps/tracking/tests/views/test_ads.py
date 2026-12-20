import pytest

from apps.tracking.models import AdVisit

pytestmark = pytest.mark.django_db


def test_saves(send, assert_saved):
    result = send("ads", utm_source="google")
    assert_saved(result)
    assert AdVisit.objects.get().pk == result.json()["id"]


def test_invalid(send):
    assert send("ads").status_code == 400
