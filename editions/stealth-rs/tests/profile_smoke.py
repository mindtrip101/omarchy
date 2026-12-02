"""Run with python3 tests/profile_smoke.py from the edition directory."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

edition = Path(__file__).resolve().parents[1]
script = edition / "profile/workstation.py"
spec = importlib.util.spec_from_file_location("profile", script)
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)
assert profile.endpoint("https://example.test/health") == "https://example.test/health"
assert profile.endpoint("http://[::1]:8000") == "http://[::1]:8000"
for value in ("", "http://example.test", "https://user:password@example.test",
              "file:///tmp/test", "https://example.test/?key=private",
              "https://example.test/x\n", "https://example.test:99999",
              "https://example.test#private", "http://localhost@remote.test"):
    try:
        profile.endpoint(value)
    except ValueError:
        continue
    raise AssertionError("accepted invalid test endpoint")

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    home = root / "home with spaces"
    home.mkdir()
    bin_dir = root / "mock-bin"
    bin_dir.mkdir()
    opener = bin_dir / "xdg-open"
    opener.write_text('#!/bin/sh\nprintf "%s\\n" "$1" > "$HOME/opened"\n')
    opener.chmod(0o755)
    env = {**os.environ, "HOME": str(home), "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    def cli(*args):
        return subprocess.run([sys.executable, str(script), *args], env=env,
                              capture_output=True, text=True)
    assert cli("preview").returncode == 0 and not list(home.iterdir())
    assert cli("launch").returncode != 0
    installed = cli("install")
    assert installed.returncode == 0, installed.stderr
    tool, config, apps, theme = profile.layout(home)
    assert json.loads(config.read_text()) == dict.fromkeys(profile.APPS, "")
    assert config.stat().st_mode & 0o777 == 0o600 and tool.stat().st_mode & 0o100
    assert len(list(apps.glob("stealth-rs-*.desktop"))) == 3
    assert f'Exec="{tool}" launch hermes' in (apps / "stealth-rs-hermes.desktop").read_text()
    with (theme / "colors.toml").open("rb") as f:
        palette = tomllib.load(f)
    assert palette["mode"] == "dark" and len(palette) >= 25
    assert len(list((theme / "backgrounds").glob("*.webp"))) == 2
    assert cli("launch", "hermes").returncode != 0 and not (home / "opened").exists()
    config.write_text('{"hermes":"https://example.test/hermes"}')
    assert cli("install").returncode == 1
    assert cli("launch", "hermes").returncode == 0
    assert (home / "opened").read_text().strip() == "https://example.test/hermes"
    assert json.loads(config.read_text())["hermes"] == "https://example.test/hermes"
print("PASS: read-only preview, scoped install, valid palette/assets, no-overwrite, URL filtering, and mocked launcher")
