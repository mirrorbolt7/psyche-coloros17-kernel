# SPDX-License-Identifier: GPL-2.0-only
import contextlib
import io
import unittest
from unittest.mock import patch
from pathlib import Path
import subprocess
import device_check
import verify


class BuilderTests(unittest.TestCase):
    def test_inventory(self):
        names = Path("modules.list").read_text().splitlines()
        self.assertEqual(len(set(names)), 96)
        self.assertEqual(names, sorted(names))
        self.assertTrue(all(x.endswith(".ko") and "/" not in x for x in names))
        normalized = {n[:-3].replace("-", "_") for n in names}
        self.assertTrue(set(device_check.KEY_MODULES) <= normalized)

    def test_read_only(self):
        def fake(cmd, **kwargs):
            self.assertEqual(cmd[:2], ["adb", "shell"])
            self.assertIn(cmd[2], {"uname", "getprop", "ls", "cat", "getenforce"})
            value = {"/proc/device-tree/compatible": "xiaomi,psyche\0qcom,sm8250\0",
                     "-r": device_check.KREL, "sys.boot_completed": "1",
                     "ro.build.version.sdk": "37", "getenforce": "Enforcing",
                     "/proc/modules": "\n".join(device_check.KEY_MODULES)}.get(cmd[-1], "ok")
            return subprocess.CompletedProcess(cmd, 0, stdout=value)

        with patch("subprocess.run", side_effect=fake), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(device_check.inspect(["adb"]), 0)

    def test_other_device(self):
        with patch("subprocess.run", return_value=subprocess.CompletedProcess(
                [], 0, stdout="xiaomi,alioth\0qcom,sm8250")) as run:
            with self.assertRaises(SystemExit):
                device_check.inspect(["adb"])
            self.assertEqual(run.call_count, 1)

    def test_no_config(self):
        with self.assertRaises(SystemExit):
            verify.check_config("")
