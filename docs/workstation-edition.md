# Stealth RS workstation edition

Independent Omarchy variant for an MSI Stealth laptop. Windows stays on its existing NVMe; Omarchy goes on a separate NVMe with its own EFI system partition. Keep the default `quattro` branch clean. This feature branch is not a bootable release and has not been tested on the target laptop.

## What v0.1 includes

- **RS Graphite:** original graphite, carbon and red artwork and an Omarchy palette. No manufacturer artwork, branding assets or affiliation.
- **Opt-in workflow:** launchers for Jarvis Command, Hermes Console and the local model gateway. Endpoints are unset until configured privately. No account sign-ins, network enrollment, NAS mounts, host bindings or external model fallback are installed.
- **No default hardware tuning yet.** Measure idle draw and thermals on the actual Stealth. Prefer integrated graphics on battery and discrete offload on AC if supported and tested. Leave panel mode, MUX, firmware and vendor fan settings unchanged until we have SKU-specific evidence.

## Start from the existing Omarchy setup

Use the current Omarchy machine as a *configuration donor*, not as a raw cloned disk. Preserve it unchanged. Run `bash editions/stealth-rs/profile/donor-inventory.sh` on the donor for a read-only, local package inventory. Keep the output private. Privately inventory the installed release, explicitly installed packages, theme, workspace and keybind choices, and app launchers. Port only reviewed, portable settings into a clean install. Reinstall packages for the MSI and enter site settings on the laptop after installation. Keep a separate private backup of the donor if desired. Do not publish or migrate credentials, keyrings, browser sessions, Wi-Fi/Tailscale state, machine IDs, SSH keys, disk encryption metadata, hostnames, internal URLs or work files. Do not run the donor kernel or copy hardware-specific files as a starting point for MSI support.

## Test the opt-in profile

Run `python3 editions/stealth-rs/profile/workstation.py preview` in a disposable Omarchy VM. This is the default and writes nothing. Then use `install` to create the theme and desktop launchers in that VM user’s home. It refuses to overwrite existing files, installs no packages and does not select the theme automatically. Select RS Graphite from the Omarchy theme menu. Set approved endpoints in `~/.config/stealth-rs/endpoints.json`; use HTTPS or local loopback HTTP without credentials, tokens, queries or fragments. Leave unneeded entries blank. Run with dummy endpoints first. For rollback, select the previous theme, then remove only the edition-owned files listed by `preview` and the three `stealth-rs-*.desktop` entries. Back up any endpoint edits privately first.

## Package the prototype into a local ISO

Stock local-source recipes omit `editions/`. For this prototype, the x86_64 local-source runtime recipe carries the reviewed RS payload separately under `/usr/share/stealth-rs`. This preserves the relative paths between the profile and theme and avoids upstream's standard wallpaper split. It does not activate the profile or change shared desktop settings.

On a disposable, credential-free build host, pin the runtime to the fork commit under test, the [ISO recipe to b9a1475](https://github.com/omacom/omarchy-iso/tree/b9a147515702dc0a2121f129ce419fc955114398), and [packaging to 8f7dfcd](https://github.com/omacom/omarchy-pkgs/tree/8f7dfcd6be4ab791a6790041ae55fa31f5a71ceb). With the sibling checkouts named `omarchy`, `omarchy-iso` and `omarchy-pkgs`, stage the recipe and inspect its diff before invoking the builder:

```bash
python3 omarchy/editions/stealth-rs/build/prototype-package.py stage omarchy-pkgs
git -C omarchy-pkgs diff -- pkgbuilds/omarchy-dev/PKGBUILD
(cd omarchy-iso && ./bin/omarchy-iso-make --local-source ../omarchy ../omarchy-pkgs)
```

Staging refuses a changed upstream recipe. It adds only allowlisted files, a Python dependency and a prototype package release suffix. On the produced local `omarchy-dev` package archive, run `python3 omarchy/editions/stealth-rs/build/prototype-package.py verify /path/to/omarchy-dev-*.pkg.tar.zst` with the actual single package path. The live offline mirror can omit this package when it is already baked into the install image. The branch’s prototype workflow instead checks file contents, permissions, and pacman ownership in the mounted target root just before sealing, then verifies that the sealed root inside the finished ISO matches the builder’s checksum. It checks archive membership, modes and file bytes against the supplied runtime checkout without extracting to disk. A missing payload fails verification even if the build looked successful.

On a fresh disposable VM install from the actual ISO, check `pacman -Qo /usr/share/stealth-rs/profile/workstation.py`. As the VM user, test `python3 /usr/share/stealth-rs/profile/workstation.py preview` and then `install` with dummy settings. Reboot, check both backgrounds and all three launchers, then test the normal update path in a throwaway VM snapshot and recheck the packaged files separately from the per-user copies. A stock package update can remove the prototype payload; do not pin upstream security updates or release this as an update channel. If that happens, resolve package ownership before any distribution. No built ISO or VM result is implied by this source recipe.

The [December 3 prototype build](https://github.com/mindtrip101/omarchy/actions/runs/47053682034) passed all six RS file checks and the sealed-root checksum. The 7,226,619,904-byte ISO was not retained as a public download. A [second verified build](https://github.com/mindtrip101/omarchy/actions/runs/47113006642) reached the installer greeting in an offline, diskless KVM guest with ordinary UEFI. No binary was published. Installation, standalone boot, Secure Boot, and MSI hardware remain untested.

## Confirmed MSI Stealth 16 A13VG-236US target

The [A13VG chassis specification](https://www.msi.com/Laptop/Stealth-16-Mercedes-AMG-Motorsport-A13VX/Specification) lists two PCIe Gen4 M.2 NVMe slots. The [US A13VG-236 specification](https://storage-asset.msi.com/excelSku/us/nb/Stealth%2016%20MercedesAMG%20A13VG-236.pdf) lists an Intel i9-13900H, RTX 4070 Laptop GPU, 3840×2400 OLED panel, and 2 TB NVMe as shipped. The A13VG-236US is the chosen target. Slot occupancy, firmware settings and display routing on the actual laptop still need to be verified. Two supported slots do not establish that the second is empty. Add 16:10 scaling, Intel/NVIDIA offload, both USB-C display routes and HDMI to hardware acceptance.

## Read-only Windows baseline

On the MSI, unplug external storage before taking inventory. In Windows PowerShell, run:

```powershell
Get-Disk | Format-Table Number,FriendlyName,BusType,Size,IsBoot,IsSystem
```

[Get-Disk](https://learn.microsoft.com/en-us/powershell/module/storage/get-disk) reports drives visible to Windows. Confirm that both the running Windows system and its EFI boot files are on the expected Windows disk before planning an independent Linux install. A second detected drive is not presumed blank or available; a single row does not prove a physically vacant slot. If Windows or the firmware obscures the layout, stop and reconcile it rather than changing storage mode. Get the exact disk serials for later matching separately and keep them local. Use `msinfo32` to read BIOS Mode and Secure Boot State; check Device Encryption or BitLocker status separately. Do not export recovery keys or change any settings.

## Disk-selector safety gap

The [current upstream picker](https://github.com/omacom/omarchy-iso/blob/quattro/configs/airootfs/root/configurator#L694) does not show serial numbers. Before opening the installer on the live system, run `bash editions/stealth-rs/profile/nvme-preflight.sh` from a trusted local copy to list drives, serials/WWNs and partition layout. It only reads, does not select a target, and its output should stay private. Map a known physical drive to its current Linux node in the same session. Recheck immediately before any install. Stop if the identity is unknown, the disks are ambiguous, or their mapping changes. Test two equal-size, same-model VM disks with distinct serials and verify that the non-target disk is byte-for-byte unchanged. This helper does not patch the installer picker or enforce disk protection.

## Dual-NVMe ship gates

1. Verify actual drive occupancy, BIOS version and display adapters on the confirmed MSI A13VG-236US. Confirm Windows boot mode, Secure Boot, BitLocker, and storage/VMD mode. The owner must know where their Windows recovery key is stored; never paste it in chat. No BIOS, TPM, encryption or boot-order changes to discover compatibility.
2. Build from pinned [runtime](https://github.com/omacom/omarchy), [ISO](https://github.com/omacom/omarchy-iso) and packaging commits using the builder's documented local-source path on a disposable credential-free host. Confirm the image actually contains the fork rather than stock mirrored packages. Do not enable custom updates or publish binaries yet.
3. Test with UEFI, two disposable VM disks and a Windows-style EFI sentinel on the non-target disk. Verify the non-target disk is unchanged; separately test booting the pinned ISO under Secure Boot with standard firmware keys and record the actual result; validate Linux cold/warm boot, unlock, update/reboot and rollback. For faster profile-only checks, the [stock test VM](https://github.com/omacom/omarchy-iso/blob/quattro/docs/vm-images.md) can be used in isolation with dummy settings, but does not validate our ISO.
4. Live-boot on the Stealth without installing. Check display scaling/refresh, Wi‑Fi, Bluetooth, audio, webcam, lid/suspend/resume, keyboard backlight, touchpad, external display/dock and hybrid graphics. Record AC/battery behavior before tuning.
5. Before a physical install, verify backups and confirm the Linux target by serial or WWN and cross-check model and capacity in person, never merely by `nvme0n1` order. Use the stock partitioner on that disk only. Do not share or change the Windows EFI partition, disable BitLocker, clear TPM, switch VMD or change Secure Boot as a shortcut. Prove independently bootable drives and use MSI’s [F11 boot menu](https://www.msi.com/support/technical_details/NB_OS_USB_Device_Detection) first. Whether the Windows drive can safely be isolated during installation depends on the model and is a separate decision.
