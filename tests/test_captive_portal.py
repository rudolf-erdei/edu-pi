"""Captive-portal state checks must read what nmcli actually prints.

``nmcli -g GENERAL.STATE device show wlan0`` prints ``100 (connected)``, not
``connected``. ``startup_check.sh`` compared it with ``connected*``, so:

- ``hotspot_is_up()`` was always false. The hotspot came up, was given
  ``10.42.0.1``, and the script still waited 20 s, retried, and failed — setup
  mode never reached dnsmasq or the portal. That is the offline/setup branch
  which had never run on hardware (ISSUES.md).
- ``wlan0_has_realtime_connection()`` was always false, so a real WiFi
  connection with a failed internet probe would have been torn down into setup
  mode — the false positive the check exists to prevent.

``portal.py``'s ``_in_hotspot_mode()`` used ``state.startswith('connected')``
and had the same bug.
"""

import subprocess

import pytest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
STARTUP = REPO_ROOT / "wifi-connect" / "startup_check.sh"


def _run_checks(state, connection, address):
    """Source the real script's functions with a fake nmcli and run them."""
    script = STARTUP.read_text(encoding="utf-8")
    # Drop the `main "$@"` call so sourcing only defines functions/variables.
    script = script.rsplit('main "$@"', 1)[0]
    harness = f'''
nmcli() {{
    case "$2" in
        "GENERAL.STATE,GENERAL.CONNECTION") printf '%s\\t%s' "$STATE" "$CONN" ;;
        "GENERAL.STATE") echo "$STATE" ;;
        "GENERAL.CONNECTION") echo "$CONN" ;;
        "IP4.ADDRESS") echo "$ADDR" ;;
    esac
}}
{script}
hotspot_is_up && echo hotspot=yes || echo hotspot=no
wlan0_has_realtime_connection && echo real=yes || echo real=no
'''
    import tempfile

    with tempfile.NamedTemporaryFile(
        "w", suffix=".sh", delete=False, encoding="utf-8"
    ) as handle:
        handle.write(harness)
        harness_path = handle.name
    done = subprocess.run(
        ["bash", harness_path],
        capture_output=True,
        text=True,
        timeout=30,
        env={
            "PATH": "/usr/bin:/bin",
            "STATE": state,
            "CONN": connection,
            "ADDR": address,
        },
    )
    assert done.returncode == 0, done.stderr
    return dict(
        line.split("=") for line in done.stdout.splitlines() if "=" in line
    )


def test_the_hotspot_is_recognised_when_nmcli_reports_100_connected():
    result = _run_checks("100 (connected)", "Tinko-Setup", "10.42.0.1/24")

    assert result == {"hotspot": "yes", "real": "no"}


def test_a_real_network_is_recognised_as_not_the_hotspot():
    result = _run_checks("100 (connected)", "SchoolWiFi", "192.168.1.50/24")

    assert result == {"hotspot": "no", "real": "yes"}


def test_a_disconnected_radio_is_neither():
    result = _run_checks("30 (disconnected)", "", "")

    assert result == {"hotspot": "no", "real": "no"}


def test_portal_recognises_nmcli_100_connected():
    import importlib.util

    path = REPO_ROOT / "wifi-connect" / "portal.py"
    spec = importlib.util.spec_from_file_location("tinko_portal", path)
    portal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(portal)

    with mock.patch.object(
        portal.subprocess,
        "check_output",
        side_effect=["100 (connected)", "Tinko-Setup"],
    ):
        assert portal._in_hotspot_mode() is True


class TestPortalPages:
    """The pages must carry the hotspot credentials and the address to open."""

    @pytest.fixture
    def client(self):
        import importlib.util

        path = REPO_ROOT / "wifi-connect" / "portal.py"
        spec = importlib.util.spec_from_file_location("tinko_portal_pages", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.app.config["TESTING"] = True
        return module, module.app.test_client()

    def test_the_setup_page_shows_the_hotspot_and_the_portal_url(self, client):
        module, flask_client = client
        with mock.patch.object(module, "get_available_ssids", return_value=[]):
            resp = flask_client.get("/")

        body = resp.data.decode()
        assert resp.status_code == 200
        assert "Tinko-Setup" in body
        assert "tinko1234" in body
        assert "http://10.42.0.1" in body

    def test_the_setup_page_loads_nothing_from_the_internet(self, client):
        module, flask_client = client
        with mock.patch.object(module, "get_available_ssids", return_value=[]):
            body = flask_client.get("/").data.decode()

        assert "https://" not in body
        assert "fonts.googleapis" not in body
        assert "<style>" in body

    def test_the_wait_page_repeats_the_address_to_open(self, client):
        module, flask_client = client
        with mock.patch.object(module.subprocess, "Popen"):
            resp = flask_client.post(
                "/connect", data={"ssid": "SchoolWiFi", "password": "secret123"}
            )

        body = resp.data.decode()
        assert resp.status_code == 200
        assert "SchoolWiFi" in body
        assert "http://10.42.0.1" in body
