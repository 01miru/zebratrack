"""Audyt tytułów stron (znacznik <title>) na podstawie odsłon."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from django.db.models import Count

from apps.tracking.models import PageView, Project
from apps.tracking.services import BaseService

from .period import ReportPeriod
from .sessions import page_path

# Typowa długość tytułu wyświetlanego w wynikach wyszukiwania.
MAX_TITLE_LENGTH = 60


@dataclass(frozen=True)
class DuplicateTitle:
    """Tytuł współdzielony przez kilka stron."""

    title: str
    paths: list[str]
    pageviews: int


@dataclass
class TitleAudit:
    """Wyniki audytu tytułów (każda lista ograniczona do `limit` pozycji)."""

    pages: int = 0
    missing: list[tuple[str, int]] = field(default_factory=list)
    duplicates: list[DuplicateTitle] = field(default_factory=list)
    inconsistent: list[tuple[str, list[str]]] = field(default_factory=list)
    too_long: list[tuple[str, str]] = field(default_factory=list)

    @property
    def issues(self) -> int:
        """Łączna liczba wykrytych problemów (w ramach limitów list)."""
        return len(self.missing) + len(self.duplicates) + len(self.inconsistent) + len(self.too_long)


class TitleAuditService(BaseService[TitleAudit]):
    """Wykrywa strony bez tytułu, duplikaty tytułów, zmienne i zbyt długie tytuły."""

    def __init__(self, project: Project, period: ReportPeriod, limit: int = 20) -> None:
        self.project = project
        self.period = period
        self.limit = limit

    def execute(self) -> TitleAudit:
        """Zwraca wyniki audytu."""
        titles, views = self.collect()
        return TitleAudit(
            pages=len(titles),
            missing=self.missing(titles, views),
            duplicates=self.duplicates(titles, views),
            inconsistent=self.inconsistent(titles, views),
            too_long=self.too_long(titles, views),
        )

    def collect(self) -> tuple[dict[str, set[str]], Counter[str]]:
        """Zwraca tytuły każdej ścieżki i liczbę jej odsłon (agregacja w bazie, normalizacja ścieżek tutaj)."""
        titles: dict[str, set[str]] = defaultdict(set)
        views: Counter[str] = Counter()
        rows = (
            PageView.objects.filter(
                project=self.project,
                event=PageView.Event.PAGEVIEW,
                received_at__gte=self.period.start,
                received_at__lt=self.period.end,
            )
            .values_list("url", "title")
            .annotate(count=Count("id"))
            .order_by()
        )
        for url, title, count in rows:
            path = page_path(url)
            titles[path].add(title.strip())
            views[path] += count
        return titles, views

    def missing(self, titles: dict[str, set[str]], views: Counter[str]) -> list[tuple[str, int]]:
        """Ścieżki, dla których zarejestrowano pusty tytuł."""
        paths = [path for path, found in titles.items() if "" in found]
        return [(path, views[path]) for path in self.ranked(paths, views)]

    def duplicates(self, titles: dict[str, set[str]], views: Counter[str]) -> list[DuplicateTitle]:
        """Niepuste tytuły używane przez co najmniej dwie ścieżki."""
        by_title: dict[str, list[str]] = defaultdict(list)
        for path, found in titles.items():
            for title in found - {""}:
                by_title[title].append(path)
        result = [
            DuplicateTitle(title, sorted(paths), sum(views[path] for path in paths))
            for title, paths in by_title.items()
            if len(paths) > 1
        ]
        result.sort(key=lambda item: (-len(item.paths), -item.pageviews, item.title))
        return result[: self.limit]

    def inconsistent(self, titles: dict[str, set[str]], views: Counter[str]) -> list[tuple[str, list[str]]]:
        """Ścieżki z więcej niż jednym niepustym tytułem w okresie."""
        paths = [path for path, found in titles.items() if len(found - {""}) > 1]
        return [(path, sorted(titles[path] - {""})) for path in self.ranked(paths, views)]

    def too_long(self, titles: dict[str, set[str]], views: Counter[str]) -> list[tuple[str, str]]:
        """Ścieżki z tytułem dłuższym niż `MAX_TITLE_LENGTH` znaków."""
        paths = [path for path, found in titles.items() if any(len(t) > MAX_TITLE_LENGTH for t in found)]
        return [(path, max(titles[path], key=len)) for path in self.ranked(paths, views)]

    def ranked(self, paths: list[str], views: Counter[str]) -> list[str]:
        """Sortuje ścieżki malejąco po odsłonach i obcina do limitu."""
        return sorted(paths, key=lambda path: (-views[path], path))[: self.limit]
