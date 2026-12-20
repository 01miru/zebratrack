import pytest

from apps.tracking.models import Project, ProjectOrigin

ORIGIN = "https://shop.example.test"
OTHER_ORIGIN = "https://other.example.test"
PAGE_URL = ORIGIN + "/produkt?utm_source=google&key=secret#hidden"


@pytest.fixture
def project(db):
    project = Project.objects.create(name="Test shop")
    ProjectOrigin.objects.create(project=project, origin=ORIGIN)
    return project


@pytest.fixture
def other_project(db):
    project = Project.objects.create(name="Other shop")
    ProjectOrigin.objects.create(project=project, origin=OTHER_ORIGIN)
    return project


@pytest.fixture
def payload(project):
    """Fabryka danych formularza kolektora: wspólne pola + identyfikatory, nadpisywalne argumentami."""

    def make(**fields):
        return {
            "project_id": str(project.pk),
            "session_id": "s_abc123",
            "url": PAGE_URL,
            "visitor_id": "v_abc123",
            "ad_session_id": "ad_abc123",
            **fields,
        }

    return make
