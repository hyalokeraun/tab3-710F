#!/usr/bin/env bash
# make_release_assets.sh — stage the v0.1.0-m1 GitHub Release assets into
# release-staging/ (gitignored; fully regenerable — docs/10-reproduction-guide.md §8).
# Usage: scripts/make_release_assets.sh
set -euo pipefail

PROJ_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJ_DIR"
KREL="extracted/src/tree/Andy-lite-wifi-OSC/kernel-3.10"
STOCK="Stock_ROM/TB3_710F_S000028_170316_ROW_DCC_SVC"
OUT="release-staging"

for f in "$KREL/arch/arm/boot/zImage" "$KREL/vmlinux" "$STOCK/boot.img" "$STOCK/recovery.img"; do
    [[ -e "$f" ]] || { echo "ERROR: missing input artifact: $f" >&2; exit 1; }
done
mkdir -p "$OUT"

echo "== staging built-kernel artifacts =="
cp -v "$KREL/arch/arm/boot/zImage" "$KREL/vmlinux" "$OUT/"

echo "== staging stock boot-image splits (reference for T3.x repack) =="
cp -v extracted/boot/boot.kernel extracted/boot/boot.kernel.decomp \
      extracted/boot/boot.ramdisk.cpio extracted/boot/recovery.kernel \
      extracted/boot/recovery.ramdisk.cpio "$OUT/"

echo "== staging stock boot/recovery images (flash references) =="
cp -v "$STOCK/boot.img"     "$OUT/stock-boot.img"
cp -v "$STOCK/recovery.img" "$OUT/stock-recovery.img"

echo "== building m1-build-metadata.tar.gz =="
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cp "$KREL/.config"                        "$TMP/config.m1-baseline"
cp "$KREL/Module.symvers"                 "$TMP/"
cp "$KREL/include/generated/utsrelease.h" "$TMP/"
# NOTE: 'grep -m1' closes the pipe early -> 'strings' dies with SIGPIPE (141), which
# would trip 'set -o pipefail'. Toggle pipefail off for this one pipeline and verify.
set +o pipefail
strings "$KREL/vmlinux" | grep -m1 "Linux version" > "$TMP/version-string.txt"
set -o pipefail
[[ -s "$TMP/version-string.txt" ]] || { echo "ERROR: version string not found in vmlinux" >&2; exit 1; }
cp "$STOCK/MT8127_Android_scatter.txt"    "$TMP/"
cp docs/build-logs/*.log                  "$TMP/"    # primary evidence: F14 / OOM / success
tar czf "$OUT/m1-build-metadata.tar.gz" -C "$TMP" .

echo "== checksums + release notes =="
( cd "$OUT" && sha256sum zImage vmlinux boot.kernel boot.kernel.decomp \
    boot.ramdisk.cpio recovery.kernel recovery.ramdisk.cpio \
    stock-boot.img stock-recovery.img m1-build-metadata.tar.gz > SHA256SUMS.txt )

cat > "$OUT/RELEASE-NOTES-v0.1.0-m1.md" <<'NOTES'
# M1 — Baseline kernel build (frozen 2026-12-15)

Stock vendor kernel **Linux 3.10.54** for the Lenovo TB3-710F (MT8127), rebuilt
unmodified from Lenovo's GPL source with an era-correct toolchain.

    Linux version 3.10.54 (gcc version 4.8.4 (Ubuntu/Linaro 4.8.4-2ubuntu1~14.04.1)) #1 SMP PREEMPT

- Built in a pinned Ubuntu 14.04 (trusty) podman container, gcc 4.8.4 cross-toolchain
- `make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- MTK_PROJECT=hq8127_tb_b2b_l -j2`
- `.config` = vendor defconfig (SHA-256 `4eb07d62...`), verified identical
- Full runbook: `docs/10-reproduction-guide.md`; toolchain image:
  `localhost/tab3build:trusty-gcc48-m1` (push to ghcr.io per guide §8)

## Assets
| File | What |
|------|------|
| `zImage` | **The built kernel** (3.8 MB, ARM zImage, XZ-compressed) |
| `vmlinux` | Built kernel ELF with symbols (114 MB, for debugging/GDB) |
| `boot.kernel`, `boot.kernel.decomp` | Stock kernel as shipped / XZ-decompressed (diff reference) |
| `boot.ramdisk.cpio`, `recovery.*` | Stock ramdisks + recovery kernel (repack references, T3.x) |
| `stock-boot.img`, `stock-recovery.img` | Original firmware images (Lenovo copyright; kept for reference/recovery) |
| `m1-build-metadata.tar.gz` | `.config`, `Module.symvers`, `utsrelease.h`, version string, MT8127 scatter file, all four build logs (F14 failure → OOM → success evidence) |
| `SHA256SUMS.txt` | Integrity checksums for all assets |

Note: kernel builds embed a timestamp — a fresh rebuild will not match these bytes.
NOTES

echo "== staged =="
ls -la "$OUT"
du -sh "$OUT"
echo "DONE. Upload per docs/10-reproduction-guide.md §8."