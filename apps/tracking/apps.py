from django.apps import AppConfig


class TrackingConfig(AppConfig):
    """Konfiguracja aplikacji ZebraTrack."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.tracking"
    label = "tracking"
    verbose_name = "ZebraTrack"
