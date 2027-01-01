# SPDX-License-Identifier: GPL-2.0-only
"""Gate on the resolved arm64 config, including selects from board drivers."""
from pathlib import Path
import sys

groups = {
    "Board": """MACH_XIAOMI_PSYCHE QPNP_SMB5_PSYCHE CHARGER_LN8000_PSYCHE
        PD_POLICY_MANAGER_PSYCHE FUEL_GAUGE_BQ27Z561_PSYCHE TECHPACK_CAMERA_XIAOMI_PSYCHE
        SCSI_UFS_QCOM SCSI_UFS_CRYPTO QCOM_KGSL TOUCHSCREEN_XIAOMI_TOUCHFEATURE
        SND_SOC QCA_CLD_WLAN BT BT_LE MSM_BT_POWER BT_SLIM_QCA6390 RMNET RMNET_IPA3
        THERMAL CPU_THERMAL USB_CONFIGFS_F_FS USB_CONFIGFS_F_MTP""",
    "Android": """ANDROID_BINDER_IPC ANDROID_BINDERFS CGROUP_FREEZER MEMCG PSI
        SCHED_WALT BPF BPF_JIT BPF_SYSCALL BPF_LSM CGROUP_BPF NET_CLS_BPF SECCOMP
        DM_DEFAULT_KEY DM_VERITY FS_ENCRYPTION FS_VERITY F2FS_FS F2FS_FS_COMPRESSION
        EXT4_FS INCREMENTAL_FS SECURITY_SELINUX IKCONFIG_PROC TRACING PSTORE""",
}

def audit(config, fragment):
    checks = {"CONFIG_" + k: "y" for keys in groups.values() for k in keys.split()}
    checks.update(dict(line.split("=", 1) for line in fragment.splitlines()
                       if line.startswith("CONFIG_")))
    for line in fragment.splitlines():
        if line.startswith("# CONFIG_") and line.endswith(" is not set"):
            checks[line.split()[1]] = "n"
    checks["CONFIG_MACH_XIAOMI_PIPA"] = "n"
    checks["CONFIG_ANDROID_BINDER_DEVICES"] = '"binder,hwbinder,vndbinder"'
    actual = dict(line.split("=", 1) for line in config.splitlines()
                  if line.startswith("CONFIG_"))
    failed = []
    for key, want in sorted(checks.items()):
        got = actual.get(key, "n")
        print(f"{key}={got} (expected {want})")
        if got != want:
            failed.append(key)
    return failed

if __name__ == "__main__":
    failed = audit(*(Path(p).read_text() for p in sys.argv[1:]))
    if failed:
        sys.exit("Configuration drift: " + ", ".join(failed))
