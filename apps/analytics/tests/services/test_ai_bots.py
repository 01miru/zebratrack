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


def test_visits_are_grouped_in_database(project, make_bot_visit, period):
    for status in (200, 200, 404, 500):
        make_bot_visit("GPTBot", "OpenAI", "training", "/oferta", status=status)

    assert list(AiBotsService(project, period).rows()) == [
        ("GPTBot", "OpenAI", "training", "https://sklep.example.pl/oferta", 4, 2)
    ]
    bots = AiBotsService.call(project, period)
    assert (bots.total, bots.errors, bots.pages) == (4, 2, [("/oferta", 4)])


def test_ties_are_sorted_by_name(project, make_bot_visit, period):
    for path in ("/b", "/c", "/a"):
        make_bot_visit("GPTBot", "OpenAI", "training", path)
    assert AiBotsService.call(project, period).pages == [("/a", 1), ("/b", 1), ("/c", 1)]


def test_empty_period(project, period):
    bots = AiBotsService.call(project, period)
    assert (bots.total, bots.bots, bots.error_rate) == (0, [], None)
