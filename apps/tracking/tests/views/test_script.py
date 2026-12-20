import gzip

import pytest
from django.urls import reverse

from apps.tracking.models import Project

pytestmark = pytest.mark.django_db


@pytest.fixture
def script_path(project):
    return reverse("tracking:script", args=[project.pk])


def test_serves_javascript_with_cache_headers(client, script_path, settings):
    result = client.get(script_path)
    assert result.status_code == 200
    assert result["Content-Type"] == "application/javascript; charset=utf-8"
    assert result["Cache-Control"] == f"public, max-age={settings.ZEBRATRACK_SCRIPT_MAX_AGE}"
    assert result["ETag"]
    assert result["X-ZebraTrack-Version"]
    assert result["Cross-Origin-Resource-Policy"] == "cross-origin"


def test_not_modified_for_matching_etag(client, script_path):
    etag = client.get(script_path)["ETag"]
    result = client.get(script_path, headers={"If-None-Match": etag})
    assert result.status_code == 304
    assert result["ETag"] == etag


def test_gzip_when_accepted(client, script_path):
    result = client.get(script_path, headers={"Accept-Encoding": "gzip"})
    assert result["Content-Encoding"] == "gzip"
    assert gzip.decompress(result.content).startswith(b"/*! ZebraTrack ")


def test_gzipped_etag_revalidates(client, script_path):
    etag = client.get(script_path, headers={"Accept-Encoding": "gzip"})["ETag"]
    result = client.get(script_path, headers={"Accept-Encoding": "gzip", "If-None-Match": etag})
    assert result.status_code == 304


def test_api_url_from_setting(client, script_path, settings):
    settings.ZEBRATRACK_PUBLIC_URL = "https://api.example.test"
    assert b'apiBaseUrl:"https://api.example.test"' in client.get(script_path).content


def test_api_url_falls_back_to_request_host(client, script_path, settings):
    settings.ZEBRATRACK_PUBLIC_URL = ""
    settings.ALLOWED_HOSTS = ["collector.example.test"]
    content = client.get(script_path, headers={"Host": "collector.example.test"}, secure=True).content
    assert b'apiBaseUrl:"https://collector.example.test"' in content


def test_inactive_project_not_found(client, project, script_path):
    Project.objects.filter(pk=project.pk).update(is_active=False)
    assert client.get(script_path).status_code == 404


def test_post_not_allowed(client, script_path):
    assert client.post(script_path).status_code == 405
