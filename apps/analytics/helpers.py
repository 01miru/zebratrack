"""Zamiana raportu SEO na dane dla szablonu (karty KPI, wykresy Chart.js, tabele Unfold)."""

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from django.utils.formats import date_format

from apps.tracking.models import Conversion

from .channels import Channel
from .services import SeoReport, TrafficSummary

CHANNEL_COLORS = {
    Channel.ORGANIC: "var(--color-green-500)",
    Channel.AI: "var(--color-primary-500)",
    Channel.SOCIAL: "var(--color-blue-500)",
    Channel.REFERRAL: "var(--color-orange-500)",
    Channel.MERCHANT: "var(--color-green-800)",
    Channel.CAMPAIGN: "var(--color-yellow-500)",
    Channel.DIRECT: "var(--color-base-400)",
    Channel.INTERNAL: "var(--color-base-600)",
    Channel.UNKNOWN: "var(--color-red-500)",
}


def number(value: float | Decimal | None, digits: int = 0) -> str:
    """Formatuje liczbę po polsku (spacja tysięcy, przecinek dziesiętny); None → „–”."""
    if value is None:
        return "–"
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")


def percent(value: float | None) -> str:
    """Formatuje ułamek jako procent z jednym miejscem po przecinku."""
    return "–" if value is None else number(value * 100, 1) + "%"


@dataclass(frozen=True)
class Kpi:
    """Definicja karty KPI: atrybut TrafficSummary, sposób formatowania i kierunek „lepiej”."""

    label: str
    attr: str
    is_rate: bool = False
    digits: int = 0
    lower_is_better: bool = False
    hint: str = ""


KPIS = (
    Kpi("Sesje", "sessions"),
    Kpi("Odsłony", "pageviews"),
    Kpi("Odwiedzający", "visitors", hint="Tylko z trwałym identyfikatorem (tryb zgody / standard)."),
    Kpi("Sesje z wyszukiwarek", "organic_sessions"),
    Kpi("Udział ruchu organicznego", "organic_share", is_rate=True),
    Kpi("Sesje z asystentów AI", "ai_sessions"),
    Kpi("Współczynnik odrzuceń", "bounce_rate", is_rate=True, lower_is_better=True, hint="Sesje z jedną odsłoną."),
    Kpi("Odsłony na sesję", "pages_per_session", digits=2),
    Kpi("Konwersje", "conversions", hint="Bez mikrokonwersji (koszyk, kroki kasy i rezerwacji, formularz konta)."),
    Kpi("Współczynnik konwersji", "conversion_rate", is_rate=True, hint="Sesje z konwersją / wszystkie sesje."),
)


def delta(kpi: Kpi, current: float | None, previous: float | None) -> tuple[str, str]:
    """Zwraca opis zmiany względem poprzedniego okresu i klasę koloru."""
    if current is None or previous is None:
        return "brak danych do porównania", ""
    if kpi.is_rate:
        change, text = current - previous, number((current - previous) * 100, 1) + " pp"
    elif previous:
        change = (current - previous) / previous
        text = number(change * 100, 1) + "%"
    else:
        return ("nowe" if current else "bez zmian"), ""
    if not change:
        return "bez zmian", ""
    good = (change < 0) if kpi.lower_is_better else (change > 0)
    color = "text-green-700 dark:text-green-400" if good else "text-red-600 dark:text-red-400"
    return ("+" if change > 0 else "") + text, color


def kpi_cards(current: TrafficSummary, previous: TrafficSummary) -> list[dict[str, str]]:
    """Buduje karty KPI z porównaniem do poprzedniego okresu."""
    cards = []
    for kpi in KPIS:
        value, before = getattr(current, kpi.attr), getattr(previous, kpi.attr)
        change, color = delta(kpi, value, before)
        formatted = percent(value) if kpi.is_rate else number(value, kpi.digits)
        cards.append({"label": kpi.label, "value": formatted, "delta": change, "color": color, "hint": kpi.hint})
    return cards


def trend_chart(report: SeoReport) -> str:
    """Dane wykresu liniowego: sesje dziennie per kanał."""
    datasets = [
        {
            "label": channel.label,
            "data": values,
            "borderColor": CHANNEL_COLORS[channel],
            "backgroundColor": CHANNEL_COLORS[channel],
            "displayYAxis": index == 0,
        }
        for index, (channel, values) in enumerate(report.trend.series.items())
    ]
    labels = [date_format(day, "d.m") for day in report.trend.days]
    return json.dumps({"labels": labels, "datasets": datasets})


def channels_chart(report: SeoReport) -> str:
    """Dane wykresu kołowego udziału kanałów."""
    channels = report.sources.channels
    return json.dumps(
        {
            "labels": [channel.label for channel, _ in channels],
            "datasets": [
                {
                    "data": [count for _, count in channels],
                    "backgroundColor": [CHANNEL_COLORS[channel] for channel, _ in channels],
                }
            ],
        }
    )


def legend(report: SeoReport) -> list[dict[str, str]]:
    """Legenda kanałów (z kolorem i liczbą sesji)."""
    total = sum(count for _, count in report.sources.channels)
    return [
        {
            "label": str(channel.label),
            "color": CHANNEL_COLORS[channel],
            "value": number(count),
            "share": percent(count / total if total else None),
        }
        for channel, count in report.sources.channels
    ]


def table(headers: list[str], rows: list[list[str]], numeric_from: int = 1) -> dict:
    """Buduje dane komponentu `unfold/components/table.html`; kolumny od `numeric_from` wyrównane do prawej."""
    right = "text-right whitespace-nowrap tabular-nums"

    def cells(values: list[str]) -> list[dict[str, str]]:
        return [{"content": v, "class": right if i >= numeric_from else ""} for i, v in enumerate(values)]

    return {"headers": cells(headers), "rows": [cells(row) for row in rows]}


def landing_table(report: SeoReport) -> dict:
    """Tabela stron docelowych."""
    rows = [
        [
            page.path,
            page.title or "(brak tytułu)",
            number(page.entries),
            number(page.organic_entries),
            percent(page.bounce_rate),
            number(page.pages_per_session, 2),
            number(page.conversions),
        ]
        for page in report.landing_pages
    ]
    headers = ["Strona", "Tytuł", "Wejścia", "Z wyszukiwarek", "Odrzucenia", "Odsłony / sesję", "Sesje z konwersją"]
    return table(headers, rows, numeric_from=2)


def source_tables(report: SeoReport) -> dict[str, dict]:
    """Tabele wyszukiwarek, asystentów AI i domen odsyłających."""
    sources = report.sources
    return {
        "search": table(["Wyszukiwarka", "Sesje"], [[name, number(n)] for name, n in sources.search_engines]),
        "ai": table(["Asystent AI", "Sesje"], [[host, number(n)] for host, n in sources.ai_assistants]),
        "referrers": table(
            ["Domena", "Kanał", "Sesje"],
            [[host, str(channel.label), number(n)] for host, channel, n in sources.referrers],
            numeric_from=2,
        ),
    }


def title_tables(report: SeoReport) -> dict[str, dict]:
    """Tabele audytu tytułów."""
    audit = report.titles
    return {
        "missing": table(["Strona", "Odsłony"], [[path, number(n)] for path, n in audit.missing]),
        "duplicates": table(
            ["Tytuł", "Strony", "Odsłony"],
            [[d.title, ", ".join(d.paths), number(d.pageviews)] for d in audit.duplicates],
            numeric_from=2,
        ),
        "inconsistent": table(
            ["Strona", "Tytuły"], [[path, " | ".join(titles)] for path, titles in audit.inconsistent], numeric_from=2
        ),
        "too_long": table(
            ["Strona", "Tytuł", "Znaki"],
            [[path, title, str(len(title))] for path, title in audit.too_long],
            numeric_from=2,
        ),
    }


def conversion_tables(report: SeoReport) -> dict[str, Any]:
    """Tabele konwersji wg kanału i typu."""
    conversions = report.conversions
    currency = ", ".join(sorted(conversions.currencies))
    channel_rows = [
        [str(row.channel.label), number(row.goals), number(row.micro), number(row.purchases), number(row.revenue, 2)]
        for row in sorted(conversions.by_channel.values(), key=lambda row: (-row.goals, -row.micro))
    ]
    labels = dict(Conversion.Kind.choices)
    kind_rows = [[labels.get(kind, kind), number(n)] for kind, n in conversions.by_kind.most_common()]
    revenue = f"Przychód{f' ({currency})' if currency else ''}"
    return {
        "channels": table(["Kanał wejścia", "Konwersje", "Mikrokonwersje", "Zakupy", revenue], channel_rows),
        "kinds": table(["Typ", "Liczba"], kind_rows),
        "mixed_currencies": len(conversions.currencies) > 1,
    }


def ai_bot_tables(report: SeoReport) -> dict:
    """Tabele wizyt botów AI."""
    bots = report.ai_bots
    return {
        "total": number(bots.total),
        "error_rate": percent(bots.error_rate),
        "bots": table(
            ["Bot", "Operator", "Cel", "Wizyty"],
            [[name, operator, purpose, number(n)] for name, operator, purpose, n in bots.bots],
            numeric_from=3,
        ),
        "purposes": table(["Cel", "Wizyty"], [[label, number(n)] for label, n in bots.purposes]),
        "pages": table(["Strona", "Wizyty"], [[path, number(n)] for path, n in bots.pages]),
    }


def dashboard_context(report: SeoReport) -> dict:
    """Pełny kontekst szablonu dashboardu."""
    period = report.period
    return {
        "report": report,
        "period_label": f"{date_format(period.dates()[0], 'j E Y')} – {date_format(period.dates()[-1], 'j E Y')}",
        "kpis": kpi_cards(report.summary, report.previous_summary),
        "trend_chart": trend_chart(report),
        "channels_chart": channels_chart(report),
        "legend": legend(report),
        "landing_table": landing_table(report),
        "sources": source_tables(report),
        "titles": title_tables(report),
        "conversions": conversion_tables(report),
        "ai_bots": ai_bot_tables(report),
    }
