import pathlib

p = pathlib.Path("wifi-connect/startup_check.sh")
s = p.read_text(encoding="utf-8")

const_anchor = 'HOTSPOT_IP="10.42.0.1"\n'
assert const_anchor in s
s = s.replace(
    const_anchor,
    const_anchor + '\n# Own nftables table for the HTTP capture. Named so teardown can delete\n'
    '# exactly this and never NetworkManager\'s shared-mode tables.\nCAPTIVE_TABLE="tinko_captive"\n',
    1,
)

anchor = "# --- setup-mode steps ------------------------------------------------------\n"
assert anchor in s
funcs = '''# --- setup-mode steps ------------------------------------------------------

enable_captive_redirect() {
    # DNS hijacking only reaches clients that use the hotspot's resolver.
    # Phones on Private DNS / DoH resolve names themselves and go straight to
    # the real IP, so their OS connectivity probe never sees the portal.
    # Redirecting every HTTP packet from wlan0 to the local portal captures
    # that probe whatever the destination address it resolved to.
    nft list table ip "$CAPTIVE_TABLE" >/dev/null 2>&1 && return 0

    nft add table ip "$CAPTIVE_TABLE" || return 1
    nft "add chain ip $CAPTIVE_TABLE prerouting { type nat hook prerouting priority dstnat; policy accept; }" || return 1
    nft add rule ip "$CAPTIVE_TABLE" prerouting iifname "wlan0" tcp dport 80 redirect to :80 || return 1
    log "HTTP capture active for hotspot clients (works with DoH / Private DNS)"
}

disable_captive_redirect() {
    if nft list table ip "$CAPTIVE_TABLE" >/dev/null 2>&1; then
        nft delete table ip "$CAPTIVE_TABLE" && log "HTTP capture removed"
    fi
}

'''
s = s.replace(anchor, funcs, 1)

s = s.replace(
    "    start_portal || return 1\n",
    "    start_portal || return 1\n"
    "    enable_captive_redirect || log \"WARNING: continuing without HTTP capture (DoH phones may not see the portal)\"\n",
    1,
)

s = s.replace(
    "            systemctl stop dnsmasq 2>/dev/null || true\n"
    "            # Free the radio so NM can reconnect any saved network.\n",
    "            systemctl stop dnsmasq 2>/dev/null || true\n"
    "            disable_captive_redirect\n"
    "            # Free the radio so NM can reconnect any saved network.\n",
    1,
)

s = s.replace(
    "    # Belt & braces: the wildcard dnsmasq must not survive a successful handoff.\n",
    "    disable_captive_redirect\n"
    "    # Belt & braces: the wildcard dnsmasq must not survive a successful handoff.\n",
    1,
)

p.write_bytes(s.encode("utf-8"))
print("captive HTTP redirect added")
