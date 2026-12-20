from django.contrib import admin
from django.urls import path

from . import views

app_name = "analytics"
urlpatterns = [
    path("seo/", admin.site.admin_view(views.SeoDashboardView.as_view(admin_site=admin.site)), name="seo_dashboard"),
]
