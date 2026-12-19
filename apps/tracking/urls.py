from django.urls import path

from . import views

app_name = "tracking"
# Nie zmieniamy rozszerzenia .php: to jedynie ścieżka URL, Django obsługuje ją bez PHP.
urlpatterns = [
    path("pageview-track.php", views.pageview, name="pageview"),
    path("ads-track.php", views.ads, name="ads"),
    path("conversion-track.php", views.conversion, name="conversion"),
    path("booksy-trace.php", views.booksy, name="booksy"),
]
