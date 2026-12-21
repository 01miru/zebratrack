import io
import zipfile

import pytest

from apps.tracking.helpers import SCRIPT_STUB, php_string
from apps.tracking.services import ProjectAccessError, WordPressPluginService
from apps.tracking.services.wordpress_plugin import PLUGIN_DIR

pytestmark = pytest.mark.django_db

ENDPOINT = "https://api.example.test/collect/bot"
SCRIPT_URL = "https://api.example.test/script/1.js"


@pytest.fixture
def archive(project):
    return WordPressPluginService.call(project.pk, ENDPOINT, SCRIPT_URL)


@pytest.fixture
def files(archive):
    with zipfile.ZipFile(io.BytesIO(archive.content)) as zf:
        return {name: zf.read(name).decode() for name in zf.namelist()}


def test_filename_contains_project_id(archive, project):
    assert archive.filename == f"zebratrack-ai-bots-projekt-{project.pk}.zip"


def test_contains_plugin_files_in_plugin_directory(files):
    assert "zebratrack-ai-bots/zebratrack-ai-bots.php" in files
    assert all(name.startswith("zebratrack-ai-bots/") for name in files)


def test_readme_is_not_included(files):
    assert "zebratrack-ai-bots/README.md" not in files


def test_plugin_file_matches_source(files):
    source = (PLUGIN_DIR / "zebratrack-ai-bots.php").read_text(encoding="utf-8")
    assert files["zebratrack-ai-bots/zebratrack-ai-bots.php"] == source


def test_config_contains_project_settings(files, project):
    config = files["zebratrack-ai-bots/config.php"]
    assert config.startswith("<?php")
    assert "defined('ABSPATH')" in config
    assert f"'endpoint' => '{ENDPOINT}'" in config
    assert f"'project_id' => '{project.pk}'" in config
    assert f"'ingest_key' => '{project.ingest_key}'" in config
    assert f"'script_url' => '{SCRIPT_URL}'" in config


def test_plugin_stub_matches_backend_stub(files):
    plugin = files["zebratrack-ai-bots/zebratrack-ai-bots.php"]
    stub = SCRIPT_STUB.removeprefix("<script>").removesuffix("</script>")
    assert stub in plugin


@pytest.mark.parametrize(
    ("value", "expected"),
    [("abc", "'abc'"), ("a'b", "'a\\'b'"), ("a\\b", "'a\\\\b'")],
)
def test_php_string_escapes(value, expected):
    assert php_string(value) == expected


def test_missing_project_raises():
    with pytest.raises(ProjectAccessError):
        WordPressPluginService.call(999999, ENDPOINT, SCRIPT_URL)
