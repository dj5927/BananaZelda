"""Regression of the two-panel handoff and the existing Duo direct route."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]

@unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "POSIX launcher")
class PortHandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.port = self.root/"ports"
        self.port.mkdir()
        self.launcher = self.port/"BananaZeldaNative.sh"
        shutil.copyfile(ROOT/"BananaZeldaNative.sh", self.launcher)
        game = self.port/"bananazelda-native"
        for f in ("cores/bananazelda_native_libretro.so","smz3/zelda.py",
                  "smz3/native_prepare.py","native-wide/headless_extract.py"):
            p = game/f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.touch()
        self.bin = self.root/"bin"
        self.bin.mkdir()
        stub = self.bin/"python3"
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ZELDA_DATA/python-called"\nexit 0\n')
        stub.chmod(0o755)
        self.data = self.root/"data"
        self.logdir = self.root/"logs"
        self.env = os.environ.copy()
        self.env.pop("BANANA_DRM_LEASE_FD", None)
        self.env.update(ZELDA_DATA=str(self.data), ZELDA_LOG_DIR=str(self.logdir),
                        PATH=str(self.bin)+":"+self.env["PATH"])
    def run_port(self, lease=None, *args):
        env = self.env.copy()
        if lease is not None:
            env["BANANA_DRM_LEASE_FD"] = str(lease)
        start = time.monotonic()
        r = subprocess.run(["sh", str(self.launcher), *args],env=env,
                           capture_output=True,timeout=5)
        return r, time.monotonic()-start
    def test_rgds_first_attempt_refuses_before_converter_then_retry(self):
        r, seconds = self.run_port(12)
        self.assertEqual(r.returncode, 1)
        self.assertLess(seconds, 2)
        self.assertFalse((self.data/"python-called").exists())
        self.assertIn("top-only lease inherited",(self.logdir/"BananaZeldaNative.log").read_text())
        # Matches BananaOS 0.8.0.56's short failure retry: no inherited lease.
        r, _ = self.run_port()
        self.assertEqual(r.returncode, 0)
        self.assertIn("smz3.native_prepare",(self.data/"python-called").read_text())
        self.assertIn("top-only lease inherited",(self.data/"companion.log.old").read_text())
        self.assertIn("direct dual-panel mode", (self.logdir/"BananaZeldaNative.log").read_text())
    def test_duo_direct_route_and_prepare_only(self):
        self.env.update(BANANA_TOP="DSI-1",BANANA_BOTTOM="DP-1",BANANA_TOP_ROTATION="270")
        r, _ = self.run_port()
        self.assertEqual(r.returncode, 0)
        self.assertIn("rotation=270",(self.logdir/"BananaZeldaNative.log").read_text())
        r, _ = self.run_port(12, "--prepare-only")
        self.assertEqual(r.returncode, 0)
        self.assertIn("--prepare-only",(self.data/"python-called").read_text())

if __name__ == "__main__":
    unittest.main()
