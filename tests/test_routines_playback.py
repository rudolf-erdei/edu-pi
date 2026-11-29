"""Playback path for routines.

The player used to load a routine, leave it ``pending`` and stop: the web page
only ever sent ``start``, and the service refused to move without a cached
WAV. On a board with no TTS the session sat in "În așteptare" forever and
nothing was heard. The browser now speaks the lines itself; the server still
has to track which line is current so status and progress are real.
"""

import json

import pytest
from django.urls import reverse

from plugins.edupi.routines.models import Routine
from plugins.edupi.routines.services.routine_player import routine_player

pytestmark = pytest.mark.django_db

CONTROL = "routines:routine_control"
STATUS = "routines:routine_status"


def _routine():
    return Routine.objects.create(
        title="Finger Stretch",
        content="First line\nSecond line\nThird line",
        tts_engine=Routine.TTSEngine.PYTTSX3,
    )


def _control(client, **payload):
    return client.post(
        reverse(CONTROL),
        data=json.dumps(payload),
        content_type="application/json",
    )


@pytest.fixture(autouse=True)
def _fresh_player():
    routine_player.reset()
    yield
    routine_player.reset()


def test_play_starts_the_session_even_with_no_cached_audio(client):
    routine = _routine()
    assert _control(client, action="start", routine_id=routine.id).json()["success"]

    response = _control(client, action="play")

    assert response.json()["success"] is True
    status = client.get(reverse(STATUS)).json()["session"]
    assert status["status"] == "playing"
    assert status["current_line_index"] == 0


def test_next_line_advances_the_tracked_line_without_audio(client):
    routine = _routine()
    _control(client, action="start", routine_id=routine.id)
    _control(client, action="play")

    response = _control(client, action="next")

    assert response.json()["success"] is True
    status = client.get(reverse(STATUS)).json()["session"]
    assert status["current_line_index"] == 1
    assert status["current_line"] == "Second line"


def test_the_player_page_speaks_the_lines_itself(client):
    """Sound must come from the browser: the Pi may have no speakers."""
    routine = _routine()

    page = client.get(
        reverse("routines:routine_player", args=[routine.id])
    ).content.decode()

    assert "speechSynthesis" in page
    assert "SpeechSynthesisUtterance" in page


def test_default_categories_read_romanian(client):
    """Seeded category names and descriptions are English in the database."""
    from plugins.edupi.routines.models import RoutineCategory

    category = RoutineCategory.objects.create(
        category_type=RoutineCategory.CategoryType.WARM_UP,
        name="Warm-up",
        description="Routines to warm up before activities",
    )
    Routine.objects.create(title="Stretch", content="Line", category=category)

    page = client.get(
        reverse("routines:dashboard"), HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "Încălzire" in page
    assert "Rutine de încălzire înainte de activități" in page
