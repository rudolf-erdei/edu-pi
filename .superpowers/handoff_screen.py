import pathlib

# ---- portal.py: connected screen on handoff SIGTERM ------------------------
p = pathlib.Path("wifi-connect/portal.py")
s = p.read_text(encoding="utf-8")

anchor = "def _handle_sigterm(signum, frame):"
assert anchor in s
start = s.index(anchor)
end = s.index("WIFI_WORKER_SCRIPT", start) if "WIFI_WORKER_SCRIPT" in s[start:] else None
handler_end = s.index("    sys.exit(0)\n", start) + len("    sys.exit(0)\n")
old_handler = s[start:handler_end]
new_handler = '''def _wlan0_ipv4() -> str:
    """The address wlan0 holds right now, without the prefix length."""
    try:
        lines = subprocess.check_output(
            ["nmcli", "-g", "IP4.ADDRESS", "device", "show", "wlan0"],
            text=True,
            timeout=5,
        ).strip().splitlines()
    except Exception:
        return ""
    return lines[0].split("/", 1)[0] if lines else ""


def _read_handoff_ssid() -> str:
    """The SSID the worker wrote just before it signalled us.

    A successful handoff is announced with a file rather than an argument,
    because SIGTERM carries none. No file means this is a teardown (watchdog
    timeout, manual stop, failure), so the screen is cleared instead.
    """
    try:
        with open(HANDOFF_FILE, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""
    finally:
        try:
            os.unlink(HANDOFF_FILE)
        except OSError:
            pass


def _handle_sigterm(signum, frame):
    """Leave the right screen behind when the worker stops the portal.

    On a successful handoff the radio is already on the real network and the
    portal still owns the GPIO pins, so this is the one moment a "Connected,
    open this address" screen can be drawn without racing Django's LCD plugin.
    """
    print("Portal received SIGTERM, cleaning up LCD...")
    ssid = _read_handoff_ssid()
    url = ""
    if ssid:
        ip = _wlan0_ipv4()
        if ip:
            url = f"http://{ip}"

    if ssid and url:
        _show_connected_on_lcd(ssid, url)
    else:
        _clear_lcd()

    try:
        os.unlink(PID_FILE)
    except OSError:
        pass
    sys.exit(0)


'''
s = s[:start] + new_handler + s[handler_end:]

# HANDOFF_FILE constant next to other path constants
const_anchor = 'REEXEC_ENV_FLAG = "TINKO_PORTAL_REEXEC"\n'
assert const_anchor in s
s = s.replace(
    const_anchor,
    const_anchor + '\n# Written by wifi_worker.sh immediately before it sends SIGTERM.\n'
    'HANDOFF_FILE = os.environ.get("PORTAL_HANDOFF_FILE", "/run/tinko-portal.handoff")\n'
    'PID_FILE = "/run/tinko-portal.pid"\n',
    1,
)

# drop the now-unused CLI mode: the SIGTERM handler owns the screen
cli_start = s.index(
    '    if len(sys.argv) >= 2 and sys.argv[1] == "--show-connected":'
)
cli_end = s.index("        raise SystemExit(0)\n", cli_start) + len(
    "        raise SystemExit(0)\n\n"
)
s = s[:cli_start] + s[cli_end:]

p.write_bytes(s.encode("utf-8"))
print("portal: SIGTERM draws connected screen")

# ---- wifi_worker.sh: announce handoff, drop the helper call -----------------
w = pathlib.Path("wifi-connect/wifi_worker.sh")
t = w.read_text(encoding="utf-8")

t = t.replace(
    'PORTAL_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/portal.py"\n',
    'HANDOFF_FILE="${PORTAL_HANDOFF_FILE:-/run/tinko-portal.handoff}"\n',
    1,
)

stop_anchor = "    stop_portal\n"
assert stop_anchor in t
t = t.replace(
    stop_anchor,
    "    printf '%s' \"$SSID\" > \"$HANDOFF_FILE\" 2>/dev/null || true\n" + stop_anchor,
    1,
)

helper_start = t.index("    # Leave the screen saying where to go.")
helper_end = t.index("    # Boot ordering (tinko-wifi Before=tinko)", helper_start)
t = t[:helper_start] + t[helper_end:]

w.write_bytes(t.encode("utf-8"))
print("worker: handoff file written, helper call removed")
