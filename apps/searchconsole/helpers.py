"""Funkcje pomocnicze panelu Search Console i raportu skuteczności (karty, wykresy, tabele Unfold)."""

import json
from collections.abc import Callable
from typing import Any
from urllib.parse import urlencode, urlsplit

from django.urls import reverse
from django.utils.formats import date_format
from django.utils.html import format_html

from apps.analytics.helpers import Kpi, delta, delta_icon, number, percent, table

from .services import LinkedProperty, PerformanceReport, PerformanceRow, ProjectProperties

GOOD = "text-green-700 dark:text-green-400"
BAD = "text-red-600 dark:text-red-400"
KPIS = (
    Kpi("Kliknięcia", "clicks", icon="ads_click"),
    Kpi(
        "Wyświetlenia",
        "impressions",
        hint="Suma wyświetleń stron. W Search Console bywa niższa, bo kilka stron w jednym wyniku liczy się tam raz.",
        icon="visibility",
    ),
    Kpi("CTR", "ctr", is_rate=True, hint="Kliknięcia / wyświetlenia.", icon="percent"),
    Kpi(
        "Średnia pozycja",
        "position",
        digits=1,
        lower_is_better=True,
        hint="Ważona wyświetleniami. Im niższa, tym lepiej.",
        icon="leaderboard",
    ),
)


def difference(current: float | None, previous: float | None, *, digits: int = 0, lower_is_better: bool = False):
    """Zwraca (różnicę ze znakiem, klasę koloru); puste napisy, gdy nie ma różnicy albo z czym porównać."""
    if current is None or previous is None:
        return "", ""
    change = round(current - previous, digits)
    if not change:
        return "", ""
    return ("+" if change > 0 else "") + number(change, digits), GOOD if (change < 0) == lower_is_better else BAD


def kpi_cards(report: PerformanceReport) -> list[dict[str, str]]:
    """Buduje karty z porównaniem do poprzedniego okresu (zmiana pozycji w miejscach, nie w procentach)."""
    cards = []
    for kpi in KPIS:
        value, before = getattr(report.summary, kpi.attr), getattr(report.previous, kpi.attr, None)
        change, color = delta(kpi, value, before)
        if kpi.attr == "position" and value is not None and before is not None:
            change, color = difference(value, before, digits=1, lower_is_better=True)
        cards.append(
            {
                "label": kpi.label,
                "value": percent(value) if kpi.is_rate else number(value, kpi.digits),
                "delta": change or "bez zmian",
                "delta_icon": delta_icon(value, before) if change else "trending_flat",
                "color": color,
                "hint": kpi.hint,
                "icon": kpi.icon,
            }
        )
    return cards


def daily_chart(report: PerformanceReport, column: int, label: str, color: str) -> str:
    """Dane wykresu liniowego jednej kolumny `report.daily` (1: kliknięcia, 2: wyświetlenia)."""
    dataset = {
        "label": label,
        "data": [row[column] for row in report.daily],
        "borderColor": color,
        "backgroundColor": color,
        "displayYAxis": True,
    }
    return json.dumps({"labels": [date_format(row[0], "d.m") for row in report.daily], "datasets": [dataset]})


def performance_url(report: PerformanceReport, page: str = "") -> str:
    """Zwraca adres raportu projektu z zachowaniem okresu, opcjonalnie zawężony do strony."""
    params: dict[str, Any] = {"project": report.project.pk}
    if report.period:
        params["period"] = report.period.days
    if page:
        params["page"] = page
    return f"{reverse('searchconsole:performance')}?{urlencode(params)}"


def page_cell(report: PerformanceReport, page: str) -> str:
    """Komórka ze ścieżką strony (host tylko w podpowiedzi) i linkiem do jej fraz."""
    parts = urlsplit(page)
    path = page.removeprefix(f"{parts.scheme}://{parts.netloc}") or "/"
    return format_html(
        '<a href="{}" title="{}" class="text-primary-600 dark:text-primary-500">{}</a>',
        performance_url(report, page),
        page,
        path,
    )


def value_cell(value: str, change: str, color: str) -> str:
    """Komórka z wartością i zmianą względem poprzedniego okresu."""
    return format_html('{} <span class="zt-change {}">{}</span>', value, color, change)


def performance_table(report: PerformanceReport, header: str, rows: list[PerformanceRow], label: Callable[[str], str]):
    """Buduje tabelę fraz albo stron; bez poprzedniego okresu nie pokazuje zmian."""
    body = []
    for row in rows:
        now, before = row.current, row.previous
        is_new = before is None and report.previous is not None
        clicks = ("nowe", "") if is_new else difference(now.clicks, getattr(before, "clicks", None))
        impressions = difference(now.impressions, getattr(before, "impressions", None))
        position = difference(now.position, getattr(before, "position", None), digits=1, lower_is_better=True)
        body.append(
            [
                label(row.key),
                value_cell(number(now.clicks), *clicks),
                value_cell(number(now.impressions), *impressions),
                percent(now.ctr),
                value_cell(number(now.position, 1), *position),
            ]
        )
    return table([header, "Kliknięcia", "Wyświetlenia", "CTR", "Pozycja"], body)


def performance_context(report: PerformanceReport) -> dict[str, Any]:
    """Zwraca pełny kontekst szablonu raportu."""
    if report.period is None:
        return {"report": report}
    start, end = date_format(report.period.start, "j E Y"), date_format(report.period.end, "j E Y")
    return {
        "report": report,
        "period_label": f"{start} – {end}",
        "all_pages_url": performance_url(report),
        "kpis": kpi_cards(report),
        "clicks_chart": daily_chart(report, 1, "Kliknięcia", "var(--color-primary-500)"),
        "impressions_chart": daily_chart(report, 2, "Wyświetlenia", "var(--color-green-500)"),
        "queries_table": performance_table(report, "Fraza", report.queries, str),
        "pages_table": performance_table(report, "Strona", report.pages, lambda page: page_cell(report, page)),
    }


def properties_url(project_id: int) -> str:
    """Zwraca adres strony integracji projektu."""
    return f"{reverse('searchconsole:properties')}?project={project_id}"


def _state(item: LinkedProperty, *, google_failed: bool) -> tuple[str, str, str]:
    """Zwraca (opis, kolor, ikonę) stanu dostępu do podpiętej usługi."""
    if google_failed:
        return "Nie sprawdzono", "blue", "help"
    if item.site is None:
        return "Brak dostępu", "red", "error"
    if item.site.is_restricted:
        return "Ograniczone uprawnienia", "orange", "warning"
    return "Dostęp działa", "green", "check_circle"


def linked_rows(report: ProjectProperties) -> list[dict[str, Any]]:
    """Zwraca wiersze tabeli podpiętych usług."""
    rows = []
    for item in report.linked:
        label, tone, icon = _state(item, google_failed=bool(report.error))
        rows.append({"property": item.property, "label": label, "tone": tone, "icon": icon})
    return rows
