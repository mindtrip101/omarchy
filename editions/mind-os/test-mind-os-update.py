#!/usr/bin/env python3
"""Run the updater in isolated homes with the pinned v0.1 installer as fixture."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
OLD = Path(sys.argv.pop(1)).resolve()
NEW = ROOT / "mind-os.py"
TOOL = ROOT / "mind-os-update.py"
HASH = hashlib.sha256(NEW.read_bytes()).hexdigest()
UP = runpy.run_path(str(TOOL))

class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.h = Path(self.tmp.name)
        self.env = dict(os.environ, HOME=str(self.h))
        self.proc(OLD, "install")
        self.cfg = self.h / ".config/mind-os/endpoints.json"
        self.cfg.write_text(json.dumps({"home-assistant": "http://test.home.arpa:8123"}))
        self.private = self.cfg.read_bytes()
        self.shell = self.h / ".config/omarchy/shell.json"
        self.shell.write_text('{"dock":{"pinned":["mine"]},"theme":"mine"}')
        self.pref = self.shell.read_bytes()
        self.html = self.h / ".config/mind-os/control-deck.html"
        self.deck = self.html.read_bytes()

    def proc(self, script, *args, ok=True):
        res = subprocess.run([sys.executable, str(script), *map(str, args)], env=self.env,
                             capture_output=True, text=True, timeout=12)
        self.assertEqual(res.returncode == 0, ok, res.stdout + res.stderr)
        return res

    def up(self, command, checksum=HASH, ok=True):
        args = [] if command == "rollback" else ["--source", NEW, "--sha256", checksum]
        return self.proc(TOOL, command, *args, ok=ok)

    def profile(self):
        return (self.h / UP["SCRIPT"]).read_bytes()

    def assert_private(self):
        self.assertEqual(self.cfg.read_bytes(), self.private)
        self.assertEqual(self.shell.read_bytes(), self.pref)
        self.assertEqual(self.html.read_bytes(), self.deck)

    def test_preview_apply_noop_rollback(self):
        before = self.profile()
        existing = {str(p) for p in self.h.rglob("*")}
        self.assertIn("0.1.0 → 0.2.0", self.up("preview").stdout)
        self.assertEqual(existing, {str(p) for p in self.h.rglob("*")})
        self.assertIn("updated 1", self.up("apply").stdout)
        self.assertEqual(self.profile(), NEW.read_bytes())
        self.assertEqual(self.proc(self.h / UP["SCRIPT"], "version").stdout.strip(), "0.2.0")
        manifest = self.h / UP["STATE"]
        stamp = manifest.stat().st_mtime_ns
        self.assertIn("no managed", self.up("apply").stdout)
        self.assertEqual(manifest.stat().st_mtime_ns, stamp)
        self.assert_private()
        self.up("rollback")
        self.assertEqual(self.profile(), before)
        self.assert_private()
        self.up("apply")

    def test_checksum_and_modified_theme(self):
        before = self.profile()
        self.assertIn("checksum", self.up("apply", "0" * 64, ok=False).stderr)
        theme = self.h / UP["THEME"]
        theme.write_bytes(theme.read_bytes() + b"\n# my edit")
        self.assertIn("Locally changed", self.up("apply", ok=False).stderr)
        self.assertEqual(self.profile(), before)
        self.assertIn(b"# my edit", theme.read_bytes())
        self.assert_private()

    def test_owner_only_install_permissions_preserved(self):
        for key, nominal in UP["MODES"].items():
            if nominal == 0o644:
                (self.h / key).chmod(0o600)
        self.up("apply")
        self.up("rollback")
        for key, nominal in UP["MODES"].items():
            self.assertEqual((self.h / key).stat().st_mode & 0o777,
                             0o600 if nominal == 0o644 else nominal)
        self.assert_private()

    def test_symlink_refused(self):
        target = self.h / UP["THEME"]
        target.unlink()
        target.symlink_to(self.cfg)
        self.assertIn("symlink", self.up("apply", ok=False).stderr)
        self.assert_private()

    def test_interrupted_update_rollback(self):
        before = self.profile()
        def interrupt(*args):
            raise OSError("simulated interruption immediately after journal")
        globals_ = UP["apply"].__globals__
        original = globals_["replace"]
        def intercept(path, *args):
            if path == self.h / UP["SCRIPT"]:
                interrupt()
            return original(path, *args)
        globals_["replace"] = intercept
        try:
            with self.assertRaises(OSError):
                UP["apply"](self.h, NEW, HASH)
        finally:
            globals_["replace"] = original
        st = self.h / UP["STATE"]
        self.assertEqual(json.loads(st.read_text())["phase"], "applying")
        self.up("apply", ok=False)
        self.up("rollback")
        self.assertEqual(self.profile(), before)
        self.assert_private()

    def test_rollback_refuses_local_changes(self):
        self.up("apply")
        f = self.h / UP["SCRIPT"]
        f.write_bytes(f.read_bytes() + b"\n# my user edit")
        self.assertIn("local edits", self.up("rollback", ok=False).stderr)
        self.assertIn(b"my user edit", f.read_bytes())
        self.assert_private()

if __name__ == "__main__":
    unittest.main()
