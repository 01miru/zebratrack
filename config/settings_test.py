"""Ustawienia Django dla testów (pytest).

Rozszerzają `config.settings` o konfigurację nastawioną na szybkość:
baza SQLite w pamięci i szybkie (niebezpieczne) haszowanie haseł.
Nie używać poza testami.
"""

from config.settings import *  # noqa: F403

# Baza w pamięci niezależnie od zmiennych środowiskowych (np. POSTGRES_DB).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Szybki hasher – domyślny PBKDF2 celowo jest wolny i spowalnia tworzenie użytkowników w testach.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Crawler w testach nie czeka między żądaniami.
SEO_CRAWL_DELAY = 0

# Testy nie używają prawdziwego klucza Google z .env.
GSC_CREDENTIALS_FILE = ""
