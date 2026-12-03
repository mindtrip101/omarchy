"""Stage and check the Stealth RS payload for a disposable local-source ISO build."""
import argparse
import hashlib
import re
import stat
import subprocess
import tarfile
from pathlib import Path

RECIPE = Path("pkgbuilds/omarchy-dev/PKGBUILD")
ORIGINAL_BLOB = "e8ade388c5f392033f6358291325dc284ea659bb"
SOURCE = Path(__file__).resolve().parents[1]
PREFIX = "usr/share/stealth-rs/"
FILES = {
    "profile/workstation.py": 0o755,
    "profile/nvme-preflight.sh": 0o755,
    "profile/donor-inventory.sh": 0o755,
    "theme/rs-graphite/colors.toml": 0o644,
    "theme/rs-graphite/backgrounds/01-graphite-16x10.webp": 0o644,
    "theme/rs-graphite/backgrounds/02-graphite-ultrawide.webp": 0o644,
}


def stage(root):
    recipe = root / RECIPE
    if recipe.resolve() != root / RECIPE or not recipe.is_file():
        raise ValueError("Expected a regular PKGBUILD in a disposable packaging checkout.")
    original = recipe.read_bytes()
    blob = hashlib.sha1(f"blob {len(original)}\0".encode() + original).hexdigest()
    if blob != ORIGINAL_BLOB:
        raise ValueError("Recipe differs from the reviewed upstream blob; leave it unchanged and review the diff.")
    old = b"package() {\n"
    if original.count(old) != 1:
        raise ValueError("Expected exactly one package function.")
    block = [
        "  # Prototype-only Stealth RS payload, separate from upstream themes.",
        '  local rs_payload="$srcdir/omarchy/editions/stealth-rs"',
        "  depends+=('python')",
    ]
    for filename, mode in FILES.items():
        block.extend([
            f'  [[ -f $rs_payload/{filename} && ! -L $rs_payload/{filename} ]] || return 1',
            f'  install -Dm{mode:o} "$rs_payload/{filename}" "$pkgdir/{PREFIX}{filename}" || return 1',
        ])
    result = original.replace(old, old + ("\n".join(block) + "\n\n").encode())
    result, changed = re.subn(rb"(?m)^pkgrel=1$", b"pkgrel=1.1", result)
    if changed != 1:
        raise ValueError("Unexpected package release field.")
    subprocess.run(["bash", "-n"], input=result, check=True)
    # Re-read before replacing to avoid overwriting an unrelated local edit.
    if recipe.read_bytes() != original:
        raise ValueError("Recipe changed during staging.")
    scratch = recipe.with_name(".stealth-rs-PKGBUILD")
    with scratch.open("xb") as handle:
        handle.write(result)
    try:
        scratch.chmod(stat.S_IMODE(recipe.stat().st_mode))
        scratch.replace(recipe)
    finally:
        scratch.unlink(missing_ok=True)
    print(f"Staged {len(FILES)} files in {recipe} (prototype pkgrel 1.1).")


def verify(package):
    seen = set()
    with subprocess.Popen(["zstd", "-dc", "--", str(package)], stdout=subprocess.PIPE) as compressed:
        with tarfile.open(fileobj=compressed.stdout, mode="r|") as archive:
            for member in archive:
                name = member.name.removeprefix("./")
                if not name.startswith(PREFIX) or member.isdir():
                    continue
                filename = name.removeprefix(PREFIX)
                if (
                    filename not in FILES or filename in seen or not member.isfile()
                    or member.mode != FILES[filename]
                ):
                    raise ValueError(f"Unexpected file, type, mode, or duplicate: {name}")
                expected = (SOURCE / filename).read_bytes()
                if member.size != len(expected) or archive.extractfile(member).read() != expected:
                    raise ValueError(f"Payload does not match this runtime source: {name}")
                seen.add(filename)
        # zstd must finish cleanly, including any compressed data after the tar terminator.
        while compressed.stdout.read(65536):
            pass
        if compressed.wait():
            raise ValueError("Could not decompress the complete package.")
    if seen != FILES.keys():
        raise ValueError(f"Missing payload: {', '.join(sorted(FILES.keys() - seen))}")
    print(f"Verified all {len(seen)} Stealth RS files, modes, and bytes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("stage").add_argument("packaging_checkout", type=Path)
    commands.add_parser("verify").add_argument("package", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "stage":
            stage(args.packaging_checkout.resolve())
        else:
            verify(args.package.resolve())
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
