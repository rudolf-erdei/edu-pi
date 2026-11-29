from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class ManualsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "plugins.edupi.manuals"
    label = "edupi_manuals"
    verbose_name = _("Manuals")
