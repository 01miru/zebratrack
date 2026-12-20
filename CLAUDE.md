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
- Każdy serwis dziedziczy po `BaseService[T]` (`services/base.py`): dane wejściowe w `__init__`, logika w `execute()`,
  wywołanie przez `Serwis.call(...)`.
- Serwisy nie znają HTTP (nie przyjmują `HttpRequest`, nie zwracają `HttpResponse`); błędy zgłaszają wyjątkami
  (`services/exceptions.py` lub `InputError`), które widok mapuje na statusy.

## Złożoność cyklomatyczna

- Limit McCabe: **8** na funkcję/metodę (`[tool.ruff.lint.mccabe]` w `pyproject.toml`, reguła `C901`).
- Przekroczenie rozbij na mniejsze metody; nie podnoś limitu i nie dodawaj `# noqa: C901` bez uzasadnienia.
- Sprawdzenie: `uv run ruff check .` (część standardowego zestawu kontroli).

## Kontrola przed zakończeniem pracy

```bash
uv run ruff check .
uv run ruff format --check .
uv run python manage.py test
```

## Struktura widoków

- Każda aplikacja ma pakiet `views/`, a w nim **jeden widok na plik** (np. `views/pageview.py` → `PageViewView`).
  Klasę bazową trzymaj w osobnym pliku (np. `collector.py`), a funkcje pomocnicze w module `helpers.py` aplikacji (`apps/<app>/helpers.py`, poza pakietem `views/`).
- Widoki eksportuj w `views/__init__.py` (import + `__all__`), a `urls.py` korzysta z `from . import views`.
- Nie importuj widoków w `__init__.py` samej aplikacji (`apps/<app>/__init__.py`) — załadowałoby to modele przed
  gotowością rejestru aplikacji Django.
- Osobne odpowiedzialności to osobne aplikacje (np. `apps/healthcheck` dla `/health/`, nie w `config/urls.py`).
