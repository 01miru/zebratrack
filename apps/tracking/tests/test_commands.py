import io

import pytest
from django.core.management import CommandError, call_command

from apps.tracking.models import Project

pytestmark = pytest.mark.django_db


def test_creates_project_with_normalized_unique_origins():
    out = io.StringIO()
    origins = ["https://New.example.test/", "https://new.example.test", "https://www.new.example.test"]
    flags = [arg for origin in origins for arg in ("--origin", origin)]
    call_command("create_tracking_project", "New shop", *flags, stdout=out)
    project = Project.objects.get(name="New shop")
    assert sorted(project.origins.values_list("origin", flat=True)) == [
        "https://new.example.test",
        "https://www.new.example.test",
    ]
    assert f"#{project.pk}" in out.getvalue()
    assert f"/collect/zebratrack/{project.public_key}.js" in out.getvalue()


@pytest.mark.parametrize(
    ("name", "origin"), [(" ", "https://a.test"), ("x" * 151, "https://a.test"), ("Ok", "ftp://a")]
)
def test_rejects_invalid_arguments(name, origin):
    with pytest.raises(CommandError):
        call_command("create_tracking_project", name, origin=[origin], stdout=io.StringIO())
    assert not Project.objects.exists()
