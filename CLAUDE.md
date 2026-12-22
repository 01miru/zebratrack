# Reguły repozytorium ZebraTrack

## Widoki

- Widoki w aplikacjach (`apps/*/views.py`) są **klasowe** (`django.views.View` i pochodne), nie funkcyjne.
- Widoki są cienkie: obsługują tylko warstwę HTTP (nagłówki, metoda, format/rozmiar żądania, mapowanie wyjątków na
  statusy). Logika biznesowa należy do warstwy serwisów.
- Wspólną logikę HTTP umieszczaj w klasie bazowej (np. `CollectorView` w `apps/tracking/views/collector.py`), a podklasy
  ustawiają tylko to, co się różni (np. `service_class`).
- W `urls.py` używaj `NazwaWidoku.as_view()`.
- `csrf_exempt` stosuj wyłącznie przez `@method_decorator(csrf_exempt, name="dispatch")` na klasie.
- Nowe publiczne endpointy zbierające dane dziedziczą po `CollectorView`, a ich logika po `CollectorService`.

## Serwisy

- Każda aplikacja z logiką biznesową ma pakiet `services/`, **jeden serwis na plik** (np. `services/pageview.py` →
  `PageViewService`), eksportowany w `services/__init__.py` (import + `__all__`).
- Każdy serwis dziedziczy po `BaseService[T]` (`apps/tracking/services/base.py`, import
  `from apps.tracking.services import BaseService`): dane wejściowe w `__init__`, logika w `execute()`,
  wywołanie przez `Serwis.call(...)`.
- Serwisy nie znają HTTP (nie przyjmują `HttpRequest`, nie zwracają `HttpResponse`); błędy zgłaszają wyjątkami
  (`services/exceptions.py` lub `InputError`), które widok mapuje na statusy.

## Modele

- Modele aplikacji trzymaj w pakiecie `models/`, **jeden model na plik** (nazwa pliku w snake_case od klasy, np.
  `models/bot_visit.py` → `BotVisit`). Abstrakcyjne bazy (np. `CollectedEvent`) też mają osobne pliki.
- Eksportuj je w `models/__init__.py` (import + `__all__`), a w kodzie importuj z pakietu
  (`from apps.tracking.models import PageView`, `from ..models import PageView`), nie z pojedynczych modułów.

## Złożoność cyklomatyczna

- Limit McCabe: **8** na funkcję/metodę (`[tool.ruff.lint.mccabe]` w `pyproject.toml`, reguła `C901`).
- Przekroczenie rozbij na mniejsze metody; nie podnoś limitu i nie dodawaj `# noqa: C901` bez uzasadnienia.
- Sprawdzenie: `uv run ruff check .` (część standardowego zestawu kontroli).

## Testy

- Testy piszemy w **pytest** (`pytest-django`): funkcje `test_*` i fixture'y, a nie klasy `TestCase`; dostęp do bazy przez
  `@pytest.mark.django_db` (lub `pytestmark` w module), warianty danych przez `@pytest.mark.parametrize`, a nie pętle
  ani `subTest`.
- Każda aplikacja ma pakiet `tests/` (z `__init__.py`), nigdy pojedynczy plik `tests.py`.
- Struktura `tests/` odwzorowuje strukturę kodu, a każda funkcjonalność jest testowana osobno:
  - `tests/services/test_<moduł>.py` – serwisy wywoływane bezpośrednio (`Serwis.call(...)`), bez HTTP;
  - `tests/views/test_<moduł>.py` – warstwa HTTP przez klienta testowego (statusy, nagłówki, uprawnienia, szablony);
  - `tests/test_<moduł>.py` dla pozostałych modułów aplikacji (`test_validation.py`, `test_models.py`, `test_forms.py`,
    `test_helpers.py`, `test_urls.py`, `test_admin.py`, `test_commands.py` itd.).
- Każdy podpakiet testów ma `__init__.py`. Wspólne fixture'y trzymaj w `conftest.py` na najniższym wspólnym poziomie
  (`tests/conftest.py`, `tests/views/conftest.py`), a nie kopiuj ich między plikami.
- Testy widoków nie sprawdzają szczegółów logiki biznesowej (należą do testów serwisów); testy serwisów nie używają
  klienta HTTP.
- Uruchomienie: `uv run pytest` (konfiguracja w `[tool.pytest.ini_options]` w `pyproject.toml`).

## Typowanie

- Kod przechodzi `uv run pyright` bez błędów (tryb `basic`, konfiguracja w `[tool.pyright]` w `pyproject.toml`).
- Atrybuty tworzone przez Django (`<fk>_id`, `get_<pole>_display`, relacje odwrotne) deklaruj w modelu samą adnotacją,
  np. `origins: RelatedManager[ProjectOrigin]`, z importami potrzebnymi tylko typom pod `if TYPE_CHECKING:`.
- Błędy wyciszaj tylko punktowo, z nazwą reguły i powodem: `# pyright: ignore[reportXxx]  # dlaczego`.

## Zakres pracy i weryfikacja

- Rób to, o co proszę. Inne zauważone problemy wypisz na końcu, ale ich nie ruszaj.
- W trakcie pracy uruchamiaj testy zmienianego modułu, a pełną kontrolę (niżej) raz, na końcu. Nie powtarzaj
  przechodzących testów i nie rób benchmarków bez prośby.
- Przy migracjach, zabezpieczeniach crawlera (SSRF) i błędach trudnych do odtworzenia sprawdzaj tyle, ile trzeba.
- Na końcu napisz, czego nie udało się sprawdzić.
- `deploy.sh` wysyła pliki prosto na serwer produkcyjny: uruchamiaj go tylko na wyraźną prośbę.

## Kontrola przed zakończeniem pracy

```bash
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```

## Struktura widoków

- Każda aplikacja ma pakiet `views/`, a w nim **jeden widok na plik** (np. `views/pageview.py` → `PageViewView`).
  Klasę bazową trzymaj w osobnym pliku (np. `collector.py`), a funkcje pomocnicze w module `helpers.py` aplikacji (`apps/<app>/helpers.py`, poza pakietem `views/`).
- Widoki eksportuj w `views/__init__.py` (import + `__all__`), a `urls.py` korzysta z `from . import views`.
- Nie importuj widoków w `__init__.py` samej aplikacji (`apps/<app>/__init__.py`) — załadowałoby to modele przed
  gotowością rejestru aplikacji Django.
- Osobne odpowiedzialności to osobne aplikacje (np. `apps/healthcheck` dla `/health/`, nie w `config/urls.py`).

## Audyt SEO (`apps/seo`)

- Crawler (`apps/seo/crawler/`) czyta mapę witryny (robots.txt → `Sitemap:`, potem `/sitemap.xml` itd.) i pobiera
  strony bez podążania za przekierowaniami, z blokadą adresów prywatnych (SSRF). Dane z HTML trafiają do `SeoPage`.
- Kolejką jest model `SeoCrawl`: panel (`/admin/audyt-seo/`) dodaje crawl, a komenda `manage.py crawl_seo`
  (cron, np. co 5 min, z `--max-seconds` krótszym niż odstęp) przetwarza go pod blokadą pliku `SEO_CRAWL_LOCK_FILE`.
  Crawl przerwany limitem czasu zostaje `running` i jest wznawiany. Witryny audytowane choć raz są crawlowane
  ponownie co `SEO_CRAWL_INTERVAL_DAYS`.
- Reguły audytu są w `apps/seo/rules/` (progi w `thresholds.py`): reguły stron (`PAGE_RULES`) działają po pobraniu
  strony, reguły całej witryny (`SITE_RULES`, duplikaty) przy zakończeniu crawla. Nowa reguła = klasa reguły
  + wartość w `SeoIssue.Rule` + wpis w rejestrze w `rules/__init__.py`.
- Testy nie wykonują żądań sieciowych: fixture `site` (`apps/seo/tests/conftest.py`) podmienia `crawler.fetch`.
