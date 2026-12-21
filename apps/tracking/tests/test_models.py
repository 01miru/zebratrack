import re

import pytest
from django.core.exceptions import ValidationError

from apps.tracking.models import Project, ProjectOrigin

pytestmark = pytest.mark.django_db


def test_origin_normalized_on_save(project):
    origin = ProjectOrigin.objects.create(project=project, origin="https://EXAMPLE.test:443/")
    assert origin.origin == "https://example.test"


def test_origin_clean_reports_invalid(project):
    with pytest.raises(ValidationError) as exc:
        ProjectOrigin(project=project, origin="https://example.test/path").clean()
    assert "origin" in exc.value.message_dict


def test_project_str(project):
    assert str(project) == f"Test shop (#{project.pk})"


def test_project_privacy_mode_defaults_to_consent(project):
    assert project.privacy_mode == "consent"


def test_projects_get_distinct_ingest_keys(project, other_project):
    assert len(project.ingest_key) >= 40
    assert project.ingest_key != other_project.ingest_key


def test_ingest_key_survives_save(project):
    key = project.ingest_key
    project.name = "Nowa nazwa"
    project.save()
    assert Project.objects.get(pk=project.pk).ingest_key == key


def test_projects_get_distinct_public_keys(project, other_project):
    assert re.fullmatch(r"[A-Za-z0-9_-]{22}", project.public_key)
    assert project.public_key != other_project.public_key
