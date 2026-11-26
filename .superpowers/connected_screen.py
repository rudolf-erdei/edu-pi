import pathlib

# ---- portal.py: connected-screen function + CLI mode -----------------------
p = pathlib.Path("wifi-connect/portal.py")
s = p.read_text(encoding="utf-8")

anchor = "def _clear_lcd():"
assert anchor in s
connected = '''def _show_connected_on_lcd(ssid, url):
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


'''
s = s.replace(anchor, connected + anchor, 1)

main_anchor = "if __name__ == '__main__':\n"
assert main_anchor in s
cli = '''if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == "--show-connected":
        use_lcd_capable_interpreter()
        connected_ssid = sys.argv[2] if len(sys.argv) > 2 else ""
        connected_url = sys.argv[3] if len(sys.argv) > 3 else PORTAL_URL
        if _init_lcd():
            _show_connected_on_lcd(connected_ssid, connected_url)
        raise SystemExit(0)

'''
s = s.replace(main_anchor, cli, 1)
p.write_bytes(s.encode("utf-8"))
print("portal: connected screen added")

# ---- wifi_worker.sh: draw screen + start Django ----------------------------
w = pathlib.Path("wifi-connect/wifi_worker.sh")
t = w.read_text(encoding="utf-8")

top_anchor = 'HOTSPOT_SSID="Tinko-Setup"\n'
assert top_anchor in t
t = t.replace(
    top_anchor,
    top_anchor + 'PORTAL_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/portal.py"\n',
    1,
)

success_anchor = '''    if curl -s --connect-timeout 3 --max-time 4 -o /dev/null "https://github.com"; then
        log "Internet reachable on '$SSID'"
    else
        log "NOTE: '$SSID' is connected but the internet probe failed — a network that needs its own sign-in page looks like this"
    fi
'''
assert success_anchor in t
extra = success_anchor + '''
    # Leave the screen saying where to go. Portal's SIGTERM cleanup has just
    # cleared it, and Django may take a few seconds to repaint.
    WLAN_IP="$(nmcli -g IP4.ADDRESS device show wlan0 2>/dev/null | head -n 1 | cut -d/ -f1)"
    if [[ -n "$WLAN_IP" ]]; then
        python3 "$PORTAL_SCRIPT" --show-connected "$SSID" "http://$WLAN_IP" \\
            || log "WARNING: could not draw the connected screen"
    fi

    # Boot ordering (tinko-wifi Before=tinko) starts Django, but a manual
    # `systemctl start tinko-wifi` has no such job after it. --no-block also
    # keeps the boot case from waiting on itself.
    if systemctl is-active --quiet tinko; then
        log "Django is already running"
    elif systemctl start --no-block tinko; then
        log "Django start requested"
    else
        log "WARNING: could not ask systemd to start tinko"
    fi
'''
t = t.replace(success_anchor, extra, 1)
w.write_bytes(t.encode("utf-8"))
print("worker: connected screen + django start added")
