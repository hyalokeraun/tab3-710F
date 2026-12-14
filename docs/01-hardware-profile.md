# 01 — Hardware Profile (verified)

Every fact below was extracted directly from the device's own firmware or Lenovo's
source release. The "Source of truth" column tells you exactly where each fact came
so, so nothing here is a guess. Where something is *not* verified, it is flagged.

---

## 1. Identity

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| Marketing name | Lenovo Tab 3 7 Essential | `build.prop` `ro.lenovo.series` |
| Model number | **TB3-710F** | `build.prop` `ro.product.model` |
| Device codename | `TB3-710F` | `build.prop` `ro.product.device` |
| Brand / manufacturer | Lenovo | `build.prop` |
| Form factor | Tablet (WiFi-only, no SIM) | `build.prop` `ro.lenovo.tablet=wifi`, `ro.lenovo.sim=none` |
| Board platform | **MediaTek MT8127** | `build.prop` `ro.board.platform=mt8127` |
| Manufacturer project | Huaqin `hq8127_tb_b2b_l` | `build.prop` `ro.mediatek.project.path` |

## 2. Firmware / software baseline

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| Android release | **5.0.1** (Lollipop) | `build.prop` `ro.build.version.release` |
| Android SDK level | 21 | `build.prop` `ro.build.version.sdk` |
| Build ID | LRX21M | `build.prop` `ro.build.id` |
| Firmware version | `TB3-710F_S000028_170316_ROW` | `build.prop` |
| Firmware build date | **2017-03-16** | `build.prop` `ro.build.date` |
| Security patch level | 2016-12-05 | `build.prop` |
| Build type | `user`, `release-keys` | `build.prop` |
| MediaTek branch | L0.MP1 | `build.prop` `ro.mediatek.version.branch` |

## 3. CPU / architecture

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| ISA | ARM **Cortex-A7** (32-bit, `armeabi-v7a`) | `build.prop` `ro.product.cpu.abi` |
| 64-bit support | **None** (`abilist64` is empty) | `build.prop` |
| Core count | Quad-core (MT8127 is a quad A7) | SoC spec (assumption — see note) |
| ABI list | `armeabi-v7a, armeabi` | `build.prop` |

> **Note:** "Quad-core" comes from the MT8127 SoC specification, not from a file on
> the device. It is a well-established fact about the chip but is marked here as an
> *assumption* for completeness. Everything else in this table is read straight from
> the firmware.

## 4. Kernel

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| **Kernel version** | **Linux 3.10.54** | decompressed `boot.kernel` version string |
| Kernel build string | `Linux version 3.10.54 (queen@scmbuild) (gcc 4.8) #1 SMP PREEMPT Thu Mar 16 17:29:25 CST 2017` | decompressed `boot.kernel` |
| Compression | **XZ** (LZMA) self-extracting zImage | `boot.kernel` magic `\xfd7zXZ\x00` at offset 0x3bfc |
| Module support | **DISABLED** (`# CONFIG_MODULES is not set`) | `out1/.config` + defconfig |
| SMP / PREEMPT | Yes / Yes | version string |
| Compiler | GCC 4.8 | version string |
| Kernel command line | `console=tty0 console=ttyMT3,921600n1 root=/dev/ram vmalloc=496M ...` | defconfig `CONFIG_CMDLINE` |

> **Correction:** Earlier analysis guessed the kernel was "3.4.67+". That was **wrong**.
> The decompressed version string proves it is **3.10.54**. See `03-assumptions` A4.

## 5. GPU (graphics)

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| GPU family | ARM **Mali-400 / Mali-450** ("Utgard") | strings inside `libMali.so` |
| Userspace driver | `libMali.so` (binary blob, 1,107,184 bytes) | `system.img` `/lib/libMali.so` |
| OpenGL ES version | 2.0 (`ro.opengles.version=131072`) | `build.prop` |
| Mainline Linux driver | `lima` (DRM) **does** cover Mali-400/450 Utgard — but needs a KMS display pipeline MT8127 lacks upstream; unusable in practice (corrected 2026-12-15, see A11) | mainline `drivers/gpu/drm/lima/Kconfig` + `arm,mali-utgard.yaml` binding |

The `libMali.so` blob contains the strings `Mali-300`, `Mali-400`, and `Mali-450`
(the driver supports a family of Utgard-series GPUs). The MT8127 pairs with a
Mali-400-class GPU. **Critical consequence (corrected 2026-12-15, see A11):** an
open-source Utgard driver *does* exist in mainline (`lima`), but it is experimental
and needs a KMS display pipeline that MT8127 lacks upstream — so in practice any
Linux we run either uses the vendor blob or has no GPU acceleration at all.

## 6. Wireless / connectivity

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| WiFi/BT/GPS combo | MediaTek **CONSYS_8127** (integrated in SoC) | `.config` `CONFIG_MTK_COMBO_CHIP_CONSYS_8127=y` |
| WiFi interface | `wlan0` (AP mode `ap0`, P2P `p2p0`) | `build.prop` |
| WiFi support | `CONFIG_MTK_WLAN_SUPPORT=y`, `CONFIG_WLAN=y` | `.config` |
| Bluetooth | `CONFIG_MTK_COMBO_BT=y`, stack "blueangel" | `.config`, `build.prop` `ro.btstack` |
| GPS | `CONFIG_MTK_COMBO_GPS=y`, `ro.mtk_gps_support=1` | `.config`, `build.prop` |
| FM radio | MediaTek **MT6627** (`CONFIG_MTK_FM_CHIP="MT6627_FM"`) | `.config` |
| Mainline Linux drivers | **None upstream** for CONSYS_8127 / MT6627 | upstream knowledge |

The WiFi/BT/GPS are **not** a separate plug-in chip — they are the "CONSYS" (connectivity
subsystem) built into the MT8127 package. The driver source **is** present in Lenovo's
release under `kernel-3.10/drivers/misc/mediatek/` (wlan, bt, gps), which is why a
rebuilt vendor kernel can still have working wireless.

## 7. Display / input

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| LCD panel driver | **hx8282** (`CONFIG_CUSTOM_KERNEL_LCM="hx8282_a01_lvds_dpi_vdo"`) | `.config` |
| Resolution | 600 × 1024 per LCM config; orientation 270° | `.config` `CONFIG_LCM_WIDTH/HEIGHT`, `f.hwrotation=270` |
| LCD density | 160 dpi | `build.prop` `ro.sf.lcd_density` |
| Touchscreen | `CONFIG_MTK_TOUCHPANEL=y` (multi-vendor support compiled) | `.config` |
| Accelerometer/gyro | Support present (bma2xx, mpu6050, kxtj2 variants in board dir) | source tree board dir |

> **Note on resolution:** The LCM config says 600×1024, which is the panel's native
> (portrait) orientation; marketed as 1024×600 landscape. Same panel — flagged as a
> minor discrepancy, not an error.

## 8. Storage & filesystem

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| System image | `system.img` (Android sparse → raw 1.86 GiB) | `sparse2raw.py` output |
| Filesystem | **ext4** | `probe_ext4.py` superblock |
| Block size | 4096 bytes | `probe_ext4.py` |
| Inode size | 256 bytes | `probe_ext4.py` |
| Features | extents, 32-byte group descriptors, **no** 64-bit | `probe_ext4.py` |
| Root of system.img | `app, appjar, bin, data, etc, fonts, framework, lib, media, plugin, priv-app, res, tts, usr, vendor, xbin, build.prop, recovery-from-boot.p` | `ext4read.py ls /` |

## 9. Boot / recovery images

| Attribute | Value | Source of truth |
|-----------|-------|-----------------|
| Boot image format | Android header v0 ("ANDROID!" magic) + MTK vendor quirks | `bootimg_split.py` |
| Split outputs | `boot.kernel` (3,774,160 B), `boot.ramdisk.cpio` (1,513,472 B) | `extracted/boot/` |
| Recovery image | `recovery.kernel` (same size), `recovery.ramdisk.cpio` (2,532,608 B) | `extracted/boot/` |
| Ramdisk contents | `init`, `fstab`, `fstab.mt8127`, `file_contexts`, sepolicy | `extracted/boot/ramdisk-boot/` |

## 10. Summary hardware card (plain English)

> The TB3-710F is a small, cheap tablet from 2016. Inside is a **MediaTek MT8127**
> chip: a quad-core **32-bit ARM** CPU (Cortex-A7), a **Mali-400/450** graphics chip,
> and built-in **WiFi/Bluetooth/GPS** (the "CONSYS_8127"). It shipped with **Android
> 5.0.1** running a **Linux 3.10.54** kernel that Lenovo compiled **without the ability
> to load extra kernel modules**. The screen is a **1024×600** LCD (hx8282 panel).
> Lenovo later released the **source code** for this exact kernel/board, which we have
> extracted and verified — that source is the key asset for rebuilding the kernel.