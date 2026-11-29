"""URL configuration for the Manuals plugin."""

from django.urls import path

from . import views

app_name = "manuals"

urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("year/<int:pk>/", views.YearView.as_view(), name="year"),
    path("subject/<int:pk>/", views.SubjectView.as_view(), name="subject"),
    path("upload/", views.UploadView.as_view(), name="upload"),
    path("manual/<int:pk>/", views.ViewerView.as_view(), name="viewer"),
    path("manual/<int:pk>/file/", views.manual_file, name="manual_file"),
    path("manual/<int:pk>/edit/", views.ManualEditView.as_view(), name="manual_edit"),
    path("manual/<int:pk>/delete/", views.manual_delete, name="manual_delete"),
    path("config/", views.ConfigView.as_view(), name="config"),
    path("config/year/add/", views.year_add, name="year_add"),
    path("config/year/<int:pk>/rename/", views.year_rename, name="year_rename"),
    path("config/year/<int:pk>/delete/", views.year_delete, name="year_delete"),
    path("config/subject/add/", views.subject_add, name="subject_add"),
    path("config/subject/<int:pk>/rename/", views.subject_rename, name="subject_rename"),
    path("config/subject/<int:pk>/delete/", views.subject_delete, name="subject_delete"),
]
