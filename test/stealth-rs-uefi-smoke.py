"""Boot an already verified ISO in a diskless, disconnected UEFI test guest."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import time

FW = Path("/usr/share/OVMF")


def qmp_request(stream, operation, **arguments):
    stream.write((json.dumps({"execute": operation, "arguments": arguments}) + "\n").encode())
    while line := stream.readline():
        message = json.loads(line)
        if "error" in message:
            raise RuntimeError(f"QMP {operation}: {message['error']}")
        if "return" in message:
            return message["return"]
    raise RuntimeError(f"QMP closed while handling {operation}")


def wait_socket(path, process):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and process.poll() is None:
        client = socket.socket(socket.AF_UNIX)
        try:
            client.connect(str(path))
            client.settimeout(20)
            return client
        except OSError:
            client.close()
            time.sleep(0.2)
    raise RuntimeError("QEMU did not create the monitor socket")


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def smoke(iso, work):
    code, template = FW / "OVMF_CODE_4M.fd", FW / "OVMF_VARS_4M.fd"
    if not code.is_file() or not template.is_file():
        raise RuntimeError("Plain UEFI OVMF firmware pair is unavailable")
    variables = work / "vars.fd"
    shutil.copyfile(template, variables)
    os.chmod(variables, 0o600)
    qmp = work / "qmp"
    serial = work / "serial.log"
    shot = work / "screen.ppm"
    accel = "kvm:tcg"
    command = [
        "qemu-system-x86_64", "-machine", f"q35,accel={accel}",
        "-cpu", "max", "-smp", "4", "-m", "6144",
        "-drive", f"if=pflash,format=raw,readonly=on,file={code}",
        "-drive", f"if=pflash,format=raw,file={variables}",
        "-drive", f"file={iso},media=cdrom,if=none,format=raw,readonly=on,id=iso",
        "-device", "ide-cd,drive=iso,bootindex=1",
        "-nic", "none", "-display", "none", "-vga", "std",
        "-qmp", f"unix:{qmp},server=on,wait=off", "-serial", f"file:{serial}",
        "-monitor", "none", "-no-reboot",
    ]
    process = subprocess.Popen(command)
    try:
        with wait_socket(qmp, process) as client, client.makefile("rwb", buffering=0) as stream:
            if "QMP" not in json.loads(stream.readline()):
                raise RuntimeError("QEMU monitor greeting was missing")
            qmp_request(stream, "qmp_capabilities")
            kvm = qmp_request(stream, "query-kvm")["enabled"]
            print(f"Diskless ordinary UEFI test with {'KVM' if kvm else 'software emulation'}", flush=True)
            deadline = time.monotonic() + 720
            last_text = ""
            while process.poll() is None and time.monotonic() < deadline:
                qmp_request(stream, "screendump", filename=str(shot))
                scan = subprocess.run(
                    ["tesseract", str(shot), "stdout", "--psm", "11"],
                    check=False, capture_output=True, text=True, timeout=15,
                )
                current = " ".join(scan.stdout.lower().split())
                if re.search(r"linux\s+by\s+dhh", current) or "keyboard layout" in current:
                    print("Reached the Omarchy installer greeting in a diskless UEFI VM.", flush=True)
                    return
                if current:
                    last_text = current
                time.sleep(8)
            raise RuntimeError(f"Installer greeting not observed; last screen: {last_text[:300]}")
    finally:
        stop(process)
        if serial.is_file() and serial.stat().st_size:
            with serial.open("rb") as handle:
                handle.seek(max(0, serial.stat().st_size - 2048))
                print(handle.read().decode(errors="replace"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=Path)
    args = parser.parse_args()
    iso = args.iso.resolve(strict=True)
    if not iso.is_file():
        parser.error("ISO must be a regular file")
    with tempfile.TemporaryDirectory(prefix="rs-uefi-") as tmp:
        smoke(iso, Path(tmp))
