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
