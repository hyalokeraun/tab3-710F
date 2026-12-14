# 00 — Project Charter

**Project:** tab3linux — Running ARM Linux on a Lenovo TB3-710F
**Document owner:** (you) / assisted by Cline
**Version:** 1.0 · 2026-12-14

---

## 1. Mission

Turn a discarded/cheap 2016 Lenovo Tab 3 7 Essential (TB3-710F) into a machine that
runs **ARM Linux** with **standard package support** (so we can `apt install` normal
Linux software), and give ourselves the ability to **build and update the kernel**
ourself rather than being stuck with Lenovo's 2017 firmware.

## 2. Why this matters (motivation)

- The tablet is e-waste if left idle: it has a usable quad-core ARM CPU, WiFi, and a
  screen, but runs an abandoned Android 5.0.1 with no security updates since 2017.
- Learning value: reverse-engineering a stock ROM, reading ext4 by hand, splitting
  boot images, and cross-compiling a kernel are all transferable embedded/Linux skills.
- Goal of *ownership*: we want software **we** control, not whatever Lenovo shipped.

## 3. Original goal (as first stated) vs. revised goal

### 3.1 Original goal — "side-load extracted kernel modules"

> *"Run arm Linux with the official package support so that I can update the kernels
> as well, and side load the extracted kernel modules from the pre-existing Android
> image."*

This assumed the stock Android image contained **loadable kernel modules** (`.ko`
files) that could be copied onto a fresh Linux system. **Analysis proved this
assumption false** (see `03-assumptions-and-corrections.md`, item A1):

- The stock kernel was built with `# CONFIG_MODULES is not set` — it physically
  **cannot load any module**, even if one existed.
- There are **no `.ko` files anywhere** in `system.img` or either ramdisk.
- All drivers (WiFi, BT, GPS, GPU, video codec) are **compiled into the kernel
  binary** (`=y`), not built as separate loadable pieces (`=m`).

### 3.2 Revised goal — "rebuild the kernel from Lenovo's GPL source"

After locating Lenovo's official source release (see `02-findings` §"Source tree"),
the goal was restated in an achievable form:

> **Rebuild the device kernel from Lenovo's released GPL source**, enabling whatever
> we need (module support, specific drivers, patches), then flash and run it — while
> using a Linux userland (chroot/proot or a repurposed root filesystem) that provides
> standard `apt` package support.

## 4. Scope

### 4.1 In scope

- Extracting and analyzing the stock ROM (boot, recovery, system).
- Verifying hardware identity and driver availability from source.
- Building a custom kernel for the MT8127 / `hq8127_tb_b2b_l` board.
- Preparing a Linux userland on the device (chroot, proot, or netboot).
- Documenting every finding, assumption, and correction.

### 4.2 Out of scope (for now)

- Writing brand-new mainline drivers for unsupported hardware (WiFi/GPU) — only
  considered if the exploratory "native mainline" path is chosen (see `05-project-plan`
  Phase 5, marked *stretch/low-feasibility*).
- Unlocking the bootloader / rooting the device ( prerequisite for flashing — tracked
  as an open question in `05-project-plan`, not yet resolved).
- Full AOSP Android rebuild (the source tree includes it, but it is not the goal).

## 5. Constraints & realities

| Constraint | Impact |
|-----------|--------|
| 32-bit ARM only (Cortex-A7, `armeabi-v7a`) | Must use 32-bit (armhf) toolchains & rootfs |
| No mainline MT8127 support | Native upstream Linux will lack GPU/WiFi; vendor kernel is the practical base |
| Mali-Utgard GPU has no upstream driver | No mainline GPU acceleration; rely on vendor blob |
| MTK build system is Linux-only | Windows cannot build; need WSL2 or a Linux host |
| Bootloader unlock status unknown | Flashing a custom kernel may be blocked until/unless unlocked |
| Device is ~2016 hardware, 1 GB RAM class | Limited headroom; keep userland lightweight |

## 6. Success criteria

The project is "successful" when, at minimum:

1. [ ] We can produce a **bootable custom `boot.img`** for the TB3-710F from source.
2. [ ] The custom kernel **boots on the actual device** with WiFi working.
3. [ ] A **Linux userland** is present with working `apt`/package installation.
4. [ ] Kernel **module support is enabled** (`CONFIG_MODULES=y`) so drivers *can* be
      loaded as modules (fulfilling the spirit of the original goal).
5. [ ] All findings, tools, and steps are **reproducible** from the docs + scripts here.

## 7. Risks

| Risk | Likelihood | Mitigation |
|------|-----------|------------|
| Bootloader cannot be unlocked | Medium | Fall back to chroot/proot userland on stock Android (no flashing) |
| Custom kernel fails to boot (bricks) | Medium | Always keep stock `boot.img`; use recovery/fastboot flash, not raw write |
| Toolchain/version mismatch breaks build | High | Match gcc 4.8 era toolchain; build in a pinned WSL2 image |
| No WiFi driver in rebuilt kernel | Low | Source tree contains CONSYS_8127 driver; verify config |
| Time/effort exceeds payoff | Medium | Phase the plan; stop at any phase that delivers usable value |

## 8. References

- Stock firmware: `D:\vibe_coding\lenovo_tab\Stock_ROM\TB3_710F_S000028_170316_ROW_DCC_SVC\`
- Lenovo GPL source archive: `D:\vibe_coding\lenovo_tab\lenovo_tab3_7_essential_201601.tar.bz2`
- Extracted source tree: `D:\vibe_coding\lenovo_tab\extracted\src\tree\Andy-lite-wifi-OSC\`