import pytest

from apps.analytics.forms import DEFAULT_PERIOD, ReportFilterForm
from apps.tracking.models import Project

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("days", [7, 14, 28, 90])
def test_valid_selection(project, other_project, days):
    assert ReportFilterForm({"project": other_project.pk, "period": str(days)}).resolve() == (other_project, days)


def test_default_period_is_seven_days(project):
    assert ReportFilterForm({}).resolve() == (project, 7)


@pytest.mark.parametrize("data", [{}, {"project": "abc", "period": "5"}, {"project": "999999", "period": "x"}])
def test_invalid_values_fall_back_to_defaults(project, data):
    assert ReportFilterForm(data).resolve() == (project, DEFAULT_PERIOD)


def test_default_project_prefers_active():
    Project.objects.create(name="A nieaktywny", is_active=False)
    active = Project.objects.create(name="B aktywny")
    assert ReportFilterForm({}).resolve()[0] == active


def test_no_projects(db):
    assert ReportFilterForm({}).resolve() == (None, DEFAULT_PERIOD)
