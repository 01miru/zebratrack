"""Wyjątki warstwy serwisów aplikacji tracking."""


class ServiceError(Exception):
    """Bazowy błąd serwisu."""


class MalformedRequestError(ServiceError):
    """Żądanie nie ma poprawnej struktury (np. powtórzone pola, błędny project_id)."""


class ProjectAccessError(ServiceError):
    """Projekt nie istnieje, jest nieaktywny lub nie dopuszcza danego Origin."""


class OriginMismatchError(ServiceError):
    """Origin żądania nie odpowiada adresowi strony."""
