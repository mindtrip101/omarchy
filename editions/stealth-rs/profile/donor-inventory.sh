#!/usr/bin/env bash
# Read-only inventory: do not paste this into a public issue or commit the output.
set -euo pipefail
command -v pacman >/dev/null || { echo "Run on the existing Arch/Omarchy donor." >&2; exit 1; }
printf 'Private workstation inventory. Review before sharing; package names may be private.\n\n'
printf 'Omarchy packages, if packaged:\n'
pacman -Q omarchy omarchy-settings 2>/dev/null || true
printf '\nExplicitly installed packages:\n'
pacman -Qqe
printf '\nPortable settings to review manually (contents are not read by this script):\n'
printf '  %s\n' 'Chosen theme and wallpaper' 'Window/monitor layout and keybindings' 'Editor and shell preferences' 'Desktop launchers and user scripts'
printf '\nDo not export keys, credentials, browser state, Wi-Fi/VPN state, private URLs or personal files.\n'
