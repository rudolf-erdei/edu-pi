from flask import Flask, request, render_template_string, redirect
import glob
import subprocess
import os
import ssl
import threading
import http.server
import signal
import sys

# LCD display support for captive portal mode
# Shows WiFi credentials on the physical screen during setup
_lcd_device = None
_lcd_backlight = None
_lcd_cs_pin = None
_lcd_dc_pin = None
_lcd_rst_pin = None
_lcd_width = 320
_lcd_height = 240

# Pillow is imported apart from the GPIO stack: it is what draws the screen, so
# it is worth having even on an interpreter that turns out to have no LCD.
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None
    ImageDraw = None
    ImageFont = None

try:
    import digitalio
    import board
    import adafruit_rgb_display.ili9341 as ili9341
    from gpiozero import PWMLED

    LCD_AVAILABLE = True
except ImportError:
    LCD_AVAILABLE = False

#: Fonts to try for the LCD text, in preference order. Raspberry Pi OS ships
#: the DejaVu family; the fallback is PIL's built-in bitmap font, which is
#: small but always there.
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
)

#: Credential lines are drawn at the largest of these that fits the screen, so
#: a long network name shrinks rather than running off the edge.
CREDENTIAL_SIZES = (30, 26, 22, 18, 16, 14, 12, 11)

#: Set in the environment before re-exec, so the portal can never re-exec twice.
REEXEC_ENV_FLAG = "TINKO_PORTAL_REEXEC"

# Written by wifi_worker.sh immediately before it sends SIGTERM.
HANDOFF_FILE = os.environ.get("PORTAL_HANDOFF_FILE", "/run/tinko-portal.handoff")
PID_FILE = "/run/tinko-portal.pid"

# Where the portal is reachable while the hotspot is up. The LCD, the setup
# page and the captive-detection redirect all quote this one value.
PORTAL_URL = "http://10.42.0.1"
DEFAULT_HOTSPOT_SSID = "Tinko-Setup"
DEFAULT_HOTSPOT_PASSWORD = "tinko1234"

# The portal is the first thing a teacher sees, often before any language
# setting exists. It follows the phone's Accept-Language: Romanian when the
# browser asks for it, English otherwise.
PORTAL_TEXT = {
    "en": {
        "page_title": "Set up Tinko",
        "headline": "Give Tinko a network",
        "lede": "Tinko is running its own setup network. Add your school Wi-Fi and Tinko will restart on it.",
        "ticket_title": "Join this network first",
        "network": "Network",
        "password": "Password",
        "setup_page": "Setup page",
        "ticket_note": "Your phone may say this network has no internet. That is expected: this page is served by Tinko.",
        "wifi_name": "Wi-Fi name",
        "wifi_placeholder": "School network",
        "wifi_hint": "Type the exact name. Scanning is off while Tinko is the hotspot.",
        "wifi_password": "Wi-Fi password",
        "password_placeholder": "Network password",
        "connect": "Connect Tinko",
        "after_before": "When it connects, open",
        "after_after": "on this phone.",
        "invalid": "Invalid input provided.",
        "wait_page_title": "Tinko is connecting",
        "next_title": "What happens next",
        "wait_heading": "Trying",
        "works_title": "It works",
        "works_before": "Tinko-Setup disappears. Open",
        "works_after": "in this browser.",
        "fails_title": "It does not",
        "fails_text": "Tinko-Setup returns in about 20 seconds. Reconnect and check the password.",
        "wait_note_before": "This page is at",
        "wait_note_after": "if you need it again.",
    },
    "ro": {
        "page_title": "Configurarea Tinko",
        "headline": "Oferă-i lui Tinko o rețea",
        "lede": "Tinko rulează propria rețea de configurare. Adaugă Wi-Fi-ul școlii și Tinko va reporni pe el.",
        "ticket_title": "Conectează-te mai întâi la această rețea",
        "network": "Rețea",
        "password": "Parolă",
        "setup_page": "Pagina de configurare",
        "ticket_note": "Telefonul poate spune că rețeaua nu are internet. Este normal: această pagină este servită de Tinko.",
        "wifi_name": "Numele rețelei Wi-Fi",
        "wifi_placeholder": "Rețeaua școlii",
        "wifi_hint": "Scrie numele exact. Scanarea este oprită cât timp Tinko este hotspot.",
        "wifi_password": "Parola Wi-Fi",
        "password_placeholder": "Parola rețelei",
        "connect": "Conectează Tinko",
        "after_before": "Când se conectează, deschide",
        "after_after": "pe acest telefon.",
        "invalid": "Date invalide.",
        "wait_page_title": "Tinko se conectează",
        "next_title": "Ce se întâmplă în continuare",
        "wait_heading": "Se încearcă",
        "works_title": "Funcționează",
        "works_before": "Tinko-Setup dispare. Deschide",
        "works_after": "în acest browser.",
        "fails_title": "Nu funcționează",
        "fails_text": "Tinko-Setup revine în aproximativ 20 de secunde. Reconectează-te și verifică parola.",
        "wait_note_before": "Această pagină este la",
        "wait_note_after": "dacă ai nevoie din nou.",
    },
}


def _portal_text(request) -> dict:
    language = request.accept_languages.best_match(["ro", "en"]) or "en"
    return PORTAL_TEXT[language]


def _hotspot_ssid() -> str:
    return os.environ.get("HOTSPOT_SSID", DEFAULT_HOTSPOT_SSID)


def _hotspot_password() -> str:
    return os.environ.get("HOTSPOT_PASSWORD", DEFAULT_HOTSPOT_PASSWORD)

#: Everything the portal needs from an interpreter: the LCD stack, and Flask to
#: keep serving the setup page afterwards.
REQUIRED_IMPORTS = ("board", "digitalio", "adafruit_rgb_display", "PIL", "flask")


def _can_run_portal_with_lcd(python: str) -> bool:
    """Whether an interpreter can drive the LCD and still serve the portal.

    Args:
        python: Path to a Python interpreter.

    Returns:
        bool: True if every module in REQUIRED_IMPORTS imports under it.
    """
    try:
        result = subprocess.run(
            [python, "-c", "import " + ", ".join(REQUIRED_IMPORTS)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
    except Exception:
        return False
    return result.returncode == 0


def _lcd_capable_interpreters():
    """Candidate interpreters that may carry the LCD libraries, best first.

    Yields:
        str: Paths to try, which may not exist.
    """
    candidates = []
    override = os.environ.get("TINKO_VENV_PYTHON")
    if override:
        candidates.append(override)
    # This script is copied out of the project at install time, so its own
    # directory is the sibling of the project directory that owns the venv.
    candidates.extend(
        sorted(glob.glob(os.path.join(SCRIPT_DIR, "*", ".venv", "bin", "python")))
    )
    candidates.extend(sorted(glob.glob("/opt/*/.venv/bin/python")))

    seen = set()
    for path in candidates:
        if path not in seen:
            seen.add(path)
            yield path


def use_lcd_capable_interpreter() -> None:
    """Re-run the portal under an interpreter that has the LCD libraries.

    The portal is launched with the system ``python3``, but the adafruit/PIL
    stack used to draw on the LCD is installed only in the project venv. Under
    the system interpreter the import above fails, the screen stays dark, and
    nothing on the page says so — so switch interpreters instead of giving up
    on the screen.

    ``os.execv`` keeps the PID, so the launcher's pidfile and its watchdog
    still point at this process.

    Returns:
        None: It either returns, having found nothing better, or never returns.
    """
    if os.environ.get(REEXEC_ENV_FLAG) == "1":
        return  # Already re-exec'd once. Never loop.
    if _can_run_portal_with_lcd(sys.executable):
        return

    for candidate in _lcd_capable_interpreters():
        if os.path.abspath(candidate) == os.path.abspath(sys.executable):
            continue
        if not _can_run_portal_with_lcd(candidate):
            continue
        print(f"LCD: re-running the portal under {candidate}")
        os.environ[REEXEC_ENV_FLAG] = "1"
        try:
            os.execv(candidate, [candidate, os.path.abspath(__file__), *sys.argv[1:]])
        except OSError as e:
            # A candidate that answers the import check can still fail to
            # execute (a venv symlinked to an interpreter that is gone). The
            # portal must survive that: no screen is bad, no setup page is worse.
            print(f"LCD: could not re-run under {candidate}: {e}")
            os.environ.pop(REEXEC_ENV_FLAG, None)

    print("LCD: no interpreter with the LCD libraries found; screen stays dark")


def _init_lcd():
    """Initialize the ILI9341 LCD display. Returns True on success."""
    global _lcd_device, _lcd_backlight, _lcd_cs_pin, _lcd_dc_pin, _lcd_rst_pin

    if not LCD_AVAILABLE:
        print("LCD: Libraries not available, skipping display")
        return False

    try:
        _lcd_cs_pin = digitalio.DigitalInOut(board.D22)
        _lcd_dc_pin = digitalio.DigitalInOut(board.D24)
        _lcd_rst_pin = digitalio.DigitalInOut(board.D23)
        spi = board.SPI()

        _lcd_device = ili9341.ILI9341(
            spi,
            rotation=90,  # landscape
            cs=_lcd_cs_pin,
            dc=_lcd_dc_pin,
            rst=_lcd_rst_pin,
            baudrate=16000000,
        )

        _lcd_width = 320
        _lcd_height = 240

        _lcd_backlight = PWMLED(18)
        _lcd_backlight.value = 1.0  # full brightness

        print(f"LCD: Initialized {_lcd_width}x{_lcd_height}")
        return True

    except Exception as e:
        print(f"LCD: Initialization failed: {e}")
        _lcd_device = None
        _lcd_backlight = None
        _lcd_cs_pin = None
        _lcd_dc_pin = None
        _lcd_rst_pin = None
        return False


def _lcd_font(size: int):
    """Return a font of about the requested size.

    Args:
        size: Desired height in pixels.

    Returns:
        The first available font from FONT_CANDIDATES, else None, which makes
        PIL draw with its built-in bitmap font.
    """
    if ImageFont is None:
        return None
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return None


def _text_width(draw, text: str, font) -> int:
    """Width in pixels that ``text`` occupies in ``font``.

    Args:
        draw: The ImageDraw to measure with.
        text: The text to measure.
        font: Font to measure with, or None for PIL's default.

    Returns:
        int: Width in pixels.
    """
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _line_height(font) -> int:
    """Vertical distance to leave between two lines drawn with ``font``."""
    return getattr(font, "size", CREDENTIAL_SIZES[-1]) + 4


def _truncate_to_fit(draw, text: str, font, max_width: int) -> str:
    """Shorten ``text`` until it fits, marking the cut.

    Args:
        draw: The ImageDraw to measure with.
        text: The text to shorten.
        font: Font it will be drawn in.
        max_width: Available width in pixels.

    Returns:
        str: The longest prefix that fits, ending in an ellipsis.
    """
    for cut in range(len(text) - 1, 0, -1):
        candidate = text[:cut].rstrip() + "..."
        if _text_width(draw, candidate, font) <= max_width:
            return candidate
    return "..."


def _fitted_font(draw, text: str, max_width: int):
    """Largest credential font whose rendering of ``text`` fits the screen.

    Args:
        draw: The ImageDraw to measure with.
        text: The line to be drawn.
        max_width: Available width in pixels.

    Returns:
        A font from CREDENTIAL_SIZES, the smallest if none of them fit.
    """
    for size in CREDENTIAL_SIZES:
        font = _lcd_font(size)
        if _text_width(draw, text, font) <= max_width:
            return font
    return _lcd_font(CREDENTIAL_SIZES[-1])


def _fit_credential(draw, text: str, max_width: int):
    """Choose the font and the lines that show a credential in full.

    Shrinking is tried first, then wrapping, and only then clipping: a password
    shown short is a password that does not work, so the text is never cut
    while there is any way to show all of it.

    Args:
        draw: The ImageDraw to measure with.
        text: The network name or password.
        max_width: Available width in pixels.

    Returns:
        tuple: ``(font, lines)``. Two lines only when the smallest size cannot
        hold the text on one.
    """
    font = _fitted_font(draw, text, max_width)
    if _text_width(draw, text, font) <= max_width:
        return font, [text]

    smallest = _lcd_font(CREDENTIAL_SIZES[-1])
    half = (len(text) + 1) // 2
    split = [text[:half], text[half:]]
    if all(_text_width(draw, line, smallest) <= max_width for line in split):
        return smallest, split

    return smallest, [_truncate_to_fit(draw, text, smallest, max_width)]


def _draw_centred(draw, text: str, y: int, font, fill: str) -> None:
    """Draw one line of text horizontally centred on the LCD.

    Args:
        draw: The ImageDraw to draw with.
        text: The line to be drawn.
        y: Top edge of the line, in pixels.
        font: Font to draw with, or None for PIL's default.
        fill: Text colour.

    Returns:
        None
    """
    width = _text_width(draw, text, font)
    draw.text(((_lcd_width - width) // 2, y), text, font=font, fill=fill)


def _draw_credential(draw, text: str, y: int, max_width: int) -> None:
    """Draw a network name or password, wrapped if it cannot fit on one line.

    Args:
        draw: The ImageDraw to draw with.
        text: The credential to draw.
        y: Top edge of the first line, in pixels.
        max_width: Available width in pixels.

    Returns:
        None
    """
    font, lines = _fit_credential(draw, text, max_width)
    for number, line in enumerate(lines):
        _draw_centred(draw, line, y + number * _line_height(font), font, "white")


def _show_wifi_on_lcd(ssid, password, url=PORTAL_URL):
    """Show the three facts a teacher needs on the built-in screen.

    Join this network, with this password, then open this address. The screen
    is the only place an unboxed Pi can state all three without a working
    network, so the address belongs in the credential block rather than a
    sentence telling someone to "open a browser".
    """
    if not _lcd_device:
        return

    try:
        img = Image.new("RGB", (_lcd_width, _lcd_height), "black")
        draw = ImageDraw.Draw(img)
        max_width = _lcd_width - 28

        _draw_centred(draw, "Tinko WiFi Setup", 10, _lcd_font(22), "white")
        draw.line([(30, 42), (_lcd_width - 30, 42)], fill="gray", width=1)

        _draw_centred(draw, "NETWORK", 54, _lcd_font(14), "gray")
        _draw_credential(draw, ssid, 70, max_width)

        _draw_centred(draw, "PASSWORD", 114, _lcd_font(14), "gray")
        _draw_credential(draw, password, 130, max_width)

        draw.line([(30, 174), (_lcd_width - 30, 174)], fill="gray", width=1)
        _draw_centred(draw, "OPEN IN BROWSER", 184, _lcd_font(14), "gray")
        _draw_centred(draw, url, 202, _lcd_font(20), "white")

        _lcd_device.image(img)
        print(f"LCD: Showing WiFi credentials and {url} (SSID: {ssid})")

    except Exception as e:
        print(f"LCD: Failed to display WiFi info: {e}")


def _show_connected_on_lcd(ssid, url):
    """Confirmation screen after a successful handoff.

    The portal clears the LCD when the worker stops it, which left a black
    screen until Django's LCD plugin repainted. This mode is called by
    ``wifi_worker.sh`` right after the radio joins the real network, so the
    screen says where to go even if Django is slow to start.
    """
    if not _lcd_device:
        return

    try:
        img = Image.new("RGB", (_lcd_width, _lcd_height), "black")
        draw = ImageDraw.Draw(img)
        max_width = _lcd_width - 28

        _draw_centred(draw, "Connected", 12, _lcd_font(26), "white")
        draw.line([(30, 52), (_lcd_width - 30, 52)], fill="gray", width=1)

        _draw_centred(draw, "NETWORK", 64, _lcd_font(14), "gray")
        _draw_credential(draw, ssid, 80, max_width)

        draw.line([(30, 128), (_lcd_width - 30, 128)], fill="gray", width=1)
        _draw_centred(draw, "OPEN IN BROWSER", 138, _lcd_font(14), "gray")
        _draw_centred(draw, url, 156, _lcd_font(20), "white")
        _draw_centred(draw, "or http://tinko.local", 188, _lcd_font(14), "gray")

        _lcd_device.image(img)
        print(f"LCD: Showing connected screen ({url})")

    except Exception as e:
        print(f"LCD: Failed to display connected screen: {e}")


def _clear_lcd():
    """Clear the LCD screen and release resources."""
    global _lcd_device, _lcd_backlight, _lcd_cs_pin, _lcd_dc_pin, _lcd_rst_pin

    if not _lcd_device:
        return

    try:
        img = Image.new("RGB", (_lcd_width, _lcd_height), "black")
        _lcd_device.image(img)
        print("LCD: Screen cleared")
    except Exception as e:
        print(f"LCD: Failed to clear screen: {e}")

    try:
        if _lcd_backlight:
            _lcd_backlight.close()
            _lcd_backlight = None
    except Exception as e:
        print(f"LCD: Failed to release backlight: {e}")

    for pin in (_lcd_cs_pin, _lcd_dc_pin, _lcd_rst_pin):
        if pin:
            try:
                pin.deinit()
            except Exception as e:
                print(f"LCD: Failed to deinit pin: {e}")

    _lcd_cs_pin = None
    _lcd_dc_pin = None
    _lcd_rst_pin = None
    _lcd_device = None


def _wlan0_ipv4() -> str:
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
    # A handoff file left behind by a crashed worker must not claim the radio
    # left the hotspot: check the radio itself.
    if ssid and not _in_hotspot_mode():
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




app = Flask(__name__)

# Path to the wifi worker script - can be overridden via environment variable
# Default: same directory as this script
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WIFI_WORKER_SCRIPT = os.environ.get('WIFI_WORKER_SCRIPT', os.path.join(SCRIPT_DIR, 'wifi_worker.sh'))



def validate_wifi_input(ssid: str, password: str) -> bool:
    """Validate SSID and password to prevent command injection."""
    if not ssid or not password:
        return False
    if len(ssid) > 32 or len(password) > 64:
        return False
    # Block control characters (0x00-0x1f and 0x7f)
    for c in ssid + password:
        if ord(c) < 32 or ord(c) == 127:
            return False
    return True

def _in_hotspot_mode():
    """True when wlan0 is associated to the Tinko-Setup hotspot (AP mode)."""
    try:
        state = subprocess.check_output(
            ['nmcli', '-g', 'GENERAL.STATE', 'device', 'show', 'wlan0'], text=True, timeout=5
        ).strip()
        conn = subprocess.check_output(
            ['nmcli', '-g', 'GENERAL.CONNECTION', 'device', 'show', 'wlan0'], text=True, timeout=5
        ).strip()
        # nmcli -g GENERAL.STATE prints "100 (connected)", not "connected".
        return (state == 'connected' or state.endswith('(connected)')) and conn == 'Tinko-Setup'
    except Exception:
        return False


# Helper function to ask NetworkManager for nearby Wi-Fi networks
def get_available_ssids():
    # A single radio cannot scan while serving the hotspot — skip the scan
    # instead of blocking the page render on a doomed nmcli call.
    if _in_hotspot_mode():
        return []
    try:
        # Run the nmcli command to list only the SSIDs
        result = subprocess.check_output(['nmcli', '-t', '-f', 'SSID', 'dev', 'wifi'], text=True, timeout=8)

        # Split the output by line
        ssids = result.split('\n')
        
        # Clean up the list: remove blanks, remove duplicates, and remove our own hotspot
        clean_ssids = list(set([s.strip() for s in ssids if s.strip() and s.strip() != 'Tinko-Setup']))
        
        # Sort them alphabetically for a better user experience
        clean_ssids.sort()
        return clean_ssids
    except Exception as e:
        # If the scan fails for any reason, return an empty list so the page still loads
        print(f"Wi-Fi scan failed: {e}")
        return []

PORTAL_STYLE = """<style>
    :root {
        --paper: #f2f6ef;
        --sheet: #fbfdf9;
        --ink: #18251c;
        --muted: #5c6b5f;
        --green: #2c5f34;
        --deep: #1e4425;
        --amber: #b9731a;
        --line: #d8e2d5;
        --ticket: #edf4e9;
    }
    * { box-sizing: border-box; }
    html { -webkit-text-size-adjust: 100%; }
    body {
        margin: 0;
        min-height: 100vh;
        padding: 28px 18px 44px;
        background:
            radial-gradient(circle at 12% 8%, rgba(44, 95, 52, 0.10), transparent 38%),
            var(--paper);
        color: var(--ink);
        font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 16px;
        line-height: 1.55;
    }
    .sheet { width: 100%; max-width: 430px; margin: 0 auto; }
    .brand { display: flex; align-items: center; gap: 12px; margin-bottom: 22px; }
    .face { width: 46px; height: 46px; flex: none; }
    .brand-text { display: flex; flex-direction: column; line-height: 1.15; }
    .wordmark { font-size: 20px; font-weight: 700; letter-spacing: -0.01em; }
    .tagline { font-size: 13px; color: var(--muted); }
    h1 {
        margin: 0 0 10px;
        font-size: 31px;
        line-height: 1.14;
        letter-spacing: -0.025em;
        font-weight: 700;
        text-wrap: balance;
    }
    .lede { margin: 0 0 22px; color: var(--muted); }

    /* The one loud element: a setup ticket with punched notches. Everything
       else stays quiet so the credentials are the thing remembered. */
    .ticket {
        position: relative;
        margin: 0 0 20px;
        padding: 18px 20px 16px;
        background: var(--ticket);
        border: 1px solid var(--line);
        border-radius: 4px 18px 4px 18px;
    }
    .ticket::before,
    .ticket::after {
        content: "";
        position: absolute;
        top: 50%;
        width: 18px;
        height: 18px;
        margin-top: -9px;
        border-radius: 50%;
        background: var(--paper);
        border: 1px solid var(--line);
    }
    .ticket::before { left: -10px; border-left-color: transparent; }
    .ticket::after { right: -10px; border-right-color: transparent; }
    .ticket h2 {
        margin: 0 0 12px;
        font-size: 15px;
        font-weight: 600;
        color: var(--deep);
    }
    .facts { display: grid; gap: 10px; margin: 0; }
    .fact { display: grid; grid-template-columns: 92px 1fr; align-items: baseline; gap: 8px; }
    .fact dt { font-size: 13px; color: var(--muted); }
    .fact dd {
        margin: 0;
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        font-size: 16px;
        font-weight: 600;
        letter-spacing: -0.01em;
        word-break: break-all;
    }
    .fact dd a { color: var(--green); text-decoration-thickness: 2px; text-underline-offset: 3px; }
    .ticket-note {
        margin: 12px 0 0;
        padding-top: 10px;
        border-top: 1px dashed var(--line);
        font-size: 13px;
        color: var(--muted);
    }

    .card {
        background: var(--sheet);
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 20px;
        box-shadow: 0 10px 24px rgba(24, 37, 28, 0.06);
    }
    .field { display: block; margin-bottom: 16px; }
    .field span { display: block; margin-bottom: 6px; font-size: 14px; font-weight: 600; }
    .field input {
        width: 100%;
        padding: 13px 14px;
        font: inherit;
        color: var(--ink);
        background: #fff;
        border: 1px solid #c7d3c3;
        border-radius: 9px;
        outline: none;
    }
    .field input:focus-visible { border-color: var(--green); box-shadow: 0 0 0 3px rgba(44, 95, 52, 0.18); }
    .field small { display: block; margin-top: 6px; color: var(--muted); font-size: 13px; }
    .submit {
        width: 100%;
        padding: 14px 18px;
        font: inherit;
        font-weight: 700;
        color: #fff;
        background: var(--deep);
        border: 0;
        border-radius: 10px;
        cursor: pointer;
    }
    .submit:hover { background: var(--green); }
    .submit:focus-visible { outline: 3px solid var(--amber); outline-offset: 2px; }
    .hint { margin: 14px 0 0; font-size: 13px; color: var(--muted); }
    .alert {
        margin: 0 0 16px;
        padding: 12px 14px;
        font-size: 14px;
        color: #6c2d0e;
        background: #fdf1e6;
        border: 1px solid #e8c6a4;
        border-radius: 9px;
    }
    .after { color: var(--green); font-weight: 600; }

    .spinner {
        width: 54px;
        height: 54px;
        margin: 4px auto 22px;
        border-radius: 50%;
        background: conic-gradient(var(--green) 0 32%, var(--line) 32% 100%);
        -webkit-mask: radial-gradient(circle, transparent 55%, #000 56%);
        mask: radial-gradient(circle, transparent 55%, #000 56%);
        animation: turn 1s linear infinite;
    }
    @keyframes turn { to { transform: rotate(360deg); } }
    @media (prefers-reduced-motion: reduce) { .spinner { animation: none; } }
    .outcomes { margin: 0 0 20px; padding: 0; list-style: none; }
    .outcomes li {
        padding: 11px 0;
        border-top: 1px solid var(--line);
        font-size: 14px;
    }
    .outcomes li:first-child { border-top: 0; }
    .outcomes strong { display: block; color: var(--deep); }
</style>"""


FACE_SVG = """<svg class="face" viewBox="0 0 48 48" aria-hidden="true">
    <rect x="4" y="7" width="40" height="34" rx="12" fill="#2c5f34"/>
    <circle cx="17" cy="22" r="3.4" fill="#fbfdf9"/>
    <circle cx="31" cy="22" r="3.4" fill="#fbfdf9"/>
    <path d="M16 31c2.6 2.6 5.9 3.9 8 3.9s5.4-1.3 8-3.9" fill="none"
          stroke="#fbfdf9" stroke-width="3" stroke-linecap="round"/>
    <rect x="20" y="1" width="8" height="7" rx="3" fill="#b9731a"/>
</svg>"""


HTML_FORM = """
<!doctype html>
<html lang="{{ language }}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#1e4425">
<title>{{ t.page_title }}</title>
{{ portal_style|safe }}
</head>
<body>
<main class="sheet">
    <header class="brand">
        {{ face_svg|safe }}
        <div class="brand-text">
            <span class="wordmark">Tinko</span>
            <span class="tagline">classroom robot</span>
        </div>
    </header>

    <h1>{{ t.headline }}</h1>
    <p class="lede">{{ t.lede }}</p>

    <section class="ticket" aria-labelledby="ticket-title">
        <h2 id="ticket-title">{{ t.ticket_title }}</h2>
        <dl class="facts">
            <div class="fact"><dt>{{ t.network }}</dt><dd>{{ hotspot_ssid }}</dd></div>
            <div class="fact"><dt>{{ t.password }}</dt><dd>{{ hotspot_password }}</dd></div>
            <div class="fact"><dt>{{ t.setup_page }}</dt><dd><a href="{{ portal_url }}">{{ portal_url }}</a></dd></div>
        </dl>
        <p class="ticket-note">{{ t.ticket_note }}</p>
    </section>

    <form class="card" method="post" action="/connect">
        {% if error %}<p class="alert" role="alert">{{ error }}</p>{% endif %}
        <label class="field">
            <span>{{ t.wifi_name }}</span>
            <input list="network-list" type="text" name="ssid" placeholder="{{ t.wifi_placeholder }}"
                   required autocomplete="off" autocapitalize="none" spellcheck="false">
            <small>{{ t.wifi_hint }}</small>
        </label>
        <label class="field">
            <span>{{ t.wifi_password }}</span>
            <input type="password" name="password" placeholder="{{ t.password_placeholder }}"
                   required autocomplete="current-password">
        </label>
        <button class="submit" type="submit">{{ t.connect }}</button>
        <p class="hint">{{ t.after_before }} <span class="after">http://tinko.local</span> {{ t.after_after }}</p>
    </form>

    {% if ssids %}
    <datalist id="network-list">
        {% for ssid in ssids %}
        <option value="{{ ssid }}"></option>
        {% endfor %}
    </datalist>
    {% endif %}
</main>
</body>
</html>
"""


WAIT_PAGE = """
<!doctype html>
<html lang="{{ language }}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#1e4425">
<title>{{ t.wait_page_title }}</title>
{{ portal_style|safe }}
</head>
<body>
<main class="sheet">
    <header class="brand">
        {{ face_svg|safe }}
        <div class="brand-text">
            <span class="wordmark">Tinko</span>
            <span class="tagline">classroom robot</span>
        </div>
    </header>

    <h1>{{ t.wait_heading }} {{ ssid }}</h1>
    <div class="spinner" role="status" aria-label="{{ t.wait_page_title }}"></div>

    <section class="ticket">
        <h2 id="wait-title">{{ t.next_title }}</h2>
        <ul class="outcomes">
            <li><strong>{{ t.works_title }}</strong>{{ t.works_before }} <span class="after">http://tinko.local</span> {{ t.works_after }}</li>
            <li><strong>{{ t.fails_title }}</strong>{{ t.fails_text }}</li>
        </ul>
        <p class="ticket-note">{{ t.wait_note_before }} {{ portal_url }} {{ t.wait_note_after }}</p>
    </section>
</main>
</body>
</html>
"""


# Captive portal detection URLs - redirect to the setup page.
# These URLs are probed by OS-level connectivity checks (Android, Apple, Windows).
# Returning a 302 redirect triggers the "Sign in to Wi-Fi" notification.
@app.route('/generate_204')
@app.route('/gen_204')
@app.route('/hotspot-detect.html')
@app.route('/connecttest.txt')
@app.route('/ncsi.txt')
@app.route('/library/test/success.html')
def captive_portal_redirect():
    return redirect(PORTAL_URL + '/', code=302)


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def index(path):
    found_networks = get_available_ssids()
    return render_template_string(
        HTML_FORM,
        ssids=found_networks,
        portal_style=PORTAL_STYLE,
        face_svg=FACE_SVG,
        hotspot_ssid=_hotspot_ssid(),
        hotspot_password=_hotspot_password(),
        portal_url=PORTAL_URL,
        t=_portal_text(request),
        language=request.accept_languages.best_match(["ro", "en"]) or "en",
    )

@app.route('/connect', methods=['POST'])
def connect():
    ssid = request.form.get('ssid', '').strip()
    password = request.form.get('password', '')

    # Validate inputs to prevent command injection
    if not validate_wifi_input(ssid, password):
        return (
            render_template_string(
                HTML_FORM,
                ssids=get_available_ssids(),
                portal_style=PORTAL_STYLE,
                face_svg=FACE_SVG,
                hotspot_ssid=_hotspot_ssid(),
                hotspot_password=_hotspot_password(),
                portal_url=PORTAL_URL,
                t=_portal_text(request),
                language=request.accept_languages.best_match(["ro", "en"]) or "en",
                error=_portal_text(request)["invalid"],
            ),
            400,
        )

    # Spawn the worker script safely using list args (no shell injection).
    # No sudo needed — portal.py runs as root (started by startup_check.sh which
    # runs as root via tinko-wifi.service).
    subprocess.Popen(['bash', WIFI_WORKER_SCRIPT, ssid, password])

    # Immediately return the wait page BEFORE the Wi-Fi radio resets
    return render_template_string(
        WAIT_PAGE,
        ssid=ssid,
        portal_style=PORTAL_STYLE,
        face_svg=FACE_SVG,
        portal_url=PORTAL_URL,
        t=_portal_text(request),
        language=request.accept_languages.best_match(["ro", "en"]) or "en",
    )

if __name__ == '__main__':
    # The system python3 cannot import the LCD libraries, so switch to an
    # interpreter that can before serving anything.
    use_lcd_capable_interpreter()

    # Initialize LCD and show WiFi credentials during captive portal
    hotspot_ssid = _hotspot_ssid()
    hotspot_password = _hotspot_password()

    if _init_lcd():
        _show_wifi_on_lcd(hotspot_ssid, hotspot_password, PORTAL_URL)

    # Register SIGTERM handler after LCD init so cleanup works on exit
    signal.signal(signal.SIGTERM, _handle_sigterm)

    # Start HTTPS redirect server on port 443 in a background thread.
    # Some Android devices use HTTPS for captive portal checks.
    # A self-signed cert is sufficient — Android's connectivity check
    # does not enforce cert validation, it just needs a response.
    CERT_PATH = '/etc/tinko-portal/cert.pem'
    KEY_PATH = '/etc/tinko-portal/key.pem'

    if os.path.exists(CERT_PATH) and os.path.exists(KEY_PATH):
        class RedirectHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(302)
                self.send_header('Location', f'http://10.42.0.1{self.path}')
                self.end_headers()

            do_POST = do_GET  # type: ignore[assignment]

            def log_message(self, format, *args):
                pass  # Suppress access logs for the redirect server

        def run_https():
            try:
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(CERT_PATH, KEY_PATH)
                server = http.server.HTTPServer(('0.0.0.0', 443), RedirectHandler)
                server.socket = ctx.wrap_socket(server.socket, server_side=True)
                server.serve_forever()
            except OSError as e:
                # Port 443 already taken (e.g. daphne HTTPS). HTTPS captive
                # detection degrades to HTTP-only; do not crash the portal.
                print(f"HTTPS redirect server could not bind port 443: {e}")
            except Exception as e:
                print(f"HTTPS redirect server error: {e}")

        https_thread = threading.Thread(target=run_https, daemon=True)
        https_thread.start()
        print("HTTPS redirect server started on port 443")

    # Start the main HTTP Flask server on port 80 (override for testing).
    PORTAL_PORT = int(os.environ.get('PORTAL_PORT', '80'))
    app.run(host='0.0.0.0', port=PORTAL_PORT)