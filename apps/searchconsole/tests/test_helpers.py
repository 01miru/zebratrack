import json
from datetime import date

import pytest

from apps.searchconsole.client import Site
from apps.searchconsole.helpers import BAD, GOOD, difference, linked_rows, performance_context
from apps.searchconsole.services import (
    LinkedProperty,
    Metrics,
    PerformancePeriod,
    PerformanceReport,
    PerformanceRow,
    ProjectProperties,
)

from .conftest import DOMAIN_SITE, ORIGIN


@pytest.mark.parametrize(
    ("site", "error", "label"),
    [
        (Site(DOMAIN_SITE, "siteFullUser"), "", "Dostęp działa"),
        (Site(DOMAIN_SITE, "siteRestrictedUser"), "", "Ograniczone uprawnienia"),
        (None, "", "Brak dostępu"),
        (None, "Google nie odpowiada.", "Nie sprawdzono"),
    ],
)
def test_linked_rows_state(project, linked, site, error, label):
    report = ProjectProperties(project, [], linked=[LinkedProperty(linked, site)], error=error)
    assert [row["label"] for row in linked_rows(report)] == [label]


@pytest.fixture
def report(project):
    """Raport z jednego dnia z jedną frazą i jedną stroną."""
    day = date(2026, 12, 26)
    return PerformanceReport(
        project,
        period=PerformancePeriod(day, day),
        summary=Metrics(30, 1000, 4.0),
        previous=Metrics(20, 1000, 5.5),
        daily=[(day, 30, 1000)],
        queries=[PerformanceRow("<b>buty</b>", Metrics(3, 40, 4.0), Metrics(5, 30, 6.0))],
        pages=[PerformanceRow(f"{ORIGIN}/buty?a=1&b=2", Metrics(3, 40, 4.0), None)],
    )


@pytest.mark.parametrize(
    ("current", "previous", "options", "expected"),
    [
        (5, 3, {}, ("+2", GOOD)),
        (3, 5, {}, ("-2", BAD)),
        (3.0, 5.0, {"digits": 1, "lower_is_better": True}, ("-2,0", GOOD)),
        (5.0, 3.0, {"digits": 1, "lower_is_better": True}, ("+2,0", BAD)),
        (3.01, 3.0, {"digits": 1}, ("", "")),
        (3, None, {}, ("", "")),
    ],
)
def test_difference(current, previous, options, expected):
    assert difference(current, previous, **options) == expected


def test_kpi_cards(report):
    cards = performance_context(report)["kpis"]
    assert [(card["value"], card["delta"]) for card in cards] == [
        ("30", "+50,0%"),
        ("1 000", "bez zmian"),
        ("3,0%", "+1,0 pp"),
        ("4,0", "-1,5"),
    ]
    assert cards[3]["color"] == GOOD


def test_kpi_cards_without_comparison(report):
    report.previous = None
    assert {card["delta"] for card in performance_context(report)["kpis"]} == {"brak danych do porównania"}


def test_charts(report):
    context = performance_context(report)
    assert json.loads(context["clicks_chart"])["datasets"][0]["data"] == [30]
    assert json.loads(context["impressions_chart"])["datasets"][0]["data"] == [1000]


def test_tables(report):
    context = performance_context(report)
    query = [cell["content"] for cell in context["queries_table"]["rows"][0]]
    assert query[0] == "<b>buty</b>"
    assert not hasattr(query[0], "__html__")  # frazę escapuje szablon
    assert "-2" in query[1]
    page = [cell["content"] for cell in context["pages_table"]["rows"][0]]
    assert "buty%3Fa%3D1%26b%3D2" in page[0]
    assert ">/buty?a=1&amp;b=2</a>" in page[0]
    assert "nowe" in page[1]


def test_report_without_data(project):
    report = PerformanceReport(project)
    assert performance_context(report) == {"report": report}
