import pytest

from apps.tracking.models import BooksyTrace

pytestmark = pytest.mark.django_db


def test_saves(send, assert_saved):
    result = send("booksy", w="850", trace="1700,810", steps="time", done="1")
    assert_saved(result)
    assert BooksyTrace.objects.get().pk == result.json()["id"]


def test_invalid(send):
    assert send("booksy", w="5", trace="x").status_code == 400
