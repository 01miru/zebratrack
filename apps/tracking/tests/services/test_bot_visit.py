import pytest

from apps.tracking.models import BotVisit
from apps.tracking.services import BotVisitService, OriginMismatchError, ProjectAccessError
from apps.tracking.validation import InputError

from ..conftest import ORIGIN, OTHER_ORIGIN

pytestmark = pytest.mark.django_db

GPTBOT_UA = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.2; +https://openai.com/gptbot"


@pytest.fixture
def bot_form(form, project):
    """Formularz zgłoszenia bota z poprawnym kluczem serwerowym projektu."""

    def make(**fields):
        return form(**{"ingest_key": project.ingest_key, "user_agent": GPTBOT_UA, "status_code": "200", **fields})

    return make


def test_saves_classified_visit(bot_form):
    record = BotVisitService.call(bot_form(), ORIGIN)
    assert (record.bot_name, record.operator, record.purpose) == ("GPTBot", "OpenAI", "training")
    assert record.status_code == 200
    assert record.user_agent == GPTBOT_UA
    assert record.url == ORIGIN + "/produkt?utm_source=google"


@pytest.mark.parametrize("key", ["", "wrong"])
def test_rejects_invalid_ingest_key(bot_form, key):
    with pytest.raises(ProjectAccessError):
        BotVisitService.call(bot_form(ingest_key=key), ORIGIN)
    assert not BotVisit.objects.exists()


def test_rejects_key_of_other_project(form, project, other_project):
    data = form(ingest_key=other_project.ingest_key, user_agent=GPTBOT_UA, status_code="200")
    with pytest.raises(ProjectAccessError):
        BotVisitService.call(data, ORIGIN)


def test_rejects_url_from_other_origin(bot_form, project):
    with pytest.raises(OriginMismatchError):
        BotVisitService.call(bot_form(url=OTHER_ORIGIN + "/x"), ORIGIN)


@pytest.mark.parametrize(
    "fields",
    [
        {"user_agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/120.0"},
        {"user_agent": ""},
        {"status_code": "99"},
        {"status_code": "abc"},
    ],
)
def test_rejects_invalid_fields(bot_form, fields):
    with pytest.raises(InputError):
        BotVisitService.call(bot_form(**fields), ORIGIN)
    assert not BotVisit.objects.exists()
