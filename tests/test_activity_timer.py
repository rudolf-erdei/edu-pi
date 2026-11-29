"""The Quick Start form must actually start the timer the teacher typed.

`startQuickTimer()` in the dashboard read `duration_minutes` and then called
`startTimer()` with nothing, so the view fell back to the default config: a
teacher typing 5 minutes got the 10-minute default, and the buzzer checkbox
was never sent at all. These tests pin the posted values all the way to the
session row.
"""

import pytest

from plugins.edupi.activity_timer.models import TimerConfig, TimerSession

CONTROL = "/plugins/edupi/activity_timer/control/"
STATUS = "/plugins/edupi/activity_timer/status/"


@pytest.fixture
def no_hardware(monkeypatch):
    """Record what would be started; never touch GPIO or a timer thread."""
    started = []
    monkeypatch.setattr(
        "plugins.edupi.activity_timer.views.timer_service.start_timer",
        lambda session: started.append(session),
    )
    monkeypatch.setattr(
        "plugins.edupi.activity_timer.views.timer_service.initialize_gpio",
        lambda **kwargs: None,
    )
    monkeypatch.setattr(
        "plugins.edupi.activity_timer.views.timer_service.is_timer_running",
        lambda: False,
    )
    return started


@pytest.mark.django_db
def test_a_quick_timer_uses_the_posted_duration(client, no_hardware):
    resp = client.post(
        CONTROL,
        {"action": "start", "duration_minutes": "5", "use_buzzer": "on"},
    )

    assert resp.status_code == 200
    session = TimerSession.objects.latest("id")
    assert session.duration_seconds == 300
    assert session.remaining_seconds == 300
    assert session.config is None
    assert session.enable_buzzer is True
    assert resp.json()["remaining_seconds"] == 300
    assert no_hardware == [session]


@pytest.mark.django_db
def test_a_quick_timer_without_the_checkbox_has_no_buzzer(client, no_hardware):
    client.post(CONTROL, {"action": "start", "duration_minutes": "2"})

    assert TimerSession.objects.latest("id").enable_buzzer is False


@pytest.mark.django_db
@pytest.mark.parametrize("value", ["0", "121", "abc", ""])
def test_a_quick_timer_rejects_a_duration_outside_the_field_range(
    client, no_hardware, value
):
    resp = client.post(
        CONTROL, {"action": "start", "duration_minutes": value}
    )

    assert resp.status_code == 400
    assert TimerSession.objects.count() == 0


@pytest.mark.django_db
def test_starting_a_config_copies_its_buzzer_and_warning_threshold(client, no_hardware):
    config = TimerConfig.objects.create(
        name="Quiet reading",
        duration_minutes=7,
        enable_buzzer=False,
        warning_threshold_percent=35,
    )

    client.post(CONTROL, {"action": "start", "config_id": config.pk})

    session = TimerSession.objects.latest("id")
    assert session.duration_seconds == 420
    assert session.enable_buzzer is False
    assert session.warning_threshold_percent == 35


@pytest.mark.django_db
def test_a_custom_session_still_reports_a_colour_without_a_config():
    session = TimerSession.objects.create(duration_seconds=100, remaining_seconds=90)

    assert session.get_current_color() == "#00FF00"

    session.remaining_seconds = 15
    assert session.get_current_color() == "#FFFF00"

    session.remaining_seconds = 0
    assert session.get_current_color() == "#FF0000"


@pytest.mark.django_db
def test_status_reports_the_warning_threshold_the_page_compares_against(
    client, monkeypatch
):
    session = TimerSession.objects.create(duration_seconds=600, remaining_seconds=600)
    monkeypatch.setattr(
        "plugins.edupi.activity_timer.views.timer_service.get_active_session",
        lambda: session,
    )

    payload = client.get(STATUS).json()

    assert payload["session"]["warning_threshold_percent"] == 20


@pytest.mark.django_db
def test_default_presets_show_in_the_active_language():
    from django.utils import translation

    from plugins.edupi.activity_timer.models import TimerPreset

    preset, _ = TimerPreset.objects.get_or_create(
        preset_type=TimerPreset.PresetType.MINUTE_OF_SILENCE,
        defaults={"name": "Minute of Silence"},
    )

    with translation.override("ro"):
        assert preset.display_name == "Minut de liniște"


@pytest.mark.django_db
def test_a_custom_preset_keeps_the_name_the_teacher_gave_it():
    from plugins.edupi.activity_timer.models import TimerPreset

    preset, _ = TimerPreset.objects.get_or_create(
        preset_type=TimerPreset.PresetType.CUSTOM,
        defaults={"name": "My own timer"},
    )

    assert preset.display_name == "My own timer"


@pytest.mark.django_db
def test_the_dashboard_no_longer_repeats_the_presets_as_quick_presets(client):
    from plugins.edupi.activity_timer.models import TimerPreset

    TimerPreset.objects.get_or_create(
        preset_type=TimerPreset.PresetType.BREAK_TIME,
        defaults={"name": "Break Time", "duration_minutes": 10},
    )

    page = client.get("/plugins/edupi/activity_timer/").content.decode()

    assert "Quick Presets" not in page
    assert "startWithPreset(" not in page


@pytest.mark.django_db
def test_a_config_made_from_a_default_preset_translates_its_stored_name():
    from django.utils import translation

    from plugins.edupi.activity_timer.models import TimerConfig

    config = TimerConfig.objects.create(
        name="Minute of Silence",
        description="60 seconds of silence to calm down and prepare mentally",
        duration_minutes=1,
    )

    with translation.override("ro"):
        assert config.display_name == "Minut de liniște"
        assert (
            config.display_description
            == "60 de secunde de liniște pentru calmare și pregătire mentală"
        )


@pytest.mark.django_db
def test_a_custom_config_keeps_its_own_name():
    from plugins.edupi.activity_timer.models import TimerConfig

    config = TimerConfig.objects.create(name="Reading circle", duration_minutes=5)

    assert config.display_name == "Reading circle"
    assert config.display_description == ""


@pytest.mark.django_db
def test_the_visible_timer_list_translates_stored_default_names(client):
    from plugins.edupi.activity_timer.models import TimerConfig

    TimerConfig.objects.create(name="Minute of Silence", duration_minutes=1)

    page = client.get(
        "/plugins/edupi/activity_timer/", HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "Minut de liniște" in page
    assert "Minute of Silence" not in page


@pytest.mark.django_db
def test_identical_auto_created_configs_are_merged_into_one():
    from plugins.edupi.activity_timer.maintenance import merge_duplicate_configs
    from plugins.edupi.activity_timer.models import TimerConfig, TimerSession

    first = TimerConfig.objects.create(name="Minute of Silence", duration_minutes=1)
    duplicate = TimerConfig.objects.create(
        name="Minute of Silence", duration_minutes=1, is_default=True
    )
    session = TimerSession.objects.create(
        config=duplicate, duration_seconds=60, remaining_seconds=60
    )

    assert merge_duplicate_configs() == 1

    assert TimerConfig.objects.filter(name="Minute of Silence").count() == 1
    first.refresh_from_db()
    session.refresh_from_db()
    assert session.config_id == first.pk
    assert first.is_default is True


@pytest.mark.django_db
def test_the_lcd_shows_the_remaining_time(monkeypatch):
    from plugins.edupi.activity_timer.timer_service import TimerService
    from plugins.edupi.lcd_display import lcd_service as lcd_module

    session = TimerSession.objects.create(duration_seconds=300, remaining_seconds=125)
    service = object.__new__(TimerService)
    service._active_session = session

    shown = []
    monkeypatch.setattr(lcd_module.lcd_service, "is_initialized", lambda: True)
    monkeypatch.setattr(
        lcd_module.lcd_service, "show_text", lambda text, **kw: shown.append(text)
    )

    service._show_lcd_countdown()

    assert shown == ["02:05"]


@pytest.mark.django_db
def test_starting_the_timer_shows_the_countdown_on_the_lcd(monkeypatch):
    import threading

    from plugins.edupi.activity_timer.timer_service import TimerService

    session = TimerSession.objects.create(duration_seconds=300, remaining_seconds=300)
    service = object.__new__(TimerService)
    service._active_session = None
    service._stop_event = threading.Event()
    service._callback = None
    service._is_paused = False
    service._last_update_time = 0.0

    shown = []
    monkeypatch.setattr(service, "_show_lcd_countdown", lambda: shown.append("lcd"))
    monkeypatch.setattr(service, "_update_led_display", lambda: None)
    monkeypatch.setattr(threading, "Thread", lambda **kw: type(
        "T", (), {"daemon": True, "start": lambda self: None}
    )())

    service.start_timer(session)

    assert shown == ["lcd"]


@pytest.mark.django_db
def test_stopping_the_timer_gives_the_face_back_to_the_lcd(monkeypatch):
    import threading

    from plugins.edupi.activity_timer.timer_service import TimerService
    from plugins.edupi.lcd_display import lcd_service as lcd_module

    session = TimerSession.objects.create(duration_seconds=300, remaining_seconds=120)
    service = object.__new__(TimerService)
    service._active_session = session
    service._stop_event = threading.Event()
    service._red_led = service._green_led = service._blue_led = service._buzzer = None

    resumed = []
    monkeypatch.setattr(lcd_module.lcd_service, "is_initialized", lambda: True)
    monkeypatch.setattr(
        lcd_module.lcd_service,
        "resume_face_animation",
        lambda: resumed.append("face"),
    )

    service.stop_timer()

    assert resumed == ["face"]


@pytest.mark.django_db
def test_the_dashboard_beeps_in_the_browser_when_a_timer_ends(client):
    """Sound through the laptop/TV, for boards without a buzzer or speaker.

    The Pi buzzer is optional hardware; the page that started the timer can
    sound a short tone when the session it was watching disappears.
    """
    from django.urls import reverse

    page = client.get(reverse("activity_timer:dashboard")).content.decode()

    assert "AudioContext" in page
    assert "beepTimerDone" in page


@pytest.mark.django_db
def test_dashboard_names_the_default_config_in_the_interface_language(client):
    TimerConfig.objects.create(
        name="Default Timer", duration_minutes=10, is_default=True, is_active=True
    )

    page = client.get(
        "/plugins/edupi/activity_timer/", HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    box = page.split('id="current-config-name"', 1)[1].split("</span>", 1)[0]
    assert "Timer implicit" in box


@pytest.mark.django_db
def test_starting_a_config_tells_the_page_its_name(client, no_hardware):
    config = TimerConfig.objects.create(
        name="Break Time", duration_minutes=10, is_active=True
    )

    response = client.post(
        CONTROL,
        {"action": "start", "config_id": config.id},
        HTTP_ACCEPT_LANGUAGE="ro",
    )

    assert response.json()["config_name"] == "Pauză"


def test_starting_the_timer_twice_does_not_rebuild_the_leds(monkeypatch):
    """Pins were re-claimed on every start: 'GPIO17 is already in use'.

    The service keeps one PWM device per pin; a second start must reuse them
    instead of building new objects the old ones still own.
    """
    from plugins.edupi.activity_timer import timer_service as module

    created = []

    class Led:
        def __init__(self, pin):
            created.append(("led", pin))
            self.value = 0

        def off(self):
            self.value = 0

        def close(self):
            pass

    class Buzzer:
        def __init__(self, pin):
            created.append(("buzzer", pin))

        def off(self):
            pass

        def close(self):
            pass

    service = object.__new__(module.TimerService)
    service._initialized = True
    service._red_led = service._green_led = service._blue_led = service._buzzer = None
    service._brightness = 1.0
    service._pins = None

    monkeypatch.setattr(module, "PWMLED", Led)
    monkeypatch.setattr(module, "Buzzer", Buzzer)

    service.initialize_gpio(17, 27, 22, 3, brightness=100)
    service.initialize_gpio(17, 27, 22, 3, brightness=50)

    assert created == [("led", 17), ("led", 27), ("led", 22), ("buzzer", 3)]
    assert service._brightness == 0.5


@pytest.mark.django_db
def test_sessions_left_running_by_a_restart_are_cancelled_on_boot():
    from plugins.edupi.activity_timer.maintenance import cancel_orphaned_sessions

    running = TimerSession.objects.create(
        status=TimerSession.Status.RUNNING, duration_seconds=60, remaining_seconds=30
    )
    paused = TimerSession.objects.create(
        status=TimerSession.Status.PAUSED, duration_seconds=60, remaining_seconds=20
    )
    done = TimerSession.objects.create(
        status=TimerSession.Status.COMPLETED, duration_seconds=60, remaining_seconds=0
    )

    assert cancel_orphaned_sessions() == 2

    running.refresh_from_db()
    paused.refresh_from_db()
    done.refresh_from_db()
    assert running.status == TimerSession.Status.CANCELLED
    assert paused.status == TimerSession.Status.CANCELLED
    assert done.status == TimerSession.Status.COMPLETED


@pytest.mark.django_db
def test_plugin_boot_cancels_leftover_sessions():
    from plugins.edupi.activity_timer.plugin import Plugin

    leftover = TimerSession.objects.create(
        status=TimerSession.Status.RUNNING, duration_seconds=60, remaining_seconds=30
    )

    Plugin("plugins.edupi.activity_timer").boot()

    leftover.refresh_from_db()
    assert leftover.status == TimerSession.Status.CANCELLED


@pytest.mark.django_db
def test_preset_buttons_reuse_their_config_instead_of_making_new_rows(client):
    """Every press of a preset button used to add another identical row."""
    payload = {
        "name": "Quiz Time",
        "duration_minutes": "15",
        "is_active": "true",
        "reuse": "1",
    }

    first = client.post("/plugins/edupi/activity_timer/configs/create/", payload)
    second = client.post("/plugins/edupi/activity_timer/configs/create/", payload)

    assert first.json()["success"] is True
    assert second.json()["success"] is True
    assert second.json()["reused"] is True
    assert TimerConfig.objects.filter(name="Quiz Time").count() == 1


@pytest.mark.django_db
def test_percent_in_a_translated_label_survives_the_trans_tag(client):
    """Django doubles `%` inside {% trans %}: the catalogue key must match.

    The config table header read "Warning %" on a Romanian page because the
    template looks up "Warning %%", and only "Warning %" existed. The doubled
    key is what the tag actually asks for.
    """
    page = client.get(
        "/plugins/edupi/activity_timer/configs/", HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "% Avertizare" in page
