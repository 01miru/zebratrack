# ZebraTrack AI Bots — wtyczka WordPress

Wtyczka robi dwie rzeczy: ładuje na stronach skrypt `zebratrack.js` (odsłony, konwersje) oraz zgłasza
wizyty botów AI. Boty AI (GPTBot, ChatGPT-User, ClaudeBot, PerplexityBot i inne) pobierają tylko HTML i nie uruchamiają
JavaScriptu, więc `zebratrack.js` ich nie widzi. Wtyczka rozpoznaje je po nagłówku `User-Agent` po stronie
serwera i zgłasza wizytę do endpointu `/collect/bot`. Wyniki są w panelu ZebraTrack: *Analiza SEO → Boty AI*.

## Instalacja

**Najprościej (ZIP z panelu):** na stronie projektu w panelu ZebraTrack (sekcja „Boty AI”) kliknij
*Pobierz wtyczkę (ZIP)*. Archiwum zawiera `config.php` z endpointem, ID projektu i kluczem serwerowym. W WordPressie:
*Wtyczki → Dodaj nową → Wyślij wtyczkę na serwer*, wybierz ZIP, zainstaluj i włącz. Nic więcej nie trzeba ustawiać.

**Ręcznie:**

1. Skopiuj katalog `zebratrack-ai-bots` do `wp-content/plugins/` i włącz wtyczkę.
2. W panelu ZebraTrack otwórz stronę projektu. Sekcja „Boty AI” podaje endpoint, ID projektu i klucz serwerowy.
3. Wpisz te wartości w *Ustawienia → ZebraTrack AI Bots* albo w `wp-config.php`:

   ```php
   define('ZT_AI_BOTS_ENDPOINT', 'https://analytics.example.pl/collect/bot');
   define('ZT_AI_BOTS_PROJECT_ID', 1);
   define('ZT_AI_BOTS_KEY', '…');
   define('ZT_AI_BOTS_SCRIPT_URL', 'https://analytics.example.pl/collect/zebratrack/Xk3v9QpL2mTzR8wYb1Nc0A.js');
   ```

Kolejność ustawień: stałe z `wp-config.php`, potem panel WordPressa, na końcu `config.php` z ZIP-a.
`config.php` zawiera sekret, więc nie dodawaj go do repozytorium.

Domena witryny (`home_url()`) musi być dodana do dozwolonych Origin projektu.

## Skrypt JS

Hook `wp_head` wstawia stub API (`zebraTrackConsent/Purchase/AddToCart`) i `<script async src="…">` z adresem
`script_url`. Nie wklejaj tagu skryptu osobno (motyw, GTM), bo wtyczka robi to za Ciebie. Jeśli skrypt ma
zostać w GTM, ustaw w `wp-config.php` `define('ZT_AI_BOTS_SCRIPT_URL', '');` – wtyczka przestanie go ładować.
Skrypt ma blokadę przed podwójnym uruchomieniem, więc ewentualny duplikat nie policzy odsłon dwa razy.
Stub w pliku PHP musi być zgodny z `SCRIPT_STUB` w `apps/tracking/helpers.py`.

## Jak to działa

- Hook `shutdown`: jeśli serwer obsługuje `fastcgi_finish_request()` (PHP-FPM) albo
  `litespeed_finish_request()`, odpowiedź trafia do bota przed wysyłką zgłoszenia. W przeciwnym razie wtyczka
  wysyła zgłoszenie bez czekania na odpowiedź (timeout 1 s).
- Wysyłane pola: adres strony (bez parametrów poza UTM), kod odpowiedzi HTTP, User-Agent i pseudonimowy
  identyfikator dnia (skrót IP + UA + data + sól WordPressa). Surowe IP nie jest wysyłane.
- Pomijane są `wp-admin`, AJAX, cron, REST API i WP-CLI.

## Ograniczenia

- **Cache stron.** Strony serwowane z pełnego cache (LiteSpeed Cache, WP Super Cache, W3 Total Cache,
  Cloudflare APO itp.) nie uruchamiają PHP, więc takie wizyty nie zostaną policzone. Wyklucz z cache
  User-Agenty botów AI, np. w LiteSpeed Cache: *Excludes → Do Not Cache User Agents*.
- **Gemini** nie ma własnego User-Agenta do pobierania stron (korzysta z Googlebota; `Google-Extended` to tylko
  token w `robots.txt`), więc nie da się go odróżnić od zwykłego indeksowania Google.
- **Podszywanie się.** User-Agent może podać każdy. Wtyczka nie weryfikuje adresów IP botów.
- Lista botów jest w dwóch miejscach: prefiltr w `zebratrack-ai-bots.php` i klasyfikacja w
  `apps/tracking/validation.py` (`AI_BOTS`). Nowego bota dopisz w obu.

## Brak podwójnego liczenia ze skryptem JS

Wtyczkę można używać razem z `zebratrack.js`. Backend wstawia do skryptu wzorzec zbudowany z `AI_BOTS`, a skrypt
nie uruchamia się, gdy User-Agent pasuje do bota AI albo przeglądarka jest sterowana automatycznie
(`navigator.webdriver`). Boty renderujące JavaScript (np. Applebot) trafiają więc tylko do „Botów AI”, a nie
dodatkowo do odsłon. Zmiana `AI_BOTS` zmienia wersję i ETag skryptu, więc przeglądarki pobiorą go ponownie.
