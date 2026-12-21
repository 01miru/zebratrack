from django.urls import path, re_path

from . import views

app_name = "tracking"
urlpatterns = [
    path("pageview", views.PageViewView.as_view(), name="pageview"),
    path("ads", views.AdsView.as_view(), name="ads"),
    path("conversion", views.ConversionView.as_view(), name="conversion"),
    path("bot", views.BotVisitView.as_view(), name="bot"),
    path("booksy", views.BooksyView.as_view(), name="booksy"),
    re_path(r"^zebratrack/(?P<public_key>[A-Za-z0-9_-]{16,32})\.js$", views.TrackerScriptView.as_view(), name="script"),
    # Przestarzały adres po ID projektu: zostaje dla tagów i wtyczek zainstalowanych przed kluczem publicznym.
    path("zebratrack/<int:project_id>.js", views.LegacyTrackerScriptView.as_view(), name="script_legacy"),
]
