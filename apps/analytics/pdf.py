"""Dwustronicowy szablon A4. Współrzędne w punktach od lewego górnego rogu."""

from io import BytesIO
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING

from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from apps.tracking.models import Conversion

from .helpers import Kpi, delta, number, percent

if TYPE_CHECKING:
    from apps.seo.services import SeoAuditReport

    from .services import ReportPeriod, SeoReport

WIDTH, HEIGHT = A4
LEFT, RIGHT = 36, WIDTH - 36
SPAN = RIGHT - LEFT
INK, MUTED, LINE = "#102A43", "#506780", "#DDE6EE"
BLUE, TEAL, MINT = "#2365C9", "#007769", "#6DE9C4"
LIGHT, WHITE = "#F1F6FB", "#FFFFFF"
REGULAR, BOLD = "DejaVuSans", "DejaVuSans-Bold"

METRICS = (
    Kpi("Sesje", "sessions"),
    Kpi("Odsłony", "pageviews"),
    Kpi("Konwersje", "conversions"),
    Kpi("Sesje z konwersją", "conversion_rate", is_rate=True),
)


def date_range(period: ReportPeriod) -> str:
    """Pokazuje obie daty włącznie, zgodnie z kalendarzem panelu."""
    days = period.dates()
    return f"{days[0]:%d.%m.%Y} – {days[-1]:%d.%m.%Y}"


class ReportPdf:
    """Rysuje tekst, tabele i wykresy bez pobierania zewnętrznych zasobów."""

    def __init__(self, report: SeoReport, audit: SeoAuditReport) -> None:
        self.report = report
        self.audit = audit
        self.buffer = BytesIO()
        self.canvas = Canvas(self.buffer, pagesize=A4, pageCompression=1)
        self.generated = timezone.localtime()

    def render(self) -> bytes:
        """Tworzy dwie strony z osadzonymi fontami obsługującymi polskie znaki."""
        for font in (REGULAR, BOLD):
            if font not in pdfmetrics.getRegisteredFontNames():
                path = Path(__file__).parent / "fonts" / f"{font}.ttf"
                pdfmetrics.registerFont(TTFont(font, str(path)))
        self.canvas.setAuthor("ZebraTrack")
        self.canvas.setTitle(f"{self.report.project.name} | Raport SEO | {date_range(self.report.period)}")
        self._frame(1, "Ruch i wyniki")
        self._metrics()
        self._trend()
        self._channels()
        self.canvas.showPage()
        self._frame(2, "Strony i działania")
        self._pages()
        self._conversions()
        self._ai()
        self._audit()
        self.canvas.save()
        return self.buffer.getvalue()

    def _text(self, x, y, text, size: float = 10, color=INK, *, bold=False, right=False, width=None):
        """Skraca długie etykiety do szerokości kolumny. Tekst jest dosłowny, bez interpretacji HTML."""
        font = BOLD if bold else REGULAR
        text = " ".join(text.split())
        if width and pdfmetrics.stringWidth(text, font, size) > width:
            text = text[: int(width / size * 4)]
            while pdfmetrics.stringWidth(text + "…", font, size) > width:
                text = text[:-1]
            text += "…"
        self.canvas.setFont(font, size)
        self.canvas.setFillColor(color)
        draw = self.canvas.drawRightString if right else self.canvas.drawString
        draw(x, HEIGHT - y, text)

    def _box(self, x, y, width, height, color=LIGHT, radius=8):
        self.canvas.setFillColor(color)
        self.canvas.roundRect(x, HEIGHT - y - height, width, height, radius, stroke=0, fill=1)

    def _line(self, y, start=LEFT, end=RIGHT):
        self.canvas.setStrokeColor(LINE)
        self.canvas.setLineWidth(0.65)
        self.canvas.line(start, HEIGHT - y, end, HEIGHT - y)

    def _frame(self, page: int, title: str):
        """Stałe elementy identyfikacji raportu i numeracja."""
        self._box(0, 0, WIDTH, 130, INK, 0)
        c = self.canvas
        c.setStrokeColor("#21506A")
        c.setLineWidth(1.3)
        for i in range(20):
            c.bezier(362 + i * 8, HEIGHT - 130, 458 + i * 5, HEIGHT - 92, 472 + i * 6, HEIGHT - 25, 525 + i * 8, HEIGHT)
        c.setStrokeColor(MINT)
        c.setLineWidth(3.5)
        for x in (LEFT + 2, LEFT + 9, LEFT + 16):
            c.line(x, HEIGHT - 38, x + 7, HEIGHT - 24)
        self._text(LEFT + 30, 36, "ZebraTrack", 13, WHITE, bold=True)
        self._text(RIGHT, 36, title.upper(), 9, MINT, right=True, bold=True)
        self._text(LEFT, 78, self.report.project.name, 24, WHITE, bold=True, width=SPAN)
        self._text(LEFT, 105, f"Raport SEO    /    {date_range(self.report.period)}", 11, WHITE)
        self._line(798)
        self._text(LEFT, 817, f"ZebraTrack     /     Wygenerowano {self.generated:%d.%m.%Y o %H:%M}", 8.5, MUTED)
        self._text(RIGHT, 817, f"0{page}   /   02", 9, INK, right=True, bold=True)

    def _metrics(self):
        comparison = date_range(self.report.period.previous())
        self._text(LEFT, 159, "Najważniejsze wyniki", 14, bold=True)
        self._text(RIGHT, 159, f"Porównanie z okresem {comparison}", 9, MUTED, right=True)
        width = (SPAN - 24) / 4
        for i, metric in enumerate(METRICS):
            x = LEFT + (width + 8) * i
            current = getattr(self.report.summary, metric.attr)
            previous = getattr(self.report.previous_summary, metric.attr)
            change, _ = delta(metric, current, previous)
            color = TEAL if change.startswith("+") else "#B53F50" if change.startswith("-") else MUTED
            self._box(x, 174, width, 84)
            self._text(x + 11, 194, metric.label, 9, MUTED, bold=True)
            value = percent(current) if metric.is_rate else number(current)
            size = min(19, (width - 20) / pdfmetrics.stringWidth(value, BOLD, 1))
            self._text(x + 11, 222, value, size, bold=True)
            if current is None or previous is None:
                change = "brak porównania"
            self._text(x + 11, 244, change, 9, color, bold=True, width=width - 18)

    def _trend(self):
        """Sumuje kanały w obrębie dnia, zachowując dni z zerowym ruchem."""
        trend = self.report.trend
        counts = [sum(row[i] for row in trend.series.values()) for i in range(len(trend.days))]
        peak = max(counts)
        self._text(LEFT, 291, "Sesje dziennie", 14, bold=True)
        if not peak:
            self._text(LEFT, 329, "Brak zarejestrowanych sesji w wybranym okresie.", 10, MUTED)
            return
        day = trend.days[counts.index(peak)]
        self._text(RIGHT, 291, f"Najwięcej sesji  ·  {day:%d.%m}  /  {number(peak)}", 9, BLUE, right=True, bold=True)
        ticks = min(4, peak)
        ceiling = ((peak + ticks - 1) // ticks) * ticks
        start, end = LEFT + 50, RIGHT - 15
        for i in range(ticks + 1):
            y = 425 - 110 * i / ticks
            self._line(y, start, end)
            self._text(start - 8, y + 3, number(ceiling * i // ticks), 8, MUTED, right=True)
        points = [
            (start + (end - start) * i / (len(counts) - 1), HEIGHT - 425 + 110 * n / ceiling)
            for i, n in enumerate(counts)
        ]
        c = self.canvas
        path = c.beginPath()
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
        path.lineTo(end, HEIGHT - 425)
        path.lineTo(start, HEIGHT - 425)
        c.setFillColor("#DBEAFD")
        c.drawPath(path, stroke=0, fill=1)
        c.setLineWidth(2)
        c.setStrokeColor(BLUE)
        c.setLineJoin(1)
        c.lines([(*a, *b) for a, b in pairwise(points)])
        c.setFillColor(BLUE)
        c.circle(*points[counts.index(peak)], 3.5, stroke=0, fill=1)
        for i in range(7):
            index = round(i * (len(points) - 1) / 6)
            self._text(points[index][0] - 11, 442, trend.days[index].strftime("%d.%m"), 8, MUTED)

    def _channels(self):
        """Wyświetla też konwersje, dla których nie udało się ustalić kanału sesji."""
        self._text(LEFT, 479, "Źródła ruchu", 14, bold=True)
        channels = dict(self.report.sources.channels)
        conversions = self.report.conversions.by_channel
        for channel in conversions:
            channels.setdefault(channel, 0)
        if not channels:
            self._text(LEFT, 511, "Brak danych o źródłach ruchu.", 10, MUTED)
            return
        self._text(LEFT, 505, "Kanał wejścia", 9, MUTED)
        for x, label in [(390, "Udział"), (465, "Sesje"), (RIGHT, "Konwersje")]:
            self._text(x, 505, label, 9, MUTED, right=True)
        self._line(514)
        total = self.report.summary.sessions
        for i, (channel, count) in enumerate(channels.items()):
            y = 533 + i * min(31, 228 / len(channels))
            share = count / total if total else None
            self._text(LEFT, y, str(channel.label), 9.5)
            self._box(172, y - 7, 152, 6, LIGHT, 3)
            if share:
                self._box(172, y - 7, 152 * share, 6, BLUE, 3)
            self._text(390, y, percent(share), 9.5, MUTED, right=True)
            self._text(465, y, number(count), 9.5, right=True, bold=True)
            row = conversions.get(channel)
            self._text(RIGHT, y, number(row.goals if row else 0), 9.5, right=True, bold=True)
        self._text(
            LEFT, 778, "Kanał wynika z pierwszej odsłony sesji. Dane z ostatniego dnia są jeszcze niepełne.", 8.5, MUTED
        )

    def _pages(self):
        self._text(LEFT, 161, "Najczęstsze strony wejścia", 14, bold=True)
        self._text(RIGHT, 161, "Do 6 stron według liczby wejść", 9, MUTED, right=True)
        if not self.report.landing_pages:
            self._text(LEFT, 195, "Brak sesji z rozpoznaną stroną wejścia.", 10, MUTED)
            return
        self._box(LEFT, 177, SPAN, 26, LIGHT, 5)
        self._text(LEFT + 10, 194, "Ścieżka", 9, MUTED, bold=True)
        for x, label in [(335, "Wejścia"), (428, "Z wyszukiwarek"), (RIGHT - 10, "Sesje z konwersją")]:
            self._text(x, 194, label, 8.5, MUTED, bold=True, right=True)
        for i, page in enumerate(self.report.landing_pages[:6]):
            y = 222 + 27 * i
            self._text(LEFT + 10, y, page.path, 9.5, width=220)
            self._text(335, y, number(page.entries), 9.5, right=True, bold=True)
            self._text(428, y, number(page.organic_entries), 9.5, right=True)
            self._text(RIGHT - 10, y, number(page.conversions), 9.5, right=True)
            self._line(y + 9)

    def _conversions(self):
        self._text(LEFT, 403, "Konwersje", 14, bold=True)
        self._text(LEFT, 425, "Najczęstsze cele w tym okresie", 9, MUTED)
        goals = self.report.conversions.goals_by_kind()
        if not goals:
            self._text(LEFT, 453, "Brak zarejestrowanych konwersji.", 9.5, MUTED)
        labels = dict(Conversion.Kind.choices)
        labels[Conversion.Kind.PURCHASE] = "Zakup"
        for i, (kind, count) in enumerate(goals[:5]):
            y = 453 + i * 23
            self._text(LEFT, y, labels.get(kind, kind), 9.5, width=193)
            self._text(279, y, number(count), 9.5, right=True, bold=True)
        self._line(556, LEFT, 279)
        self._text(LEFT, 575, "Wszystkie konwersje", 10, bold=True)
        self._text(279, 575, number(self.report.summary.conversions), 10, TEAL, bold=True, right=True)

    def _ai(self):
        x = 315
        self._text(x, 403, "Ruch z AI", 14, bold=True)
        self._text(x, 425, "Sesje z poleceń asystentów AI", 9, MUTED)
        assistants = self.report.sources.ai_assistants
        if not assistants:
            self._text(x, 453, "Brak zarejestrowanych wejść z AI.", 9.5, MUTED)
        for i, (host, count) in enumerate(assistants[:3]):
            self._text(x, 453 + 23 * i, host, 9.5, width=185)
            self._text(RIGHT, 453 + 23 * i, number(count), 9.5, right=True, bold=True)
        self._text(x, 535, "Łącznie sesji z AI", 10, bold=True)
        self._text(RIGHT, 535, number(self.report.summary.ai_sessions), 10, TEAL, right=True, bold=True)
        self._line(556, x, RIGHT)
        self._text(x, 575, "Osobno zliczone wizyty botów AI", 9, MUTED)
        self._text(RIGHT, 575, number(self.report.ai_bots.total), 10, right=True, bold=True)

    def _audit(self):
        self._box(LEFT, 605, SPAN, 116, "#E4F6F1")
        self._text(LEFT + 15, 631, "Audyt techniczny SEO", 13, bold=True)
        self._text(RIGHT - 15, 631, f"Stan na {self.generated:%d.%m.%Y}", 9, TEAL, right=True, bold=True)
        if not self.audit.audited:
            self._text(LEFT + 15, 663, "Brak zakończonego audytu dla tego projektu.", 10)
        else:
            self._text(
                LEFT + 15,
                656,
                f"Strony w audycie: {number(self.audit.pages)}     /     Otwarte problemy: {number(self.audit.issues)}",
                10,
            )
            for i, row in enumerate(self.audit.rules[:2]):
                self._text(LEFT + 15, 681 + i * 20, row.label, 9.5, width=350)
                self._text(RIGHT - 15, 681 + i * 20, f"Liczba stron: {number(row.pages)}", 9.5, TEAL, right=True)
            if not self.audit.issues:
                self._text(LEFT + 15, 685, "Brak otwartych problemów w audycie.", 10, TEAL)
        self._text(
            LEFT,
            750,
            "Konwersje obejmują m.in. kliknięcia w linki, formularze i zakupy zgłoszone przez przeglądarkę.",
            8.5,
            MUTED,
        )
        self._text(
            LEFT,
            766,
            "Jedna sesja może zawierać kilka konwersji. Etapy koszyka i rezerwacji są liczone osobno.",
            8.5,
            MUTED,
        )
