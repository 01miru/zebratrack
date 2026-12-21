import json
import re

import pytest

from apps.tracking.models import Project
from apps.tracking.services import ProjectAccessError, TrackerScriptService, load_base_script
from apps.tracking.services.tracker_script import MARKERS, SCRIPT_PATH
from apps.tracking.validation import AI_BOT_PATTERN, AI_BOTS

pytestmark = pytest.mark.django_db

API = "https://api.example.test"


def by_key(project):
    return {"public_key": project.public_key}


def test_injects_project_configuration(project):
    content = TrackerScriptService.call(by_key(project), API).content
    assert f"apiBaseUrl:{json.dumps(API)}" in content
    assert f"projectId:{project.pk}" in content
    assert 'privacyMode:"consent"' in content


@pytest.mark.parametrize("mode", Project.PrivacyMode.values)
def test_injects_privacy_mode(project, mode):
    Project.objects.filter(pk=project.pk).update(privacy_mode=mode)
    assert f"privacyMode:{json.dumps(mode)}" in TrackerScriptService.call(by_key(project), API).content


def test_injects_ai_bot_pattern(project):
    content = TrackerScriptService.call(by_key(project), API).content
    assert f"botPattern:{json.dumps(AI_BOT_PATTERN)}" in content


@pytest.mark.parametrize(("name", "operator", "purpose"), AI_BOTS)
def test_bot_pattern_matches_every_classified_bot(name, operator, purpose):
    assert re.search(AI_BOT_PATTERN, f"Mozilla/5.0 (compatible; {name.upper()}/1.0)", re.IGNORECASE)


def test_bot_pattern_ignores_regular_browsers():
    assert not re.search(AI_BOT_PATTERN, "Mozilla/5.0 (Windows NT 10.0) Chrome/120.0 Safari/537.36", re.IGNORECASE)


def test_output_is_minified_without_markers(project):
    content = TrackerScriptService.call(by_key(project), API).content
    assert len(content) < len(SCRIPT_PATH.read_text(encoding="utf-8"))
    assert not any(marker in content for marker in MARKERS)


def test_banner_contains_version(project):
    script = TrackerScriptService.call(by_key(project), API)
    assert script.version == load_base_script().version
    assert script.content.startswith(f"/*! ZebraTrack {script.version} */\n")


def test_etag_is_stable(project):
    assert TrackerScriptService.call(by_key(project), API).etag == TrackerScriptService.call(by_key(project), API).etag


def test_etag_changes_with_privacy_mode(project):
    before = TrackerScriptService.call(by_key(project), API).etag
    Project.objects.filter(pk=project.pk).update(privacy_mode=Project.PrivacyMode.STANDARD)
    assert TrackerScriptService.call(by_key(project), API).etag != before


def test_etag_changes_with_api_url(project):
    assert (
        TrackerScriptService.call(by_key(project), API).etag
        != TrackerScriptService.call(by_key(project), API + ":8443").etag
    )


def test_escapes_closing_script_tag(project):
    content = TrackerScriptService.call(by_key(project), "https://x.test/</script>").content
    assert "</script>" not in content
    assert "<\\/script>" in content


def test_inactive_project_rejected(project):
    Project.objects.filter(pk=project.pk).update(is_active=False)
    with pytest.raises(ProjectAccessError):
        TrackerScriptService.call(by_key(project), API)


def test_lookup_by_pk_serves_same_project(project):
    content = TrackerScriptService.call({"pk": project.pk}, API).content
    assert f"projectId:{project.pk}" in content


def test_etag_same_for_key_and_pk_lookup(project):
    assert (
        TrackerScriptService.call({"pk": project.pk}, API).etag == TrackerScriptService.call(by_key(project), API).etag
    )


@pytest.mark.parametrize("lookup", [{"pk": 999}, {"public_key": "brak-takiego-klucza-xyz"}])
def test_missing_project_rejected(lookup):
    with pytest.raises(ProjectAccessError):
        TrackerScriptService.call(lookup, API)


def test_missing_marker_is_deployment_error(tmp_path, monkeypatch):
    broken = tmp_path / "zebratrack.js"
    broken.write_text("var CONFIG = {apiBaseUrl: ''};", encoding="utf-8")
    monkeypatch.setattr("apps.tracking.services.tracker_script.SCRIPT_PATH", broken)
    load_base_script.cache_clear()
    try:
        with pytest.raises(RuntimeError):
            load_base_script()
    finally:
        load_base_script.cache_clear()


@pytest.mark.parametrize("command", ["consent", "purchase", "addtocart", "add_to_cart"])
def test_drains_queued_api_calls(project, command):
    content = TrackerScriptService.call(by_key(project), API).content
    assert f"{command}:'zebraTrack" in content
