import json

import pytest

from apps.analytics.channels import Channel
from apps.analytics.helpers import (
    KPIS,
    Kpi,
    bar_cell,
    bar_rows,
    channel_cell,
    delta,
    delta_icon,
    kpi_cards,
    number,
    percent,
    table,
)
from apps.analytics.services import TrafficSummary

COUNT = Kpi("Sesje", "sessions")
RATE = Kpi("Udział", "organic_share", is_rate=True)
BOUNCE = Kpi("Odrzucenia", "bounce_rate", is_rate=True, lower_is_better=True)


@pytest.mark.parametrize(
    ("value", "digits", "text"),
    [(1234567, 0, "1 234 567"), (1.5, 2, "1,50"), (None, 0, "–"), (0, 0, "0")],
)
def test_number(value, digits, text):
    assert number(value, digits) == text


@pytest.mark.parametrize(("value", "text"), [(0.1234, "12,3%"), (1, "100,0%"), (None, "–")])
def test_percent(value, text):
    assert percent(value) == text


@pytest.mark.parametrize(
    ("kpi", "current", "previous", "text", "color"),
    [
        (COUNT, 150, 100, "+50,0%", "green"),
        (COUNT, 50, 100, "-50,0%", "red"),
        (COUNT, 100, 100, "bez zmian", ""),
        (COUNT, 5, 0, "nowe", ""),
        (COUNT, 0, 0, "bez zmian", ""),
        (RATE, 0.5, 0.4, "+10,0 pp", "green"),
        (BOUNCE, 0.5, 0.4, "+10,0 pp", "red"),
        (BOUNCE, 0.3, 0.4, "-10,0 pp", "green"),
        (RATE, None, 0.4, "brak danych do porównania", ""),
    ],
)
def test_delta(kpi, current, previous, text, color):
    result_text, result_color = delta(kpi, current, previous)
    assert result_text == text
    assert color in result_color
    assert bool(result_color) is bool(color)


@pytest.mark.parametrize(
    ("current", "previous", "icon"),
    [
        (2, 1, "trending_up"),
        (1, 2, "trending_down"),
        (1, 1, "trending_flat"),
        (5, 0, "trending_up"),
        (None, 1, ""),
        (1, None, ""),
    ],
)
def test_delta_icon(current, previous, icon):
    assert delta_icon(current, previous) == icon


def test_kpi_cards():
    current = TrafficSummary(20, 10, 8, 5, 1, 4, 2, 2)
    previous = TrafficSummary(10, 5, 4, 1, 0, 1, 1, 1)
    cards = kpi_cards(current, previous)
    assert len(cards) == len(KPIS)
    assert cards[0] == {
        "label": "Sesje",
        "value": "10",
        "delta": "+100,0%",
        "delta_icon": "trending_up",
        "color": cards[0]["color"],
        "hint": "",
        "icon": "bar_chart",
        "tone": "primary",
    }
    assert cards[4]["value"] == "50,0%"


def test_table_aligns_numeric_columns():
    data = table(["Strona", "Wejścia"], [["/a", "1"]])
    assert data["headers"][0]["class"] == ""
    assert "text-right" in data["rows"][0][1]["class"]
    json.dumps(data)  # dane muszą dać się serializować


@pytest.mark.parametrize(("value", "maximum", "width"), [(10, 10, 100), (1, 4, 25), (0, 0, 0)])
def test_bar_cell_width(value, maximum, width):
    assert f"width: {width}%" in bar_cell(value, maximum)


def test_bar_rows_scale_to_largest_value():
    rows = bar_rows([("a", 4), ("b", 2)])
    assert [row[0] for row in rows] == ["a", "b"]
    assert "width: 50%" in rows[1][1]
    assert bar_rows([]) == []


def test_channel_cell_uses_chart_color():
    cell = channel_cell(Channel.ORGANIC)
    assert "var(--color-green-500)" in cell
    assert "Wyszukiwarki" in cell
