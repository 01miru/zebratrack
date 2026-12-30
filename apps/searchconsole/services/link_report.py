"""Serwis podsumowania zaimportowanych linków projektu."""

from dataclasses import dataclass

from apps.tracking.models import Project
from apps.tracking.services import BaseService

from ..models import LinkImport, LinkRow

TOP_LIMIT = 20


@dataclass(frozen=True)
class LinkSummary:
    """Import z pierwszymi wierszami pliku."""

    link_import: LinkImport
    rows: list[LinkRow]


class LinkReportService(BaseService[list[LinkSummary]]):
    """Zwraca importy projektu, w kolejności usług i rodzajów z `LinkImport.Kind`.

    Attributes:
        project: Projekt.
    """

    def __init__(self, project: Project) -> None:
        self.project = project

    def execute(self) -> list[LinkSummary]:
        """Zwraca podsumowania importów."""
        order = LinkImport.Kind.values
        imports = LinkImport.objects.filter(property__project=self.project).select_related("property")
        return [
            LinkSummary(item, list(LinkRow.objects.filter(link_import=item)[:TOP_LIMIT]))
            for item in sorted(imports, key=lambda item: (item.property.site_url, order.index(item.kind)))
        ]
