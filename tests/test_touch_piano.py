"""Tests for the Touch Piano hardware path.

The field Pi runs a gpiozero release whose ``DigitalInputDevice`` does not
accept arbitrary attributes. Assigning a private ``_name`` to each device made
``initialize_gpio`` abort on the first key, so no physical key worked and every
web press logged a GPIO error.
"""

from unittest import mock

import pytest
from django.urls import reverse

from plugins.edupi.touch_piano import piano_service as module


class SlottedDigitalInputDevice:
    """A device like the real one: fixed attributes, no ``_name`` slot."""

    __slots__ = ("pin", "pull_up", "when_activated", "when_deactivated", "closed")

    created = 0

    def __init__(self, pin, pull_up=True):
        type(self).created += 1
        self.pin = pin
        self.pull_up = pull_up
        self.when_activated = None
        self.when_deactivated = None
        self.closed = False

    def close(self):
        self.closed = True


def test_gpio_initialization_does_not_write_attributes_onto_devices():
    service = module.piano_service
    service.cleanup_gpio()

    with mock.patch.object(module, "DigitalInputDevice", SlottedDigitalInputDevice):
        initialized = service.initialize_gpio()

    try:
        assert initialized is True
        assert len(service._gpio_devices) == len(module.DEFAULT_KEY_MAPPING)
        assert all(
            device.pull_up for device in service._gpio_devices.values()
        )
        # DigitalInputDevice has when_activated/when_deactivated; Button has
        # when_pressed/when_released. Assigning the wrong pair aborts init.
        assert all(
            callable(device.when_activated) and callable(device.when_deactivated)
            for device in service._gpio_devices.values()
        )
    finally:
        service.cleanup_gpio()


@pytest.mark.django_db
def test_the_keys_play_in_the_browser_not_only_on_the_pi(client):
    """A machine without speakers must still play: sound comes from the page.

    The Pi renders WAVs and plays them on its own sound card, which many
    installs do not have. The keyboard therefore needs its own Web Audio
    oscillator, fed by each key's frequency.
    """
    page = client.get(reverse("touch_piano:dashboard")).content.decode()

    assert "AudioContext" in page
    assert "data-frequency=" in page


def test_web_presses_do_not_also_play_on_the_pi_speaker():
    """The browser plays the note; the board must not double it."""
    service = module.piano_service
    with mock.patch.object(service, "_play_note") as play_note:
        service.simulate_key_press(1, play_audio=False)
        service.simulate_key_release(1)

    play_note.assert_not_called()


def test_web_presses_reuse_an_initialized_gpio_mapping():
    """Web play must not rebuild the touch devices on every press.

    Rebuilding closed and reopened six inputs per click; on a Pi that is
    slow and logs a GPIO busy error whenever an old object still holds a pin.
    """
    service = module.piano_service
    service.cleanup_gpio()

    SlottedDigitalInputDevice.created = 0
    with mock.patch.object(module, "DigitalInputDevice", SlottedDigitalInputDevice):
        service.prepare_for_web_play()
        first = list(service._gpio_devices.values())
        service.prepare_for_web_play()
        second = list(service._gpio_devices.values())

    try:
        assert SlottedDigitalInputDevice.created == len(module.DEFAULT_KEY_MAPPING)
        assert first == second
    finally:
        service.cleanup_gpio()


@pytest.mark.django_db
def test_default_config_reads_romanian(client):
    """The seeded default configuration is stored in English; show it translated."""
    from plugins.edupi.touch_piano.models import PianoConfig

    PianoConfig.objects.create(
        name="Default Piano", description="Standard 6-key piano layout"
    )

    page = client.get(
        reverse("touch_piano:config_list"), HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "Pian implicit" in page
    assert "Schemă standard pian cu 6 taste" in page


@pytest.mark.django_db
def test_settings_tab_description_follows_the_interface_language(client):
    from django.contrib.auth.models import User

    client.force_login(User.objects.create_superuser("admin", "a@b.c", "pw"))
    page = client.get(
        "/settings/?tab=edupi_touch_piano", HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "Volum, sensibilitate la atingere și aranjarea clapelor" in page


def test_touching_the_pin_is_the_deactivated_event_not_activation():
    """Pull-up wiring: touch shorts to ground, so the pin goes inactive.

    Mapping the handlers the intuitive way round would play on release.
    """
    service = module.piano_service
    service.cleanup_gpio()
    pressed, released = [], []

    with mock.patch.object(module, "DigitalInputDevice", SlottedDigitalInputDevice):
        service.initialize_gpio()
        try:
            service._key_press_callback = pressed.append
            service._key_release_callback = lambda key, duration: released.append(key)
            device = service._gpio_devices[1]
            device.when_deactivated()   # finger touches the pad
            device.when_activated()     # finger lifts
        finally:
            service.cleanup_gpio()

    assert pressed == [1]
    assert released == [1]
