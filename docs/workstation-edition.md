# Workstation edition v0.1

This is an independent personal workstation variant based on [Omarchy](https://github.com/omacom/omarchy). Keep its MIT license and attribution intact. The fork's `quattro` branch tracks upstream; keep edition changes small and isolated on `workstation-v0.1`. This branch is a starting point, not a release.

## First target

Start with an x86_64 test VM, then the AMD Beelink GTR6. Do not replace the Beelink's existing installation to test the first build. Leave the upstream kernel, Hyprland session, bootloader, disk encryption and package signature checks unchanged.

Proposed first feature: an optional workstation profile for local development and AI. Start with a small package manifest and a read-only setup preview. Add user-level shortcuts and configuration only after the package/source list is agreed. Tailscale enrollment, NAS mounts and local model endpoints stay opt-in and configured after install. Never commit hostnames, IPs, credentials, work data or private infrastructure configuration to this public fork. No services should be exposed or auto-enrolled by the profile.

## Build and acceptance

1. Record the exact runtime, ISO-builder and packaging commits used. Use the [upstream ISO builder](https://github.com/omacom/omarchy-iso) and its documented `--local-source` path with a sibling packaging checkout. The default builder installs upstream mirrored packages and does not prove this fork made it into the ISO. Verify the runtime provenance inside the resulting image.
2. Build on a disposable Linux worker without personal credentials, private mounts or physical drive passthrough. Review the builder before running it: the pinned builder container runs privileged.
3. Run the upstream ISO unit tests and boot the image in an x86_64 UEFI VM with a blank disposable virtual disk. Verify live boot, install, reboot, login, networking, Hyprland session and the profile's opt-in behavior. Repeat profile application and confirm no duplicate or unexpected changes. Keep logs and a SHA-256 checksum of the image.
4. Rehearse a compatible upstream update and a VM rollback before any hardware test. For Beelink testing, use a separate drive or a backed-up and explicitly selected target. Physical installation, publication of binaries and a custom update channel are separate decisions.
