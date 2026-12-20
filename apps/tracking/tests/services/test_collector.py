"""Wspólna logika CollectorService (testowana przez PageViewService, bo baza jest abstrakcyjna)."""

import pytest
from django.http import QueryDict

from apps.tracking.models import PageView, ProjectOrigin
from apps.tracking.services import (
    MalformedRequestError,
    OriginMismatchError,
    PageViewService,
    ProjectAccessError,
)
from apps.tracking.validation import InputError

from ..conftest import ORIGIN, OTHER_ORIGIN

pytestmark = pytest.mark.django_db


def test_saves_common_fields(form, project):
    record = PageViewService.call(form(event="pageview"), ORIGIN)
    assert record.project == project
    assert record.origin == ORIGIN
    assert record.url == ORIGIN + "/produkt?utm_source=google"
    assert record.session_id == "s_abc123"


def test_duplicate_fields_are_malformed(form):
    data = form(event="pageview").copy()
    data.appendlist("project_id", "2")
    with pytest.raises(MalformedRequestError):
        PageViewService.call(data, ORIGIN)


@pytest.mark.parametrize("project_id", ["", "abc", "0", "-1", "9" * 20])
def test_invalid_project_id_is_malformed(form, project_id):
    with pytest.raises(MalformedRequestError):
        PageViewService.call(form(event="pageview", project_id=project_id), ORIGIN)


def test_missing_project_id_is_malformed(project):
    with pytest.raises(MalformedRequestError):
        PageViewService.call(QueryDict("event=pageview"), ORIGIN)


@pytest.mark.parametrize("origin", ["https://attacker.example", OTHER_ORIGIN])
def test_origin_not_allowed_for_project(form, other_project, origin):
    with pytest.raises(ProjectAccessError):
        PageViewService.call(form(event="pageview"), origin)


def test_other_project_rejected(form, other_project):
    with pytest.raises(ProjectAccessError):
        PageViewService.call(form(event="pageview", project_id=str(other_project.pk)), ORIGIN)


def test_unknown_project_rejected(form):
    with pytest.raises(ProjectAccessError):
        PageViewService.call(form(event="pageview", project_id="999999"), ORIGIN)


def test_inactive_project_rejected(form, project):
    project.is_active = False
    project.save()
    with pytest.raises(ProjectAccessError):
        PageViewService.call(form(event="pageview"), ORIGIN)
    assert not PageView.objects.exists()


def test_project_changes_take_effect_immediately(form, project):
    PageViewService.call(form(event="pageview"), ORIGIN)
    ProjectOrigin.objects.filter(project=project).delete()
    with pytest.raises(ProjectAccessError):
        PageViewService.call(form(event="pageview"), ORIGIN)


def test_page_url_must_match_origin(form, other_project):
    with pytest.raises(OriginMismatchError):
        PageViewService.call(form(event="pageview", url=OTHER_ORIGIN + "/"), ORIGIN)


@pytest.mark.parametrize(
    "fields",
    [
        {"session_id": ""},
        {"session_id": "bad id!"},
        {"url": "javascript:alert(1)"},
        {"url": ""},
        {"visitor_id": "x" * 129},
    ],
)
def test_invalid_common_fields(form, fields):
    with pytest.raises(InputError):
        PageViewService.call(form(event="pageview", **fields), ORIGIN)


def test_origin_checked_on_each_call(form, django_assert_num_queries):
    for _ in range(2):
        with django_assert_num_queries(2):  # sprawdzenie projektu/Origin + INSERT
            PageViewService.call(form(event="pageview"), ORIGIN)
