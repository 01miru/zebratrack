from django.contrib import admin
from django.urls import path

from . import views

app_name = "searchconsole"
# Strony panelu (wpinane pod /admin/search-console/, przed admin.site.urls).
urlpatterns = [
    path("uslugi/", admin.site.admin_view(views.PropertiesView.as_view(admin_site=admin.site)), name="properties"),
    path(
        "skutecznosc/",
        admin.site.admin_view(views.PerformanceView.as_view(admin_site=admin.site)),
        name="performance",
    ),
    path("indeksowanie/", admin.site.admin_view(views.IndexingView.as_view(admin_site=admin.site)), name="indexing"),
    path("linki/", admin.site.admin_view(views.LinksView.as_view(admin_site=admin.site)), name="links"),
    path("<int:project_id>/import-linkow/", admin.site.admin_view(views.LinkImportView.as_view()), name="link_import"),
    path("<int:project_id>/podepnij/", admin.site.admin_view(views.PropertyLinkView.as_view()), name="link"),
    path(
        "<int:project_id>/odepnij/<int:pk>/",
        admin.site.admin_view(views.PropertyUnlinkView.as_view()),
        name="unlink",
    ),
]
