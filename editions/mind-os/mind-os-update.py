#!/usr/bin/env python3
"""Explicit, user-only Mind OS update. No downloads, endpoints or OS writes."""
import argparse
import ast
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

V01 = "0ee04f6a8a1d080aa26ca1c38f2584a350060bda030ce3a30e32a097630772b2"
ROOT = ".local/share/mind-os"
SCRIPT = ROOT + "/mind-os.py"
STATE = ROOT + "/update-state.json"
LOCK = ROOT + "/update.lock"
THEME = ".config/omarchy/themes/mind-os-graphite/colors.toml"
IDS = ("deck", "home-assistant", "solar", "jarvis", "hermes", "models", "proxmox", "synology", "unifi")
MODES = {SCRIPT: 0o700, ROOT + "/mind-os.svg": 0o644, THEME: 0o644}
MODES.update({f".local/share/applications/mind-os-{k}.desktop": 0o644 for k in IDS})

def digest(data):
    return hashlib.sha256(data).hexdigest()

def path(home, rel):
    p = home
    for part in Path(rel).parts:
        p /= part
        if p.is_symlink():
            raise ValueError(f"Refusing symlink: {rel}")
    return p

def read(p, limit=1000000):
    st = p.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
        raise ValueError("Expected a small regular file.")
    return p.read_bytes()

def replace(p, data, mode):
    fd, name = tempfile.mkstemp(prefix=".mind-os-", dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            os.fchmod(f.fileno(), mode)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, p)
        fd = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(name).unlink(missing_ok=True)

def payload(home, data):
    vals = {}
    for item in ast.parse(data).body:
        if isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name):
            key = item.targets[0].id
            if key in {"VERSION", "LOGO", "THEME", "SERVICES"}:
                vals[key] = ast.literal_eval(item.value)
    version = vals.get("VERSION")
    if version is None and digest(data) == V01:
        version = "0.1.0"
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Unknown profile version.")
    services = vals["SERVICES"]
    if sorted(services) != sorted(IDS[1:]):
        raise ValueError("Launcher list changed; this needs a separate migration.")
    targets = {SCRIPT: data, ROOT + "/mind-os.svg": vals["LOGO"].encode(), THEME: vals["THEME"].encode()}
    entries = {"deck": ("Mind OS Control Deck", "open")}
    entries.update({k: (v[0], "launch " + k) for k, v in services.items()})
    for key, (label, command) in entries.items():
        if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9 .&+-]+", label):
            raise ValueError("Unexpected launcher label.")
        text = (f"[Desktop Entry]\nType=Application\nName={label}\n"
                f'Exec=/usr/bin/python3 "{home / SCRIPT}" {command}\n'
                f"Icon={home / ROOT / 'mind-os.svg'}\nCategories=Utility;\nTerminal=false\n")
        targets[f".local/share/applications/mind-os-{key}.desktop"] = text.encode()
    return version, targets

def hashes(targets):
    return {k: digest(v) for k, v in targets.items()}

def pack(targets):
    return {k: base64.b64encode(v).decode() for k, v in targets.items()}

def unpack(items):
    if set(items) != set(MODES):
        raise ValueError("Unexpected rollback file list.")
    return {k: base64.b64decode(v, validate=True) for k, v in items.items()}

def state(home):
    f = path(home, STATE)
    if not f.exists():
        return {}
    if f.stat().st_mode & 0o077:
        raise ValueError("Update state must be private.")
    data = json.loads(read(f))
    if not isinstance(data, dict):
        raise ValueError("Invalid update state.")
    return data

def record(home, data):
    replace(path(home, STATE), json.dumps(data, indent=2).encode(), 0o600)

def actual(home):
    return {k: read(path(home, k)) for k in MODES}

def permission(home, key):
    mode = stat.S_IMODE(path(home, key).stat().st_mode)
    if mode == MODES[key] or (MODES[key] == 0o644 and mode == 0o600):
        return mode
    return None

def check(home, before):
    current = actual(home)
    conflicts = sorted(k for k in MODES if current[k] != before[k]
                       or permission(home, k) is None)
    if conflicts:
        raise ValueError("Locally changed files; nothing changed:\n" + "\n".join(conflicts))

def plan(home, source, expect):
    if not re.fullmatch(r"[0-9a-f]{64}", expect):
        raise ValueError("Pin the release file with its SHA-256.")
    data = read(source)
    if digest(data) != expect:
        raise ValueError("Release checksum does not match.")
    after_version, after = payload(home, data)
    st = state(home)
    if st.get("phase") in ("applying", "rolling-back"):
        raise ValueError("An update was interrupted; run rollback first.")
    old_data = read(path(home, SCRIPT))
    before_version, before = payload(home, old_data)
    if not st:
        if digest(old_data) not in (V01, expect):
            raise ValueError("Cannot establish ownership of the installed profile.")
    elif st.get("current") != {"version": before_version, "files": hashes(before)}:
        raise ValueError("Installed profile differs from its recorded hashes.")
    check(home, before)
    if tuple(map(int, after_version.split("."))) < tuple(map(int, before_version.split("."))):
        raise ValueError("Use rollback, not apply, to return to a previous version.")
    if before_version == after_version and before != after:
        raise ValueError("Release versions are immutable.")
    changed = [k for k in MODES if before[k] != after[k]]
    return before_version, before, after_version, after, changed

def apply(home, source, expect):
    bver, before, aver, after, changed = plan(home, source, expect)
    current = {"version": aver, "files": hashes(after)}
    if not changed:
        if not state(home):
            record(home, {"phase": "ready", "current": current})
        print(f"Mind OS {aver}: no managed files changed.")
        return
    previous = {"version": bver, "files": hashes(before)}
    tx = {"phase": "applying", "current": current, "previous": previous,
          "old": pack(before), "new": pack(after)}
    record(home, tx)
    for key in changed:
        if read(path(home, key)) != before[key]:
            raise ValueError("A file changed during apply; inspect and use rollback.")
        mode = permission(home, key)
        if mode is None:
            raise ValueError("File permissions changed during apply.")
        replace(path(home, key), after[key], mode)
    check(home, after)
    tx["phase"] = "ready"
    record(home, tx)
    print(f"Mind OS {bver} → {aver}: updated {len(changed)} managed file(s).")

def rollback(home):
    tx = state(home)
    if "previous" not in tx:
        raise ValueError("No previous checkpoint is available.")
    old, new = unpack(tx["old"]), unpack(tx["new"])
    if hashes(old) != tx["previous"]["files"] or hashes(new) != tx["current"]["files"]:
        raise ValueError("Rollback checkpoint hashes do not match.")
    found = actual(home)
    conflicts = [k for k in MODES if found[k] not in (old[k], new[k])
                 or permission(home, k) is None]
    if conflicts:
        raise ValueError("Rollback would replace local edits:\n" + "\n".join(conflicts))
    tx["phase"] = "rolling-back"
    record(home, tx)
    for key in MODES:
        if found[key] != old[key]:
            if read(path(home, key)) != found[key]:
                raise ValueError("File changed during rollback; inspect before retry.")
            mode = permission(home, key)
            if mode is None:
                raise ValueError("File permissions changed during rollback.")
            replace(path(home, key), old[key], mode)
    check(home, old)
    record(home, {"phase": "ready", "current": tx["previous"]})
    print(f"Restored Mind OS {tx['previous']['version']}.")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("preview", "apply", "rollback"))
    p.add_argument("--source", type=Path)
    p.add_argument("--sha256")
    args = p.parse_args()
    home = Path.home().resolve()
    if not re.fullmatch(r"[/A-Za-z0-9_. -]+", str(home)):
        p.error("Unsupported profile location.")
    try:
        if args.command in ("preview", "apply") and (not args.source or not args.sha256):
            p.error("Select an explicit release file and SHA-256.")
        if args.command == "preview":
            b, _, a, _, changed = plan(home, args.source, args.sha256)
            print(f"Preview: Mind OS {b} → {a}. No files were written.")
            for key in changed:
                print(key)
            if not changed:
                print("No managed files would change.")
            return
        flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path(home, LOCK), flags, 0o600), "r+b") as lock:
            if not stat.S_ISREG(os.fstat(lock.fileno()).st_mode):
                raise ValueError("Invalid update lock.")
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.command == "apply":
                apply(home, args.source, args.sha256)
            else:
                rollback(home)
    except (OSError, ValueError, SyntaxError, KeyError, AttributeError, TypeError) as exc:
        p.exit(1, f"Mind OS update stopped: {exc}\n")

if __name__ == "__main__":
    main()
