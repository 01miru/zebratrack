import io
import zipfile

import pytest

from apps.tracking.helpers import SCRIPT_STUB
from apps.tracking.services import PrestaShopModuleService, ProjectAccessError
from apps.tracking.services.prestashop_module import MODULE_DIR

pytestmark = pytest.mark.django_db

ENDPOINT = "https://api.example.test/collect/bot"
SCRIPT_URL = "https://api.example.test/script/1.js"
MAIN_FILE = "zebratrackaibots/zebratrackaibots.php"


@pytest.fixture
def archive(project):
    return PrestaShopModuleService.call(project.pk, ENDPOINT, SCRIPT_URL)


@pytest.fixture
def files(archive):
    with zipfile.ZipFile(io.BytesIO(archive.content)) as zf:
        return {name: zf.read(name).decode() for name in zf.namelist()}


def test_filename_contains_project_id(archive, project):
    assert archive.filename == f"zebratrackaibots-projekt-{project.pk}.zip"


def test_contains_module_files_in_module_directory(files):
    assert MAIN_FILE in files
    assert "zebratrackaibots/index.php" in files
    assert all(name.startswith("zebratrackaibots/") for name in files)


def test_readme_is_not_included(files):
    assert "zebratrackaibots/README.md" not in files


def test_module_file_matches_source(files):
    assert files[MAIN_FILE] == (MODULE_DIR / "zebratrackaibots.php").read_text(encoding="utf-8")


def test_module_declares_supported_prestashop_versions(files):
    assert "$this->ps_versions_compliancy = ['min' => '1.7.6.0', 'max' => '9.99.99']" in files[MAIN_FILE]


def test_module_checks_minimum_php_version_before_install(files):
    source = files[MAIN_FILE]
    assert source.index("PHP_VERSION_ID < 70100") < source.index("parent::install()")


def test_config_contains_project_settings(files, project):
    config = files["zebratrackaibots/config.php"]
    assert config.startswith("<?php")
    assert "defined('_PS_VERSION_')" in config
    assert f"'endpoint' => '{ENDPOINT}'" in config
    assert f"'project_id' => '{project.pk}'" in config
    assert f"'ingest_key' => '{project.ingest_key}'" in config
    assert f"'script_url' => '{SCRIPT_URL}'" in config


def test_module_stub_matches_backend_stub(files):
    stub = SCRIPT_STUB.removeprefix("<script>").removesuffix("</script>")
    assert stub in files[MAIN_FILE]


def test_missing_project_raises():
    with pytest.raises(ProjectAccessError):
        PrestaShopModuleService.call(999999, ENDPOINT, SCRIPT_URL)
