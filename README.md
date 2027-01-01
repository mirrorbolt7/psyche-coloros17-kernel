# Xiaomi 12X · Linux 6.18.32 for ColorOS 17

Experimental arm64 kernel for Xiaomi `psyche` (Snapdragon 870). This repository builds a new kernel, an embedded device tree and 96 matching modules from pinned public sources. It uses Linux EEVDF, utilization clamping and schedutil. The build rejects WALT scheduler code, configuration and linked symbols.

**Integration status** — Android 17 port target. No boot, hardware, thermal, battery, frame timing or CTS/VTS results yet. This is a device-specific ACK build with a custom release string. It has no GKI certification.

## Building

Open [Actions](https://github.com/mirrorbolt7/psyche-coloros17-kernel/actions/workflows/kernel.yml), choose **Run workflow** on `main`, then download the `psyche-6.18.32-cos17-*` artifact of a successful run. On Linux, use a fresh checkout in a path without spaces, install the Ubuntu 24.04 packages in [kernel.yml](.github/workflows/kernel.yml), and run `bash build.sh`. The output is under `dist/`. Use a new checkout for each build.

After extracting the artifact, run `sha256sum -c SHA256SUMS` from its directory. Keep the kernel and all modules from one build together. `kernel.config`, `kernel.release`, `System.map`, `Module.symvers`, `checks.txt` and `manifest.txt` document the build. The module list is an inventory in alphabetical order, **never a load order**.

## Driver coverage

| Area | Source and implementation | Still needs validation |
|---|---|---|
| Display and input | L3A DRM panel with 60/90/120 Hz modes, HBM/DC interfaces, ST FTS SPI, Xiaomi touch, Goodix, AW8697 | Brightness, AOD, gesture wake, FOD unlock, resume, haptic strength |
| GPU, cameras and video | KGSL, SM8250 camera stack, FastRPC, Iris and Venus | Matching firmware, graphics mapper, camera HAL, all lenses and codecs |
| Connectivity | QCA6390/ath11k, BT, SDX55M MHI, IPA, NXP NFC, IR | SIM calls and data, IMS, hotspot, SCO, NFC polling, suspend and reconnect |
| Audio and sensors | QDSP6, voice MHI, SLIMbus, WCD938x, CS35L41, ADSP/CDSP/SLPI | Firmware, speaker calibration, mic routing, proximity and sensor HAL |
| Storage and power | UFS ICE, F2FS, EROFS, dm-user, QCOM sensors, BQ27xxx, LN8000, USB-PD policy | Decryption, suspend current, temperature limits and charging negotiation |
| Android | Binder / BinderFS, BPF, cgroups, PSI, userfaultfd, SELinux, USB configfs | Android init, VINTF, service startup and app compatibility |
| OnePlus | Android 17 Hans, shell temperature interface, foreground input and timeout hints | Permissions, daemon handshake and measured effect on missed frames |

### OnePlus adaptations

* [Android 17 Hans](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8975/tree/b1a6ffbfd3a9feebc904fcbfbfd1226d2cd2b437/vendor/oplus/kernel/hans) uses Android Binder and signal hooks, the `oplus_hans` generic netlink family and network notifications. [Local changes](hans.patch) retain the admin permission check and use the sender port, handle early Binder initialization and avoid interpreting private OEM queue data. The matching privileged daemon must be present in the ROM.
* [Horae](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8975/blob/b1a6ffbfd3a9feebc904fcbfbfd1226d2cd2b437/vendor/oplus/kernel/cpu/thermal/horae_shell_temp.c) supplies the format for `/proc/shell-temp`. Userspace supplies an index and temperature. Reads return the maximum, initially zero. This is telemetry only. Xiaomi hardware thermal protection remains in place.
* [psyche_frame.c](psyche_frame.c) uses the [OnePlus 13s Android 16 LP64 ioctl header](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8750/blob/6d7ebcd4fa1799bfa2b3199ad62ab3a42db868fd/vendor/oplus/kernel/cpu/uad/ua_ioctl/frame_ioctl.h) for a subset of the frame interface. System assigns foreground and IME groups through `sys_ctrl`. Registered apps can send the frame interval, input-start and timeout hints through `ctrl`. An accepted hint requests 100 µs CPU idle exit latency for roughly one frame, rate limited to one every 48 ms. Scheduling delays can extend expiry. This can cost standby power and needs measurement. No CPU frequency or thermal limit overrides are applied.
* The full OPlus UI First, game, multi-frame, HMBird and vendor QoS implementations are absent. The [published Android 17 scheduler assistant](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8975/blob/b1a6ffbfd3a9feebc904fcbfbfd1226d2cd2b437/vendor/oplus/kernel/cpu/sched/sched_assist/sa_common.c) has empty UX handlers, while [ovnet](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8975/blob/b1a6ffbfd3a9feebc904fcbfbfd1226d2cd2b437/vendor/oplus/kernel/network/oplus_vnet/oplus_vnet.c) excludes 6.18. Test the actual ROM for unmet service dependencies. OnePlus board drivers are specific to their own hardware.

## Donor selection

The [OnePlus 13s India stable ColorOS 17 release](https://community.oneplus.com/thread/2244666337869692936) is a candidate for an Indian software port. Use a full CPH2723 package for the framework and applications. Keep the 12X hardware stack. Check native libraries against the Snapdragon 870 CPU instruction set, service dependencies against the device VINTF manifests, and frame calls against the driver subset above. The published 13s Android 16 interface provides a starting point. Compatibility with the 13s Android 17 ROM remains untested.

The [Chinese OnePlus Ace 3V](https://www.oneplus.com/cn/ace-3v/specs) is a candidate for framework and app integration. It appears on the [ColorOS 17 upgrade plan](https://www.coloros.com/upgrade/) and offers the same discrete 60/90/120 Hz settings as this board. Preserve [Xiaomi 12X](https://www.mi.com/global/product/xiaomi-12x/specs/) display geometry, cutout, fingerprint position, hardware services, firmware and board-specific drivers. The donor uses a different SoC and 2772 × 1240 display. Adapt overlays to 2400 × 1080. The [Ace 3V Android 16 header](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm7675/blob/136f9a176b460180a38b2b5b4ee5678b3d7fa6a3/vendor/oplus/kernel/cpu/uad/ua_ioctl/frame_ioctl.h) agrees on the two ioctl numbers, payload layout and stage values used here. Confirm these against actual Android 17 userspace before relying on them.

Run `python donor_check.py /path/to/extracted-partitions > donor-report.json` on an extracted full ROM with directories such as `system/`, `product/`, `my_product/` and `system_ext/`. Keep the report private. This offline tool inventories build properties and literal vendor interface names in ELF, raw DEX and selected configuration files. It skips module directories, symlinks, compressed apps and images. Verify the SDK and build identity manually. Review each unverified reference against its caller, the expected driver, access policy and possible fallbacks. Strings alone cannot prove a runtime dependency or detect paths built dynamically. A successful scan only means the files were read. No Ace 3V Android 17 ROM has been validated.

## Verified build

[Run 4](https://github.com/mirrorbolt7/psyche-coloros17-kernel/actions/runs/53138873404) compiled commit `6bd9ad61bd834577b431483ea3fc124cbad4ea7d` with Clang 18.1.3. The 39,219,208-byte ARM64 Image contains the board DTB. All 96 modules report release `6.18.32-psyche-cos17`. The archive passed independent verification of all 108 entries in SHA256SUMS and aligns with Android 17 `b/android-6.12` (258/260 base, 5/6 conditional; only 6.18-removed/renamed symbols differ) plus `ZRAM_ANDROID_IOCTL`, `FUSE_BPF`, `CGROUP_PIDS` and `CGROUP_FAVOR_DYNMODS` with `FW_CACHE` disabled. The artifact expires on January 15, 2027, and new builds use a different build number.

* ZIP SHA-256 `0e70ad41315bac47bda8a3b763366ef66818a04d9a072b955df2256fb0494eae`
* DTB SHA-256 `25b7a404fca06a2033754dda7393d3b47116594e06ec45ad766796450ca61fb7`

Compiler warnings remain in the board drivers. In particular, [camera HFI](https://github.com/hanliu660-gif/android_kernel_xiaomi_psyche/blob/e871ffd08c10921f5950f89bd72f9730d179f2eb/psyche/external/ext-camera/drivers/cam_icp/hfi.c#L273-L440) allocates variable-length packets with a declared one-word trailing array. Clang flags indexing beyond that declared bound. The reviewed allocations include the extra payload, but the code still needs runtime validation. Test camera and touch initialization, capture, resume and long sessions on hardware.

## ROM integration and testing

**Do not flash the ZIP, raw Image, Image.gz, DTB or individual modules.** No bootloader or partition writes are performed by this project. A matching 6.18 vendor environment is required before a boot test. Kernel-only substitution into a ROM built around legacy modules can prevent boot.

1. Keep a recoverable backup of the current ROM and its boot partitions. Verify that the device and bootloader match `psyche`. Check the firmware-provided Kona DT, boot header, ramdisks, partition sizes and verified boot requirements.
2. Integrate the release-matched modules using the ROM's module paths, dependency ordering, firmware and init rules. Check matching graphics, camera, audio, modem and fingerprint HALs, DSP images, vendor services and SELinux permissions. The board code embeds the processed DTB and imports memory and chosen properties from the bootloader. The standalone DTB is for inspection.
3. Use a temporary boot test only with a compatible vendor environment and packaged test image. After a successful boot run `python device_check.py` from this repository with Python 3.10+ and an authorized ADB connection. The script only reads a small set of checks and reports unavailable endpoints. It never uses root, changes settings or reboots the phone.
4. Compare the same app scrolling, launcher transitions, video and an input-heavy app at the same refresh rate, brightness and temperature. Use Perfetto FrameTimeline for missed deadlines and p95/p99 frame times. Compare three runs per condition and check the `accepted` counter in `/proc/oplus_frame_boost/psyche_stats`. Zero means no measured acceptance. Check for additional heat and idle drain before enabling in a daily ROM.

Run `python -m unittest discover -s tests -v` for local checks. The simulated ADB tests do not test physical hardware.

## Provenance

The [Mi 12X board source](https://github.com/hanliu660-gif/android_kernel_xiaomi_psyche/tree/e871ffd08c10921f5950f89bd72f9730d179f2eb) identifies [Android Common Kernel b1e96f99](https://android.googlesource.com/kernel/common/+/b1e96f99cc54fce82ed2e4f3ddc909e5e25fa5a3) as its base. The build compiles that device adaptation with LLVM 18. See [build.sh](build.sh) for exact revisions and [modules.list](modules.list) for the module inventory. No kernels, boot images or binaries from a workstation are inputs. Upstream files retain their original licenses. New kernel code and build scripts are GPL-2.0-only.
