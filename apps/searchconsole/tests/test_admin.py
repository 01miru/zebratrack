import pytest
from django.urls import reverse

from apps.searchconsole.helpers import inspections_url
from apps.searchconsole.models import LinkImport, LinkRow


def test_inspection_list_filters_from_report(admin_client, project, add_page):
    add_page("/ok", indexed=True, state="Zindeksowana")
    add_page("/nie", indexed=False, state="Nie znaleziono (404)")
    add_page("/brak", age=None, indexed=None)
    add_page("/usunieta", indexed=False, state="Nie znaleziono (404)", removed=True)
    everything = admin_client.get(inspections_url(project.pk)).content.decode()
    assert "/ok</a>" in everything
    assert "/usunieta" not in everything
    for filters in ({"is_indexed__exact": "0"}, {"coverage_state": "Nie znaleziono (404)"}):
        content = admin_client.get(inspections_url(project.pk, **filters)).content.decode()
        assert "/nie</a>" in content
        assert "/ok</a>" not in content


def test_link_list_filters(admin_client, linked):
    sites = LinkImport.objects.create(property=linked, kind="sites")
    latest = LinkImport.objects.create(property=linked, kind="latest")
    LinkRow.objects.create(link_import=sites, value="blog.pl", links=3)
    LinkRow.objects.create(link_import=latest, value="https://inny.pl/x")
    url = reverse("admin:searchconsole_linkrow_changelist")
    params = {"link_import__property__id__exact": linked.pk, "link_import__kind__exact": "latest"}
    content = admin_client.get(url, params).content.decode()
    assert 'href="https://inny.pl/x"' in content
    assert "blog.pl" not in content


@pytest.mark.parametrize("model", ["urlinspection", "linkrow"])
def test_data_is_read_only(admin_client, model):
    assert admin_client.get(reverse(f"admin:searchconsole_{model}_add")).status_code == 403
