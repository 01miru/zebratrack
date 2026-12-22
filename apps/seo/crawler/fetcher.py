"""Pobieranie adresów witryny przez crawler (bez przekierowań, z limitem rozmiaru i blokadą adresów prywatnych)."""

import codecs
import ipaddress
import re
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

import requests
from django.conf import settings
from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.exceptions import NewConnectionError

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ZebraTrackBot/1.0; audyt SEO)",
    "Accept": "text/html,application/xml;q=0.9,*/*;q=0.8",
}
TIMEOUT = 15
# Limit treści strony HTML; dłuższa jest przycinana (parser i tak dostaje początek dokumentu).
MAX_BYTES = 3 * 1024 * 1024
CHUNK_SIZE = 64 * 1024
CHARSET_RE = re.compile(r"charset=[\"']?([\w.:-]+)", re.IGNORECASE)
# `<meta charset="...">` albo `<meta http-equiv="Content-Type" content="text/html; charset=...">`.
META_CHARSET_RE = re.compile(rb"<meta[^>]+charset\s*=\s*[\"']?\s*([\w.:-]+)", re.IGNORECASE)
# Deklaracja kodowania w HTML musi się znaleźć na początku dokumentu (specyfikacja HTML: pierwsze 1024 bajty).
META_CHARSET_BYTES = 4096
BOMS = ((codecs.BOM_UTF8, "utf-8-sig"), (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"))
PRIVATE_ADDRESS_MESSAGE = "Nieznany host albo adres w sieci prywatnej."


@dataclass(frozen=True)
class FetchResult:
    """Wynik pobrania adresu.

    Attributes:
        url: Pobierany adres.
        status: Kod HTTP albo 0, gdy nie udało się połączyć.
        content_type: Typ treści bez parametrów (np. `text/html`).
        charset: Kodowanie z nagłówka Content-Type (puste, gdy brak); `text` uzupełnia je o BOM i `<meta charset>`.
        body: Treść odpowiedzi (najwyżej `max_bytes`).
        location: Nagłówek Location (przekierowania).
        robots: Nagłówek X-Robots-Tag.
        error: Opis błędu połączenia (dla `status` 0).
        truncated: Czy treść była dłuższa niż `max_bytes` i została przycięta.
    """

    url: str
    status: int
    content_type: str = ""
    charset: str = ""
    body: bytes = b""
    location: str = ""
    robots: str = ""
    error: str = ""
    truncated: bool = False

    @property
    def text(self) -> str:
        """Treść zdekodowana kodowaniem z `encoding` (błędne bajty zastąpione, bez znaków NUL).

        Znaku NUL nie da się zapisać w polu tekstowym PostgreSQL, a w HTML i tak nie ma on znaczenia.
        """
        try:
            text = self.body.decode(self.encoding, errors="replace")
        except LookupError:
            text = self.body.decode("utf-8", errors="replace")
        return text.replace("\x00", "")

    @property
    def encoding(self) -> str:
        """Kodowanie treści: z BOM, z nagłówka, z `<meta charset>` (dla HTML), a domyślnie UTF-8."""
        for bom, encoding in BOMS:
            if self.body.startswith(bom):
                return encoding
        if self.charset:
            return self.charset
        meta = META_CHARSET_RE.search(self.body[:META_CHARSET_BYTES]) if "html" in self.content_type else None
        return meta.group(1).decode("ascii") if meta else "utf-8"


def is_public_ip(address: str) -> bool:
    """Czy adres IP (także IPv6 ze strefą, np. `fe80::1%en0`) jest publiczny."""
    try:
        return ipaddress.ip_address(address.split("%")[0]).is_global
    except ValueError:
        return False


def host_is_public(host: str) -> bool:
    """Sprawdza, czy wszystkie adresy IP hosta są publiczne (ochrona przed SSRF do sieci wewnętrznej).

    Origin witryny ustawia personel w panelu, ale adres jak `http://127.0.0.1` nie może prowadzić do usług serwera.
    To wstępne sprawdzenie; ostatecznie chroni sprawdzenie adresu połączenia w `PublicOnlyConnectionMixin`.
    """
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror, UnicodeError, ValueError:
        return False
    addresses = {str(info[4][0]) for info in infos}
    return bool(addresses) and all(is_public_ip(address) for address in addresses)


class PrivateAddressError(NewConnectionError):
    """Połączenie trafiło na adres w sieci prywatnej."""


class PublicOnlyConnectionMixin:
    """Zamyka połączenie, gdy serwer po drugiej stronie ma adres prywatny.

    Sprawdzany jest adres faktycznie nawiązanego połączenia, a nie wynik osobnego zapytania DNS, więc
    domena, która między sprawdzeniem a połączeniem zmieni adres na wewnętrzny (DNS rebinding), nie przejdzie.
    """

    def _new_conn(self) -> socket.socket:
        sock = super()._new_conn()  # type: ignore[misc]
        if not settings.SEO_CRAWL_ALLOW_PRIVATE and not is_public_ip(sock.getpeername()[0]):
            sock.close()
            # Mixin jest łączony wyłącznie z klasami HTTPConnection.
            raise PrivateAddressError(self, PRIVATE_ADDRESS_MESSAGE)  # pyright: ignore[reportArgumentType]
        return sock


class PublicHTTPConnection(PublicOnlyConnectionMixin, HTTPConnection):
    """Połączenie HTTP tylko z adresami publicznymi."""


class PublicHTTPSConnection(PublicOnlyConnectionMixin, HTTPSConnection):
    """Połączenie HTTPS tylko z adresami publicznymi (SNI i certyfikat nadal dla nazwy hosta)."""


class PublicHTTPConnectionPool(HTTPConnectionPool):
    """Pula połączeń HTTP tylko z adresami publicznymi."""

    # Protokół w urllib3 nie pasuje nawet do własnych klas połączeń urllib3 (atrybuty Final i ClassVar).
    ConnectionCls = PublicHTTPConnection  # pyright: ignore[reportAssignmentType]


class PublicHTTPSConnectionPool(HTTPSConnectionPool):
    """Pula połączeń HTTPS tylko z adresami publicznymi."""

    ConnectionCls = PublicHTTPSConnection  # pyright: ignore[reportAssignmentType]  # jak wyżej


class PublicOnlyAdapter(HTTPAdapter):
    """Adapter requests, który łączy się wyłącznie z adresami publicznymi."""

    def init_poolmanager(self, *args, **kwargs) -> None:
        """Podmienia klasy pul połączeń menedżera na wersje z blokadą adresów prywatnych."""
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {"http": PublicHTTPConnectionPool, "https": PublicHTTPSConnectionPool}


def build_session() -> requests.Session:
    """Sesja crawlera: blokada adresów prywatnych i brak proxy ze zmiennych środowiska (proxy ominęłoby blokadę)."""
    session = requests.Session()
    session.trust_env = False
    adapter = PublicOnlyAdapter()
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


# Jedna sesja na proces: kolejne żądania do tej samej witryny używają tego samego połączenia (keep-alive).
SESSION = build_session()


def fetch(url: str, *, max_bytes: int = MAX_BYTES) -> FetchResult:
    """Pobiera adres http(s) bez podążania za przekierowaniami; błędy połączenia zwraca jako `status` 0."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return FetchResult(url, 0, error="Nieobsługiwany adres.")
    if not settings.SEO_CRAWL_ALLOW_PRIVATE and not host_is_public(parts.hostname):
        return FetchResult(url, 0, error=PRIVATE_ADDRESS_MESSAGE)
    try:
        with SESSION.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=False, stream=True) as response:
            body, truncated = read_limited(response, max_bytes)
    except requests.RequestException as exc:
        return FetchResult(url, 0, error=describe_error(exc))
    content_type = response.headers.get("Content-Type", "")
    charset = CHARSET_RE.search(content_type)
    return FetchResult(
        url,
        response.status_code,
        content_type=content_type.split(";", 1)[0].strip().lower(),
        charset=charset.group(1) if charset else "",
        body=body,
        location=response.headers.get("Location", ""),
        robots=response.headers.get("X-Robots-Tag", ""),
        truncated=truncated,
    )


def read_limited(response: requests.Response, max_bytes: int) -> tuple[bytes, bool]:
    """Czyta najwyżej `max_bytes` bajtów treści (rozpakowanej z gzip/deflate); zwraca ją i czy została przycięta."""
    chunks, size = [], 0
    for chunk in response.iter_content(CHUNK_SIZE):
        chunks.append(chunk)
        size += len(chunk)
        if size > max_bytes:
            break
    return b"".join(chunks)[:max_bytes], size > max_bytes


def describe_error(exc: requests.RequestException) -> str:
    """Zwraca krótki opis błędu połączenia do pokazania w panelu."""
    if isinstance(getattr(exc.args[0] if exc.args else None, "reason", None), PrivateAddressError):
        return PRIVATE_ADDRESS_MESSAGE
    if isinstance(exc, requests.Timeout):
        return "Przekroczony czas odpowiedzi."
    if isinstance(exc, requests.exceptions.SSLError):
        return "Błąd certyfikatu TLS."
    if isinstance(exc, requests.ConnectionError):
        return "Nie można połączyć się z serwerem."
    return f"Błąd pobierania ({type(exc).__name__})."
