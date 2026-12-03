#!/usr/bin/env python3
"""Mind OS user-space control deck. No services run in the background."""
import argparse
from html import escape
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

VERSION = "0.2.0"

SERVICES = {
    "home-assistant": ("Home Assistant", "Home", "Automations and device status"),
    "solar": ("Solar Assistant", "Home", "Solar production, batteries and loads"),
    "jarvis": ("Jarvis Command", "AI lab", "GPU activity, services and gateway health"),
    "hermes": ("Hermes", "AI lab", "Your local agent console"),
    "models": ("Model Gateway", "AI lab", "Local model routing and usage"),
    "proxmox": ("Proxmox", "Infrastructure", "P620 VMs, storage and backups"),
    "synology": ("Synology", "Infrastructure", "NAS, storage and backup console"),
    "unifi": ("UniFi", "Infrastructure", "Network and WAN status"),
}
LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" aria-label="Mind OS">
<rect width="96" height="96" rx="20" fill="#16181e"/>
<path fill="#aeb5c3" d="M12 71 32 23 49 45 43 53 34 42 23 67Z"/>
<path fill="#eff2f8" d="M37 56 48 66 72 33 84 72 72 67 67 49 49 76 31 64Z"/>
<path fill="#ff3048" d="m24 77 5 0 49-52-6 0Z"/></svg>"""
THEME = """mode = "dark"
accent = "#ff3048"
selection = "#47212d"
muted = "#5a606e"
background = "#101116"
dark_background = "#0b0c10"
darker_background = "#08090c"
lighter_background = "#1b1e27"
foreground = "#e6e8ef"
dark_foreground = "#8f97aa"
light_foreground = "#edf1f9"
bright_foreground = "#ffffff"
red = "#ff3048"
yellow = "#e5c27b"
orange = "#fa9a61"
green = "#80d9ac"
cyan = "#8adbe7"
blue = "#7d9bff"
magenta = "#bd96f0"
brown = "#986552"
bright_red = "#ff687b"
bright_yellow = "#f9da96"
bright_green = "#a4efc6"
bright_cyan = "#a4edf3"
bright_blue = "#9fb5ff"
bright_magenta = "#daadfa"
"""
CSS = """@media(prefers-reduced-motion:reduce){*{transition:none!important}}
:root{color-scheme:dark;font:17px system-ui;background:#101116;color:#e6e8ef}
body{margin:auto;max-width:1150px;padding:clamp(20px,5vw,68px)}
header{display:flex;align-items:center;gap:18px;border-bottom:1px solid #393c48;padding-bottom:24px}
header svg{width:64px;flex:none}h1{font-size:clamp(32px,6vw,68px);letter-spacing:.08em;margin:0}
.kicker{color:#ff6679;letter-spacing:.18em;font-size:.74rem;font-weight:700}
p{color:#b5bbc8}h2{font-size:1.14em;letter-spacing:.05em}section{margin:30px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,225px),1fr));gap:13px}
article{background:#191b22;border:1px solid #303443;border-radius:12px;padding:16px}
article h3{margin:0;font-size:1em}article p{font-size:.84em;min-height:2.5em;margin:.65em 0}
a,.pending{font-size:.82em;font-weight:700}a{color:#ff8593}a:focus-visible{outline:2px solid #fff;outline-offset:4px}
.pending{color:#a5abba}footer{border-top:1px solid #393c48;padding-top:14px;color:#a5abba;font-size:.8em}"""

def local_http(host):
    if host == "localhost" or host.endswith((".local", ".lan", ".home.arpa")):
        return True
    try:
        a = ipaddress.ip_address(host)
    except ValueError:
        return False
    ranges = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16",
              "127.0.0.0/8", "100.64.0.0/10", "fc00::/7", "::1/128")
    return any(a in ipaddress.ip_network(n) for n in ranges)

def url(value):
    if not isinstance(value, str) or not value or len(value) > 1000 or not value.isascii():
        raise ValueError("Enter a direct HTTPS or local HTTP URL.")
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value) or any(c in value for c in '\\?#'):
        raise ValueError("URLs cannot contain spaces, backslashes, queries, or fragments.")
    u = urlsplit(value)
    if not u.hostname or "@" in u.netloc or "%" in u.netloc or u.port == 0:
        raise ValueError("URLs cannot contain sign-in information.")
    if u.scheme not in ("http", "https") or (u.scheme == "http" and not local_http(u.hostname)):
        raise ValueError("Use HTTPS, or HTTP on a private network.")
    return value

def page(config):
    sections = []
    for cat in ("Home", "AI lab", "Infrastructure"):
        cards = []
        for key, (name, category, detail) in SERVICES.items():
            if cat != category:
                continue
            try:
                address = url(config.get(key))
            except ValueError:
                address = ""
            action = ('<a rel="noreferrer noopener" href="' + escape(address, quote=True)
                      + '">Open console →</a>') if address else '<span class="pending">Not configured</span>'
            cards.append(f"<article><h3>{name}</h3><p>{detail}</p>{action}</article>")
        sections.append(f'<section><h2>{cat}</h2><div class="grid">{"".join(cards)}</div></section>')
    return ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="referrer" content="no-referrer">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'">'
            f'<title>Mind OS | Control Deck</title><style>{CSS}</style>'
            f'<header>{LOGO}<div><div class="kicker">PERSONAL WORKSTATION</div><h1>MIND OS</h1></div></header>'
            f'<p>Home and homelab control deck</p>{"".join(sections)}'
            '<footer>Local launchpad. No polling, remote assets or credential storage. '
            'Each service uses its normal sign-in.</footer></html>')

def paths(home):
    return home / ".local/share/mind-os", home / ".config/mind-os", home / ".local/share/applications"

def safe(home, target):
    if not target.resolve().is_relative_to(home.resolve()) or target.is_symlink():
        raise ValueError("Refusing a path outside the profile or a symlink.")

def config(home):
    f = paths(home)[1] / "endpoints.json"
    safe(home, f)
    if f.exists() and f.stat().st_mode & 0o077:
        raise ValueError("Endpoint configuration must be private (mode 0600).")
    d = json.loads(f.read_text()) if f.exists() else {}
    if not isinstance(d, dict):
        raise ValueError("Invalid endpoint configuration.")
    return d

def atomic(home, target, data):
    safe(home, target)
    with tempfile.NamedTemporaryFile(dir=target.parent, mode="w", encoding="utf-8", delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)

def install(home):
    base, private, apps = paths(home)
    script = base / "mind-os.py"
    if not re.fullmatch(r"[/A-Za-z0-9_. -]+", str(script)):
        raise ValueError("Unsupported path for desktop entries.")
    theme = home / ".config/omarchy/themes/mind-os-graphite/colors.toml"
    deck = private / "control-deck.html"
    safe(home, deck)
    if deck.exists():
        raise ValueError("A previous Control Deck exists; no files were replaced.")
    entries = {"deck": ("Mind OS Control Deck", "open")}
    entries.update({k: (v[0], "launch " + k) for k, v in SERVICES.items()})
    contents = [(script, Path(__file__).read_bytes(), 0o700),
                (base / "mind-os.svg", LOGO.encode(), 0o644),
                (private / "endpoints.json", (json.dumps(dict.fromkeys(SERVICES, ""), indent=2) + "\n").encode(), 0o600),
                (theme, THEME.encode(), 0o644)]
    for key, (label, cmd) in entries.items():
        text = (f"[Desktop Entry]\nType=Application\nName={label}\n"
                f'Exec=/usr/bin/python3 "{script}" {cmd}\n'
                f"Icon={base / 'mind-os.svg'}\nCategories=Utility;\nTerminal=false\n")
        contents.append((apps / f"mind-os-{key}.desktop", text.encode(), 0o644))
    for path, _, _ in contents:
        safe(home, path)
        if path.exists():
            raise ValueError("Mind OS files already exist; no files were replaced.")
    made = []
    try:
        for path, data, mode in contents:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
            made.append(path)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
        render(home)
    except Exception:
        for f in reversed(made):
            f.unlink(missing_ok=True)
        raise
    print("Mind OS installed. The current theme, dock and system remain unchanged.")

def render(home):
    private = paths(home)[1]
    f = private / "control-deck.html"
    atomic(home, f, page(config(home)))
    return f

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("preview", "install", "render", "open", "set", "launch", "version"), default="preview", nargs="?")
    p.add_argument("service", choices=SERVICES, nargs="?")
    a = p.parse_args()
    home = Path.home()
    try:
        if a.command == "version":
            print(VERSION)
        elif a.command == "install":
            install(home)
        elif a.command == "preview":
            for path in paths(home):
                print(path)
        elif a.command == "render":
            print(render(home))
        elif a.command in ("set", "launch"):
            if not a.service:
                p.error("select a service")
            d = config(home)
            if a.command == "set":
                d[a.service] = url(input("Service URL (no secret): "))
                atomic(home, paths(home)[1] / "endpoints.json", json.dumps(d, indent=2) + "\n")
                render(home)
            else:
                value = d.get(a.service)
                target = url(value) if value else render(home).as_uri()
                subprocess.run(["xdg-open", target], check=True)
        else:
            subprocess.run(["xdg-open", render(home).as_uri()], check=True)
    except (OSError, ValueError, subprocess.CalledProcessError):
        p.exit(1, "Mind OS couldn't complete the request. Check the install and URL; nothing was uploaded.\n")

if __name__ == "__main__":
    main()
