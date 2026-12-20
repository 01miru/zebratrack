from django.apps import AppConfig


class HealthcheckConfig(AppConfig):
    """Konfiguracja aplikacji sprawdzającej stan usługi."""

    name = "apps.healthcheck"
    label = "healthcheck"
