from io import BytesIO

import pytest
from django.utils import timezone
from pypdf import PdfReader

from apps.analytics.services import SeoPdfService
from apps.seo.models import SeoCrawl, SeoIssue, SeoPage
from apps.tracking.models import Conversion, ProjectOrigin

from ..conftest import NOW, SITE

pytestmark = pytest.mark.django_db


def test_project_period_and_polish_text(project, other_project, make_pageview, make_conversion, monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: NOW)
    project.name = "Łąka i żółwie"
    make_pageview("a", "/koszule?utm_source=prywatne", kind="ai", host="chatgpt.com")
    make_pageview("b", "/spoza-okresu", days_ago=9)
    make_pageview("c", "/inna-firma", project=other_project)
    make_conversion("a", Conversion.Kind.PHONE)
    make_conversion("a", Conversion.Kind.ADD_TO_CART)
    reader = PdfReader(BytesIO(SeoPdfService.call(project, 7)))
    first, second = [page.extract_text() for page in reader.pages]
    assert "Łąka i żółwie" in first
    assert "14.12.2026 – 20.12.2026" in first
    assert "07.12.2026 – 13.12.2026" in first
    assert "100,0%" in first
    assert "/koszule" in second
    assert "chatgpt.com" in second
    assert "Kliknięcie telefonu" in second
    assert "Dodanie do koszyka" not in second
    assert "prywatne" not in second
    assert "/spoza-okresu" not in second
    assert "/inna-firma" not in second


def test_empty_project(project):
    reader = PdfReader(BytesIO(SeoPdfService.call(project, 90)))
    assert "Brak zarejestrowanych sesji" in reader.pages[0].extract_text()
    assert "Brak zakończonego audytu" in reader.pages[1].extract_text()


def test_includes_current_audit(project):
    ProjectOrigin.objects.create(project=project, origin=SITE)
    SeoCrawl.objects.create(project=project, origin=SITE, status="finished", finished_at=timezone.now())
    page = SeoPage.objects.create(project=project, origin=SITE, url=SITE)
    SeoIssue.objects.create(page=page, rule="title_missing", severity="high")
    SeoIssue.objects.create(page=page, rule="meta_missing", severity="high", ignored=True)
    reader = PdfReader(BytesIO(SeoPdfService.call(project, 28)))
    text = reader.pages[1].extract_text()
    assert "Brak tytułu" in text
    assert "Brak meta description" not in text
