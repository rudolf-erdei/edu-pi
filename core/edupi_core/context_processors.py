"""
Context processors for the edu-pi project.
"""

from django.conf import settings as django_settings
from core.plugin_system.settings import SiteSettings


def plugin_nav(request):
    """Navbar links declared by enabled plugins.

    Every plugin is reachable through its Home card; only a plugin that calls
    ``register_nav_item()`` is advertised on every page. Nothing is added to
    the database and no plugin pages are touched, so this stays a read.
    """
    from core.plugin_system.base import plugin_manager

    items = []
    for plugin in plugin_manager.get_enabled_plugins().values():
        items.extend(plugin.get_nav_items())
    items.sort(key=lambda item: (item["order"], str(item["label"])))
    return {"plugin_nav_items": items}


def site_settings(request):
    """
    Add site settings to template context.

    Returns:
        Dict with site settings for use in templates.
    """
    return {
        # `or` rather than the get() default: the settings form can save an
        # empty string, and get() only falls back when the row is missing.
        # Taken literally, a blank robot name erases the brand from the
        # navbar and the dashboard hero.
        "ROBOT_NAME": SiteSettings.get("tinko.global.robot_name") or "Tinko",
        "SCHOOL_NAME": SiteSettings.get("tinko.global.school_name", ""),
        "SCHOOL_LOGO": SiteSettings.get("tinko.global.logo_path", ""),
        "MEDIA_URL": django_settings.MEDIA_URL,
    }
