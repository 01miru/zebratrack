"""URL configuration for zebratrack project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/

Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import include, path

# Nagłówki panelu konfiguruje słownik UNFOLD w config/settings.py.

urlpatterns = [
    # Własne strony panelu muszą być przed admin.site.urls.
    path("admin/analytics/", include("apps.analytics.urls")),
    path("admin/audyt-seo/", include("apps.seo.urls")),
    path("admin/search-console/", include("apps.searchconsole.urls")),
    path("admin/", admin.site.urls),
    path("collect/", include("apps.tracking.urls")),
    path("health/", include("apps.healthcheck.urls")),
]
