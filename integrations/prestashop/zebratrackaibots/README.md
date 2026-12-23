# ZebraTrack AI Bots — moduł dla PrestaShop od 1.7.6 do 9.x

Moduł robi dwie rzeczy: ładuje na stronach sklepu skrypt `zebratrack.js` (odsłony, konwersje) oraz zgłasza wizyty
botów AI (GPTBot, ChatGPT-User, ClaudeBot, PerplexityBot i inne). Boty AI pobierają tylko HTML i nie uruchamiają
JavaScriptu, więc `zebratrack.js` ich nie widzi. Moduł rozpoznaje je po nagłówku `User-Agent` po stronie serwera i
zgłasza wizytę do endpointu `/collect/bot`. Wyniki są w panelu ZebraTrack: *Analiza SEO → Boty AI*.

Moduł wymaga PrestaShop od 1.7.6.0 do 9.x, PHP co najmniej 7.1 i rozszerzenia cURL.
Wersja PHP musi też być zgodna z wersją sklepu. W przypadku PrestaShop 1.7.6
wspólny zakres to PHP 7.1 i 7.2. Na PHP 5.6 i 7.0 moduł odmówi instalacji.

## Instalacja

**Najprościej (ZIP z panelu):** na stronie projektu w panelu ZebraTrack kliknij *Pobierz moduł PrestaShop (ZIP)*.
Archiwum zawiera `config.php` z endpointem, ID projektu i kluczem serwerowym. W panelu sklepu:
*Moduły → Module Manager → Wgraj moduł*, wybierz ZIP. Po instalacji nic więcej nie trzeba ustawiać.

**Ręcznie:**

1. Skopiuj katalog `zebratrackaibots` do `modules/` (albo spakuj go do ZIP-a) i zainstaluj moduł.
2. Wpisz wartości ze strony projektu w ZebraTrack w *Konfiguruj* przy module albo zdefiniuj stałe PHP
   (np. w `config/defines_custom.inc.php`): `ZT_AI_BOTS_ENDPOINT`, `ZT_AI_BOTS_PROJECT_ID`, `ZT_AI_BOTS_KEY`,
   `ZT_AI_BOTS_SCRIPT_URL`.

Kolejność ustawień: stałe PHP, potem formularz modułu, na końcu `config.php` z ZIP-a. Pusty `ZT_AI_BOTS_SCRIPT_URL`
wyłącza ładowanie skryptu (np. gdy został w GTM). `config.php` zawiera sekret, więc nie dodawaj go do repozytorium.

Domena sklepu musi być dodana do dozwolonych Origin projektu.

## Jak to działa

- Hook `displayHeader` wstawia stub API (`zebraTrackConsent/Purchase/AddToCart`) i `<script async src="…">`.
  Nie wklejaj tagu skryptu osobno (motyw, GTM). Stub musi być zgodny z `SCRIPT_STUB` w `apps/tracking/helpers.py`.
- Hook `actionDispatcherBefore` (tylko front) sprawdza User-Agent. Dla bota rejestruje funkcję wykonywaną po
  zakończeniu żądania: przy PHP-FPM/LiteSpeed odpowiedź trafia do bota przed wysyłką zgłoszenia, w innym wypadku
  zgłoszenie idzie z krótkim timeoutem (1 s).
- Wysyłane pola: adres strony, kod odpowiedzi HTTP, User-Agent i pseudonimowy identyfikator dnia (skrót IP + UA +
  data + `_COOKIE_KEY_`). Surowe IP nie jest wysyłane.

## Ograniczenia

- **Cache stron** poza PrestaShop (Cloudflare APO, Varnish, LiteSpeed Cache) omija PHP, więc takie wizyty nie
  zostaną policzone. Wyklucz z cache User-Agenty botów AI.
- **Gemini** korzysta z Googlebota, więc nie da się go odróżnić od zwykłego indeksowania Google.
- **Podszywanie się.** User-Agent może podać każdy; adresy IP botów nie są weryfikowane.
- Lista botów jest w trzech miejscach: prefiltr w tym module, prefiltr we wtyczce WordPress i klasyfikacja w
  `apps/tracking/validation.py` (`AI_BOTS`). Nowego bota dopisz we wszystkich.
