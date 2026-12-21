import pytest

from apps.analytics.services import AiBotsService

pytestmark = pytest.mark.django_db


def test_aggregates_bot_visits(project, other_project, make_bot_visit, period):
    make_bot_visit("GPTBot", "OpenAI", "training", "/oferta?utm_source=x")
    make_bot_visit("GPTBot", "OpenAI", "training", "/oferta")
    make_bot_visit("ChatGPT-User", "OpenAI", "user", "/brak", status=404)
    make_bot_visit("ClaudeBot", "Anthropic", "training", "/", project=other_project)
    make_bot_visit("ClaudeBot", "Anthropic", "training", "/", days_ago=30)

    bots = AiBotsService.call(project, period)

    assert bots.total == 3
    assert bots.bots == [
        ("GPTBot", "OpenAI", "Trening modeli", 2),
        ("ChatGPT-User", "OpenAI", "Pobranie na prośbę użytkownika", 1),
    ]
    assert bots.purposes == [("Trening modeli", 2), ("Pobranie na prośbę użytkownika", 1)]
    assert bots.pages == [("/oferta", 2), ("/brak", 1)]
    assert bots.error_rate == pytest.approx(1 / 3)


def test_empty_period(project, period):
    bots = AiBotsService.call(project, period)
    assert (bots.total, bots.bots, bots.error_rate) == (0, [], None)
