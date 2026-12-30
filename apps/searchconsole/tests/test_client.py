import json
from datetime import UTC, date, datetime

import pytest
import requests
import rsa

from apps.searchconsole import client

from .conftest import EMAIL


def reply(status, data):
    """Odpowiedź HTTP z treścią JSON (albo surowym tekstem)."""
    response = requests.Response()
    response.status_code = status
    response._content = (data if isinstance(data, str) else json.dumps(data)).encode()
    return response


@pytest.fixture(scope="module")
def private_key():
    """Klucz RSA konta usługi wygenerowany na potrzeby testów."""
    return rsa.newkeys(1024)[1].save_pkcs1().decode()


@pytest.fixture
def credentials(tmp_path, settings, private_key):
    """Plik klucza konta usługi ustawiony w konfiguracji."""
    path = tmp_path / "gsc.json"
    info = {"client_email": EMAIL, "private_key": private_key, "token_uri": "https://token.test/"}
    path.write_text(json.dumps(info))
    settings.GSC_CREDENTIALS_FILE = str(path)


@pytest.fixture
def api(monkeypatch, credentials):
    """Podmienia sieć: token zawsze się udaje, a odpowiedź API ustawia test (`api["reply"]`)."""
    state = {"reply": reply(200, {}), "headers": {}, "analytics": [], "requests": [], "tokens": 0}

    def request(self, method, url, headers=None, **kwargs):
        if url == "https://token.test/":
            state["tokens"] += 1
            return reply(200, {"access_token": "tajny-token", "expires_in": 3600})
        if url.endswith("/searchAnalytics/query"):
            state["requests"].append((method, url, kwargs["json"]))
            return reply(200, {"rows": state["analytics"].pop(0)} if state["analytics"] else {})
        if url == client.INSPECTION_URL:
            state["requests"].append((method, url, kwargs["json"]))
            return state["reply"]
        assert url == client.SITES_URL
        state["headers"] = headers or {}
        if isinstance(state["reply"], Exception):
            raise state["reply"]
        return state["reply"]

    monkeypatch.setattr(requests.Session, "request", request)
    return state


def test_lists_sites_with_access_token(api):
    api["reply"] = reply(200, {"siteEntry": [{"siteUrl": "sc-domain:a.pl", "permissionLevel": "siteOwner"}]})
    assert client.list_sites() == [client.Site("sc-domain:a.pl", "siteOwner")]
    assert api["headers"]["authorization"] == "Bearer tajny-token"


def test_account_without_sites(api):
    assert client.list_sites() == []


@pytest.mark.parametrize(
    ("result", "message"),
    [
        (reply(403, {"error": {"message": "API has not been used"}}), "HTTP 403"),
        (reply(429, {}), "limit zapytań"),
        (reply(500, "<html>"), "HTTP 500"),
        (reply(200, "<html>"), "połączyć z Google"),
        (requests.ConnectionError("brak sieci"), "połączyć z Google"),
    ],
)
def test_api_failure_is_reported(api, result, message):
    api["reply"] = result
    with pytest.raises(client.SearchConsoleError, match=message):
        client.list_sites()


def test_account_email(credentials):
    assert client.account_email() == EMAIL


def test_missing_configuration():
    with pytest.raises(client.NotConfiguredError, match="GSC_CREDENTIALS_FILE"):
        client.account_email()


@pytest.mark.parametrize("content", [None, "to nie json", "{}"])
def test_invalid_key_file(tmp_path, settings, content):
    path = tmp_path / "gsc.json"
    if content is not None:
        path.write_text(content)
    settings.GSC_CREDENTIALS_FILE = str(path)
    with pytest.raises(client.NotConfiguredError, match="Nie można odczytać"):
        client.account_email()


@pytest.mark.parametrize(
    ("permission", "verified", "restricted"),
    [
        ("siteOwner", True, False),
        ("siteFullUser", True, False),
        ("siteRestrictedUser", True, True),
        ("siteUnverifiedUser", False, False),
    ],
)
def test_site_permissions(permission, verified, restricted):
    site = client.Site("sc-domain:a.pl", permission)
    assert (site.is_verified, site.is_restricted) == (verified, restricted)


def analytics_row(page):
    """Wiersz statystyk w formacie odpowiedzi Google (liczby zmiennoprzecinkowe)."""
    return {"keys": [page], "clicks": 3.0, "impressions": 40.0, "ctr": 0.075, "position": 4.5}


def test_search_analytics_requests_single_day(api):
    api["analytics"] = [[analytics_row("https://a.pl/")]]
    rows = client.search_analytics("sc-domain:a.pl", date(2026, 12, 1), ["page"])
    assert rows == [client.AnalyticsRow(["https://a.pl/"], 3, 40, 4.5)]
    [(method, url, body)] = api["requests"]
    assert (method, url) == ("POST", f"{client.SITES_URL}/sc-domain%3Aa.pl/searchAnalytics/query")
    assert (body["startDate"], body["endDate"], body["dimensions"]) == ("2026-12-01", "2026-12-01", ["page"])


def test_search_analytics_reads_all_pages(api, monkeypatch):
    monkeypatch.setattr(client, "PAGE_SIZE", 2)
    api["analytics"] = [[analytics_row("1"), analytics_row("2")], [analytics_row("3")]]
    rows = client.search_analytics("https://a.pl/", date(2026, 12, 1), ["page"])
    assert [row.keys[0] for row in rows] == ["1", "2", "3"]
    assert [body["startRow"] for _, _, body in api["requests"]] == [0, 2]


def test_search_analytics_without_data(api):
    assert client.search_analytics("https://a.pl/", date(2026, 12, 1), ["page"]) == []


def test_access_token_is_reused(api):
    client.list_sites()
    client.list_sites()
    assert api["tokens"] == 1


def test_inspect_url(api):
    result = {
        "verdict": "PASS",
        "coverageState": "Przesłana i zindeksowana",
        "robotsTxtState": "ALLOWED",
        "indexingState": "INDEXING_ALLOWED",
        "pageFetchState": "SUCCESSFUL",
        "lastCrawlTime": "2026-12-20T15:01:23.045123456Z",
        "googleCanonical": "https://a.pl/",
        "userCanonical": "https://a.pl/x",
    }
    api["reply"] = reply(200, {"inspectionResult": {"indexStatusResult": result}})
    inspection = client.inspect_url("sc-domain:a.pl", "https://a.pl/x")
    assert inspection == client.Inspection(
        is_indexed=True,
        coverage_state="Przesłana i zindeksowana",
        robots_txt_state="ALLOWED",
        indexing_state="INDEXING_ALLOWED",
        page_fetch_state="SUCCESSFUL",
        last_crawl_time=datetime(2026, 12, 20, 15, 1, 23, 45123, tzinfo=UTC),
        google_canonical="https://a.pl/",
        user_canonical="https://a.pl/x",
    )
    assert api["requests"][0][2]["inspectionUrl"] == "https://a.pl/x"
    assert api["requests"][0][2]["siteUrl"] == "sc-domain:a.pl"


@pytest.mark.parametrize(
    ("verdict", "indexed"), [("NEUTRAL", False), ("FAIL", False), ("VERDICT_UNSPECIFIED", None), (None, None)]
)
def test_inspect_url_verdicts(api, verdict, indexed):
    status = {"verdict": verdict} if verdict else {}
    api["reply"] = reply(200, {"inspectionResult": {"indexStatusResult": status}})
    inspection = client.inspect_url("sc-domain:a.pl", "https://a.pl/")
    assert (inspection.is_indexed, inspection.last_crawl_time) == (indexed, None)


def test_error_has_http_status(api):
    api["reply"] = reply(403, {})
    with pytest.raises(client.SearchConsoleError) as error:
        client.inspect_url("sc-domain:a.pl", "https://a.pl/")
    assert error.value.status == 403
