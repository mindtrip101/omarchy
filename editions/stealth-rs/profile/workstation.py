#!/usr/bin/env python3
"""Opt-in, user-only profile for the MSI Stealth workstation edition."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit

APPS = {
    "jarvis": "Jarvis Command",
    "hermes": "Hermes Console",
    "models": "Local Model Gateway",
}

def endpoint(value):
    if (not isinstance(value, str) or not value or not value.isascii()
            or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value)
            or "\\" in value):
        raise ValueError("Set a valid endpoint URL.")
    url = urlsplit(value)
    if url.username or url.password or "@" in url.netloc or url.query or url.fragment:
        raise ValueError("Endpoint URLs must not contain credentials, queries or fragments.")
    if not url.hostname or url.port == 0 or "%" in url.hostname:
        raise ValueError("Set a valid endpoint host and port.")
    try:
        local = ipaddress.ip_address(url.hostname).is_loopback
    except ValueError:
        local = url.hostname == "localhost"
    if url.scheme != "https" and not (url.scheme == "http" and local):
        raise ValueError("Use HTTPS or an HTTP loopback endpoint.")
    return value

def layout(home):
    tool = home / ".local/lib/stealth-rs/workstation.py"
    config = home / ".config/stealth-rs/endpoints.json"
    apps = home / ".local/share/applications"
    theme = home / ".config/omarchy/themes/rs-graphite"
    return tool, config, apps, theme

def install(home):
    source = Path(__file__).resolve()
    theme_source = source.parent.parent / "theme" / "rs-graphite"
    tool, config, apps, theme = layout(home)
    if not re.fullmatch(r"[/A-Za-z0-9_. -]+", str(tool)):
        raise ValueError("Home path contains unsupported characters; desktop entries were not written.")
    assets = [
        ("colors.toml", "colors.toml"),
    ] + [(str(p.relative_to(theme_source)), str(p.relative_to(theme_source)))
         for p in sorted((theme_source / "backgrounds").glob("*.webp"))]
    if len(assets) < 2 or any(not (theme_source / a).is_file() for a, _ in assets):
        raise ValueError("Theme files are missing; run install from the complete checkout.")
    files = [(tool, source.read_bytes(), 0o755),
             (config, (json.dumps(dict.fromkeys(APPS, ""), indent=2) + "\n").encode(), 0o600)]
    for key, title in APPS.items():
        entry = (f"[Desktop Entry]\nType=Application\nName={title}\n"
                 f'Exec="{tool}" launch {key}\n'
                 "Icon=applications-development\nCategories=Development;\nTerminal=false\n")
        files.append((apps / f"stealth-rs-{key}.desktop", entry.encode(), 0o644))
    files += [(theme / b, (theme_source / a).read_bytes(), 0o644) for a, b in assets]
    existing = [str(p) for p, _, _ in files if p.exists() or p.is_symlink()]
    if existing:
        raise ValueError("Refusing to overwrite existing profile files:\n" + "\n".join(existing))
    created = []
    try:
        for path, data, mode in files:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, mode)
            created.append(path)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
    except Exception:
        for path in reversed(created):
            path.unlink()
        raise
    print("Installed user files. Select rs-graphite in Omarchy and configure your private endpoint file.")

def launch(home, key):
    config = layout(home)[1]
    url = endpoint(json.loads(config.read_text()).get(key))
    opener = shutil.which("xdg-open")
    if not opener:
        raise ValueError("xdg-open was not found.")
    subprocess.run([opener, url], check=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("preview", "install", "launch"), nargs="?", default="preview")
    parser.add_argument("app", choices=APPS, nargs="?")
    args = parser.parse_args()
    home = Path.home()
    if args.command == "launch" and not args.app:
        parser.error("launch requires an app")
    if args.app and args.command != "launch":
        parser.error("only launch takes an app")
    try:
        if args.command == "install":
            install(home)
        elif args.command == "launch":
            launch(home, args.app)
        else:
            print("Preview only. Theme plus three launchers; no packages, firmware, disks or services changed.")
            tool, config, apps, theme = layout(home)
            for path in (tool, config, theme, *(apps / f"stealth-rs-{key}.desktop" for key in APPS)):
                print(path)
    except (OSError, ValueError, AttributeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Workstation profile: {exc}\n")

if __name__ == "__main__":
    main()
