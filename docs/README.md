# Lenovo TB3-710F — Linux Port Project Documentation

> **Project codename:** `tab3linux`
> **Target device:** Lenovo Tab 3 7 Essential (model **TB3-710F**)
> **Status:** Phase 1 (build environment) ✅ complete — rootless podman Ubuntu 14.04
> container with gcc 4.8.4 (`tab3build`). Phase 2 (baseline kernel build) ✅ complete — zImage 3.10.54 built & verified.
> **Project status:** ⏸️ **Paused at M1** (2026-12-15) — frozen for publication.
> **Last updated:** 2026-12-15 (publication freeze)

This folder is the single source of truth for the project. It records **what we
know**, **how we know it**, **what we got wrong and fixed**, and **what we plan to
do next**. Every claim here is either *verified from the device's own files* or
clearly marked as an *assumption* / *open question*.

---

## How to read these docs

| # | Document | What it answers |
|---|----------|-----------------|
| — | `README.md` (this file) | Navigation, quick facts, where to start |
| 00 | `00-project-charter.md` | *Why* are we doing this? Goals, scope, constraints |
| 01 | `01-hardware-profile.md` | *What hardware* is inside the tablet? (verified facts) |
| 02 | `02-findings-and-analysis.md` | *What did we discover* about the ROM, kernel, drivers, source? |
| 03 | `03-assumptions-and-corrections.md` | *What did we get wrong*, and how did we fix it? |
| 04 | `04-tooling-inventory.md` | *What tools* did we build, and how do we use them? |
| 05 | `05-project-plan.md` | *What's the plan?* Phases, roadmap, task tracking |
| 06 | `06-decision-log.md` | *Why did we choose* this approach over others? |
| 07 | `07-glossary.md` | Plain-English definitions of every technical term used |
| 08 | `08-worklog.md` | Chronological record of everything done, session by session |
| 09 | `09-installed-software.md` | What software is installed where, and how to remove it |
| 10 | `10-reproduction-guide.md` | Zero → built kernel: exact commands, provenance, troubleshooting, publication handoff |

**Start here if you are new:** read `README.md` → `00-project-charter.md` →
`02-findings-and-analysis.md` → `05-project-plan.md`.

---

## One-paragraph summary (the whole project in brief)

We want to run **ARM Linux** on a cheap 2016 Lenovo tablet (TB3-710F) so we can
install normal Linux software packages and, ideally, update the kernel ourselves.
The original idea was to "side-load kernel modules extracted from the stock Android
image." Deep analysis of the stock ROM proved that idea **cannot work as stated**:
the tablet's kernel was compiled with **module support entirely disabled**, and all
hardware drivers are **built into the kernel** rather than existing as separate
loadable `.ko` files. However, we located and fully extracted **Lenovo's official
GPL kernel source** for this exact board, which opens the *real* path: **rebuild the
kernel from source** (enabling modules, patching drivers, etc.) and flash it. That is
the current direction.

---

## Quick reference — verified facts

| Item | Value | Where we confirmed it |
|------|-------|-----------------------|
| Device model | Lenovo TB3-710F (Tab 3 7 Essential) | `build.prop` |
| SoC / board platform | MediaTek **MT8127** | `build.prop`, kernel config |
| CPU | ARM **Cortex-A7**, 32-bit only (`armeabi-v7a`) | `build.prop` (`abilist64` empty) |
| Stock Android | **5.0.1** (Lollipop), SDK 21 | `build.prop` |
| Stock firmware build | `TB3-710F_S000028_170316_ROW` (2017-03-16) | `build.prop` |
| **Kernel version** | **Linux 3.10.54**, SMP PREEMPT, gcc 4.8 | decompressed `boot.kernel` |
| Kernel module support | **DISABLED** (`# CONFIG_MODULES is not set`) | vendor `.config` + defconfig |
| GPU | ARM **Mali-400/450** ("Utgard") | `libMali.so` strings |
| WiFi/BT/GPS | MediaTek **CONSYS_8127** combo (SoC-integrated) | kernel `.config` |
| FM radio | MediaTek **MT6627** | kernel `.config` |
| Display | **hx8282** 600×1024 LVDS | kernel `.config` |
| System filesystem | ext4 (4K blocks, 256-byte inodes, extents) | `probe_ext4.py` |
| Kernel source | **Located & extracted** (Lenovo GPL release, Jan 2016) | `extracted/src/tree/` |

---

## Repository layout

```
lenovo_tab/
├── docs/                  ← THIS documentation set
├── scripts/               ← conversion scripts (sparse2raw, bootimg_split)
├── tools/                 ← analysis & inspection tools (ext4read, probes, verify)
├── Stock_ROM/             ← original stock firmware images (input)
├── extracted/             ← all working artifacts (outputs)
│   ├── raw/               ← converted raw disk images (system.raw.img)
│   ├── boot/              ← split kernel + ramdisk, decompressed kernel
│   ├── src/               ← extracted Lenovo kernel/Android source tree
│   ├── system/            ← (empty placeholder)
│   └── inv/               ← filesystem inventory listings
└── scrcpy-win64-v5.0.1/   ← screen-mirroring tool (for device interaction)
```

---

## Important caveats

1. **This is a 2016 budget tablet.** Mainline (upstream) Linux has essentially **no
   support** for the MT8127 SoC, its Mali-Utgard GPU, or its WiFi combo chip. Any
   "native Linux" effort is exploratory and will lack GPU acceleration and wireless
   unless drivers are written from scratch. See `02-findings` §"Mainline feasibility".
2. **The stock kernel cannot load modules.** Do not plan around "extracting `.ko`
   files" — they do not exist. See `03-assumptions` §A1.
3. **Building requires Linux — now satisfied.** The host is native Arch Linux; the
   era-pinned toolchain (gcc 4.8.4) lives in a rootless podman Ubuntu 14.04 container
   (`tab3build`). Host gcc 16 cannot build a 3.10 kernel. See D10 and
   `09-installed-software.md`.
4. Paths in older doc sections refer to the pre-migration Windows layout; the
   project now lives at `/home/rhn/programming/projects/lenovo_tab/` on the Linux
   host. Historical sections are kept as-is.