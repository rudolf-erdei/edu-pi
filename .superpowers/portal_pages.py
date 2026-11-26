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
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#1e4425">
<title>Set up Tinko</title>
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

    <h1>Give Tinko a network</h1>
    <p class="lede">Tinko is running its own setup network. Add your school Wi-Fi and Tinko will restart on it.</p>

    <section class="ticket" aria-labelledby="ticket-title">
        <h2 id="ticket-title">Join this network first</h2>
        <dl class="facts">
            <div class="fact"><dt>Network</dt><dd>{{ hotspot_ssid }}</dd></div>
            <div class="fact"><dt>Password</dt><dd>{{ hotspot_password }}</dd></div>
            <div class="fact"><dt>Setup page</dt><dd><a href="{{ portal_url }}">{{ portal_url }}</a></dd></div>
        </dl>
        <p class="ticket-note">Your phone may say this network has no internet. That is expected: this page is served by Tinko.</p>
    </section>

    <form class="card" method="post" action="/connect">
        {% if error %}<p class="alert" role="alert">{{ error }}</p>{% endif %}
        <label class="field">
            <span>Wi-Fi name</span>
            <input list="network-list" type="text" name="ssid" placeholder="School network"
                   required autocomplete="off" autocapitalize="none" spellcheck="false">
            <small>Type the exact name. Scanning is off while Tinko is the hotspot.</small>
        </label>
        <label class="field">
            <span>Wi-Fi password</span>
            <input type="password" name="password" placeholder="Network password"
                   required autocomplete="current-password">
        </label>
        <button class="submit" type="submit">Connect Tinko</button>
        <p class="hint">When it connects, open <span class="after">http://tinko.local</span> on this phone.</p>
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
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#1e4425">
<title>Tinko is connecting</title>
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

    <h1>Trying {{ ssid }}</h1>
    <div class="spinner" role="status" aria-label="Connecting"></div>

    <section class="ticket">
        <h2>What happens next</h2>
        <ul class="outcomes">
            <li><strong>It works</strong>Tinko-Setup disappears. Open <span class="after">http://tinko.local</span> in this browser.</li>
            <li><strong>It does not</strong>Tinko-Setup returns in about 20 seconds. Reconnect and check the password.</li>
        </ul>
        <p class="ticket-note">This page is at {{ portal_url }} if you need it again.</p>
    </section>
</main>
</body>
</html>
"""

