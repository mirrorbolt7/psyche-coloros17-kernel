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

    @staticmethod
    def _valid_config():
        names = """ARM64 ARM64_4K_PAGES PREEMPT ENERGY_MODEL UCLAMP_TASK
            UCLAMP_TASK_GROUP CPU_FREQ_GOV_SCHEDUTIL CPU_FREQ_DEFAULT_GOV_SCHEDUTIL
            HIGH_RES_TIMERS ARM_QCOM_CPUFREQ_HW QCOM_TSENS CHARGER_LN8000_PSYCHE
            PSYCHE_PD_CP_MANAGER SCSI_UFS_QCOM SCSI_UFS_CRYPTO DRM_MSM
            QCOM_SCM MHI_BUS ANDROID_BINDER_IPC ANDROID_BINDERFS PROC_FS ANDROID_VENDOR_HOOKS
            USERFAULTFD BPF_SYSCALL BPF_JIT CGROUP_BPF PSI MEMCG CGROUP_FREEZER
            DM_USER DM_DEFAULT_KEY DM_VERITY FS_VERITY FS_ENCRYPTION F2FS_FS
            F2FS_FS_COMPRESSION EROFS_FS EROFS_FS_ZIP EROFS_FS_SECURITY
            SECURITY_SELINUX SECCOMP ANDROID_USB_CONFIGFS_UEVENT MODVERSIONS
            ZRAM NET_CLS_BPF VSOCKETS IKCONFIG_PROC
            CPU_FREQ_TIMES UID_SYS_STATS IFB IP_NF_ARPTABLES IP_NF_ARPFILTER
            IP_NF_ARP_MANGLE IP_NF_SECURITY IP_NF_TARGET_NETMAP IP_NF_TARGET_REDIRECT
            NETFILTER_XT_MATCH_QUOTA2 NETFILTER_XT_MATCH_QUOTA2_LOG
            NETFILTER_XT_TARGET_TPROXY NETFILTER_XT_TARGET_TRACE
            HID_PLAYSTATION PLAYSTATION_FF ZRAM_ANDROID_IOCTL FUSE_BPF
            CGROUP_PIDS CGROUP_FAVOR_DYNMODS CFI SHADOW_CALL_STACK
            ASHMEM MEMFD_CREATE DMABUF_HEAPS LRU_GEN LRU_GEN_ENABLED""".split()
        lines = [f"CONFIG_{name}=y" for name in names]
        lines.append('CONFIG_ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder"')
        lines.append("# CONFIG_FW_CACHE is not set")
        return "\n".join(lines) + "\n"

    def test_valid_config(self):
        with contextlib.redirect_stdout(io.StringIO()):
            verify.check_config(self._valid_config())

    def test_fw_cache_rejected(self):
        cfg = self._valid_config().replace("# CONFIG_FW_CACHE is not set", "CONFIG_FW_CACHE=y")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            verify.check_config(cfg)

    def test_missing_android17_option_rejected(self):
        cfg = self._valid_config().replace("CONFIG_UID_SYS_STATS=y\n", "")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            verify.check_config(cfg)
