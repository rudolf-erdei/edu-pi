"""LCD faces: one visual language, delegated from the service."""

import importlib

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
