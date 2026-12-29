"""Serwis importu raportu Linki."""

from django.db import transaction

from apps.tracking.services import BaseService

from ..link_csv import LinkCsvError, ParsedLink, parse_links
from ..matching import covers, page_origin
from ..models import LinkImport, LinkRow, SearchConsoleProperty
from .exceptions import LinkImportError

BATCH_SIZE = 1000
OWN_PAGES = {LinkImport.Kind.PAGES, LinkImport.Kind.INTERNAL}


class ImportLinksService(BaseService[LinkImport]):
    """Zapisuje linki z pliku CSV, zastępując poprzedni import tego samego rodzaju.

    Attributes:
        linked: Usługa, z której pochodzi plik.
        kind: Rodzaj raportu (`LinkImport.Kind`).
        content: Zawartość pliku.
    """

    def __init__(self, linked: SearchConsoleProperty, kind: str, content: bytes) -> None:
        self.linked = linked
        self.kind = kind
        self.content = content

    def execute(self) -> LinkImport:
        """Zwraca nowy import; błędny plik nie narusza poprzedniego."""
        try:
            links, skipped = parse_links(self.content, self.kind)
        except LinkCsvError as exc:
            raise LinkImportError(str(exc)) from exc
        if self.kind in OWN_PAGES and not any(self.is_own(link) for link in links):
            raise LinkImportError(f"Plik dotyczy innej witryny niż {self.linked.site_url}.")
        return self.save(links, skipped)

    def is_own(self, link: ParsedLink) -> bool:
        """Sprawdza, czy strona docelowa należy do usługi."""
        return covers(self.linked.site_url, page_origin(link.value))

    @transaction.atomic
    def save(self, links: list[ParsedLink], skipped: int) -> LinkImport:
        """Zastępuje poprzedni import."""
        LinkImport.objects.filter(property=self.linked, kind=self.kind).delete()
        saved = LinkImport.objects.create(
            property=self.linked, kind=self.kind, row_count=len(links), skipped_count=skipped
        )
        LinkRow.objects.bulk_create(
            (
                LinkRow(
                    link_import=saved,
                    value=link.value,
                    links=link.links,
                    related=link.related,
                    crawled_on=link.crawled_on,
                )
                for link in links
            ),
            batch_size=BATCH_SIZE,
        )
        return saved
