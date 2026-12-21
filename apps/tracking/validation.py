"""Strict, bounded validation of the public collector protocol."""

import json
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from urllib.parse import parse_qsl, urlencode, urlsplit

CAMPAIGN_KEYS = (
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_content",
    "utm_term",
    "utm_id",
    "gclid",
    "fbclid",
    "msclkid",
    "ttclid",
    "dclid",
    "twclid",
    "srsltid",
)
# Identyfikatory kliknięć w płatne reklamy (sygnał reklamy niezależnie od UTM).
AD_CLICK_KEYS = ("gclid", "fbclid", "msclkid", "ttclid", "dclid", "twclid")
# Parametr automatycznego tagowania Google Merchant Center: bezpłatne wpisy produktów w Google
# (Zakupy, wyniki wyszukiwania, Grafika). W płatnych reklamach towarzyszy mu gclid.
MERCHANT_KEY = "srsltid"
AI_DOMAINS = (
    "chatgpt.com",
    "chat.openai.com",
    "perplexity.ai",
    "claude.ai",
    "gemini.google.com",
    "copilot.microsoft.com",
    "you.com",
    "phind.com",
    "poe.com",
    "deepseek.com",
    "grok.com",
    "grok.x.ai",
    "mistral.ai",
    "meta.ai",
    "groq.com",
)
# Boty AI: (token w User-Agent = nazwa bota, operator, cel). Cel: training, search lub user (pobranie na żądanie
# użytkownika czatu). Gemini nie ma własnego UA (pobiera przez Googlebota), więc nie da się go tu rozpoznać.
AI_BOTS = (
    ("GPTBot", "OpenAI", "training"),
    ("OAI-SearchBot", "OpenAI", "search"),
    ("ChatGPT-User", "OpenAI", "user"),
    ("ClaudeBot", "Anthropic", "training"),
    ("Claude-SearchBot", "Anthropic", "search"),
    ("Claude-User", "Anthropic", "user"),
    ("anthropic-ai", "Anthropic", "training"),
    ("PerplexityBot", "Perplexity", "search"),
    ("Perplexity-User", "Perplexity", "user"),
    ("Google-CloudVertexBot", "Google", "user"),
    ("meta-externalagent", "Meta", "training"),
    ("meta-externalfetcher", "Meta", "user"),
    ("Bytespider", "ByteDance", "training"),
    ("CCBot", "Common Crawl", "training"),
    ("Amazonbot", "Amazon", "search"),
    ("Applebot", "Apple", "search"),
    ("DuckAssistBot", "DuckDuckGo", "search"),
    ("MistralAI-User", "Mistral", "user"),
    ("cohere-training-data-crawler", "Cohere", "training"),
    ("cohere-ai", "Cohere", "user"),
    ("YouBot", "You.com", "search"),
    ("PhindBot", "Phind", "search"),
    ("AI2Bot", "Ai2", "training"),
    ("Diffbot", "Diffbot", "training"),
    ("Timpibot", "Timpi", "training"),
)
# Ten sam zestaw jako wzorzec regex (bez flag): wstrzykiwany do zebratrack.js, który nie wysyła odsłon botów.
AI_BOT_PATTERN = "|".join(re.escape(name) for name, _, _ in AI_BOTS)
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
MAX_NUMBER = Decimal("99999999999999.9999")


class InputError(ValueError):
    """Client validation error (never includes user-supplied values)."""


def _http_parts(value):
    if not isinstance(value, str) or not value or len(value) > 4096:
        raise InputError("Nieprawidłowy adres URL.")
    if any(ord(c) < 33 or ord(c) == 127 for c in value) or "\\" in value:
        raise InputError("Nieprawidłowy adres URL.")
    try:
        parts = urlsplit(value)
        if (
            parts.scheme not in ("http", "https")
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
        ):
            raise ValueError()
        host = parts.hostname.encode("idna").decode("ascii").lower()
        if ":" in host:
            host = f"[{host}]"
        port = parts.port
        if port and not ((parts.scheme == "https" and port == 443) or (parts.scheme == "http" and port == 80)):
            host += f":{port}"
        origin = f"{parts.scheme}://{host}"
        if len(origin) > 255:
            raise ValueError()
        return parts, origin
    except (ValueError, UnicodeError) as exc:
        raise InputError("Nieprawidłowy adres HTTP(S).") from exc


def normalize_origin(value):
    """Normalizuje adres Origin do postaci protokół://host[:port]."""
    parts, origin = _http_parts(value.strip())
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        raise InputError("Origin musi zawierać tylko protokół, host i ewentualnie port.")
    return origin


def clean_url(value, *, required=False):
    """Czyści URL, zachowując tylko parametry kampanii, i zwraca (URL, origin)."""
    if not value:
        if required:
            raise InputError("Brak adresu URL.")
        return "", ""
    parts, origin = _http_parts(value)
    try:
        params = [(k, v[:500]) for k, v in parse_qsl(parts.query, max_num_fields=100) if k in CAMPAIGN_KEYS]
    except ValueError as exc:
        raise InputError("Za dużo parametrów URL.") from exc
    cleaned = origin + (parts.path or "/") + ("?" + urlencode(params) if params else "")
    if len(cleaned) > 4096:
        raise InputError("Za długi URL.")
    return cleaned, origin


def string(data, key, limit, required=False):
    """Zwraca bezpieczny tekst z danych formularza."""
    value = data.get(key, "")
    if (
        not isinstance(value, str)
        or len(value) > limit
        or "\x00" in value
        or any(0xD800 <= ord(c) <= 0xDFFF for c in value)
    ):
        raise InputError(f"Nieprawidłowe pole: {key}.")
    if required and not value.strip():
        raise InputError(f"Brak pola: {key}.")
    return value


def identifier(data, key, required=False):
    """Zwraca zwalidowany identyfikator z danych formularza."""
    value = string(data, key, 128, required)
    if value and not ID_RE.fullmatch(value):
        raise InputError(f"Nieprawidłowy identyfikator: {key}.")
    return value


def number(value, field, *, positive=False):
    """Zamienia wartość na liczbę dziesiętną o czterech miejscach po przecinku."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)) or len(str(value)) > 64:
        raise InputError(f"Nieprawidłowa liczba: {field}.")
    try:
        d = Decimal(str(value))
        if not d.is_finite() or d < 0 or d > MAX_NUMBER or (positive and d <= 0):
            raise InvalidOperation()
        result = d.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        if positive and result <= 0:
            raise InvalidOperation()
        return result
    except (InvalidOperation, ValueError, OverflowError) as exc:
        raise InputError(f"Nieprawidłowa liczba: {field}.") from exc


def integer(value, field, minimum=0, maximum=1000000):
    """Zamienia tekst na liczbę całkowitą z podanego zakresu."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,19}", value):
        raise InputError(f"Nieprawidłowa liczba całkowita: {field}.")
    n = int(value)
    if not minimum <= n <= maximum:
        raise InputError(f"Nieprawidłowa liczba całkowita: {field}.")
    return n


def parse_items(raw):
    """Parsuje listę produktów przesłaną jako JSON."""
    if not raw:
        return []
    try:
        items = json.loads(raw, parse_float=Decimal, parse_constant=lambda _: None)
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise InputError("items musi być prawidłową tablicą JSON.") from exc
    if not isinstance(items, list) or len(items) > 50:
        raise InputError("items musi być tablicą zawierającą maksymalnie 50 pozycji.")
    result = []
    for pos, item in enumerate(items):
        if not isinstance(item, dict):
            raise InputError("Każdy produkt musi być obiektem JSON.")
        url, _ = clean_url(string(item, "url", 4096))
        result.append(
            {
                "position": pos,
                "product_id": string(item, "id", 128),
                "variant_id": string(item, "vid", 128),
                "name": string(item, "name", 300),
                "variant": string(item, "variant", 300),
                "price": number(item.get("price", 0), "price"),
                "quantity": number(item.get("qty", 1), "qty", positive=True),
                "url": url,
            }
        )
    return result


def classify_source(referrer, url):
    """Klasyfikuje źródło ruchu i zwraca (host, rodzaj źródła)."""
    host = urlsplit(referrer).hostname or ""
    params = dict(parse_qsl(urlsplit(url).query))
    if any(params.get(k) for k in AD_CLICK_KEYS):
        return host, "ad_signal"
    if params.get(MERCHANT_KEY):
        return host, "merchant"
    if params.get("utm_source"):
        return host, "campaign"
    if not host:
        return "", "direct"
    if host == urlsplit(url).hostname:
        return host, "internal"
    if any(host == d or host.endswith("." + d) for d in AI_DOMAINS):
        return host, "ai"
    return host, "referral"


def classify_bot(user_agent):
    """Rozpoznaje bota AI po User-Agent i zwraca (nazwa, operator, cel)."""
    lowered = user_agent.lower()
    for name, operator, purpose in AI_BOTS:
        if name.lower() in lowered:
            return name, operator, purpose
    raise InputError("Nieznany bot AI.")
