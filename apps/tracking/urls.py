from django.urls import path

from . import views

app_name = "tracking"
urlpatterns = [
    path("pageview", views.PageViewView.as_view(), name="pageview"),
    path("ads", views.AdsView.as_view(), name="ads"),
    path("conversion", views.ConversionView.as_view(), name="conversion"),
    path("bot", views.BotVisitView.as_view(), name="bot"),
    path("booksy", views.BooksyView.as_view(), name="booksy"),
    path("zebratrack/<int:project_id>.js", views.TrackerScriptView.as_view(), name="script"),
]
