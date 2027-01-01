#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs
mkdir dist
exec > >(tee logs/build.log) 2>&1
export LC_ALL=C PATH="/usr/lib/llvm-18/bin:$PATH"
export KBUILD_BUILD_USER=psyche KBUILD_BUILD_HOST=cos17
board=e871ffd08c10921f5950f89bd72f9730d179f2eb
oneplus=6d7ebcd4fa1799bfa2b3199ad62ab3a42db868fd
git init -q linux
git -C linux fetch --depth 1 https://github.com/hanliu660-gif/android_kernel_xiaomi_psyche.git "$board"
git -C linux checkout -q --detach FETCH_HEAD
test "$(git -C linux rev-parse HEAD)" = "$board"
test "$(make -s -C linux kernelversion)" = 6.18.32
export KBUILD_BUILD_TIMESTAMP="$(git -C linux show -s --format=%cD HEAD)"
cmp modules.list linux/psyche/modules.list
grep -q pick_eevdf linux/kernel/sched/fair.c
if git -C linux grep -iE 'CONFIG_[A-Z0-9_]*WALT|walt_sched|sched_walt' -- kernel/sched; then
  echo 'Unexpected WALT code' >&2
  exit 1
fi
header=linux/drivers/android/psyche_frame_ioctl.h
curl -fsSL --retry 4 "https://raw.githubusercontent.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8750/$oneplus/vendor/oplus/kernel/cpu/uad/ua_ioctl/frame_ioctl.h" -o "$header"
echo "cc44f6af8fe0af77e8aa3f3e3fed322819f647c0d852db30c8b01f3b9b138e11  $header" | sha256sum -c -
git -C linux apply --check "$PWD/horae.patch"
git -C linux apply "$PWD/horae.patch"
cp psyche_frame.c linux/drivers/android/
printf '\nobj-y += psyche_frame.o\n' >> linux/drivers/android/Makefile
sed -i 's/^CONFIG_LOCALVERSION=.*/CONFIG_LOCALVERSION="-psyche-cos17"/' linux/psyche/defconfig
{
  echo "board=$board"
  echo "oneplus=$oneplus"
  echo "builder=$(git rev-parse HEAD)"
  clang --version
  dtc --version
  sha256sum "$header" psyche_frame.c horae.patch modules.list
} | tee dist/manifest.txt
bash linux/build-psyche.sh
cp -r linux/out/{Image,modules,sm8250-xiaomi-psyche-6.18.dtb} dist/
cp linux/out/kernel/.config dist/kernel.config
cp linux/out/kernel/{System.map,Module.symvers,modules.builtin,modules.builtin.modinfo} dist/
cp linux/out/kernel/include/config/kernel.release dist/
cp modules.list dist/
gzip -n -c dist/Image > dist/Image.gz
python3 verify.py dist | tee dist/checks.txt
cd dist
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum --quiet -c SHA256SUMS
