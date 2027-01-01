# SPDX-License-Identifier: GPL-2.0-only
from pathlib import Path
import gzip
import re
import subprocess
import sys

def require(ok, label):
    if not ok:
        raise SystemExit("FAILED: " + label)
    print("PASS", label)

def check_config(config):
    active = dict(line.split("=", 1) for line in config.splitlines()
                  if line.startswith("CONFIG_"))
    for name in """ARM64 ARM64_4K_PAGES PREEMPT ENERGY_MODEL UCLAMP_TASK
        UCLAMP_TASK_GROUP CPU_FREQ_GOV_SCHEDUTIL CPU_FREQ_DEFAULT_GOV_SCHEDUTIL
        HIGH_RES_TIMERS ARM_QCOM_CPUFREQ_HW QCOM_TSENS CHARGER_LN8000_PSYCHE
        PSYCHE_PD_CP_MANAGER SCSI_UFS_QCOM SCSI_UFS_CRYPTO DRM_MSM
        QCOM_SCM MHI_BUS ANDROID_BINDER_IPC ANDROID_BINDERFS PROC_FS ANDROID_VENDOR_HOOKS
        USERFAULTFD BPF_SYSCALL BPF_JIT CGROUP_BPF PSI MEMCG CGROUP_FREEZER
        DM_USER DM_DEFAULT_KEY DM_VERITY FS_VERITY FS_ENCRYPTION F2FS_FS
        F2FS_FS_COMPRESSION EROFS_FS EROFS_FS_ZIP EROFS_FS_SECURITY
        SECURITY_SELINUX SECCOMP ANDROID_USB_CONFIGFS_UEVENT MODVERSIONS
        ZRAM NET_CLS_BPF VSOCKETS IKCONFIG_PROC""".split():
        require(active.get("CONFIG_" + name) == "y", name)
    require(not any(re.search(r"(?:^|_)WALT(?:_|$)", k) and v in ("m", "y")
                    for k, v in active.items()), "WALT disabled")
    require(active.get("CONFIG_ANDROID_BINDER_DEVICES") == '"binder,hwbinder,vndbinder"',
            "Binder device names")

def run(*args):
    return subprocess.check_output(args, text=True).strip()

def main(root):
    check_config((root/"kernel.config").read_text())
    release = (root/"kernel.release").read_text().strip()
    require(release == "6.18.32-psyche-cos17", release)
    image = (root/"Image").read_bytes()
    require(image[56:60] == b"ARMd" and release.encode() in image, "ARM64 release")
    require(gzip.decompress((root/"Image.gz").read_bytes()) == image, "gzip round trip")
    dtb = root/"sm8250-xiaomi-psyche-6.18.dtb"
    require("xiaomi,psyche" in run("fdtget", "-ts", dtb, "/", "compatible").split(),
            "psyche device tree")
    require(dtb.read_bytes() in image, "embedded board DTB")
    require(all(x in image for x in (b"oplus_frame_boost", b"psyche_stats", b"shell-temp")),
            "Frame and Horae endpoints linked")
    symbols = (root/"System.map").read_text()
    require(b"oplus_hans" in image and "hans_core_init" in symbols, "Hans linked")
    require(not re.search(r"\b(?:sched_walt|walt_|waltgov)", symbols, re.I), "no WALT symbols")
    expected = (root/"modules.list").read_text().splitlines()
    modules = sorted((root/"modules").glob("*.ko"))
    require(len(expected) == 96 and sorted(expected) == [m.name for m in modules],
            "96 board modules")
    for mod in modules:
        require(run("modinfo", "-F", "vermagic", mod).split()[0] == release, mod.name)
    print("Hardware and Android userspace testing remains required.")

if __name__ == "__main__":
    main(Path(sys.argv[1]))
