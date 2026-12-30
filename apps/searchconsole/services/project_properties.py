"""Serwis stanu integracji projektu z Search Console."""

from dataclasses import dataclass, field

from apps.tracking.models import Project
from apps.tracking.services import BaseService

from .. import client
from ..matching import covers_any
from ..models import SearchConsoleProperty


@dataclass(frozen=True)
class LinkedProperty:
    """Podpięta usługa i jej bieżący stan w Google (`site` to None, gdy konto nie ma dostępu)."""

    property: SearchConsoleProperty
    site: client.Site | None


@dataclass
class ProjectProperties:
    """Usługi podpięte do projektu i te, które można podpiąć.

    Attributes:
        project: Projekt.
        origins: Witryny projektu.
        account_email: E-mail konta usługi (pusty, gdy integracja nie jest skonfigurowana).
        linked: Usługi już podpięte.
        available: Niepodpięte usługi pasujące do witryn projektu.
        error: Komunikat błędu Google; gdy niepusty, stan dostępu podpiętych usług jest nieznany.
    """

    project: Project
    origins: list[str]
    account_email: str = ""
    linked: list[LinkedProperty] = field(default_factory=list)
    available: list[client.Site] = field(default_factory=list)
    error: str = ""


class ProjectPropertiesService(BaseService[ProjectProperties]):
    """Zestawia usługi podpięte do projektu z usługami widocznymi dla konta usługi.

    Attributes:
        project: Projekt.
    """

    def __init__(self, project: Project) -> None:
        self.project = project

    def execute(self) -> ProjectProperties:
        """Zwraca stan integracji; błąd Google nie ukrywa podpiętych usług."""
        origins = sorted(self.project.origins.values_list("origin", flat=True))
        result = ProjectProperties(self.project, origins)
        sites: dict[str, client.Site] = {}
        try:
            result.account_email = client.account_email()
            sites = {site.site_url: site for site in client.list_sites() if site.is_verified}
        except client.SearchConsoleError as exc:
            result.error = str(exc)
        properties = SearchConsoleProperty.objects.filter(project=self.project)
        result.linked = [LinkedProperty(item, sites.get(item.site_url)) for item in properties]
        linked_urls = {item.property.site_url for item in result.linked}
        result.available = [
            site for url, site in sorted(sites.items()) if url not in linked_urls and covers_any(url, origins)
        ]
        return result
