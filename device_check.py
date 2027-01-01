# SPDX-License-Identifier: GPL-2.0-only
"""Read-only, after boot. No root, settings changes, raw logs or device writes."""
import argparse
from pathlib import Path
import subprocess
import sys

KREL = "6.18.32-psyche-cos17"
KEY_MODULES = """msm_kgsl camera fts_touch_spi gf_spi aw8697_haptic ath11k_pci
    hci_uart nxpnfc_i2c snd_soc_sm8250 snd_q6voice fastrpc ipa mhi_pci_generic
    venus_core psyche_panel_link""".split()

def inspect(adb):
    def shell(*args):
        p = subprocess.run([*adb, "shell", *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=15)
        return p.stdout.strip() if p.returncode == 0 else None

    model = shell("cat", "/proc/device-tree/compatible")
    if not model or "xiaomi,psyche" not in model.split("\0"):
        raise SystemExit("Cannot confirm xiaomi,psyche. Stopped.")
    release = shell("uname", "-r")
    if release != KREL:
        raise SystemExit(f"Expected {KREL}, found {release!r}. Stopped.")
    print("Matching board and kernel release.")
    issues = []
    for key, want in (("sys.boot_completed", "1"), ("ro.build.version.sdk", "37")):
        got = shell("getprop", key)
        print(key, got)
        if got != want:
            issues.append(key)
    mode = shell("getenforce")
    print("SELinux", mode)
    if mode != "Enforcing":
        issues.append("SELinux")
    for path in ("/dev/kgsl-3d0", "/sys/touchpanel/oplus_gesture_mode",
                 "/proc/shell-temp", "/proc/oplus_frame_boost/ctrl",
                 "/proc/oplus_frame_boost/sys_ctrl", "/sys/class/power_supply/battery"):
        if not shell("ls", "-d", path):
            issues.append(path)
    for path in ("/proc/oplus_frame_boost/psyche_stats", "/proc/shell-temp",
                 "/sys/devices/system/cpu/cpufreq/policy0/scaling_governor"):
        print(path, shell("cat", path) or "unreadable")
    lines = shell("cat", "/proc/modules")
    if lines:
        loaded = {line.split()[0].replace("-", "_") for line in lines.splitlines() if line}
        expected = {p.removesuffix(".ko").replace("-", "_") for p in
                    Path(__file__).with_name("modules.list").read_text().splitlines()}
        print(f"Board modules visible: {len(expected & loaded)}/{len(expected)}")
        print("Not currently loaded (some are optional):", " ".join(sorted(expected - loaded)))
        issues.extend(k for k in KEY_MODULES if k not in loaded)
    else:
        issues.append("cannot read /proc/modules")
    if issues:
        print("Review missing, inaccessible or unexpected results:", ", ".join(issues))
    print("These checks cannot establish hardware functionality or frame pacing.")
    return int(bool(issues))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", help="ADB serial when multiple devices are connected")
    args = parser.parse_args()
    try:
        sys.exit(inspect(["adb"] + (["-s", args.serial] if args.serial else [])))
    except (OSError, subprocess.TimeoutExpired) as e:
        sys.exit(str(e))
