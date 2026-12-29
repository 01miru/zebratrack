"""Serwis podpięcia usługi Search Console do projektu."""

from apps.tracking.models import Project
from apps.tracking.services import BaseService

from .. import client
from ..matching import covers_any
from ..models import SearchConsoleProperty
from .exceptions import PropertyLinkError


class LinkPropertyService(BaseService[SearchConsoleProperty]):
    """Podpina usługę do projektu po sprawdzeniu dostępu w Google.

    Usługa musi obejmować witrynę projektu, żeby dane jednego klienta nie trafiły do projektu innego.
    Ponowne podpięcie tej samej usługi zwraca istniejące powiązanie.

    Attributes:
        project: Projekt.
        site_url: Identyfikator usługi w Google.
    """

    def __init__(self, project: Project, site_url: str) -> None:
        self.project = project
        self.site_url = site_url

    def execute(self) -> SearchConsoleProperty:
        """Zwraca powiązanie; zgłasza `PropertyLinkError` albo `client.SearchConsoleError`."""
        if not covers_any(self.site_url, self.project.origins.values_list("origin", flat=True)):
            raise PropertyLinkError("Usługa nie obejmuje żadnej witryny projektu.")
        if not any(site.site_url == self.site_url and site.is_verified for site in client.list_sites()):
            raise PropertyLinkError("Konto usługi nie ma dostępu do tej usługi w Search Console.")
        return SearchConsoleProperty.objects.get_or_create(project=self.project, site_url=self.site_url)[0]
