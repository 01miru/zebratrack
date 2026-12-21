import pytest
from django.urls import reverse

from apps.tracking.models import BotVisit

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db

UA = "Mozilla/5.0 (compatible; ChatGPT-User/1.0; +https://openai.com/bot)"


@pytest.fixture
def send_bot(send, project):
    """Wysyła zgłoszenie bota z kluczem serwerowym projektu."""

    def post(**fields):
        fields = {"ingest_key": project.ingest_key, "user_agent": UA, "status_code": "200", **fields}
        return send("bot", **fields)

    return post


def test_saves(send_bot, assert_saved):
    result = send_bot()
    assert_saved(result)
    assert BotVisit.objects.get().pk == result.json()["id"]


def test_wrong_key_forbidden(send_bot):
    result = send_bot(ingest_key="wrong")
    assert result.status_code == 403
    assert "Access-Control-Allow-Origin" not in result


def test_unknown_bot_bad_request(send_bot):
    assert send_bot(user_agent="curl/8.0").status_code == 400


def test_get_not_allowed(csrf_client):
    result = csrf_client.get(reverse("tracking:bot"), HTTP_ORIGIN=ORIGIN)
    assert result.status_code == 405


def test_requires_form_content_type(send):
    assert send("bot", body="{}", content_type="application/json").status_code == 415
