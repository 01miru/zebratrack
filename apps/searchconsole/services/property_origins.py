"""Serwis przydziału witryn projektu do podpiętej usługi."""

from apps.tracking.models import ProjectOrigin
from apps.tracking.services import BaseService

from ..matching import covers
from ..models import SearchConsoleProperty


class PropertyOriginsService(BaseService[list[str]]):
    """Zwraca witryny projektu, których dane pobiera ta usługa.

    Gdy witrynę obejmuje kilka usług projektu (np. domenowa i prefiks URL), jej dane pobiera tylko
    podpięta najwcześniej, żeby nie liczyć ich podwójnie.

    Attributes:
        linked: Podpięta usługa.
    """

    def __init__(self, linked: SearchConsoleProperty) -> None:
        self.linked = linked

    def execute(self) -> list[str]:
        """Zwraca posortowane Originy przydzielone usłudze."""
        project = self.linked.project
        older = list(
            SearchConsoleProperty.objects.filter(project=project, pk__lt=self.linked.pk).values_list(
                "site_url", flat=True
            )
        )
        origins = ProjectOrigin.objects.filter(project=project).order_by("origin").values_list("origin", flat=True)
        return [
            origin
            for origin in origins
            if covers(self.linked.site_url, origin) and not any(covers(url, origin) for url in older)
        ]
