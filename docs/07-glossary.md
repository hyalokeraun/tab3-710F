# 07 — Glossary (plain English)

Every technical term used across these docs, explained simply. Aimed at a reader who
is competent with computers but new to Android internals / kernel work.

---

## Firmware & images

- **ROM / firmware:** The software a device ships with — the "factory install." For
  Android it's a set of disk *images* (like `.iso` files for a PC).
- **Disk image (`.img`):** A single file that contains an entire filesystem/partition,
  byte-for-byte, as if it were a physical disk. You can "mount" or open it like a drive.
- **Sparse image:** A space-saving Android version of a disk image. Instead of storing
  every byte (including big empty/zero regions), it stores "chunks" and skips the empty
  parts. Must be converted to a **raw** image before reading. *(Our `sparse2raw.py`.)*
- **Raw image:** The full, unpacked disk image — every byte present. This is what
  filesystem tools can read.
- **`system.img`:** The image containing Android's core OS files (apps, libraries,
  framework). The "C:\Windows" equivalent of the tablet.
- **`boot.img`:** The image containing the **kernel** + **ramdisk** — what boots the
  device. Replacing this is how you run a custom kernel.
- **`recovery.img`:** A small separate Linux system used for updates/factory reset.

## Kernel & modules

- **Kernel:** The core of the operating system that talks to hardware (CPU, WiFi, GPU,
  screen). Everything else runs on top of it.
- **Kernel module / `.ko` file:** A piece of kernel code that can be **loaded and
  unloaded while the system runs** (like a plugin). "Kernel Object" file, extension
  `.ko`.
- **Built-in (`=y`) vs module (`=m`):** In the kernel config, `=y` means the driver is
  **compiled into** the kernel (always present, can't be removed); `=m` means it's a
  separate loadable `.ko`. **This device is all `=y`** — that's why there are no `.ko`
  files (F5).
- **`CONFIG_MODULES`:** The kernel build flag that enables/disables the *ability to load
  modules at all*. This device: **not set** → the kernel literally cannot load `.ko`
  files, even if they existed.
- **`insmod` / `modprobe`:** Linux commands to insert (`insmod`) or smartly load with
  dependencies (`modprobe`) a kernel module. Useless here because modules are disabled.
- **zImage:** A compressed, self-extracting Linux kernel for ARM. It contains a small
  decompressor stub + the compressed kernel. *(Ours is XZ-compressed — F6/A10.)*
- **XZ / LZMA:** A high-ratio compression format (like a stronger `.zip`). The kernel
  is stored compressed this way to fit in the boot image.
- **defconfig / `.config`:** The kernel's "build settings" — a big list of on/off
  switches (`CONFIG_*`). `defconfig` is the default; `.config` is the actual one used.
- **SMP / PREEMPT:** Kernel features — SMP = uses multiple CPU cores; PREEMPT = better
  responsiveness for real-time tasks. Both enabled here.

## Boot process & flashing

- **Ramdisk:** A tiny root filesystem loaded into RAM at boot (the "initramfs"). It
  starts the system before the real filesystem is available. Stored compressed (gzip)
  inside `boot.img` as a **cpio** archive.
- **cpio:** A simple archive format (like `.tar`) used for the ramdisk.
- **Bootloader:** The first code that runs when you power on; it decides what kernel to
  load. **Unlocking** it is usually required to flash custom software. *(Open question
  Q1 — unknown for this device.)*
- **Fastboot:** A protocol/command for flashing images to a device from a computer
  (e.g., `fastboot flash boot boot.img`). Safer than raw disk writes.
- **Flashing:** Writing an image to a device partition. **Bricking** = breaking the
  device so it won't boot (often from a bad flash). Hence the "keep stock images" rule.
- **Root (rooting):** Gaining administrator (superuser) access on Android. Needed for a
  real **chroot** Linux but *not* for **proot**. *(Open question Q3.)*

## Filesystems (ext4)

- **ext4:** The standard Linux filesystem. `system.img` uses it (F2).
- **Superblock:** The ext4 "metadata header" describing the whole filesystem (block
  size, inode size, feature flags). Read first to understand the layout.
- **Block:** The smallest unit of disk storage (here **4096 bytes**). Files are stored
  as blocks.
- **Inode:** A data structure storing one file's metadata (size, permissions, where its
  blocks are) — but *not* its name. Here inodes are **256 bytes**. Inode 2 is always the
  root directory `/`.
- **Extent:** How ext4 stores "this file's data lives in blocks 100–200." More efficient
  than old-style block pointers. This image uses extent trees (F2, A3).
- **Directory entry:** A record mapping a *name* → *inode number*, stored inside
  directory data. Getting its byte layout wrong garbles filenames (A5).
- **Group descriptor:** ext4 splits the disk into "block groups," each described by a
  32-byte record.

## Hardware & SoC terms

- **SoC (System on a Chip):** A whole computer on one chip — CPU, GPU, WiFi, etc. Here:
  **MediaTek MT8127**.
- **ARM / Cortex-A7:** The CPU *architecture* (not Intel/AMD x86). Cortex-A7 is a
  small, efficient ARM core. **32-bit** here (`armeabi-v7a`), so only 32-bit software runs.
- **armhf:** "ARM hard-float" — the 32-bit ARM Linux software convention (Debian calls
  its 32-bit ARM port `armhf`).
- **GPU / Mali-400/450 ("Utgard"):** The graphics chip. ARM's Mali "Utgard" generation
  (F7). **No mainline Linux driver exists** for it.
- **CONSYS_8127:** MediaTek's integrated **WiFi + Bluetooth + GPS** subsystem built into
  the MT8127 (F8). Not a separate chip.
- **LVDS:** A standard way to connect a display panel to a board. The screen (hx8282) uses it.
- **LCM (Liquid Crystal Module):** Fancy term for the LCD display panel + its driver.
- **Device tree (DT):** A data description of the hardware so the kernel knows what's
  connected. Mainline Linux needs one per board; **none exists for MT8127** (F11).

## Linux userland & distributions

- **Userland:** Everything *except* the kernel — apps, libraries, shell, package
  manager. "Running Linux" mostly means running a Linux userland on a kernel.
- **Distribution (distro):** A packaged Linux system (Debian, Ubuntu) with a package
  manager. We want **Debian armhf** (32-bit ARM).
- **`apt`:** Debian/Ubuntu's package manager (`apt install <package>`). The "official
  package support" the goal refers to.
- **chroot:** Running Linux with a *real* alternate root filesystem, sharing the host
  kernel. Needs **root**. Fast, near-native.
- **proot:** A user-space emulation of chroot — works **without root** (uses
  `Termux`). Slower (traces system calls) but accessible on a stock device.
- **Termux:** A terminal/Linux-emulator app for Android; the usual host for proot
  distributions.
- **rootfs (root filesystem):** The top-level `/` of a Linux system (bin, lib, etc.).
  "Installing Linux" = putting a rootfs on the device and booting into it.

## Mainline vs vendor

- **Mainline Linux:** The official upstream kernel from kernel.org (what most distros
  use). "Mainline support" for a device = it's officially supported there. **MT8127 is
  not** (F11).
- **Vendor kernel:** A kernel a *manufacturer* (MediaTek/Lenovo) modifies for their
  hardware, often based on an older mainline version (here 3.10.54) with their own
  drivers. Has working hardware support but isn't upstream.
- **GPL source:** Linux kernel code must be released under the GPL license, so
  manufacturers must provide source for their kernel changes. **This is how we obtained
  Lenovo's kernel source** — a legal requirement, not a favor. *(F10.)*

## Build & tooling terms

- **Cross-toolchain / cross-compiler:** A compiler that runs on one machine (x86 Windows/
  Linux) but produces code for another (ARM). We need an **ARM cross-compiler** (gcc
  4.8-era) to build the kernel. The source tree only ships a bare-metal one
  (`arm-none-eabi`), which is *not* enough (F10/T1.3).
- **WSL2 (Windows Subsystem for Linux):** Runs a real Linux kernel inside Windows. The
  practical way to get a Linux build environment on this Windows machine (Q2/T1.1).
- **Build system:** The scripts/Makefiles that compile source into binaries. MediaTek's
  is **Linux-only**, a key reason we can't build on Windows directly.
- **`make ... defconfig`:** The command to generate a kernel `.config` from a
  `defconfig`. First step of any kernel build.
- **Magic number / magic bytes:** A specific byte pattern that identifies a format
  (e.g., ext4 superblock `0xEF53`, XZ `\xfd7zXZ\x00`, "ANDROID!" in boot images). Used
  to find structures inside binary files. *(Caution: A10 — a magic string can be a
  decoy inside code.)*
- **Hexdump:** Printing a file's bytes in hexadecimal, to inspect its raw structure.
- **SHA-1 / SHA-256:** Cryptographic "fingerprints" of file content. Used to verify a
  rescued file matches the original, or that two configs are identical (F10).
- **Long path / MAX_PATH:** Windows historically limits file paths to 260 characters.
  The `\\?\` prefix bypasses this. Deep Android source trees exceed it (A8); 7-Zip and
  our `verify_src.py` handle it.
- **Case collision:** Two files whose names differ only by case (`xt_DSCP.h` vs
  `xt_dscp.h`). Linux allows both; Windows (case-insensitive) cannot, so one gets
  skipped (A8). Recovered by `rescue_case_variants.py`.

## Project-specific shorthand

- **Route A:** Rebuild the vendor kernel from source and flash it (deep control).
- **Route B:** Run a Linux userland (proot/chroot) on top of stock Android (fast, safe).
- **F# / A# / D# / T# / Q# / M# / G#:** Finding / Assumption-correction / Decision /
  Task / Open-question / Milestone / Decision-gate identifiers used across the docs.