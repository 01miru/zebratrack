import pytest

from apps.tracking.services import PreflightService, ProjectAccessError

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db


def test_allowed_origin(project):
    assert PreflightService.call(ORIGIN) is None


def test_unknown_origin(project):
    with pytest.raises(ProjectAccessError):
        PreflightService.call("https://attacker.example")


def test_inactive_project_origin(project):
    project.is_active = False
    project.save()
    with pytest.raises(ProjectAccessError):
        PreflightService.call(ORIGIN)
