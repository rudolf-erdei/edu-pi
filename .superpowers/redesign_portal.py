import pathlib

p = pathlib.Path("wifi-connect/portal.py")
s = p.read_text(encoding="utf-8")

anchor = "WIFI_WORKER_SCRIPT = os.environ.get('WIFI_WORKER_SCRIPT', os.path.join(SCRIPT_DIR, 'wifi_worker.sh'))\n"
assert anchor in s, "worker anchor"
addition = anchor + '''
# Where the portal is reachable while the hotspot is up. The LCD, the setup
# page and the captive-detection redirect all quote this one value.
PORTAL_URL = "http://10.42.0.1"
DEFAULT_HOTSPOT_SSID = "Tinko-Setup"
DEFAULT_HOTSPOT_PASSWORD = "tinko1234"


def _hotspot_ssid() -> str:
    return os.environ.get("HOTSPOT_SSID", DEFAULT_HOTSPOT_SSID)


def _hotspot_password() -> str:
    return os.environ.get("HOTSPOT_PASSWORD", DEFAULT_HOTSPOT_PASSWORD)
'''
s = s.replace(anchor, addition, 1)

old_start = s.index("def _show_wifi_on_lcd(ssid, password):")
old_end = s.index("def _clear_lcd():")
new_lcd = '''def _show_wifi_on_lcd(ssid, password, url=PORTAL_URL):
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


'''
s = s[:old_start] + new_lcd + s[old_end:]

start = s.index('HTML_FORM = """')
end = s.index("# Captive portal detection URLs")

pages = pathlib.Path(".superpowers/portal_pages.py").read_text(encoding="utf-8")
s = s[:start] + pages + s[end:]

s = s.replace(
    "    return render_template_string(HTML_FORM, ssids=found_networks)",
    "    return render_template_string(\n"
    "        HTML_FORM,\n"
    "        ssids=found_networks,\n"
    "        portal_style=PORTAL_STYLE,\n"
    "        face_svg=FACE_SVG,\n"
    "        hotspot_ssid=_hotspot_ssid(),\n"
    "        hotspot_password=_hotspot_password(),\n"
    "        portal_url=PORTAL_URL,\n"
    "    )",
)
s = s.replace(
    '        return render_template_string(HTML_FORM, ssids=get_available_ssids(), error="Invalid input provided."), 400',
    "        return (\n"
    "            render_template_string(\n"
    "                HTML_FORM,\n"
    "                ssids=get_available_ssids(),\n"
    "                portal_style=PORTAL_STYLE,\n"
    "                face_svg=FACE_SVG,\n"
    "                hotspot_ssid=_hotspot_ssid(),\n"
    "                hotspot_password=_hotspot_password(),\n"
    "                portal_url=PORTAL_URL,\n"
    '                error="Invalid input provided.",\n'
    "            ),\n"
    "            400,\n"
    "        )",
)
s = s.replace(
    "    return render_template_string(WAIT_PAGE, ssid=ssid)",
    "    return render_template_string(\n"
    "        WAIT_PAGE,\n"
    "        ssid=ssid,\n"
    "        portal_style=PORTAL_STYLE,\n"
    "        face_svg=FACE_SVG,\n"
    "        portal_url=PORTAL_URL,\n"
    "    )",
)
s = s.replace(
    "    hotspot_ssid = os.environ.get('HOTSPOT_SSID', 'Tinko-Setup')\n"
    "    hotspot_password = os.environ.get('HOTSPOT_PASSWORD', 'tinko1234')\n",
    "    hotspot_ssid = _hotspot_ssid()\n"
    "    hotspot_password = _hotspot_password()\n",
)
s = s.replace(
    "        _show_wifi_on_lcd(hotspot_ssid, hotspot_password)",
    "        _show_wifi_on_lcd(hotspot_ssid, hotspot_password, PORTAL_URL)",
)
s = s.replace(
    "return redirect('http://10.42.0.1/', code=302)",
    "return redirect(PORTAL_URL + '/', code=302)",
)

p.write_bytes(s.encode("utf-8"))
print("portal redesigned")
