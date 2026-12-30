# ZebraTrack — backend Django

Samodzielny kolektor danych dla skryptu ZebraTrack. Odbiera żądania HTTPS POST
wysyłane przez przeglądarkę, waliduje je i zapisuje do bazy. Nie wymaga PHP.

## 1. Uruchomienie lokalne

Wymagania: Python 3.14 oraz [uv](https://docs.astral.sh/uv/).

```bash
uv sync                      # tworzy .venv i instaluje zależności (z grupą dev)
source .venv/bin/activate    # Windows PowerShell: .venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

### Edytor: Pylance (VS Code)

Projekt jest przygotowany pod Pylance (rozszerzenie *Python* + *Pylance*).
Konfiguracja jest w repozytorium:

- `.vscode/settings.json` — interpreter `.venv`, tryb sprawdzania `basic`,
  pytest i formatowanie Ruff przy zapisie (wymaga rozszerzenia *Ruff*),
- `[tool.pyright]` w `pyproject.toml` — te same ustawienia dla Pylance/pyright,
- `django-stubs` (grupa dev) — typy Django dla podpowiedzi i analizy modeli.

Po `uv sync` wybierz interpreter `.venv` (Ctrl+Shift+P → *Python: Select
Interpreter*), a w razie problemów *Developer: Reload Window*.

Dane lokalne zapisywane są w pliku db.sqlite3. Panel admina:
http://127.0.0.1:8000/admin/. Sprawdzenie procesu:
http://127.0.0.1:8000/health/ (nie jest to test połączenia z bazą).

## 2. Dodaj projekt i jego domenę

```bash
python manage.py create_tracking_project "Mój sklep" --origin https://sklep.example.pl --origin https://www.sklep.example.pl
```

Zastąp przykładowe domeny własnymi. Komenda wypisze ID projektu.
Możesz też utworzyć projekt i dodać dozwolone Origin w panelu Django.
Origin to protokół + domena i ewentualny port; bez ścieżki.
Każdy projekt ma własną listę dozwolonych witryn.

## 3. Podłącz skrypt

Skrypt jest serwowany przez backend osobno dla każdego projektu:
`/collect/zebratrack/<klucz publiczny>.js` (losowy klucz projektu zamiast
kolejnego ID, żeby nie dało się wyliczyć adresów innych projektów; stary adres
`/collect/zebratrack/<ID>.js` nadal działa). Backend wstawia w nim adres API,
ID projektu i tryb prywatności ustawiony w panelu (pole *Tryb prywatności*),
a całość minifikuje i kompresuje gzipem. Gotowy tag do skopiowania jest
na stronie projektu w panelu admina (po dodaniu projektu panel od razu
na nią przechodzi), np.:

```html
<script>window._ztq=window._ztq||[];["Consent","Purchase","AddToCart"].forEach(function(n){var f="zebraTrack"+n;window[f]=window[f]||function(o){window._ztq.push([n.toLowerCase(),o])};});</script>
<script async src="https://analytics.example.pl/collect/zebratrack/Xk3v9QpL2mTzR8wYb1Nc0A.js"></script>
```

Pierwszy, krótki skrypt to stub API: dzięki niemu `zebraTrackConsent(...)`,
`zebraTrackPurchase(...)` i `zebraTrackAddToCart(...)` można wywołać od razu
(np. z kodu inline albo callbacku CMP), zanim skrypt `async` się załaduje.
Wywołania trafiają do kolejki `window._ztq`, a tracker wykonuje je po
załadowaniu. Wklejaj oba tagi razem i stub zawsze przed tagiem `async`.

Adres API w skrypcie pochodzi ze zmiennej `ZEBRATRACK_PUBLIC_URL`
(np. `https://analytics.example.pl`). Musi to być adres `https://` bez
query i fragmentu, inaczej backend nie wystartuje. Gdy zmiennej brak,
backend używa `https://` i hosta z żądania.

**Cache i wersje:** przeglądarka trzyma skrypt przez godzinę
(`ZEBRATRACK_SCRIPT_MAX_AGE`), a potem sprawdza go po ETag i zwykle dostaje
304. Szablon skryptu leży w `apps/tracking/assets/zebratrack.js`. Jego
wersja to skrót treści pliku: widać ją w nagłówku `X-ZebraTrack-Version`,
w pierwszym komentarzu skryptu i w panelu. Po zmianie szablonu i restarcie
backendu nowa wersja dotrze na strony najpóźniej po godzinie, bez zmiany
wklejonych tagów. Znaczników `__ZT_…__` w `CONFIG` szablonu nie usuwaj:
backend w nie wstawia konfigurację.

**Migracja ze starych adresów:** wcześniejsze wersje używały ścieżek
/api/pageview-track.php, /api/ads-track.php, /api/conversion-track.php
i /api/booksy-trace.php. Backend ich już nie obsługuje (zwracają 404, a dane
giną bez błędu w przeglądarce). Przed wdrożeniem tej wersji zastąp wszystkie
osadzone kopie skryptu (GTM, szablony stron) tagiem z panelu admina, a po
wdrożeniu sprawdź w panelu, że z każdej witryny napływają nowe zdarzenia.

Frontend wymaga rzeczywistego adresu HTTPS API. Lokalny serwer runserver
obsługuje HTTP; testy lokalne wykonuj curl, a integrację przeglądarkową
przez prawidłowo skonfigurowany serwer HTTPS. Tryb consent wysyła
zdarzenia dopiero po uzyskaniu zgody. Własny banner może wywołać
window.zebraTrackConsent(true) przy zgodzie i false przy odmowie/cofnięciu.
Nie włączaj trybu standard bez zweryfikowania wymagań prywatności.

### Boty AI (WordPress, PrestaShop)

Boty AI (GPTBot, ChatGPT-User, ClaudeBot, PerplexityBot…) nie uruchamiają
JavaScriptu, więc skrypt ich nie widzi. Na stronach WordPress liczy je wtyczka
`integrations/wordpress/zebratrack-ai-bots` (instrukcja w jej README). Wtyczka
wysyła zgłoszenia z serwera na `POST /collect/bot` i uwierzytelnia się
kluczem serwerowym projektu, widocznym na stronie projektu w panelu. Wyniki są
w sekcji „Boty AI” panelu Analiza SEO.

Moduł `integrations/prestashop/zebratrackaibots` dla PrestaShop od 1.7.6 do 9.x
wymaga PHP 7.1 lub nowszego i rozszerzenia cURL. Z panelu projektu można pobrać ZIP
z gotową konfiguracją. Instrukcja jest w [README modułu](integrations/prestashop/zebratrackaibots/README.md).

## 4. API

Każdy endpoint przyjmuje POST application/x-www-form-urlencoded.
Wymagane: nagłówek Origin odpowiadający dozwolonej domenie projektu,
project_id, session_id oraz url (adres strony o tym samym Origin).
Żądanie nie wymaga cookies ani tokenu CSRF. CORS dopuszcza wyłącznie
domeny z listy konkretnego projektu. Są to publiczne endpointy zapisu,
a nie uwierzytelnione endpointy płatności.

| Endpoint | Pozostałe pola |
|---|---|
| /collect/pageview | visitor_id, ad_session_id, referrer, title, event=pageview/leave |
| /collect/ads | referrer, utm_source, utm_medium, utm_campaign, utm_content, utm_term, utm_id, gclid, fbclid, msclkid, ttclid, dclid, twclid, srsltid |
| /collect/conversion | visitor_id, ad_session_id, event_type, event_value, event_label, items (tablica JSON, najwyżej 50 produktów) |
| /collect/booksy | w, trace (wysokości oddzielone przecinkiem), done (1/0/puste), steps (time,login) |

**Ważne:** w endpointcie reklamowym pole session_id to identyfikator
sesji reklamowej AD_SESSION_ID, a nie zwykła sesja. Powiązanie:
AdVisit.session_id = Conversion.ad_session_id i PageView.ad_session_id
w obrębie tego samego projektu. Nie łącz rekordów różnych projektów.

API zwraca HTTP 201 wraz z {"ok":true,"id":...} po zapisaniu danych.
Błędy: 400 (walidacja), 403 (projekt/domena), 405 (metoda),
413 (limity), 415 (typ treści). OPTIONS obsługuje CORS. Dopuszczalny
rozmiar żądania 128 KiB, maksymalnie 100 parametrów.
Nie ma automatycznego ponawiania wygasłych żądań.

### Przykładowe lokalne testy curl (Linux/macOS)

Zakładamy projekt o ID 1 i dozwolony Origin https://sklep.example.pl.

```bash
curl -i http://127.0.0.1:8000/collect/pageview \
  -H 'Origin: https://sklep.example.pl' \
  --data-urlencode 'project_id=1' \
  --data-urlencode 'url=https://sklep.example.pl/produkt?utm_source=google' \
  --data-urlencode 'session_id=s_demo' \
  --data-urlencode 'visitor_id=v_demo' \
  --data-urlencode 'ad_session_id=ad_demo' \
  --data-urlencode 'title=Produkt' \
  --data-urlencode 'event=pageview'

curl -i http://127.0.0.1:8000/collect/ads \
  -H 'Origin: https://sklep.example.pl' \
  --data-urlencode 'project_id=1' \
  --data-urlencode 'url=https://sklep.example.pl/?utm_source=google' \
  --data-urlencode 'session_id=ad_demo' \
  --data-urlencode 'utm_source=google' \
  --data-urlencode 'utm_campaign=test' \
  --data-urlencode 'gclid=test-click-id'

curl -i http://127.0.0.1:8000/collect/conversion \
  -H 'Origin: https://sklep.example.pl' \
  --data-urlencode 'project_id=1' \
  --data-urlencode 'url=https://sklep.example.pl/dziekujemy' \
  --data-urlencode 'session_id=s_demo' \
  --data-urlencode 'visitor_id=v_demo' \
  --data-urlencode 'ad_session_id=ad_demo' \
  --data-urlencode 'event_type=purchase' \
  --data-urlencode 'event_value=199.90' \
  --data-urlencode 'event_label=PLN 199.90 #12345' \
  --data-urlencode 'items=[{"id":"P1","vid":"V1","name":"Koszulka","variant":"M","price":99.95,"qty":2}]'

curl -i http://127.0.0.1:8000/collect/booksy \
  -H 'Origin: https://sklep.example.pl' \
  --data-urlencode 'project_id=1' \
  --data-urlencode 'url=https://sklep.example.pl/rezerwacje' \
  --data-urlencode 'session_id=s_demo' \
  --data-urlencode 'w=800' \
  --data-urlencode 'trace=1600,850,650' \
  --data-urlencode 'steps=time,login' \
  --data-urlencode 'done=1'
```

## 5. Struktura danych

| Model (tabela Django) | Obszar |
|---|---|
| Project (tracking_project) | konfiguracja projektu, aktywność |
| ProjectOrigin (tracking_projectorigin) | dozwolone Origin danego projektu |
| PageView (tracking_pageview) | odsłony i leave, tytuł, referrer, źródło, identyfikatory |
| AdVisit (tracking_advisit) | kampanie, parametry UTM i click ID |
| Conversion (tracking_conversion) | typ, wartość, etykieta, kwota, waluta, referencja zamówienia |
| ConversionItem (tracking_conversionitem) | pozycje konwersji, ID i wariant, nazwa, cena jednostkowa, ilość, URL produktu |
| BooksyTrace (tracking_booksytrace) | wymiary, etapy, stan rezerwacji |
| SeoCrawl (seo_seocrawl) | kolejka i historia crawli audytu SEO (witryna, stan, postęp, błąd) |
| SeoPage (seo_seopage) | adres z mapy witryny i dane z HTML: kod HTTP, tytuł, opis, H1, canonical, noindex, słowa, obrazy, typy danych strukturalnych |
| SeoIssue (seo_seoissue) | problemy SEO stron: reguła, priorytet, szczegóły, ignorowanie, data rozwiązania |

Wszystkie rekordy zdarzeń mają czas odebrania przez serwer i klucz
obcy projektu. Konwersja i jej produkty zapisywane są w jednej
transakcji. Ceny i ilości są zapisane przez DecimalField (4 miejsca
po przecinku), a oryginalna wartość konwersji pozostaje również tekstem.
Kwota zakupu i waluta są danymi zgłoszonymi przez przeglądarkę. Waluta
i numer zamówienia są parsowane pomocniczo z etykiety, jeśli są dostępne.

Obsługiwane typy konwersji: phone_click, email_click, ai_button,
external_link, social_exit, booking_click, booking_complete,
booking_step, add_to_cart, purchase, form_submit, checkout_step, account_form.

Zadbano o indeksy czasu, projektu, sesji oraz identyfikatora reklamowego.
Prosta klasyfikacja odsłon rozróżnia ad_signal (sam sygnał kliknięcia,
nie dowód płatnej reklamy), campaign, ai, internal, direct, referral.
Panel /admin/ wyświetla wszystkie modele, z filtrami i wyszukiwaniem.
Konta staff z nadanym dostępem do modeli widzą wszystkie projekty;
to nie jest panel klientów z izolacją użytkowników na poziomie projektu.

### Analiza SEO

Strona /admin/analytics/seo/ (menu „Analiza” → „Analiza SEO” albo link
w liście projektów) pokazuje raport dla wybranego projektu za ostatnie
7, 14, 28 lub 90 dni, z porównaniem KPI do poprzedniego okresu: sesje,
odsłony, odwiedzający, ruch z wyszukiwarek i asystentów AI, odrzucenia,
konwersje, trend dzienny wg kanału, strony docelowe, wyszukiwarki,
domeny odsyłające, konwersje wg kanału wejścia i audyt tytułów (brak,
duplikaty, zmienne, ponad 60 znaków). Wymaga uprawnienia
tracking.view_project.

Wyszukiwarki i social media są rozpoznawane podczas generowania raportu
po hoście odsyłającym rekordów referral (apps/analytics/channels.py),
więc obejmuje to także dane zebrane wcześniej. Sesja to session_id
trackera; jej kanał i strona wejścia wynikają z pierwszej odsłony
w okresie. Wykresy korzystają z Chart.js wbudowanego w django-unfold.

### Raport PDF dla klienta

W panelu **Analiza → Analiza SEO** wybierz projekt i ostatnie 7, 14, 28 lub 90 dni,
a następnie kliknij **Pobierz PDF**. Przycisk korzysta bezpośrednio z pól
formularza. Raport wymaga tego samego uprawnienia `tracking.view_project`
co widok analizy.

Pierwsza strona zawiera porównanie z poprzednim okresem tej samej długości,
wykres dzienny oraz kanały ruchu. Druga pokazuje najczęstsze strony wejścia,
konwersje, ruch z AI i bieżący stan audytu SEO. Okres obejmuje również
dzisiejszy, jeszcze niepełny dzień. Pobranie PDF nie uruchamia nowego audytu.

Przykładowy raport na fikcyjnych danych można obejrzeć na dwóch obrazach
[Ruch i wyniki](docs/raport-seo/strona-1.png) oraz
[Strony i działania](docs/raport-seo/strona-2.png).

ReportLab generuje plik w pamięci, z dołączonymi do projektu fontami DejaVu Sans
(`apps/analytics/fonts/`). Po aktualizacji zależności nie trzeba instalować
przeglądarki ani fontów systemowych na serwerze.

### Audyt SEO

Strona /admin/audyt-seo/ (menu „Analiza” → „Audyt SEO”) sprawdza witryny
projektu crawlerem. Przy każdej dozwolonej witrynie projektu jest przycisk
„Uruchom audyt” (wymaga uprawnienia seo.add_seocrawl), który dodaje crawl
do kolejki. Crawl wykonuje komenda `crawl_seo` uruchamiana z crona
(sekcja 6), więc wyniki pojawiają się po jej najbliższym przebiegu.
Witryny audytowane choć raz są crawlowane ponownie co
`SEO_CRAWL_INTERVAL_DAYS` dni (domyślnie 7).

Crawler (apps/seo/crawler/):

- czyta mapę witryny: wiersze `Sitemap:` z robots.txt, a gdy ich nie ma,
  /sitemap.xml, /sitemap_index.xml i /wp-sitemap.xml; rozwija indeksy map
  i mapy .gz, pomija adresy spoza witryny, najwyżej 5000 stron na crawl;
- pobiera strony biblioteką requests po kolei, z przerwą `SEO_CRAWL_DELAY`
  między żądaniami, bez podążania za przekierowaniami, z limitem 3 MB
  na stronę i User-Agentem `ZebraTrackBot/1.0`;
- nie łączy się z adresami w sieci prywatnej (127.0.0.1, 10.x, 169.254.x
  itd.), żeby Origin wpisany w panelu nie prowadził do usług serwera;
- z robots.txt bierze tylko adresy map (nie respektuje `Disallow`, bo
  audytuje witryny klientów za ich zgodą);
- nie uruchamia JavaScriptu: strony renderowane w przeglądarce będą
  wyglądały na puste (WordPress i PrestaShop renderują HTML na serwerze).

Reguły (apps/seo/rules/, progi w thresholds.py):

| Priorytet | Problemy |
|---|---|
| wysoki | błąd pobrania, błąd HTTP 4xx/5xx, noindex strony z mapy witryny, brak tytułu, brak meta description, powielony tytuł |
| średni | przekierowanie adresu z mapy, tytuł ponad 60 znaków, meta description ponad 160 znaków, powielony meta description, brak H1, canonical wskazujący inny adres, obrazy bez alt, niepoprawny JSON-LD, niepełne dane produktu w JSON-LD |
| niski | tytuł poniżej 30 znaków, meta description poniżej 70 znaków, kilka H1, mniej niż 150 słów treści, ścieżka adresu ponad 115 znaków, brak danych strukturalnych |

Reguły treści działają tylko na stronach HTML pobranych z kodem 200.
Liczba słów pomija skrypty, style, nagłówek, menu i stopkę strony.
Duplikaty są liczone w obrębie języka strony (atrybut `lang`) na koniec
crawla. Strony, których nie ma już w mapie witryny, są oznaczane jako
usunięte, a ich problemy jako rozwiązane. Problem, który zniknął przy
kolejnym crawlu, dostaje datę rozwiązania i zostaje w historii.

Audyt odczytuje dane strukturalne JSON-LD i mikrodane (te biblioteką extruct),
a wykryte typy (np. Product, Article) widać na liście stron. Produkt
w JSON-LD jest niepełny, gdy nie ma `name` albo żadnego z pól `offers`,
`review`, `aggregateRating`; sprawdzane są produkty z najwyższego poziomu
i z `@graph`, bez zagnieżdżonych, a pola produktów o tym samym `@id` są
łączone. W mikrodanych sprawdzane są tylko typy. JSON-LD jest czytany ściśle:
zbędny przecinek albo komentarz to „Niepoprawny JSON-LD”. Gdy strona ma ponad
3 MB albo mikrodanych nie da się odczytać, brak danych nie jest zgłaszany.
Audyt nie widzi RDFa ani danych dodawanych JavaScriptem (np. przez Google
Tag Manager), więc takie strony dostaną problem „Brak danych strukturalnych”.

Lista „Problemy SEO” (/admin/seo/seoissue/) ma filtry statusu (domyślnie
otwarte), projektu, reguły i priorytetu oraz akcje „Ignoruj” i „Przywróć”
(np. dla celowego noindex). Zignorowane problemy nie liczą się
w podsumowaniu. Kolejka i historia crawli są w /admin/seo/seocrawl/,
a dane stron w /admin/seo/seopage/.

### Google Search Console

Strona /admin/search-console/uslugi/ (menu „Konfiguracja” → „Search Console”)
podpina do projektu usługi Search Console, także te założone przez klienta.
ZebraTrack czyta dane jednym kontem usługi Google (service account), z zakresem tylko
do odczytu.

Konfiguracja (raz na instalację):

1. W Google Cloud Console utwórz projekt i włącz „Google Search Console API”.
2. Utwórz konto usługi (IAM → Service Accounts, bez ról) i pobierz klucz JSON.
3. Zapisz klucz na serwerze poza katalogiem projektu, z prawami 600, i podaj
   ścieżkę w `.env`: `GSC_CREDENTIALS_FILE=/sciezka/gsc.json`.

Dla każdej witryny właściciel usługi dodaje w Search Console e-mail konta
usługi (widać go w panelu) jako użytkownika z uprawnieniem „Pełne”. Usługa
pojawia się wtedy na liście do podpięcia, o ile obejmuje któryś Origin
projektu: usługa domenowa obejmuje subdomeny, a prefiks URL tylko ten sam
protokół i host. Podpinanie wymaga uprawnienia
searchconsole.add_searchconsoleproperty, odpinanie
searchconsole.delete_searchconsoleproperty. Odpięcie usuwa też pobrane
statystyki.

Statystyki pobiera komenda `sync_search_console` uruchamiana z crona
(sekcja 6): raz na dobę ostatnie 10 dni (Google publikuje dane po 2-3 dniach),
a w pozostałym czasie historię dzień po dniu wstecz, do 16 miesięcy. Dane
trafiają do dwóch tabel: `PagePerformance` (kliknięcia, wyświetlenia i średnia
pozycja strony w danym dniu) i `QueryPerformance` (to samo w podziale na
frazy). Google ukrywa rzadkie frazy, więc suma fraz bywa niższa niż wynik
strony, i zwraca najwyżej 50 tys. wierszy na dzień. Zapisywane są tylko strony
z Originów projektu. Witrynę objętą kilkoma usługami pobiera usługa podpięta
najwcześniej, a dodanie Originu powoduje ponowne pobranie historii. Stan
i błędy synchronizacji widać na stronie Search Console.

Raport /admin/search-console/skutecznosc/ (menu „Analiza” → „Skuteczność
w Google”, uprawnienie tracking.view_project) pokazuje kliknięcia,
wyświetlenia, CTR, średnią pozycję oraz po 50 najważniejszych stron i fraz.
Kliknięcie strony zawęża raport do jej fraz. Okres kończy się ostatnim dniem
z danymi Google, a porównanie z poprzednim okresem pojawia się, gdy jego
historia jest już pobrana.

Raport /admin/search-console/indeksowanie/ pokazuje strony zindeksowane
i niezindeksowane z przyczynami podanymi przez Google. API nie udostępnia
gotowego raportu, więc ta sama komenda `sync_search_console` sprawdza po kolei
strony z mapy witryny (z audytu SEO, który trzeba najpierw uruchomić): do 1800
na dobę dla usługi, każdą co 7 dni. Liczby różnią się od raportu w Search
Console, bo Google uwzględnia też adresy spoza mapy witryny.

Linków API nie udostępnia wcale. Na stronie /admin/search-console/linki/
importuje się pliki CSV wyeksportowane z raportu „Linki” (uprawnienie
searchconsole.add_linkimport): linkujące witryny, linkowane strony, najnowsze
i przykładowe linki oraz linki wewnętrzne. Nowy plik zastępuje poprzedni tego
samego rodzaju. Google nie dokumentuje nagłówków tych plików, więc kolumny są
rozpoznawane po zawartości. Eksport tekstów linków nie jest obsługiwany.
Plik może mieć do 30 MB; taki rozmiar musi też przepuszczać serwer WWW.

## 6. PostgreSQL i produkcja

SQLite jest do lokalnego developmentu. Przy równoległym ruchu
zastosuj PostgreSQL (sterownik `psycopg` jest już w `requirements.txt`).
Django używa PostgreSQL, gdy ustawiona jest zmienna `POSTGRES_DB`;
bez niej po cichu wraca do pliku `db.sqlite3`.

Utwórz bazę i użytkownika, a konfigurację zapisz w pliku `.env`
w katalogu projektu (obok `manage.py`). Plik jest wczytywany w
`config/settings.py` i nie trafia do repozytorium. Zmienne ustawione
już w środowisku procesu (systemd, docker, panel hostingu) mają
pierwszeństwo przed `.env`.

```env
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=TU_WSTAW_WLASNY_DLUGI_LOSOWY_SEKRET
DJANGO_ALLOWED_HOSTS=analytics.example.pl
# Adres API wstawiany do skryptu
ZEBRATRACK_PUBLIC_URL=https://analytics.example.pl
POSTGRES_DB=zebratrack
POSTGRES_USER=zebratrack
POSTGRES_PASSWORD=TU_WLASNE_HASLO
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
# Dla zdalnego PostgreSQL z certyfikatem ustaw SSL odpowiednio do dostawcy.
# POSTGRES_SSLMODE=verify-full
# Audyt SEO (opcjonalne, wartości domyślne):
# SEO_CRAWL_LOCK_FILE=/tmp/zebratrack-crawl-seo.lock
# SEO_CRAWL_INTERVAL_DAYS=7
# SEO_CRAWL_DELAY=0.5
# Tylko lokalnie, do crawlowania http://127.0.0.1:
# SEO_CRAWL_ALLOW_PRIVATE=1
# Google Search Console (opcjonalne): klucz konta usługi, poza katalogiem projektu
# GSC_CREDENTIALS_FILE=/sciezka/gsc.json
# GSC_SYNC_LOCK_FILE=/tmp/zebratrack-sync-gsc.lock
```

Następnie:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check --deploy
gunicorn config.wsgi:application --bind 127.0.0.1:8000
```

Audyt SEO wymaga crona uruchamiającego crawler, np. co 5 minut:

```cron
*/5 * * * * cd /sciezka/do/projektu && .venv/bin/python manage.py crawl_seo --max-seconds 240
```

Komenda przetwarza kolejkę crawli przez `--max-seconds` sekund (ustaw mniej
niż odstęp crona) i przerywa pracę; niedokończony crawl kontynuuje następne
uruchomienie. Blokada pliku `SEO_CRAWL_LOCK_FILE` sprawia, że gdy poprzedni
przebieg jeszcze trwa, kolejny od razu się kończy. Plik blokady musi leżeć
na dysku lokalnym serwera, na którym działa cron. Klienci z Cloudflare lub
innym WAF mogą musieć dopuścić User-Agent `ZebraTrackBot`; zablokowany
crawler zgłosi na ich stronach błędy pobrania.

Dane z Google Search Console pobiera osobny wpis, np. co 30 minut:

```cron
*/30 * * * * cd /sciezka/do/projektu && .venv/bin/python manage.py sync_search_console --max-seconds 240
```

Częste uruchamianie przyspiesza tylko pobieranie historii; najnowsze dane
każdej usługi i tak są pobierane raz na dobę.

Uruchom Gunicorn za własnym reverse proxy z TLS, np. Nginx.
Proxy musi serwować /static/ bezpośrednio z katalogu staticfiles/
i kierować pozostałe ścieżki do Gunicorn. Jeśli proxy usuwa
przychodzące X-Forwarded-Proto i ustawia własny prawdziwy nagłówek,
ustaw DJANGO_TRUST_PROXY_HTTPS=1. Bez tego ustawienia przy terminacji
TLS na proxy automatyczne przekierowanie HTTPS może zapętlić żądania.
Nie ufaj nagłówkom ustawianym przez niezaufanych klientów.

Przed wystawieniem publicznym:
- skonfiguruj limity liczby żądań oraz rozmiaru body na reverse proxy
  (np. 128 KiB dla /collect/), monitoring i kopie zapasowe DB;
- zabezpiecz prywatny panel admina, konta staff, sekrety oraz dostęp do DB;
- skonfiguruj okres usuwania danych i procedury realizacji żądań użytkowników;
- dostosuj Content-Security-Policy connect-src na witrynie do adresu API;
- sprawdź zachowanie CMP, aktualizacje zależności i rzeczywistą integrację sklepów;
- dostosuj HSTS do własnej konfiguracji TLS i zweryfikuj wyniki check --deploy.

Nie zapisujemy adresu IP ani user agent. URL oczyszczamy z fragmentów
i parametrów poza listą marketingową, ale tytuły, ścieżki, etykiety
i wartości UTM nadal mogą zawierać dane osobowe przekazane przez klienta.
Weryfikacja Origin ogranicza ruch z obcych witryn w przeglądarce,
ale nie uwierzytelnia nadawcy poza przeglądarką: nagłówek i publiczny
ID projektu można podrobić. Dla ochrony przed nadużyciami potrzebny
jest rate limiting i monitoring. Nie należy traktować zgłoszenia
purchase jako niepodważalnego potwierdzenia zapłaty. Docelowo używaj
zweryfikowanych eventów serwerowych i uwierzytelnionych webhooków,
jeśli rozliczasz przychód lub prowizję. Backend celowo zachowuje wszystkie
zaakceptowane zdarzenia; nie eliminuje identycznych żądań według zgadywanej
sygnatury (mogą oznaczać odrębne kliknięcia), nie ma event_id z istniejącego JS.
Nie ma też gotowych raportów BI ani infrastruktury kolejkowej (crawler
audytu SEO korzysta z tabeli `SeoCrawl` jako kolejki i z crona).

## 7. Testy

```bash
uv run pytest
uv run pyright
python manage.py makemigrations --check --dry-run
python manage.py check
```

Testy (pytest) leżą w pakietach `apps/<app>/tests/`, podzielonych jak kod:
`services/`, `views/` i pliki `test_<moduł>.py` dla pozostałych modułów.
Dołączone testy sprawdzają wszystkie cztery endpointy, typy konwersji,
pozycje zamówień, powiązania identyfikatorów, brak kwoty, CORS,
filtrowanie URL, błędne dane i limity, a w audycie SEO: reguły, odczyt
map witryny, parser HTML, pobieranie stron (lokalny serwer HTTP), kolejkę,
blokadę i komendę `crawl_seo`. Testy crawla nie łączą się z internetem:
fixture `site` podmienia pobieranie stron. Testy uruchomiono na Django 5.2
i SQLite. Nie testowano zewnętrznego wdrożenia HTTPS ani PostgreSQL.
