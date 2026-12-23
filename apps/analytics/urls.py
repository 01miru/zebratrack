from django.contrib import admin
from django.urls import path

from . import views

app_name = "analytics"
urlpatterns = [
    path("seo/raport.pdf", admin.site.admin_view(views.SeoPdfView.as_view()), name="seo_pdf"),
    path("seo/", admin.site.admin_view(views.SeoDashboardView.as_view(admin_site=admin.site)), name="seo_dashboard"),
]
