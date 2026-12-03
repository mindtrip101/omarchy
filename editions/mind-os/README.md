# Mind OS · Graphite

An unofficial Omarchy workstation profile inspired by motorsport design, with an original Mind OS emblem. No manufacturer logos or affiliation.

- **Control Deck:** local, responsive page with Home, AI Lab and Infrastructure panels. Nothing is polled or embedded. It opens your existing authenticated consoles when configured.
- **Desktop:** a separate graphite-and-red color theme and a vector icon; installed without changing your current theme, wallpaper or layout.
- **Launchers:** Control Deck, Home Assistant, Solar Assistant, Jarvis, Hermes, model gateway, Proxmox, Synology and UniFi. No external URL is bundled. Unconfigured launchers open the Control Deck.

Run `python3 mind-os.py preview`, then `python3 mind-os.py install` from the edition folder. The installer refuses existing profile files and never needs sudo. Select **Mind OS Graphite** in the Omarchy theme picker when ready. Theme artwork from the sibling Stealth RS edition remains separate.

Configure a lane privately: `python3 ~/.local/share/mind-os/mind-os.py set home-assistant` (then enter the usual dashboard URL, without credentials). Repeat with the other service keys printed by `--help`. Your private JSON and rendered HTML stay under `~/.config/mind-os`. Native login pages handle authentication. Do not commit either file.

On Omarchy 4.5 Stable, app-grid launchers work on tiled and floating workspaces, but the dock displays only on floating workspaces. Pin a launcher with `omarchy dock pin mind-os-deck`; optional IDs include `mind-os-home-assistant`, `mind-os-solar`, and `mind-os-jarvis`. To reverse a pin, run `omarchy dock unpin <id>`. Omarchy 4.6 adds an always-visible dock for tiled workspaces. This profile does not change your update channel. Test in a disposable user/session first for changes to the dock, wallpaper or graphics settings.

With zero URLs configured, the dashboard provides a local preview, not live telemetry. Check that each configured link opens the expected login or dashboard in a browser. Add live metrics only behind a separately approved local, read-only service and never place access tokens in browser code.

## Update an existing install

Mind OS updates are separate from `omarchy update`. Never rerun `install` against an existing profile, and do not replace your private endpoint file.

For **v0.2.0**, get `mind-os-update.py` and `mind-os.py` from the same reviewed immutable Git commit. From that release directory, check the updater itself before executing it:

```sh
printf '%s  %s\n' 2adb683d878cf0d68d3cb608b294c3abb26ffdaf2269cc52045b0d48f0b326ba mind-os-update.py | sha256sum -c -
release_sha=064f865bbcf8ef33a35e71c41f839f83d741a3a9261239b21ca2673787084626
python3 mind-os-update.py preview --source mind-os.py --sha256 "$release_sha"
# Read the preview first, then explicitly apply.
python3 mind-os-update.py apply --source mind-os.py --sha256 "$release_sha"
python3 ~/.local/share/mind-os/mind-os.py version
```

Only the launcher Python, logo, theme palette and known desktop entries are managed. The current theme selection, wallpaper, dock positions and pins, endpoints, and rendered Control Deck stay outside the updater. Managed files with local edits block the whole update. The updater saves one rollback checkpoint before changing files; to restore it or recover a partially applied update use `python3 mind-os-update.py rollback`. A later apply replaces the previous rollback checkpoint. Rerunning the same release does not rewrite managed files.

Test the upgrade with a disposable home via `python3 test-mind-os-update.py /path/to/pinned-v0.1/mind-os.py`. Use the v0.1 fixture from commit `4baac95bfc96b258b81b57a1aae8fe48d0eaed61`.
