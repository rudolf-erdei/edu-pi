"""LCD faces: one visual language, delegated from the service."""

import importlib

import pytest
from PIL import Image, ImageDraw


def _face(mood, variant):
    faces = importlib.import_module("plugins.edupi.lcd_display.faces")
    img = Image.new("RGB", (320, 240), "black")
    faces.draw_face(ImageDraw.Draw(img), 320, 240, mood, variant)
    return img


def test_every_mood_and_variant_draws_and_differs():
    moods = ["happy", "neutral", "sad", "angry", "laughing", "concentrated"]
    rendered = {}
    for mood in moods:
        for variant in (0, 1):
            img = _face(mood, variant)
            assert img.getbbox() is not None, (mood, variant)
            rendered[(mood, variant)] = img.tobytes()

    assert len(set(rendered.values())) == len(rendered), "duplicate face image"


def test_the_face_uses_the_whole_panel():
    """No head outline: artwork must fill the screen, not sit in a box."""
    img = _face("happy", 0)
    left, top, right, bottom = img.getbbox()

    assert right - left > 200
    assert bottom - top > 150


def test_the_service_delegates_mood_drawing_to_the_face_module(monkeypatch):
    lcd_service = importlib.import_module("plugins.edupi.lcd_display.lcd_service")
    calls = []
    monkeypatch.setattr(
        lcd_service.face_art,
        "draw_face",
        lambda draw, w, h, mood, variant: calls.append((mood, variant)),
    )
    service = object.__new__(lcd_service.LCDService)
    image = Image.new("RGB", (320, 240), "black")

    service._draw_mood_face(ImageDraw.Draw(image), 320, 240, lcd_service.Mood.SAD, 1)

    assert calls == [("sad", 1)]


FACE_URL = "/plugins/edupi/lcd_display/api/face/{mood}/{variant}/"


import pytest


@pytest.mark.django_db
def test_each_mood_button_gets_its_two_real_faces(client):
    page = client.get("/plugins/edupi/lcd_display/").content.decode()

    for mood in ("happy", "neutral", "sad", "angry", "laughing", "concentrated"):
        for variant in (0, 1):
            assert FACE_URL.format(mood=mood, variant=variant) in page


def test_face_thumbnail_endpoint_serves_a_png(client):
    response = client.get(FACE_URL.format(mood="happy", variant=0))

    assert response.status_code == 200
    assert response["Content-Type"] == "image/png"
    assert len(response.content) > 1000
    assert response["Cache-Control"].startswith("public")


def test_face_thumbnail_rejects_unknown_moods_and_variants(client):
    assert client.get(FACE_URL.format(mood="ecstatic", variant=0)).status_code == 404
    assert client.get(FACE_URL.format(mood="happy", variant=2)).status_code == 404


def test_happy_variant_one_is_not_the_laughing_face():
    """Both used to be closed eyes + open mouth; the wink makes it distinct."""
    assert _face("happy", 1).tobytes() != _face("laughing", 1).tobytes()


@pytest.mark.django_db
def test_the_current_mood_is_a_label_and_description_in_romanian(client):
    page = client.get(
        "/plugins/edupi/lcd_display/", HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "Mood.HAPPY" not in page
    assert "Fericit" in page
    assert "Fericit - Robotul este vesel" in page


def test_display_information_sits_after_the_display_settings():
    from pathlib import Path

    template = (
        Path(__file__).resolve().parent.parent
        / "plugins/edupi/lcd_display/templates/lcd_display/index.html"
    ).read_text(encoding="utf-8")

    assert template.index("Display Settings") < template.index("Display Information")


class _FakeLcd:
    def __init__(self):
        self.last = None

    def image(self, img):
        self.last = img


def _service_with_fake_lcd():
    import importlib

    lcd_service = importlib.import_module("plugins.edupi.lcd_display.lcd_service")
    service = object.__new__(lcd_service.LCDService)
    service._device = _FakeLcd()
    service._width, service._height = 320, 240
    service._animation_running = False
    service._animation_paused = False
    return service, lcd_service


def _text_bbox(img):
    return img.getbbox()


def test_a_single_letter_fills_the_screen():
    service, _ = _service_with_fake_lcd()

    service.show_text("A")

    left, top, right, bottom = _text_bbox(service._device.last)
    assert right - left > 120
    assert bottom - top > 150


def test_a_word_uses_the_largest_size_that_fits():
    service, _ = _service_with_fake_lcd()

    service.show_text("poppy")

    left, top, right, bottom = _text_bbox(service._device.last)
    assert right - left > 250
    assert bottom - top > 60


def test_a_longer_word_is_shrunk_rather_than_clipped():
    service, _ = _service_with_fake_lcd()

    service.show_text("extraordinary")

    image = service._device.last
    left, top, right, bottom = image.getbbox()
    assert 0 <= left and right <= 320 and 0 <= top and bottom <= 240


def test_choosing_a_mood_resumes_an_animation_paused_by_text(monkeypatch):
    import importlib

    lcd_service = importlib.import_module("plugins.edupi.lcd_display.lcd_service")
    service = object.__new__(lcd_service.LCDService)
    service._is_initialized = True
    service._mood_manager = lcd_service.MoodManager()
    service._animation_running = True
    service._animation_paused = True
    drawn, resumed = [], []
    monkeypatch.setattr(
        service, "show_face_for_mood", lambda mood, face_variant=0: drawn.append(mood)
    )
    monkeypatch.setattr(service, "resume_face_animation", lambda: resumed.append(True))

    service.set_mood(lcd_service.Mood.SAD)

    assert drawn == [lcd_service.Mood.SAD]
    assert resumed == [True]


def test_a_short_phrase_wraps_to_two_lines_and_fills_the_height():
    service, _ = _service_with_fake_lcd()

    service.show_text("Safe to unplug")

    left, top, right, bottom = service._device.last.getbbox()
    assert bottom - top > 110


def test_the_shutdown_screen_is_bye_plus_a_one_line_subtitle():
    service, _ = _service_with_fake_lcd()

    service.show_shutdown_screen()

    img = service._device.last
    assert img is not None
    left, top, right, bottom = img.getbbox()
    # Large BYE above, smaller one-line subtitle below: two separate ink bands.
    rows = [
        y for y in range(img.height) if any(
            img.getpixel((x, y)) != (0, 0, 0) for x in range(img.width)
        )
    ]
    bands = 1 + sum(1 for a, b in zip(rows, rows[1:]) if b - a > 1)
    assert bands >= 2


@pytest.mark.django_db
def test_settings_form_labels_follow_the_interface_language(client):
    """Auto labels from field names stayed English: "Rotation:".

    The form module imported eager gettext, so its labels, help texts and the
    text placeholder were resolved once, in English, at import.
    """
    page = client.get(
        "/plugins/edupi/lcd_display/", HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "Rotație:" in page
    assert "Iluminare din spate:" in page
    assert "Contrast:" in page
    assert "Afișează față zâmbitoare la pornire:" in page
