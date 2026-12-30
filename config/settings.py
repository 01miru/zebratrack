"""Ustawienia Django dla projektu ZebraTrack.

Konfiguracja produkcyjna pochodzi ze zmiennych środowiskowych lub pliku .env (patrz README, sekcja 6).
Domyślne wartości służą wyłącznie do lokalnego developmentu.
"""

import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from django.urls import reverse_lazy
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Zmienne z pliku .env w katalogu projektu (jeśli istnieje). Nie nadpisują zmiennych
# już ustawionych w środowisku procesu (systemd, docker, panel hostingu).
load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool) -> bool:
    """Odczytuje zmienną środowiskową jako wartość logiczną.

    Args:
        name: Nazwa zmiennej środowiskowej.
        default: Wartość zwracana, gdy zmienna nie jest ustawiona.

    Returns:
        False dla wartości "0", "false", "no", "off" i pustej; w pozostałych przypadkach True.
    """
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() not in {"", "0", "false", "no", "off"}


def public_url(value: str) -> str:
    """Normalizuje i sprawdza publiczny adres backendu (ZEBRATRACK_PUBLIC_URL).

    Args:
        value: Surowa wartość zmiennej środowiskowej.

    Returns:
        Adres bez końcowego "/" albo pusty napis, gdy zmienna nie jest ustawiona.

    Raises:
        RuntimeError: Gdy adres nie jest czystym adresem https (te same warunki co w zebratrack.js).
    """
    value = value.strip().rstrip("/")
    if not value:
        return ""
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or "@" in parts.netloc or parts.query or parts.fragment:
        raise RuntimeError("ZEBRATRACK_PUBLIC_URL musi być adresem https:// bez danych logowania, query i fragmentu.")
    return value


DEBUG = env_bool("DJANGO_DEBUG", True)

# Klucz deweloperski jest dozwolony tylko przy DEBUG; na produkcji wymagamy własnego.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("Ustaw DJANGO_SECRET_KEY, gdy DJANGO_DEBUG=0.")
    SECRET_KEY = "django-insecure-dev-only-key-do-not-use-in-production"  # noqa: S105

ALLOWED_HOSTS = [host.strip() for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if host.strip()]

# Maksymalny rozmiar body żądania do kolektora (bajty).
ZEBRATRACK_MAX_BODY = 128 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = ZEBRATRACK_MAX_BODY
DATA_UPLOAD_MAX_NUMBER_FIELDS = 100

# Publiczny adres backendu wstrzykiwany do skryptu zebratrack.js (np. https://analytics.example.pl).
# Pusty: adres to https:// + host żądania (skrypt akceptuje tylko https).
ZEBRATRACK_PUBLIC_URL = public_url(os.environ.get("ZEBRATRACK_PUBLIC_URL", ""))
# Ile sekund przeglądarka trzyma skrypt w cache, zanim zapyta ponownie (z ETag, zwykle 304).
ZEBRATRACK_SCRIPT_MAX_AGE = 3600

# Audyt SEO: crawler uruchamiany z crona (`manage.py crawl_seo`); blokada w pliku chroni przed nakładaniem się.
SEO_CRAWL_LOCK_FILE = os.environ.get(
    "SEO_CRAWL_LOCK_FILE", os.path.join(tempfile.gettempdir(), "zebratrack-crawl-seo.lock")
)
# Co ile dni powtarzać crawl witryny, dla której audyt uruchomiono ręcznie.
SEO_CRAWL_INTERVAL_DAYS = int(os.environ.get("SEO_CRAWL_INTERVAL_DAYS", "7"))
# Przerwa między żądaniami do jednej witryny (sekundy), żeby nie obciążać serwera klienta.
SEO_CRAWL_DELAY = float(os.environ.get("SEO_CRAWL_DELAY", "0.5"))
# Tylko do lokalnych testów: pozwala crawlować adresy w sieci prywatnej (np. http://127.0.0.1).
SEO_CRAWL_ALLOW_PRIVATE = env_bool("SEO_CRAWL_ALLOW_PRIVATE", False)

# Google Search Console: ścieżka do klucza JSON konta usługi (sekret, trzymaj go poza katalogiem projektu).
GSC_CREDENTIALS_FILE = os.environ.get("GSC_CREDENTIALS_FILE", "")
# Blokada komendy `manage.py sync_search_console` uruchamianej z crona.
GSC_SYNC_LOCK_FILE = os.environ.get(
    "GSC_SYNC_LOCK_FILE", os.path.join(tempfile.gettempdir(), "zebratrack-sync-gsc.lock")
)

INSTALLED_APPS = [
    # Unfold musi być przed django.contrib.admin, aby nadpisać jego szablony.
    "unfold",
    "unfold.contrib.filters",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.tracking",
    "apps.healthcheck",
    "apps.analytics",
    "apps.seo",
    "apps.searchconsole",
    "apps.accounts",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Baza danych: PostgreSQL, gdy ustawiono POSTGRES_DB; w przeciwnym razie SQLite (development).
if os.environ.get("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ.get("POSTGRES_USER", ""),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
            # Trwałe połączenia: proces Passengera nie łączy się z DB od nowa przy każdym żądaniu.
            "CONN_MAX_AGE": int(os.environ.get("POSTGRES_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": ({"sslmode": os.environ["POSTGRES_SSLMODE"]} if os.environ.get("POSTGRES_SSLMODE") else {}),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pl"
# Polskie napisy django-unfold (biblioteka ma tylko angielskie).
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Europe/Warsaw"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Panel administracyjny (django-unfold).
UNFOLD = {
    "SITE_TITLE": "ZebraTrack",
    "SITE_HEADER": "ZebraTrack",
    "SITE_SUBHEADER": "Dane analityczne",
    "SITE_SYMBOL": "monitoring",
    # Kolory: stonowany, stalowy granat zamiast domyślnego fioletu Unfolda.
    "COLORS": {
        "primary": {
            "50": "oklch(97.5% .01 248)",
            "100": "oklch(94.5% .022 248)",
            "200": "oklch(88.5% .042 248)",
            "300": "oklch(80.5% .07 248)",
            "400": "oklch(71.5% .095 248)",
            "500": "oklch(63.5% .105 248)",
            "600": "oklch(49.5% .1 248)",
            "700": "oklch(42.5% .085 248)",
            "800": "oklch(36.5% .068 248)",
            "900": "oklch(31.5% .052 248)",
            "950": "oklch(24% .04 248)",
        },
        # Przygaszone tła i napisy plakietek; odcienie 500 (wykresy) zostają z Unfolda.
        "red": {
            "100": "oklch(95% .016 25)",
            "300": "oklch(81% .055 25)",
            "400": "oklch(74% .085 25)",
            "600": "oklch(52% .125 25)",
            "700": "oklch(46% .09 25)",
        },
        "orange": {
            "100": "oklch(95.5% .02 62)",
            "300": "oklch(82% .05 62)",
            "400": "oklch(76% .07 62)",
            "700": "oklch(47% .065 62)",
        },
        "green": {
            "100": "oklch(95.5% .016 160)",
            "300": "oklch(82% .045 160)",
            "400": "oklch(75% .065 160)",
            "700": "oklch(45% .055 160)",
        },
        "blue": {
            "100": "oklch(95.5% .008 248)",
            "300": "oklch(81% .03 248)",
            "400": "oklch(74% .045 248)",
            "700": "oklch(46% .04 248)",
        },
    },
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": False,
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": [
            {
                "title": "Konfiguracja",
                "items": [
                    {
                        "title": "Projekty",
                        "icon": "folder",
                        "link": reverse_lazy("admin:tracking_project_changelist"),
                    },
                    {
                        "title": "Search Console",
                        "icon": "add_link",
                        "link": reverse_lazy("searchconsole:properties"),
                        "permission": lambda request: request.user.has_perm("searchconsole.view_searchconsoleproperty"),
                    },
                ],
            },
            {
                "title": "Analiza",
                "separator": True,
                "items": [
                    {
                        "title": "Analiza SEO",
                        "icon": "query_stats",
                        "link": reverse_lazy("analytics:seo_dashboard"),
                        "permission": lambda request: request.user.has_perm("tracking.view_project"),
                    },
                    {
                        "title": "Skuteczność w Google",
                        "icon": "travel_explore",
                        "link": reverse_lazy("searchconsole:performance"),
                        "permission": lambda request: request.user.has_perm("tracking.view_project"),
                    },
                    {
                        "title": "Indeksowanie w Google",
                        "icon": "manage_search",
                        "link": reverse_lazy("searchconsole:indexing"),
                        "permission": lambda request: request.user.has_perm("tracking.view_project"),
                    },
                    {
                        "title": "Linki z Google",
                        "icon": "link",
                        "link": reverse_lazy("searchconsole:links"),
                        "permission": lambda request: request.user.has_perm("tracking.view_project"),
                    },
                    {
                        "title": "Audyt SEO",
                        "icon": "fact_check",
                        "link": reverse_lazy("seo_panel:audit"),
                        "permission": lambda request: request.user.has_perm("tracking.view_project"),
                    },
                    {
                        "title": "Problemy SEO",
                        "icon": "report",
                        "link": reverse_lazy("admin:seo_seoissue_changelist"),
                        "permission": lambda request: request.user.has_perm("seo.view_seoissue"),
                    },
                ],
            },
            {
                "title": "Zdarzenia",
                "separator": True,
                "items": [
                    {
                        "title": "Odsłony",
                        "icon": "visibility",
                        "link": reverse_lazy("admin:tracking_pageview_changelist"),
                    },
                    {
                        "title": "Wizyty z reklam",
                        "icon": "campaign",
                        "link": reverse_lazy("admin:tracking_advisit_changelist"),
                    },
                    {
                        "title": "Konwersje",
                        "icon": "shopping_cart",
                        "link": reverse_lazy("admin:tracking_conversion_changelist"),
                    },
                    {
                        "title": "Pozycje konwersji",
                        "icon": "list_alt",
                        "link": reverse_lazy("admin:tracking_conversionitem_changelist"),
                    },
                    {
                        "title": "Ślady Booksy",
                        "icon": "route",
                        "link": reverse_lazy("admin:tracking_booksytrace_changelist"),
                    },
                ],
            },
            {
                "title": "Użytkownicy",
                "separator": True,
                "items": [
                    {
                        "title": "Użytkownicy",
                        "icon": "person",
                        "link": reverse_lazy("admin:auth_user_changelist"),
                        "permission": lambda request: request.user.has_perm("auth.view_user"),
                    },
                    {
                        "title": "Grupy",
                        "icon": "group",
                        "link": reverse_lazy("admin:auth_group_changelist"),
                        "permission": lambda request: request.user.has_perm("auth.view_group"),
                    },
                ],
            },
        ],
    },
}

# Ustawienia bezpieczeństwa włączane poza trybem DEBUG (patrz `manage.py check --deploy`).
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_CONTENT_TYPE_NOSNIFF = True
    if env_bool("DJANGO_TRUST_PROXY_HTTPS", False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")


STATIC_ROOT = os.path.join(BASE_DIR, "public", "static")
MEDIA_ROOT = os.path.join(BASE_DIR, "public", "media")
