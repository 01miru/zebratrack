from django.apps import AppConfig


class SeoConfig(AppConfig):
    """Konfiguracja aplikacji audytu SEO witryn klientów (dane z wtyczki WordPress i modułu PrestaShop)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.seo"
    label = "seo"
    verbose_name = "Audyt SEO"
