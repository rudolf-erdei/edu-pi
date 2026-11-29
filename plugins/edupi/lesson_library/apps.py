from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class LessonLibraryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "plugins.edupi.lesson_library"
    label = "edupi_lesson_library"
    verbose_name = _("Lessons & Games")
