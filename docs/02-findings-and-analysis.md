# 02 — Findings & Analysis

This document records **everything we discovered**, how we discovered it, and what
it means. It is the technical core of the project. Findings are numbered **F1, F2, …**
so other documents can reference them precisely.

Each finding states: **What we found → How we verified it → Why it matters.**

---

## F0. Methodology & tooling philosophy

**What:** We built a suite of small, dependency-free Python tools to inspect the
firmware *without* relying on Linux-only utilities (which are awkward on Windows) or
trusting opaque binaries. Everything is pure Python 3 and re-runnable.

**How:** Scripts live in `scripts/` (transformations) and `tools/` (inspection).
Outputs are written to `extracted/`. We deliberately chose to *verify empirically*
rather than assume — e.g., every ext4 offset was checked against a known inode rather
than taken from the spec on faith.

**Why it matters:** Reproducibility. Anyone (including future-us) can re-run these
tools and get the same answers. See `04-tooling-inventory.md`.

---

## F1. The stock ROM is an Android sparse-image bundle

**What:** The firmware ships `system.img` (and boot/recovery) in **Android sparse
image** format — a compressed container that expands to a raw disk image.

**How:** `scripts/sparse2raw.py` decoded the sparse format (chunk types RAW `0xCAC1`,
DONT_CARE `0xCAC2`, and a ZERO_NOPAYLOAD `0xCAC3` variant observed at block 32770) and
produced `extracted/raw/system.raw.img` = **1.86 GiB** (1,992,294,400 bytes).

**Why it matters:** You cannot read a sparse image as a filesystem directly. Converting
to raw is the prerequisite for every later step (ext4 browsing, file extraction).

---

## F2. `system.img` is ext4 with a specific geometry

**What:** The raw system image is **ext4**: 4096-byte blocks, **256-byte inodes**,
extent-based storage, 32-byte group descriptors, and **no** 64-bit feature.

**How:** `tools/probe_ext4.py` read the superblock; `tools/probe_inode.py` hexdumped
inode 2 (the root directory inode) and compared the extent-header layout against the
spec. Offsets were confirmed empirically against real inode bytes.

**Why it matters:** Knowing the exact geometry let us write a correct ext4 reader
(`tools/ext4read.py`) from scratch. The 256-byte inode size and "no 64bit" flag are
easy to get wrong and would break naive parsers.

---

## F3. The root filesystem layout (20 top-level entries)

**What:** `/` of `system.img` contains: `app, appjar, bin, data, etc, fonts, framework,
lib, media, plugin, priv-app, res, tts, usr, vendor, xbin, build.prop,
recovery-from-boot.p`.

**How:** `tools/ext4read.py ls` on the raw image. Full recursive listing saved to
`extracted/inv/walk_full.txt` (4.7 MB) and `extracted/inv/ls_root.txt`.

**Why it matters:** This is a standard Android system layout. `/lib` (~400 entries)
holds the userspace shared libraries; `/lib/modules` — which a normal Linux would use
for kernel modules — **does not exist** (see F5).

---

## F4. The boot/recovery images split cleanly into kernel + ramdisk

**What:** Both `boot.img` and `recovery.img` use Android boot-image header v0
("ANDROID!" magic) with MediaTek vendor quirks. Each splits into a kernel and a
gzip-compressed cpio ramdisk.

**How:** `scripts/bootimg_split.py` locates the ramdisk by finding a gzip stream that
*actually decompresses to cpio magic* (`070701/070702/070707`) — robust against random
`1f 8b` bytes inside the kernel — then carves the kernel using the header's
`kernel_size`. Outputs: `extracted/boot/boot.kernel` (3,774,160 B),
`boot.ramdisk.cpio`, plus recovery equivalents. Ramdisks unpacked to
`extracted/boot/ramdisk-boot/` (contains `init`, `fstab`, `fstab.mt8127`,
`file_contexts`, sepolicy).

**Why it matters:** Separating kernel from ramdisk is required before we can analyze
the kernel (F6) or later rebuild and repack a boot image.

---

## F5. There are NO kernel modules — and the kernel can't load any (KEY FINDING)

**What:** This is the single most important finding. The stock system has **zero
loadable kernel modules**, and the kernel was **compiled without module support**.

**How (three independent confirmations):**
1. **No `.ko` files anywhere.** `tools/ext4read.py extract-tree --filter '*.ko'` over
   the whole `system.img` and both ramdisks found none. `/lib/modules` does not exist.
2. **`insmod` lines are inert.** The only `insmod` references in init scripts are
   either commented out or point to files that don't exist (`vcodec_kernel_driver.ko`,
   `mtk_wmt_detect.ko`) — they fail silently and harmlessly.
3. **The kernel config disables modules.** Lenovo's own build config
   (`kernel-3.10/out1/.config`, byte-identical to the defconfig) contains
   `# CONFIG_MODULES is not set`. A kernel built this way has **no module loader at
   all** — `insmod`/`modprobe` would fail even with a valid `.ko`.

**Why it matters:** The original project goal ("side-load extracted kernel modules")
is **impossible as stated**. There is nothing to extract, and nowhere to load it. This
finding redirected the whole project toward *rebuilding the kernel from source* (F10).
Drivers are built into the kernel (`=y`), which is *why* WiFi/BT/GPS/GPU all work
without any modules — see F7, F8.

---

## F6. The kernel is Linux 3.10.54, XZ-compressed (corrects an earlier guess)

**What:** The boot kernel is **Linux 3.10.54**, SMP, PREEMPT, built with **GCC 4.8**,
timestamped **Thu Mar 16 17:29:25 CST 2017**. The kernel binary is an **XZ/LZMA**
self-extracting zImage.

**How:** The raw `boot.kernel` begins with an ARM branch instruction, then contains an
XZ stream. We located the XZ magic `\xfd7zXZ\x00` at offset **0x3bfc** (an earlier
decoy magic at 0x3b14 is a string constant inside the decompressor stub, not the real
stream), decompressed 12,212,988 bytes to `extracted/boot/boot.kernel.decomp`, and
read the embedded version string.

**Why it matters:** Gives the exact kernel version we must match when rebuilding.
Also corrected an earlier wrong assumption of "3.4.67+" (see `03-assumptions` A4).
The build timestamp (2017-03-16) matches the firmware build date exactly, confirming
this kernel belongs to this firmware.

---

## F7. GPU is Mali-400/450 ("Utgard"); mainline support exists (lima) but is unusable here

**What:** The graphics hardware is an ARM **Mali-400/450** (Utgard family). The
userspace driver is the binary blob `libMali.so`.

**How:** Extracted `/lib/libMali.so` (1,107,184 B) via `ext4read.py` and scanned its
strings — found `Mali-300`, `Mali-400`, `Mali-450`. No `mst_`/`utgard`/`midgard`/
`bifrost` symbols (those belong to newer kernel-side drivers).

**Why it matters (corrected 2026-12-15 — see A11):** Mainline Linux *does* have an
Utgard driver: **`lima`** (mainline Kconfig: "LIMA (DRM support for ARM Mali 400/450
GPU)"; binding `arm,mali-utgard.yaml`). The original claim "lima does not cover
Utgard" was **wrong**. The practical conclusion is unchanged, but the reason is:
lima is experimental on Utgard **and** requires a DRM/KMS display pipeline — MT8127
has no upstream display/board support at all (F11), so a mainline kernel cannot boot
this tablet regardless. The vendor kernel (Mali blob + kernel-side driver) remains
the only path with working graphics.

---

## F8. WiFi/BT/GPS are the SoC-integrated CONSYS_8127; FM is MT6627

**What:** Wireless is not a separate chip. WiFi, Bluetooth, and GPS are the
**MediaTek CONSYS_8127** connectivity subsystem integrated into the MT8127 package.
FM radio is a separate **MT6627** chip.

**How:** Read from the kernel `.config`:
`CONFIG_MTK_COMBO_CHIP_CONSYS_8127=y`, `CONFIG_MTK_COMBO_BT=y`,
`CONFIG_MTK_COMBO_GPS=y`, `CONFIG_MTK_COMBO_WIFI=y`, `CONFIG_MTK_FM_CHIP="MT6627_FM"`.
The MT6620/6628/6630 combo options are *not* set.

**Why it matters:** The **driver source for all of this is present** in Lenovo's GPL
release (`kernel-3.10/drivers/misc/mediatek/` for wlan/bt/gps, plus the board dir).
So a rebuilt *vendor* kernel keeps working wireless — unlike a mainline kernel, which
has no CONSYS_8127 driver. This is central to the "rebuild the vendor kernel" strategy.

---

## F9. Display is an hx8282 1024×600 LVDS panel

**What:** The LCD is driven by an **hx8282** panel over LVDS, configured as
`hx8282_a01_lvds_dpi_vdo`, 600×1024 native (rotated 270°), 160 dpi.

**How:** `.config` `CONFIG_CUSTOM_KERNEL_LCM`, `CONFIG_LCM_WIDTH/HEIGHT`,
`CONFIG_MTK_LCM_PHYSICAL_ROTATION="270"`; `build.prop` `ro.sf.lcd_density=160`,
`f.hwrotation=270`.

**Why it matters:** Confirms the display driver is also built into the vendor kernel
and present in source — another reason the vendor-kernel path "just works" for display,
while a mainline path would need an hx8282 driver written from scratch.

---

## F10. Lenovo's official GPL source for this exact board is available & extracted

**What:** We obtained and fully extracted Lenovo's GPL source release
(`lenovo_tab3_7_essential_201601.tar.bz2`, 264 MB → 1.23 GB tar → **85,403 entries**).
It is a MediaTek "Andy" Android release containing a full **kernel-3.10** tree plus
Android framework/vendor source.

**How:** Unpacked with 7-Zip (handles long paths and most case collisions). Verified
it matches the device:
- `arch/arm/configs/hq8127_tb_b2b_l_defconfig` ↔ `build.prop`
  `ro.mediatek.project.path=device/huaqin/hq8127_tb_b2b_l` — **exact match**.
- Tree kernel is **3.10.54** ("TOSSUG Baby Fish") — **matches** the firmware kernel (F6).
- `kernel-3.10/out1/.config` is **byte-identical (SHA-256)** to the defconfig, and both
  contain `# CONFIG_MODULES is not set`.
- Board directory `arch/arm/mach-mt8127/hq8127_tb_b2b_l/` contains all hardware
  sub-drivers: accdet, accelerometer, alsps, camera, lcm, leds, touchpanel, sound,
  power, rtc, vibrator, etc.

**Extraction completeness:** `tools/verify_src.py` confirmed **85,353 / 85,403** entries
on disk (99.94%). The 50 "missing" were: 1 genuinely-reserved Windows name
(`nouveau/.../aux.c`, an irrelevant NVIDIA driver), 47 **case-collision** variants
recovered by `tools/rescue_case_variants.py` into `extracted/src/case_variants/`, and a
handful of symlinks (valgrind/ndk tests) irrelevant to kernel work. Full audit in
`extracted/src_verify.txt` and `extracted/case_variants_log.txt`.

**Why it matters:** This is the project's key asset. It lets us **rebuild the exact
kernel** the tablet runs, from source, and modify it (enable `CONFIG_MODULES`, patch
drivers, etc.). See `05-project-plan.md` for how we'll use it.

---

## F11. Mainline (upstream) Linux feasibility: poor

**What:** Booting a *mainline* Linux kernel (the kind Debian/Ubuntu/postmarketOS use,
where `apt` can update the kernel) is **not viable** on this hardware.

**How (converging evidence):**
- No upstream **device tree** exists for MT8127 — mainline can't boot the board without
  someone writing board support (DT, pinmux, clocks) from scratch.
- **No usable mainline GPU path**: `lima` covers Mali-400/450 (corrected F7/A11) but
  needs a KMS display pipeline, and MT8127 has no upstream display/board support →
  no graphics.
- **No mainline CONSYS_8127 WiFi/BT driver** (F8) → no wireless.
- The device is **32-bit ARM only**, which many modern mainline efforts deprioritize.
- **Re-verified 2026-12-15:** current mainline has **no `mediatek,mt8127*` device-tree
  binding** (`Documentation/devicetree/bindings/arm/mediatek/` contains only
  audsys/mmsys/mt7622/mt7986 files). Phase 6 remains abandoned.

**Why it matters:** It rules out the "official package support + kernel updates via
apt" dream *in its purest form*. The realistic path is a **vendor-kernel rebuild**
(works, but kernel updates are manual/source-based) or a **chroot/proot Linux userland
on top of stock Android** (full `apt`, but shares the Android kernel). Tracked as
Phase options in `05-project-plan.md`.

---

## F12. Environment friction: PowerShell mangles output; Python must write files

**What:** The Windows PowerShell environment causes two recurring problems:
`>` redirection produces UTF-16/garbled text, and paths containing `+` (like
`/lib/modules/3.4.67+`) or certain commands return empty output.

**How / workaround:** We adopted the pattern of having **Python write output files
directly** (e.g., `tools/list_modules.py` writes `extracted/modules_listing.txt`)
instead of relying on shell redirection. Long-path issues were handled by 7-Zip's
`\\?\` support and by Python's `os.walk` with a `\\?\` prefix (`tools/verify_src.py`).

**Why it matters:** This is an *environment* constraint, not a device one, but it
shaped how every tool is written. Future tools should follow the same "Python writes
the file" convention. See `03-assumptions` A6/A7.

---

## F13. The Lenovo tar archive is internally inconsistent at 25 paths (Linux re-extraction)

**What:** `lenovo_tab3_7_essential_201601.tar` merges **two tree states**: Sep-2015
real files/dirs *and* Dec-2015 symlink members at the **same paths**. The 25 symlink
members are broken (self-loops like `wpa_supplicant/src -> ../src`, circular refs like
`dt-bindings -> ../../../../../include/dt-bindings` whose target files are hard-linked
*from* the dt-bindings dir, or nonexistent targets like `crazy_linker/minitest ->
../support/tests/minitest`). No extractor on any OS can materialize both members.

**How:** During the native Linux re-extraction (2026-12-15), GNU tar reported exactly
25 such conflicts: 19 NDK libc++ test symlinks (`insert.iter.opEQ` etc.), 4 wpa_supplicant
`src` symlinks, 1 `crazy_linker/minitest`, 1 kernel `dts/include/dt-bindings`. Archive
listing confirmed symlink members dated **2015-12-07**, real files **2015-09-12** — a
packaging merge gone wrong in Lenovo's release. Evidence: `extracted/src/archive_defect_symlinks.txt`,
`extracted/src/tar_listing.txt`, `extracted/src/reextract.log`.

**Why it matters:** The correct final state is the **Sep-2015 real-file state** — which is
what we now have. All 25 paths exist as populated directories and `verify_src.py` reports
**85,403 / 85,403 (100%)** — up from 99.94% on Windows (A8's case-variants are natively
present now). The kernel-relevant case (`dts/include/dt-bindings`) correctly keeps the real
files, which is what the DTS build needs for `<dt-bindings/...>` includes. This also
retires the `extracted/src/case_variants/` side-folder workaround (kept for history).

## F14. The lite release omits the per-project `*_mtk_cust.mak` build glue (restored)

**What:** The top-level kernel Makefile contains:
`-include $(srctree)/$(MTK_PROJECT)_mtk_cust.mak` followed by `LINUXINCLUDE += $(MTK_INC)`.
In Lenovo's full internal A1900 tree this per-project file is generated by the MTK build
system (`mediatek/build/shell.sh`); the public **lite** release omits it — and omits
`mediatek/` entirely, so `build.sh` cannot run either. Consequence: a plain kbuild fails
on `drivers/misc/huaqin/hardwareinfo`, because `include/mach/mt_gpio.h` includes
`<cust_gpio_usage.h>`, which lives in `arch/arm/mach-mt8127/hq8127_tb_b2b_l/dct/dct/inc/`
with no include path pointing there.

**How:** First baseline build attempt (2026-12-15, gcc 4.8.4 container) produced exactly
**one** fatal error across the whole tree — this one. The vendor's own
`drivers/misc/huaqin/Makefile.custom` documents the intended flags (`dct/dct/inc` + `core`)
but is dead code in this tree (the huaqin Makefile never includes it).

**The fix:** Created `kernel-3.10/hq8127_tb_b2b_l_mtk_cust.mak` adding
`-I$(srctree)/arch/arm/mach-mt8127/hq8127_tb_b2b_l/dct/dct/inc` and `.../core` to
`MTK_INC`, and pass `MTK_PROJECT=hq8127_tb_b2b_l` on the make command line. This is
**restored build glue, not a source modification** — defconfig and all vendor sources
remain untouched (baseline principle D8 intact). The standard build command is now:

```
make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- MTK_PROJECT=hq8127_tb_b2b_l -j4
```

---

## Open questions (not yet answered)

| ID | Question | Why it matters |
|----|----------|----------------|
| Q1 | Can the bootloader be unlocked / is flashing a custom `boot.img` permitted? | Gates the entire "rebuild & flash kernel" path |
| Q2 | ~~Is a Linux environment available?~~ **RESOLVED 2026-12-15:** native Arch Linux host + rootless podman Ubuntu 14.04 container (gcc 4.8.4). No WSL2 needed. | Unblocked Phases 1–2; see `09-installed-software.md` |
| Q3 | Is the device rooted, or rootable? | Determines chroot vs proot vs native boot |
| Q4 | Exact RAM size and eMMC capacity? | Affects userland choice (lightweight vs full) |
| Q5 | Does the rebuilt kernel need the Mali *blob* copied in, or is it self-contained? | Affects boot.img repack contents |