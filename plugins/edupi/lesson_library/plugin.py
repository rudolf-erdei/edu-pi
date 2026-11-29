"""Lessons & Games plugin.

A shelf for single-file HTML lessons and games made with an AI assistant,
browsable as Year -> Class -> Type -> Item.
"""

import logging

from django.utils.translation import gettext_lazy as _

from core.plugin_system.base import PluginBase

logger = logging.getLogger(__name__)


class Plugin(PluginBase):
    """Lessons & Games plugin implementation."""

    name = "Lessons & Games"
    description = (
        "Upload single-file HTML lessons and games and browse them by year, "
        "class and type"
    )
    author = "Tinko Team"
    version = "1.0.0"
    icon = "chalkboard-teacher"

    def register(self) -> None:
        """Register models, URLs, the settings tab and the default types."""
        from django.urls import include

        from .models import ClassGroup, Lesson, LessonType, Year

        self.register_model(Year)
        self.register_model(ClassGroup)
        self.register_model(LessonType)
        self.register_model(Lesson)

        self.register_url_pattern(
            "",
            include("plugins.edupi.lesson_library.urls"),
            name="lesson_library",
        )

        self.register_settings_tab(
            _("Lessons & Games"),
            "/plugins/edupi/lesson_library/config/",
            description=_("Years, classes, types and the upload shelf"),
            icon="chalkboard-teacher",
        )

        self._seed_types()

        logger.info(f"{self.name} plugin registered")

    def _seed_types(self) -> None:
        """Create the first type list once, never over the teacher's edits."""
        try:
            from .models import LessonType

            if LessonType.objects.exists():
                return
            for index, name in enumerate((_("Game"), _("Lesson"), _("Exercise"))):
                LessonType.objects.create(name=name, sort_order=index)
        except Exception as e:
            # The plugin's URLs and models are already registered; a database
            # that is not migrated yet must not stop the app from booting.
            logger.warning(f"Could not seed lesson types: {e}")

    def uninstall(self) -> None:
        logger.info(f"{self.name} plugin uninstalled")
