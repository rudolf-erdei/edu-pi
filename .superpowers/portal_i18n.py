import pathlib

p = pathlib.Path("wifi-connect/portal.py")
s = p.read_text(encoding="utf-8")

anchor = 'DEFAULT_HOTSPOT_PASSWORD = "tinko1234"\n'
assert anchor in s
texts = anchor + '''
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
'''
s = s.replace(anchor, texts, 1)

# Replace the two page templates wholesale.
start = s.index('HTML_FORM = """')
end = s.index("# Captive portal detection URLs")
templates = '''HTML_FORM = """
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
        <h2 id="wait-title">{{ t.works_title }}</h2>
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


'''
s = s[:start] + templates + s[end:]

# render calls: pass text and language
s = s.replace(
    "        portal_url=PORTAL_URL,\n    )",
    "        portal_url=PORTAL_URL,\n        t=_portal_text(request),\n        language=request.accept_languages.best_match([\"ro\", \"en\"]) or \"en\",\n    )",
)
s = s.replace(
    '                error="Invalid input provided.",',
    "                error=_portal_text(request)[\"invalid\"],",
)
s = s.replace(
    "        portal_url=PORTAL_URL,\n    )",
    "        portal_url=PORTAL_URL,\n        t=_portal_text(request),\n        language=request.accept_languages.best_match([\"ro\", \"en\"]) or \"en\",\n    )",
)

p.write_bytes(s.encode("utf-8"))
print("portal localised (en/ro)")
