import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import requests

from apps.seo.crawler import FetchResult, fetch, fetcher, host_is_public
from apps.seo.crawler.fetcher import HEADERS, describe_error

ROUTES = {
    "/ok": (
        200,
        {"Content-Type": "text/html; charset=iso-8859-2", "X-Robots-Tag": "noindex"},
        "Za\xbf\xf3\xb3\xe6".encode("latin-1"),
    ),
    "/redirect": (301, {"Location": "/ok"}, b""),
    "/missing": (404, {"Content-Type": "text/html"}, b"<h1>Brak</h1>"),
    "/big": (200, {"Content-Type": "text/plain"}, b"x" * 5000),
}


class Handler(BaseHTTPRequestHandler):
    """Serwer testowy: odpowiedzi z ROUTES, nagłówek User-Agent w treści dla /ua."""

    def do_GET(self):
        if self.path == "/ua":
            status, headers, body = 200, {}, self.headers["User-Agent"].encode()
        else:
            status, headers, body = ROUTES[self.path]
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server(settings):
    """Lokalny serwer HTTP (crawler musi mieć zgodę na adresy prywatne)."""
    settings.SEO_CRAWL_ALLOW_PRIVATE = True
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


def test_fetches_body_headers_and_charset(server):
    result = fetch(server + "/ok")
    assert (result.status, result.content_type, result.charset, result.robots) == (
        200,
        "text/html",
        "iso-8859-2",
        "noindex",
    )
    assert result.text == "Zażółć"


def test_does_not_follow_redirects(server):
    result = fetch(server + "/redirect")
    assert (result.status, result.location, result.body) == (301, "/ok", b"")


def test_returns_error_status_with_body(server):
    result = fetch(server + "/missing")
    assert (result.status, result.body) == (404, b"<h1>Brak</h1>")


def test_limits_body_size(server):
    result = fetch(server + "/big", max_bytes=100)
    assert (len(result.body), result.truncated) == (100, True)


@pytest.mark.parametrize("max_bytes", [5000, 5001])
def test_body_within_limit_is_not_truncated(server, max_bytes):
    result = fetch(server + "/big", max_bytes=max_bytes)
    assert (len(result.body), result.truncated) == (5000, False)


def test_sends_crawler_user_agent(server):
    assert fetch(server + "/ua").text == HEADERS["User-Agent"]


def test_connection_error_is_status_zero(settings):
    settings.SEO_CRAWL_ALLOW_PRIVATE = True
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    result = fetch(f"http://127.0.0.1:{port}/")
    assert (result.status, result.error) == (0, "Nie można połączyć się z serwerem.")


def test_blocks_private_hosts_by_default(server, settings):
    settings.SEO_CRAWL_ALLOW_PRIVATE = False
    result = fetch(server + "/ok")
    assert (result.status, result.error) == (0, "Nieznany host albo adres w sieci prywatnej.")


def test_blocks_private_address_resolved_after_dns_check(server, settings, monkeypatch):
    """DNS rebinding: wstępne sprawdzenie widzi adres publiczny, a połączenie trafia na 127.0.0.1."""
    settings.SEO_CRAWL_ALLOW_PRIVATE = False
    monkeypatch.setattr(fetcher, "host_is_public", lambda host: True)
    result = fetch(server + "/ok")
    assert (result.status, result.error) == (0, "Nieznany host albo adres w sieci prywatnej.")


def test_session_ignores_proxy_environment():
    assert fetcher.SESSION.trust_env is False


@pytest.mark.parametrize(
    ("body", "content_type", "charset", "expected"),
    [
        ('<meta charset="iso-8859-2"><title>Za\xbf\xf3\xb3\xe6', "text/html", "", "Zażółć"),
        (
            '<meta http-equiv="Content-Type" content="text/html; charset=windows-1250">\x9c',
            "text/html",
            "",
            "ś",
        ),
        ("<meta charset=iso-8859-2>\xbf", "text/html", "utf-8", "\ufffd"),
        ("<meta charset=iso-8859-2>\xbf", "application/xml", "", "\ufffd"),
        ('<meta charset="nieznane">\xbf', "text/html", "", "\ufffd"),
    ],
)
def test_text_encoding_from_meta_charset(body, content_type, charset, expected):
    """Bez kodowania w nagłówku HTML jest dekodowany według `<meta charset>`; nagłówek ma pierwszeństwo."""
    result = FetchResult(
        "https://x.test/", 200, content_type=content_type, charset=charset, body=body.encode("latin-1")
    )
    assert result.text.endswith(expected)


@pytest.mark.parametrize(
    ("body", "charset"),
    [
        (b"\xef\xbb\xbf" + "Zażółć".encode(), "iso-8859-2"),
        ("Zażółć".encode("utf-16"), ""),
    ],
)
def test_text_encoding_from_bom(body, charset):
    result = FetchResult("https://x.test/", 200, content_type="text/html", charset=charset, body=body)
    assert result.text == "Zażółć"


@pytest.mark.parametrize("url", ["ftp://example.test/x", "file:///etc/passwd", "http:///x"])
def test_rejects_unsupported_urls(url):
    assert fetch(url).status == 0


@pytest.mark.parametrize(
    ("addresses", "public"),
    [
        (["93.184.216.34"], True),
        (["2606:2800:220:1:248:1893:25c8:1946"], True),
        (["127.0.0.1"], False),
        (["10.0.0.5"], False),
        (["169.254.169.254"], False),
        (["93.184.216.34", "192.168.1.1"], False),
        (["fe80::1%en0"], False),
    ],
)
def test_host_is_public(monkeypatch, addresses, public):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [(0, 0, 0, "", (a, 0)) for a in addresses])
    assert host_is_public("example.test") is public


def test_unknown_host_is_not_public(monkeypatch):
    def fail(*args, **kwargs):
        raise socket.gaierror

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    assert host_is_public("nieistnieje.test") is False


@pytest.mark.parametrize(
    ("exc", "message"),
    [
        (requests.ConnectTimeout(), "Przekroczony czas odpowiedzi."),
        (requests.exceptions.SSLError(), "Błąd certyfikatu TLS."),
        (requests.ConnectionError(), "Nie można połączyć się z serwerem."),
        (requests.exceptions.ChunkedEncodingError(), "Błąd pobierania (ChunkedEncodingError)."),
    ],
)
def test_describe_error(exc, message):
    assert describe_error(exc) == message
