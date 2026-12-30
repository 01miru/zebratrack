from django.apps import AppConfig


class SearchConsoleConfig(AppConfig):
    """Konfiguracja aplikacji integrującej projekty z Google Search Console."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.searchconsole"
    label = "searchconsole"
    verbose_name = "Search Console"
