# Known Issues

Open items only.

Re-checked against the field Pi 2026-09-26. Every open item says why it is still
open and what would close it. PIN login shipped 2026-11-08; see
`docs/teacher/settings.md` → Settings PIN.

## Open — captive portal not yet exercised at boot with no cable

**Field-tested 2026-11-26 over the Ethernet shortcut.** SSH on `eth0` kept the
session alive while `wlan0` ran the hotspot. Proven on hardware:

- offline decision (probe blocked) → setup mode entered;
- `Tinko-Setup` hotspot created, `10.42.0.1` assigned, SSID/password
  `Tinko-Setup` / `tinko1234`;
- dnsmasq bound to `10.42.0.1:53` and wildcard-answering;
- Flask portal on `:80`, and all six captive-detection routes answer
  `302 -> http://10.42.0.1/`;
- wrong password → worker reverts: hotspot and dnsmasq restored in ~6 s;
- correct password → profile kept in `/etc`, portal and dnsmasq stopped,
  `wlan0` joined the real network, Django 200 on both addresses;
- `ALLOWED_HOSTS` now covers every interface (eth0 and wlan0 both answered;
  mDNS may hand out either).

Two bugs were found and fixed by this test:

1. `nmcli -g GENERAL.STATE` returns `100 (connected)`, not `connected`. Both
   `hotspot_is_up()` and `wlan0_has_realtime_connection()` compared
   `connected*`, so the hotspot was up and setup mode still timed out before
   dnsmasq or the portal started. `portal.py` had the same test.
2. A **new** SSID used `nmcli dev wifi connect … password`, which created the
   profile but failed activation with *"Secrets were required, but not
   provided"*. While serving the hotspot the radio cannot scan. The worker now
   creates the profile, writes `wpa-psk`/`psk`, then activates it.

Still open:

- **True boot-time path.** This test forced the offline decision by blocking
  the probe; the Pi always had `eth0`. A reboot with no cable and no known
  WiFi is the real classroom failure and has not been run.
- **Internet through the hotspot** (NetworkManager shared-mode NAT) was not
  exercised; the portal is served locally.
- Phones with Private DNS/DoH skip the wildcard DNS. Solved 2026-11-26 with
  an nftables rule that redirects all HTTP from wlan0 to the portal
  (`tinko_captive` table); field-verified present in setup mode. An
  HTTPS-only probe can still skip the popup; `http://10.42.0.1/` works.
## Known-inherent — single-radio wildcard DNS

`address=/#/10.42.0.1` breaks the Pi's own DNS while dnsmasq runs. Inherent to
a one-radio design; it cannot be removed, only contained. Contained by the
boot gate (the wildcard dnsmasq only starts when the Pi is genuinely offline)
and by stopping dnsmasq on handoff and on watchdog teardown. No action.