"""Manuals plugin.

A shelf for PDF school manuals, browsable as Year -> Subject -> Manual and
read as a two-page book on the classroom TV.
"""

import logging

from django.utils.translation import gettext_lazy as _

from core.plugin_system.base import PluginBase

logger = logging.getLogger(__name__)


class Plugin(PluginBase):
    """Manuals plugin implementation."""

    name = "Manuals"
    description = (
        "Browse and read PDF manuals by year and subject"
    )
    author = "Tinko Team"
    version = "1.0.0"
    icon = "book-open"
    requires = ["plugins.edupi.lesson_library"]

    def register(self) -> None:
        """Register the model, URLs and the Settings tab."""
        from django.urls import include

        from .models import Manual

        self.register_model(Manual)

        self.register_url_pattern(
            "",
            include("plugins.edupi.manuals.urls"),
            name="manuals",
        )

        self.register_settings_tab(
            _("Manuals"),
            "/plugins/edupi/manuals/config/",
            description=_("Years, subjects and the manual shelf"),
            icon="book-open",
        )

        logger.info(f"{self.name} plugin registered")

    def uninstall(self) -> None:
        logger.info(f"{self.name} plugin uninstalled")
