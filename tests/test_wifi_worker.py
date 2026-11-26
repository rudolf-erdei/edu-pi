"""The handoff worker must set a new network's PSK before activating it.

Field Pi, 2026-11-26: entering a brand-new SSID in the portal produced

    nmcli --wait 15 dev wifi connect '<SSID>' password '<PASS>'
    Push of the WPS button ... or a password is required
    Warning: password for '802-11-wireless-security.psk' not given
    Error: Connection activation failed: Secrets were required

The profile was written (the PSK is on disk afterwards) but the activation
ran before the secret reached it — and while serving the hotspot the radio
cannot scan, which is the other reason `dev wifi connect` is a bad fit here.
The worker now creates the profile, sets key-mgmt/psk, then activates it.
"""

import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKER = REPO_ROOT / "wifi-connect" / "wifi_worker.sh"

HARNESS = r'''#!/bin/bash
nmcli() {
    printf '%s\n' "$*" >> "$CALLS"
    case "$*" in
        "-g 802-11-wireless.ssid connection show "*) return 0 ;;
        "-g connection.uuid connection show "*) return 0 ;;
        "connection add "*) return 0 ;;
        "connection modify "*) return 0 ;;
        "--wait "*" connection up "*) return 0 ;;
        *) return 0 ;;
    esac
}
sleep() { :; }
pkill() { :; }
tee() { cat >/dev/null; }
systemctl() { return 0; }
curl() { return 0; }
. "$WORKER" "TestNet" "secret123"
'''


def test_a_new_network_gets_its_psk_written_before_activation():
    with tempfile.TemporaryDirectory() as work:
        calls = Path(work) / "calls.txt"
        harness = Path(work) / "harness.sh"
        harness.write_text(HARNESS.replace("$CALLS", str(calls)), newline="\n")
        env = {
            "PATH": "/usr/bin:/bin",
            "WORKER": str(WORKER),
        }
        done = subprocess.run(
            ["bash", str(harness)],
            capture_output=True,
            text=True,
            timeout=60,
            env=env,
            cwd=work,
        )
        assert done.returncode == 0, done.stderr + done.stdout
        lines = calls.read_text().splitlines()

    assert not any("dev wifi connect" in line for line in lines), lines
    add = next(line for line in lines if line.startswith("connection add "))
    assert "con-name Tinko-WiFi-TestNet" in add
    assert "ssid TestNet" in add
    modify = next(line for line in lines if line.startswith("connection modify "))
    assert "wifi-sec.key-mgmt wpa-psk" in modify
    assert "wifi-sec.psk secret123" in modify
    assert any(
        line.endswith("connection up Tinko-WiFi-TestNet") for line in lines
    ), lines


SUCCESS_HARNESS = r'''#!/bin/bash
nmcli() {
    printf '%s\n' "$*" >> "$CALLS"
    case "$*" in
        "-t --escape no -f NAME connection show") echo "DIGI-4z2X" ;;
        "-g 802-11-wireless.ssid connection show DIGI-4z2X") echo "DIGI-4z2X" ;;
        "-g connection.uuid connection show DIGI-4z2X") echo "uuid-1" ;;
        "-t --escape no -f UUID,FILENAME connection show")
            echo "uuid-1:/etc/NetworkManager/system-connections/DIGI-4z2X.nmconnection" ;;
        "--wait "*" connection up DIGI-4z2X") return 0 ;;
        "-g IP4.ADDRESS device show wlan0") echo "192.168.68.68/22" ;;
        *) return 0 ;;
    esac
}
python3() { printf 'python3 %s\n' "$*" >> "$CALLS"; }
systemctl() {
    printf 'systemctl %s
' "$*" >> "$CALLS"
    case "$*" in *"is-active"*) return 1 ;; *) return 0 ;; esac
}
sleep() { :; }
pkill() { :; }
tee() { cat >/dev/null; }
curl() { return 0; }
. "$WORKER" "DIGI-4z2X" "secret123"
'''


def _run_harness(tmp_path, harness):
    calls = tmp_path / "calls.txt"
    handoff = tmp_path / "handoff"
    script = tmp_path / "harness.sh"
    script.write_text(harness.replace("$CALLS", str(calls)), newline="\n")
    done = subprocess.run(
        ["bash", str(script)],
        capture_output=True,
        text=True,
        timeout=60,
        env={
            "PATH": "/usr/bin:/bin",
            "WORKER": str(WORKER),
            "PORTAL_HANDOFF_FILE": str(handoff),
        },
        cwd=tmp_path,
    )
    assert done.returncode == 0, done.stderr + done.stdout
    return calls.read_text().splitlines(), handoff


def test_a_successful_handoff_announces_the_ssid_for_the_lcd(tmp_path):
    """The portal's SIGTERM handler draws the connected screen; the worker
    hands it the SSID through a file, because a signal carries no arguments."""
    lines, handoff = _run_harness(tmp_path, SUCCESS_HARNESS)

    assert handoff.is_file(), lines
    assert handoff.read_text() == "DIGI-4z2X"


def test_a_successful_handoff_starts_django_when_it_is_not_running(tmp_path):
    lines, _handoff = _run_harness(tmp_path, SUCCESS_HARNESS)

    assert any("start --no-block tinko" in line for line in lines), lines
