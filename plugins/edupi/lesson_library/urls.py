"""URL configuration for the Lessons & Games plugin."""

from django.urls import path

from . import views

app_name = "lesson_library"

urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("year/<int:pk>/", views.YearView.as_view(), name="year"),
    path("class/<int:pk>/", views.ClassGroupView.as_view(), name="class_group"),
    path("item/<int:pk>/", views.ItemView.as_view(), name="item"),
    path("item/<int:pk>/play/", views.item_play, name="item_play"),
    path("tts/", views.tts_speech, name="tts"),
    path("item/<int:pk>/edit/", views.ItemEditView.as_view(), name="item_edit"),
    path("item/<int:pk>/delete/", views.item_delete, name="item_delete"),
    path("upload/", views.UploadView.as_view(), name="upload"),
    path("config/", views.ConfigView.as_view(), name="config"),
    path("config/year/add/", views.year_add, name="year_add"),
    path("config/year/<int:pk>/rename/", views.year_rename, name="year_rename"),
    path("config/year/<int:pk>/delete/", views.year_delete, name="year_delete"),
    path("config/class/add/", views.class_add, name="class_add"),
    path("config/class/<int:pk>/rename/", views.class_rename, name="class_rename"),
    path("config/class/<int:pk>/delete/", views.class_delete, name="class_delete"),
    path("config/type/add/", views.type_add, name="type_add"),
    path("config/type/<int:pk>/rename/", views.type_rename, name="type_rename"),
    path("config/type/<int:pk>/delete/", views.type_delete, name="type_delete"),
    path("config/reorder/", views.reorder, name="reorder"),
]
