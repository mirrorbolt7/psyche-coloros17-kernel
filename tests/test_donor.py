# SPDX-License-Identifier: GPL-2.0-only
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import donor_check


class DonorTests(unittest.TestCase):
    def test_split_string(self):
        data = b"\x00" * (1024*1024-15) + b"/proc/oplus_frame_boost/ctrl\x00oplus_hans\x00"
        self.assertEqual(donor_check.references(io.BytesIO(data)),
                         {"/proc/oplus_frame_boost/ctrl", "oplus_hans"})

    def test_donor(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            system = root / "system"
            system.mkdir()
            (system / "build.prop").write_bytes(b"ro.build.version.sdk=37\nro.serialno=private\n")
            (system / "init.rc").write_bytes(b"write /proc/oplus_sched/unknown 0\n")
            (system / "libtest.so").write_bytes(b"\x7fELF\x00/proc/shell-temp\x00")
            (system / "ignore.ko").write_bytes(b"\x7fELF\x00/proc/oplus_no\x00")
            result = donor_check.scan(root)
            self.assertEqual(result["scanned_files"], 3)
            self.assertEqual(result["properties"]["system/build.prop"], {"ro.build.version.sdk":"37"})
            refs = result["references"]
            self.assertEqual(len(refs), 2)
            self.assertEqual(refs["/proc/oplus_sched/unknown"]["review"], "unverified")
            self.assertEqual(refs["/proc/shell-temp"]["files"], ["system/libtest.so"])

    def test_empty(self):
        with TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            donor_check.scan(Path(tmp))
