import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse

pytestmark = pytest.mark.django_db
URL = reverse("analytics:seo_dashboard")


def test_anonymous_redirected_to_login(client):
    response = client.get(URL)
    assert response.status_code == 302
    assert reverse("admin:login") in response["Location"]


def test_staff_needs_view_project_permission(client, project):
    staff = User.objects.create_user("staff", password="x", is_staff=True)
    client.force_login(staff)
    assert client.get(URL).status_code == 403
    staff.user_permissions.add(Permission.objects.get(codename="view_project"))
    assert client.get(URL).status_code == 200


def test_renders_selected_project_and_period(admin_client, project, other_project):
    response = admin_client.get(URL, {"project": other_project.pk, "period": 7})
    assert response.status_code == 200
    assert response.templates[0].name == "analytics/seo_dashboard.html"
    assert response.context["report"].project == other_project
    assert response.context["report"].period.days == 7
    assert response.context["form"].initial == {"project": other_project, "period": 7}


def test_report_sections_rendered(admin_client, project, make_pageview):
    make_pageview("s1", "/oferta", kind="referral", host="www.google.pl")
    content = admin_client.get(URL).content.decode()
    for section in ("Sesje dziennie wg kanału", "Strony docelowe", "Wyszukiwarki", "Audyt tytułów"):
        assert section in content
    assert 'data-type="doughnut"' in content


def test_sidebar_branding_rendered(admin_client, settings):
    content = admin_client.get(URL).content.decode()
    assert settings.UNFOLD["SITE_SUBHEADER"] in content


def test_empty_period_message(admin_client, project):
    assert "Brak odsłon w wybranym okresie" in admin_client.get(URL).content.decode()


def test_no_projects(admin_client):
    response = admin_client.get(URL)
    assert "Brak projektów" in response.content.decode()
    assert "report" not in response.context


def test_untrusted_page_data_is_escaped(admin_client, project, make_pageview):
    make_pageview("s1", "/x", title="<b>Tytuł</b>")
    content = admin_client.get(URL).content.decode()
    assert "&lt;b&gt;Tytuł&lt;/b&gt;" in content
    assert "<b>Tytuł</b>" not in content


def test_sidebar_link(admin_client, project):
    assert URL in admin_client.get(reverse("admin:index")).content.decode()


def test_ai_bots_section_rendered(admin_client, project, make_bot_visit):
    make_bot_visit("GPTBot", "OpenAI", "training", "/oferta")
    content = admin_client.get(URL).content.decode()
    assert "Boty AI · wizyty: 1" in content
    assert "GPTBot" in content


def test_ai_bots_empty_hint(admin_client, project):
    assert "Brak wizyt botów AI" in admin_client.get(URL).content.decode()


def test_unfold_labels_are_polish(admin_client, project, make_pageview):
    make_pageview("s1", "/x")
    content = admin_client.get(URL).content.decode()
    assert "Brak danych" in content
    assert "Wszystkie aplikacje" in content
    assert "No data" not in content


def test_icons_and_clean_title_audit(admin_client, project, make_pageview):
    make_pageview("s1", "/oferta", title="Oferta")
    content = admin_client.get(URL).content.decode()
    assert "bar_chart" in content
    assert "Brak problemów" in content


def test_untrusted_referrer_host_is_escaped(admin_client, project, make_pageview):
    make_pageview("s1", "/x", kind="referral", host="<i>zly.pl</i>")
    content = admin_client.get(URL).content.decode()
    assert "&lt;i&gt;zly.pl&lt;/i&gt;" in content
    assert "<i>zly.pl</i>" not in content
