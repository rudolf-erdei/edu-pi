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


def test_the_probe_url_can_be_overridden_for_an_offline_boot_test():
    """Boot-time setup mode is otherwise only reachable by breaking the LAN."""
    import tempfile

    script = (REPO_ROOT / "wifi-connect" / "startup_check.sh").read_text(
        encoding="utf-8"
    ).rsplit('main "$@"', 1)[0]
    env = {"PATH": "/usr/bin:/bin", "INTERNET_URL": "https://127.0.0.1:9/"}
    with tempfile.NamedTemporaryFile(
        "w", suffix=".sh", delete=False, encoding="utf-8"
    ) as handle:
        handle.write(script + '\nprintf "%s" "$INTERNET_URL"')
        path = handle.name
    done = subprocess.run(
        ["bash", path], capture_output=True, text=True, timeout=20, env=env
    )
    assert done.stdout.endswith("https://127.0.0.1:9/"), done.stdout


def _run_setup_functions(calls_path, commands):
    """Source startup_check functions with a stubbed nft, then run commands."""
    import tempfile

    script = (REPO_ROOT / "wifi-connect" / "startup_check.sh").read_text(
        encoding="utf-8"
    ).rsplit('main "$@"', 1)[0]
    harness = f'''#!/bin/bash
nft() {{ printf 'nft %s\n' "$*" >> "{calls_path}"; case "$*" in "list table "*) return 1 ;; *) return 0 ;; esac; }}
log() {{ :; }}
{script}
{commands}
'''
    with tempfile.NamedTemporaryFile(
        "w", suffix=".sh", delete=False, encoding="utf-8"
    ) as handle:
        handle.write(harness)
        path = handle.name
    subprocess.run(["bash", path], capture_output=True, text=True, timeout=30)


def test_hotspot_http_is_redirected_to_the_portal(tmp_path):
    """DoH phones never ask the hotspot's DNS; their HTTP probe still leaves
    wlan0, so redirect every port-80 packet from the hotspot to the portal."""
    calls = tmp_path / "calls.txt"
    _run_setup_functions(calls, "enable_captive_redirect")

    lines = calls.read_text().splitlines()
    assert any("add table ip tinko_captive" in line for line in lines), lines
    assert any("chain ip tinko_captive prerouting" in line for line in lines), lines
    rule = [line for line in lines if "add rule ip tinko_captive prerouting" in line]
    assert rule, lines
    assert "iifname" in rule[0] and "wlan0" in rule[0]
    assert "tcp dport 80" in rule[0]
    assert "redirect to :80" in rule[0]


def test_the_redirect_is_removed_on_teardown(tmp_path):
    calls = tmp_path / "calls.txt"
    _run_setup_functions(calls, "disable_captive_redirect")

    assert "nft delete table ip tinko_captive" in calls.read_text()


def test_the_portal_follows_the_browser_language():
    import importlib.util

    path = REPO_ROOT / "wifi-connect" / "portal.py"
    spec = importlib.util.spec_from_file_location("tinko_portal_ro", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.app.config["TESTING"] = True
    flask_client = module.app.test_client()
    with mock.patch.object(module, "get_available_ssids", return_value=[]):
        resp = flask_client.get(
            "/", headers={"Accept-Language": "ro-RO,ro;q=0.9,en;q=0.8"}
        )

    body = resp.data.decode()
    assert "Oferă-i lui Tinko o rețea" in body
    assert "Conectează Tinko" in body
    assert 'lang="ro"' in body
