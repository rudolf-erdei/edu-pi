"""
Views for the Tinko core application.
"""

from django.shortcuts import render
from django.http import HttpRequest, HttpResponse, JsonResponse, HttpResponseNotAllowed
from django.views.static import serve as static_serve
import json
import subprocess
from django.utils.translation import gettext_lazy as _
from django.contrib import messages
from django.conf import settings

from core.plugin_system.base import plugin_manager
from core.plugin_system.models import PluginStatus
from core.plugin_system.settings import SiteSettings
from core.plugin_system.settings_forms import GlobalSettingsForm, LogoUploadForm
from core.edupi_core.settings_auth import settings_login_required
from core.edupi_core.system.clients import CLIENT_TTL_SECONDS
from core.edupi_core.system.clients import snapshot as client_snapshot
from core.edupi_core.system.history import survey_clean
from core.edupi_core.system.storage import measure_storage
from django.shortcuts import redirect
from django import forms
import logging

logger = logging.getLogger(__name__)


def home_view(request: HttpRequest):
    """
    Main homepage view for teachers.
    Displays all installed plugins with their names and descriptions.
    """
    # Get runtime plugin information from plugin manager
    from core.plugin_system.base import plugin_manager

    plugin_manager.load_all()
    runtime_plugins = plugin_manager.get_enabled_plugins()

    # Build plugin info with URLs
    plugins_with_urls = []
    for plugin_path, plugin in runtime_plugins.items():
        # A plugin may keep itself off the dashboard while staying reachable by
        # URL or through a navbar link it declared.
        if not getattr(plugin, "show_on_home", True):
            continue

        # Get namespace and convert to URL path
        namespace = plugin.get_namespace()
        url_path = namespace.replace(".", "/")

        plugins_with_urls.append(
            {
                "path": plugin_path,
                "name": _(plugin.name),
                "description": _(plugin.description),
                "version": plugin.version,
                "author": plugin.author,
                "icon": getattr(plugin, "icon", "puzzle-piece"),
                "url": f"/plugins/{url_path}/",
            }
        )

    # Teacher-chosen order, with whatever is new appended by name so an
    # update never buries a freshly installed app under a remembered list.
    saved = SiteSettings.get("tinko.home.plugin_order", [])
    position = (
        {path: index for index, path in enumerate(saved)}
        if isinstance(saved, list)
        else {}
    )
    plugins_with_urls.sort(
        key=lambda item: (
            position.get(item["path"], len(position)),
            str(item["name"]),
        )
    )

    context = {
        "title": "Tinko Dashboard",
        "plugins": plugins_with_urls,
        "plugin_count": len(plugins_with_urls),
        "runtime_count": len(runtime_plugins),
    }

    return render(request, "home.html", context)


def home_reorder(request: HttpRequest) -> JsonResponse:
    """Save the teacher's card order for the dashboard.

    Visible cards only: a plugin hidden from Home cannot be dragged, and a
    stale path from an uninstalled plugin is dropped when the list is written.
    The list is validated against what the dashboard is actually showing, so a
    crafted id cannot write an order for a plugin that is not on it.
    """
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    try:
        payload = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"ok": False}, status=400)

    ids = payload.get("ids")
    if (
        not isinstance(ids, list)
        or not all(isinstance(item, str) for item in ids)
        or len(ids) != len(set(ids))
    ):
        return JsonResponse({"ok": False}, status=400)

    plugin_manager.load_all()
    visible = {
        path
        for path, plugin in plugin_manager.get_enabled_plugins().items()
        if getattr(plugin, "show_on_home", True)
    }
    if set(ids) != visible:
        return JsonResponse({"ok": False}, status=400)

    SiteSettings.set("tinko.home.plugin_order", ids)
    return JsonResponse({"ok": True})


class GlobalSettingsFormImpl(GlobalSettingsForm):
    """Global settings form with all required fields."""

    school_name = forms.CharField(
        label=_("School Name"),
        max_length=200,
        required=False,
        help_text=_("The name of your school or institution"),
    )

    robot_name = forms.CharField(
        label=_("Robot Name"),
        max_length=100,
        required=False,
        initial="Tinko",
        help_text=_("Customize the robot's name for your classroom"),
    )

    default_language = forms.ChoiceField(
        label=_("Default Language"),
        choices=[
            ("en", _("English")),
            ("ro", _("Romanian")),
        ],
        required=False,
        help_text=_("Default language for the interface"),
    )

    def get_timezone_choices():
        """Get common timezone choices organized by region."""
        from zoneinfo import available_timezones

        # Common timezones organized by region
        common_timezones = [
            ("UTC", "UTC (Universal Time Coordinated)"),
            ("", "--- Europe ---"),
            ("Europe/London", "London"),
            ("Europe/Paris", "Paris"),
            ("Europe/Berlin", "Berlin"),
            ("Europe/Rome", "Rome"),
            ("Europe/Madrid", "Madrid"),
            ("Europe/Amsterdam", "Amsterdam"),
            ("Europe/Bucharest", "Bucharest"),
            ("Europe/Athens", "Athens"),
            ("Europe/Warsaw", "Warsaw"),
            ("Europe/Vienna", "Vienna"),
            ("Europe/Stockholm", "Stockholm"),
            ("Europe/Oslo", "Oslo"),
            ("Europe/Copenhagen", "Copenhagen"),
            ("Europe/Helsinki", "Helsinki"),
            ("Europe/Dublin", "Dublin"),
            ("Europe/Lisbon", "Lisbon"),
            ("Europe/Prague", "Prague"),
            ("Europe/Budapest", "Budapest"),
            ("Europe/Sofia", "Sofia"),
            ("", "--- America ---"),
            ("America/New_York", "New York (Eastern)"),
            ("America/Chicago", "Chicago (Central)"),
            ("America/Denver", "Denver (Mountain)"),
            ("America/Los_Angeles", "Los Angeles (Pacific)"),
            ("America/Anchorage", "Anchorage (Alaska)"),
            ("America/Honolulu", "Honolulu (Hawaii)"),
            ("America/Toronto", "Toronto"),
            ("America/Vancouver", "Vancouver"),
            ("America/Mexico_City", "Mexico City"),
            ("America/Sao_Paulo", "São Paulo"),
            ("America/Buenos_Aires", "Buenos Aires"),
            ("America/Santiago", "Santiago"),
            ("America/Bogota", "Bogotá"),
            ("America/Lima", "Lima"),
            ("", "--- Asia ---"),
            ("Asia/Tokyo", "Tokyo"),
            ("Asia/Shanghai", "Shanghai"),
            ("Asia/Hong_Kong", "Hong Kong"),
            ("Asia/Singapore", "Singapore"),
            ("Asia/Seoul", "Seoul"),
            ("Asia/Taipei", "Taipei"),
            ("Asia/Bangkok", "Bangkok"),
            ("Asia/Jakarta", "Jakarta"),
            ("Asia/Manila", "Manila"),
            ("Asia/Kuala_Lumpur", "Kuala Lumpur"),
            ("Asia/Dubai", "Dubai"),
            ("Asia/Qatar", "Qatar"),
            ("Asia/Tehran", "Tehran"),
            ("Asia/Baghdad", "Baghdad"),
            ("Asia/Jerusalem", "Jerusalem"),
            ("Asia/Beirut", "Beirut"),
            ("Asia/Damascus", "Damascus"),
            ("Asia/Amman", "Amman"),
            ("Asia/Kolkata", "Kolkata (India)"),
            ("Asia/Mumbai", "Mumbai (India)"),
            ("Asia/Dhaka", "Dhaka"),
            ("Asia/Karachi", "Karachi"),
            ("", "--- Australia/Oceania ---"),
            ("Australia/Sydney", "Sydney"),
            ("Australia/Melbourne", "Melbourne"),
            ("Australia/Brisbane", "Brisbane"),
            ("Australia/Perth", "Perth"),
            ("Australia/Adelaide", "Adelaide"),
            ("Australia/Darwin", "Darwin"),
            ("Australia/Canberra", "Canberra"),
            ("Pacific/Auckland", "Auckland"),
            ("Pacific/Fiji", "Fiji"),
            ("Pacific/Honolulu", "Honolulu"),
            ("", "--- Africa ---"),
            ("Africa/Cairo", "Cairo"),
            ("Africa/Johannesburg", "Johannesburg"),
            ("Africa/Lagos", "Lagos"),
            ("Africa/Nairobi", "Nairobi"),
            ("Africa/Casablanca", "Casablanca"),
            ("Africa/Tunis", "Tunis"),
            ("Africa/Algiers", "Algiers"),
            ("Africa/Tripoli", "Tripoli"),
        ]

        # Filter out empty values (section headers) if they exist
        return [(tz, name) for tz, name in common_timezones if tz]

    timezone = forms.ChoiceField(
        label=_("Timezone"),
        choices=get_timezone_choices(),
        required=False,
        initial="UTC",
        help_text=_("Select your local timezone"),
    )


def serve_media(request: HttpRequest, path: str) -> HttpResponse:
    """Serve an uploaded file (school logo, generated audio) from MEDIA_ROOT.

    MEDIA_ROOT is read per request rather than captured in the URLconf, so
    `override_settings(MEDIA_ROOT=...)` works in tests and a moved media
    directory takes effect without a restart.

    Django's `serve` view is not meant for a busy site, but here the media is
    a handful of files written by this same application on a classroom Pi and
    fetched over the local network: it reads the file per request, which is
    what an upload-then-view flow needs, and `safe_join` refuses any path that
    escapes MEDIA_ROOT.
    """
    return static_serve(request, path, document_root=settings.MEDIA_ROOT)


@settings_login_required
def settings_view(request: HttpRequest) -> HttpResponse:
    """
    Main settings page with tabs for global and plugin settings.
    """
    if request.method == "POST":
        form = GlobalSettingsFormImpl(request.POST, request.FILES)
        logo_form = LogoUploadForm(request.POST, request.FILES)

        if form.is_valid() and logo_form.is_valid():
            # Save form data
            form.save()

            # Handle logo upload
            if request.FILES.get("logo"):
                logo_path = logo_form.save()
                if logo_path:
                    from core.plugin_system.models import SiteSetting

                    SiteSetting.objects.update_or_create(
                        key="tinko.global.logo_path",
                        defaults={
                            "label": "Logo Path",
                            "setting_type": "text",
                            "value": logo_path,
                            "section": "General",
                            "is_system": True,
                        },
                    )

            messages.success(request, _("Global settings saved successfully."))
            return redirect("settings")
        else:
            messages.error(request, _("Please correct the errors below."))
    else:
        form = GlobalSettingsFormImpl()
        logo_form = LogoUploadForm()

    # Get current logo
    from core.plugin_system.models import SiteSetting

    try:
        logo_setting = SiteSetting.objects.get(key="tinko.global.logo_path")
        logo_path = logo_setting.value
    except SiteSetting.DoesNotExist:
        logo_path = None

    # Build tabs
    tabs = [
        {
            "id": "global",
            "label": _("Global Settings"),
            "icon": "globe",
            "active": True,
        }
    ]

    # Add plugin setting tabs. A plugin declares its own settings page in
    # register(); the tab links to it. The page itself stays the only editor
    # for that plugin's configuration.
    plugin_tabs = {}
    for plugin in plugin_manager.get_enabled_plugins().values():
        namespace = plugin.get_namespace().replace(".", "_")
        for index, declared in enumerate(plugin.get_settings_tabs()):
            tab_id = namespace if index == 0 else f"{namespace}_{index + 1}"
            plugin_tabs[tab_id] = declared
            tabs.append(
                {
                    "id": tab_id,
                    "label": declared["label"],
                    "icon": declared["icon"],
                    "active": False,
                }
            )

    # Add Updates tab
    tabs.append(
        {
            "id": "updates",
            "label": _("Updates"),
            "icon": "cog",
            "active": False,
        }
    )

    # Add System tab (storage, connected clients, backup, maintenance)
    tabs.append(
        {
            "id": "system",
            "label": _("System"),
            "icon": "server",
            "active": False,
        }
    )

    tab_id = request.GET.get("tab", "global")
    # An unknown ?tab= lands on Global rather than on a plugin card with
    # nothing in it. The fixed tabs are known by name; a plugin tab is known
    # only because a plugin declared that id.
    if tab_id not in {tab["id"] for tab in tabs}:
        tab_id = "global"
    is_global = tab_id == "global"
    is_update = tab_id == "updates"
    is_system = tab_id == "system"
    is_plugin = tab_id in plugin_tabs
    plugin_tab = plugin_tabs.get(tab_id)

    # Set active status for tabs
    for tab in tabs:
        tab["active"] = (tab["id"] == tab_id)

    context = {
        "title": _("Settings"),
        "form": form,
        "logo_form": logo_form,
        "logo_path": logo_path,
        "is_global": is_global,
        "is_update": is_update,
        "is_system": is_system,
        "is_plugin": is_plugin,
        "plugin_tab": plugin_tab,
        "tabs": tabs,
        "MEDIA_URL": settings.MEDIA_URL,
    }

    if is_system:
        # Only measured for the tab that shows them: walking the media and log
        # directories on every settings request would be work nobody asked for.
        context.update(
            {
                "storage": measure_storage(),
                "clean_previews": survey_clean(),
                "clients": client_snapshot(),
                "client_poll_seconds": settings.CLIENT_POLL_SECONDS,
                "client_ttl_seconds": int(CLIENT_TTL_SECONDS),
            }
        )

    return render(request, "settings/settings_page.html", context)


# The dashboard Power button runs this and nothing else. It is installed
# root:root in a directory the app user cannot write by
# install_power_helper() in scripts/update_infra.sh, which also grants the
# service user exactly this command in /etc/sudoers.d/tinko-poweroff. The halt
# itself lives in the helper, not here, so the sudoers grant is the power-off
# rather than a root shell.
POWER_HELPER = "/usr/local/sbin/tinko-poweroff"


def power_helper_ready() -> tuple[bool, str]:
    """Ask the power helper whether it can actually halt the machine.

    Runs the helper's ``--check`` under the same ``sudo -n`` grant the halt
    will use, so it fails the same way the halt would: no grant (sudo refuses
    non-interactively), no helper installed, or a missing binary. Returns
    ``(ready, message)`` where *message* is the helper's own explanation.

    Never raises: any failure to even run the check is reported as not ready.
    """
    try:
        result = subprocess.run(
            ["sudo", "-n", POWER_HELPER, "--check"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    if result.returncode == 0:
        return True, ""
    return False, (result.stderr or result.stdout).strip() or (
        f"{POWER_HELPER} --check exited {result.returncode}"
    )


def show_shutdown_screen() -> None:
    """Leave a safe-to-unplug frame on the LCD before the Pi halts.

    The panel stays powered while the board is off, so the last image is what
    a teacher reads before pulling the cable. The LCD plugin is optional: a
    missing display or a dead SPI bus must never stop the shutdown itself.
    """
    try:
        from plugins.edupi.lcd_display.lcd_service import lcd_service

        if not lcd_service.is_initialized():
            return
        lcd_service.show_shutdown_screen()
    except Exception as e:
        logger.warning("Could not show the shutdown screen: %s", e)


def power_shutdown(request: HttpRequest):
    """Safely power off the Raspberry Pi (the root-owned helper, root via the
    sudoers rule Tinko installs). Launched detached so daphne going down
    mid-request never kills the poweroff itself.

    The helper is checked synchronously first. It used to spawn
    ``sudo bash -c "<chain>"`` and answer ``ok`` immediately: that only worked
    because Raspberry Pi OS grants the app user ``NOPASSWD: ALL``, so with
    Tinko's own rules alone the button would have shown "shutting down..."
    forever with the Pi still running and nothing logged.
    """
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    ready, reason = power_helper_ready()
    if not ready:
        logger.error("Shutdown not started: power helper not ready: %s", reason)
        return JsonResponse(
            {"ok": False, "error": _("Could not start shutdown")}, status=500
        )

    show_shutdown_screen()

    try:
        subprocess.Popen(
            ["sudo", "-n", POWER_HELPER],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return JsonResponse({"ok": True})
    except OSError as e:
        logger.error("Could not start shutdown: %s", e)
        return JsonResponse(
            {"ok": False, "error": _("Could not start shutdown")}, status=500
        )
