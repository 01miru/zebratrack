import pytest

from apps.tracking.services import BooksyTraceService
from apps.tracking.validation import InputError

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db


def test_trace_with_completion(form):
    record = BooksyTraceService.call(form(w="850", trace="1700,810,650", steps="time,login", done="1"), ORIGIN)
    assert record.width == 850
    assert record.trace == [1700, 810, 650]
    assert record.steps == ["time", "login"]
    assert record.completed is True


@pytest.mark.parametrize(("done", "completed"), [("", None), ("0", False), ("1", True)])
def test_completion_states(form, done, completed):
    record = BooksyTraceService.call(form(w="850", trace="1700", steps="", done=done), ORIGIN)
    assert record.completed is completed


@pytest.mark.parametrize(
    "fields",
    [
        {"w": "5", "trace": "x", "done": "0"},
        {"w": "", "trace": "1"},
        {"w": "5", "trace": ",".join(["1"] * 81)},
        {"w": "5", "trace": "1", "done": "2"},
        {"w": "5", "trace": "1", "steps": "time,time"},
        {"w": "5", "trace": "1", "steps": "payment"},
    ],
)
def test_invalid_trace(form, fields):
    with pytest.raises(InputError):
        BooksyTraceService.call(form(**fields), ORIGIN)
