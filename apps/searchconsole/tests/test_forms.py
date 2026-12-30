from django.core.files.uploadedfile import SimpleUploadedFile

from apps.searchconsole import forms
from apps.searchconsole.models import SearchConsoleProperty
from apps.tracking.models import Project

from .conftest import FOREIGN_SITE


def build(project, linked, content=b"x"):
    data = {"property": linked.pk, "kind": "sites"}
    return forms.LinkImportForm(project, data, {"file": SimpleUploadedFile("linki.csv", content)})


def test_valid_form(project, linked):
    assert build(project, linked).is_valid()


def test_rejects_property_of_other_project(project):
    other = SearchConsoleProperty.objects.create(project=Project.objects.create(name="Inny"), site_url=FOREIGN_SITE)
    assert "property" in build(project, other).errors


def test_rejects_too_large_file(project, linked, monkeypatch):
    monkeypatch.setattr(forms, "MAX_FILE_SIZE", 2)
    assert "file" in build(project, linked, b"xxx").errors
