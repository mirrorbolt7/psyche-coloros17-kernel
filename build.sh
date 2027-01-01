#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
cd "$(dirname "$0")"
base=$PWD
mkdir -p logs
mkdir dist
exec > >(tee logs/build.log) 2>&1
rev=1b1c47e020c6f5ba4528e1dd60e0cc910d7db133
git init -q linux
git -C linux fetch --depth=1 https://github.com/Stefan-Atanasov/kernel_xiaomi_pipa_cos17.git "$rev"
git -C linux checkout -q --detach FETCH_HEAD
test "$(git -C linux rev-parse HEAD)" = "$rev"
git -C linux apply --check "$base/display.patch"
git -C linux apply "$base/display.patch"
mkdir clang
curl -fLSs --retry 4 https://android.googlesource.com/platform/prebuilts/clang/host/linux-x86/+archive/refs/heads/main/clang-r547379.tar.gz -o clang.tar.gz
tar xzf clang.tar.gz -C clang
export PATH="$base/clang/bin:$PATH"
{
  echo "kernel $rev"
  echo "builder $(git rev-parse HEAD)"
  sha256sum clang.tar.gz clang/bin/clang psyche.config display.patch
  clang --version
  ld.lld --version
} | tee dist/manifest.txt
cd linux
export ARCH=arm64 LLVM=1 LLVM_IAS=1 CROSS_COMPILE=aarch64-linux-gnu- CROSS_COMPILE_COMPAT=arm-linux-gnueabi-
export KBUILD_BUILD_USER=psyche KBUILD_BUILD_HOST=cos17 KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP="$(git show -s --format=%cD HEAD)"
unset LOCALVERSION
args=(O=out ARCH=arm64 LLVM=1 LLVM_IAS=1 CC=clang LD=ld.lld AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump STRIP=llvm-strip LOCALVERSION=)
mkdir out
c=arch/arm64/configs/vendor
scripts/kconfig/merge_config.sh -m -O out "$c/kona-perf_defconfig" "$c/xiaomi/sm8250-common.config" "$c/xiaomi/psyche.config" "$base/psyche.config" > "$base/logs/merge.log"
make "${args[@]}" olddefconfig
cp out/.config "$base/logs/kernel.config"
python3 "$base/audit.py" out/.config "$base/psyche.config" | tee "$base/logs/audit.txt"
make "${args[@]}" -j"$(nproc)" Image Image.gz dtbs modules
boot=out/arch/arm64/boot
trees=$boot/dts/vendor/qcom
for file in "$boot"/Image{,.gz} "$trees"/{kona,kona-v2,kona-v2.1}.dtb "$trees/psyche-sm8250-overlay.dtbo"; do
  test -s "$file"
  cp "$file" "$base/dist/"
done
gzip -dc "$boot/Image.gz" | cmp - "$boot/Image"
cp out/.config "$base/dist/kernel.config"
cp out/{Module.symvers,System.map} "$base/dist/"
cp "$base/logs/audit.txt" "$base/dist/"
make "${args[@]}" INSTALL_MOD_PATH="$base/modules" INSTALL_MOD_STRIP=1 modules_install
find "$base/modules" -type l -delete
tar -C "$base/modules" -czf "$base/dist/modules.tar.gz" .
cat out/include/config/kernel.release | tee -a "$base/dist/manifest.txt"
cd "$base/dist"
sha256sum * > SHA256SUMS
sha256sum -c SHA256SUMS
