from django.contrib import admin
from django.urls import path

from . import views

app_name = "seo_panel"
# Strony panelu (wpinane pod /admin/audyt-seo/, przed admin.site.urls).
urlpatterns = [
    path("", admin.site.admin_view(views.SeoAuditView.as_view(admin_site=admin.site)), name="audit"),
    path("uruchom/", admin.site.admin_view(views.CrawlRequestView.as_view()), name="crawl"),
]
