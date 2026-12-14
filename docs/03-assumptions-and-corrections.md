# 03 — Assumptions & Corrections

> **"Dump all your thinking, including what was wrong."**
> This document is deliberately honest. It records every assumption we made, why we
> believed it at the time, how we discovered it was wrong (or right), and what we did
> about it. Items are numbered **A1, A2, …**. Reading this is the fastest way to
> understand the project's pitfalls so you don't repeat them.

Assumptions fall into three buckets:
- 🔴 **Wrong — corrected:** we believed X, discovered not-X, fixed it.
- 🟡 **Wrong premise — redirected:** the idea itself was flawed; we changed course.
- 🟢 **Verified correct:** we assumed X, confirmed X empirically (kept for confidence).

---

## A1. 🔴 "We can extract kernel modules from the Android image and side-load them"

- **The assumption:** Stock Android ships hardware drivers as separate loadable
  `.ko` kernel modules living in `/lib/modules/...`, which we could copy onto a fresh
  Linux system and `insmod`.
- **Why we believed it:** This is how *desktop/server* Linux works, and it's the
  natural mental model. Many people assume Android is the same.
- **How it turned out:** **False, on three levels.**
  1. There are **no `.ko` files** anywhere in `system.img` or either ramdisk.
  2. There is **no `/lib/modules` directory** at all.
  3. The kernel was built with `# CONFIG_MODULES is not set` — it has **no module
     loader**, so it could not load a `.ko` even if one existed.
  Drivers (WiFi, BT, GPS, GPU, video) are all **compiled into the kernel binary**
  (`=y`), not built as modules (`=m`).
- **What we did instead:** Redirected the project to **rebuild the kernel from Lenovo's
  GPL source** and enable `CONFIG_MODULES=y` ourselves (see `00-charter` §3.2, F5, F10).
- **Lesson:** Never assume a platform's driver model matches another's. *Verify* by
  looking for the artifacts (`.ko` files) and the build config before planning around them.

---

## A2. 🔴 `S_IFDIR` written as hex `0x040000` instead of octal `0o040000`

- **The assumption:** In the ext4 reader, the "is this a directory?" test used the
  constant `S_IFDIR = 0x040000`.
- **Why we believed it:** It "looked right" — `040000` is the familiar octal directory
  bit, so writing it with a `0x` prefix seemed harmless.
- **How it turned out:** **Wrong.** `0x040000` (= 262144 decimal) is *not* the same as
  octal `040000` (= 16384 decimal = `0x4000`). Using the hex value made directory
  detection fail.
- **The fix:** Changed to `S_IFDIR = 0o040000` (Python octal literal), which equals
  `0x4000`. This is now in `tools/ext4read.py`.
- **Lesson:** File-mode bits are **octal**. Always write them as `0o...` in Python, or
  convert explicitly. A one-character difference (`0x` vs `0o`) silently breaks logic.

---

## A3. 🔴 Extent-tree header layout misread (magic/entry offsets, index entries)

- **The assumption:** The ext4 extent header fields and the layout of *index* extent
  entries were guessed from a loose reading of the spec.
- **How it turned out:** **Wrong in two ways.**
  1. The extent **header** layout is `magic @0x00, entries @0x02, max @0x04,
     depth @0x06`, with the first entry starting at **0x0C** — not where we first put it.
  2. **Index** entries (used in multi-level trees) are **12 bytes**:
     `logical_block u32 | leaf_lo u32 | leaf_hi u16 | unused u16`. We initially
     mis-sized them.
  3. The **fast-symlink** test must check the magic at offset 0 (not elsewhere).
- **The fix:** Corrected the parser in `tools/ext4read.py`; verified by hexdumping real
  inodes (`tools/probe_inode.py`) and comparing against actual directory data.
- **Lesson:** Don't trust a spec reading — **hexdump real bytes** from the image and
  confirm the layout empirically. This project's rule (F0) came from these mistakes.

---

## A4. 🔴 Guessed the kernel version as "3.4.67+"

- **The assumption:** Early on we referenced the kernel as "3.4.67+" (a path like
  `/lib/modules/3.4.67+` was even used in a tool name).
- **Why we believed it:** 3.4.x was a *common* MediaTek kernel version for that era,
  so it seemed plausible — but it was a **guess, not a measurement**.
- **How it turned out:** **Wrong.** Decompressing the actual `boot.kernel` (XZ stream at
  offset 0x3bfc) revealed the version string: **Linux 3.10.54**. The source tree
  confirms 3.10.54 independently.
- **What we did instead:** Updated every reference to **3.10.54** and documented the
  real build string (F6). The `+` in the old "3.4.67+" also caused PowerShell path
  issues (A7), so correcting it removed a problem too.
- **Lesson:** **Measure, don't extrapolate from "typical" versions.** A guessed version
  number propagated into tooling and caused downstream friction.

---

## A5. 🔴 Directory-entry struct format misread (`<IHHB` / `<IHHBB`)

- **The assumption:** The on-disk ext4 directory entry was parsed with struct formats
  like `"<IHHB"` or `"<IHHBB"`.
- **How it turned out:** **Wrong** — these produced garbled/incorrect filenames.
- **The fix:** The correct struct is **`"<IHBB"`** (8 bytes):
  `inode u32 | rec_len u16 | name_len u8 | file_type u8`. After fixing this, directory
  listings became correct.
- **Lesson:** Struct packing matters byte-for-byte. When names come out wrong, suspect
  the *record layout* first, not the data.

---

## A6. 🟡 "PowerShell `>` redirection will capture output cleanly"

- **The assumption:** Running `command > file.txt` in PowerShell would save readable text.
- **How it turned out:** **Problematic.** PowerShell redirection produced **UTF-16 /
  garbled** output, and several commands returned **empty** output entirely.
- **What we did instead:** Adopted the convention that **Python writes the output file
  itself** (e.g., `tools/list_modules.py` writes `extracted/modules_listing.txt`). This
  bypasses shell redirection entirely and guarantees correct encoding.
- **Lesson:** On Windows/PowerShell, don't trust `>` for text capture. Have the program
  write its own files.

---

## A7. 🟡 "Paths containing `+` will work fine in shell commands"

- **The assumption:** A path like `/lib/modules/3.4.67+` could be used directly in
  commands.
- **How it turned out:** **Problematic.** The `+` character (and some commands) caused
  empty output / parsing issues in the shell.
- **What we did instead:** Corrected the kernel version (A4, removing the `+`) and
  routed everything through Python tools rather than fragile shell one-liners.
- **Lesson:** Special characters in paths are a recurring Windows-shell hazard. Prefer
  programmatic (Python) handling.

---

## A8. 🔴 "Windows protected/reserved file names block the source extraction"

- **The assumption:** The user reported that extracting Lenovo's source on Windows
  failed because "some file names come under Windows protected file names." We assumed
  reserved names (CON, PRN, AUX, NUL, COM1–9, LPT1–9) were the main obstacle.
- **How it turned out:** **Mostly wrong.** A full scan of all 85,403 tar entries found
  only **one** genuinely-reserved name (`nouveau/.../aux.c` — an irrelevant NVIDIA
  driver). The *real* obstacles were:
  1. **49 case-collision pairs** (e.g., `xt_DSCP.h` *and* `xt_dscp.h`) — Windows'
     case-insensitive filesystem can't hold both, so 7-Zip skipped the second of each.
  2. **Long paths** (>260 chars) that break Explorer but are fine for 7-Zip via `\\?\`.
- **What we did instead:** Extracted with 7-Zip (long-path aware), then wrote
  `tools/rescue_case_variants.py` to recover the **47** skipped case-variants into
  `extracted/src/case_variants/`, content-verified against the tar. Final completeness:
  **85,353 / 85,403 (99.94%)**, audited by `tools/verify_src.py`.
- **Lesson:** Diagnose before assuming. The *stated* symptom ("protected names") was
  a red herring for the *actual* cause (case collisions + long paths). A data-driven
  scan found the truth in minutes.

---

## A9. 🟡 "We can run mainline Linux with official package support and update the kernel via apt"

- **The assumption:** Booting a standard distro kernel (Debian/Ubuntu/postmarketOS)
  would give `apt`-manageable packages *and* kernel updates, like a normal Linux PC.
- **How it turned out:** **Not viable for this hardware.** Mainline Linux has no
  MT8127 device tree, and no CONSYS_8127 WiFi driver (F11). (The "no Mali-Utgard GPU
  driver" part of this claim was later corrected — see A11: lima exists but is
  unusable without board/display support.) A native mainline boot would have no
  graphics and no wireless.
- **What we did instead:** Reframed the goal around two realistic options:
  (a) **rebuild the vendor kernel** from source (full hardware support, manual updates),
  or (b) run a **chroot/proot Linux userland on stock Android** (full `apt`, shares the
  Android kernel). Tracked in `05-project-plan.md`.
- **Lesson:** "Official package support" assumes the hardware is supported upstream.
  For old/budget/SoC-integrated hardware, it usually isn't. Check upstream support
  *before* promising a distro experience.

---

## A10. 🔴 "The first XZ magic in the kernel is the real compressed stream"

- **The assumption:** When decompressing `boot.kernel`, the first occurrence of the XZ
  magic `\xfd7zXZ\x00` (at offset 0x3b14) was assumed to be the start of the compressed
  kernel.
- **How it turned out:** **Wrong** — decompressing from 0x3b14 gave "Corrupt input
  data." That magic was a *string constant inside the decompressor stub*, not the real
  stream. The actual XZ stream starts at the **second** occurrence, offset **0x3bfc**.
- **The fix:** Tried every magic occurrence; 0x3bfc decompressed cleanly to 12,212,988
  bytes containing the version string (F6).
- **Lesson:** A magic number appearing in a binary isn't always *the* data — it can be
  a literal inside code/strings. Try all candidates and validate by result.

---

## A11. 🔴 "There is no mainline Linux driver for the Mali-Utgard GPU"

- **The assumption:** F7 and A9 stated mainline has no Utgard driver ("lima does not
  cover Utgard"), so a mainline kernel would have no graphics.
- **How it turned out:** **Wrong.** Verified 2026-12-15 against current mainline:
  `drivers/gpu/drm/lima/Kconfig` reads "LIMA (DRM support for ARM Mali 400/450 GPU)"
  and the binding `Documentation/devicetree/bindings/gpu/arm,mali-utgard.yaml` exists.
  lima was built for Utgard-class GPUs from the start.
- **What it changes:** Nothing practical. lima is experimental on Utgard and requires
  a DRM/KMS display pipeline; MT8127 has no upstream board support (no DT binding —
  re-verified 2026-12-15, F11), so mainline still cannot boot or drive this tablet.
  The vendor kernel remains the only path with working graphics (F7 conclusion holds,
  reasoning corrected).
- **Lesson:** "negative existence" claims ("no driver exists") written from memory go
  stale or are plain wrong — they need a dated source check. This one was caught
  during the publication freeze, before the docs went public.

---

## 🟢 Assumptions that were VERIFIED correct (kept for confidence)

| ID | Assumption | How verified |
|----|-----------|--------------|
| V1 | `system.img` is ext4 with 4K blocks / 256-byte inodes / extents / no-64bit | `probe_ext4.py` superblock + `probe_inode.py` inode-2 hexdump |
| V2 | All ext4 offsets used by the reader are correct | Confirmed empirically against inode 2, not just the spec |
| V3 | The boot image is header v0 with MTK quirks; splits into kernel+ramdisk | `bootimg_split.py` output matches expected sizes |
| V4 | Lenovo's source release matches this exact device | defconfig ↔ build.prop project path; kernel 3.10.54 ↔ firmware; `.config` SHA-256 == defconfig |
| V5 | The GPU is Mali-Utgard family | `libMali.so` strings (Mali-300/400/450) |

---

## Meta-lessons (the "thinking" distilled)

1. **Verify, don't extrapolate.** Most errors (A1, A4, A9) came from assuming "this
   platform is like that platform." Looking at the actual bytes/config caught every one.
2. **The stated symptom is often not the cause.** A8: "protected names" → really case
   collisions + long paths. Diagnose with data.
3. **Octal vs hex, struct packing, magic numbers** — the low-level details bite hard
   (A2, A3, A5, A10). Hexdump and validate against real data.
4. **Windows is a hostile environment for Linux artifacts.** Case sensitivity, reserved
   names, long paths, and PowerShell redirection all fought us (A6, A7, A8). The
   workarounds (Python writes files, 7-Zip `\\?\`, case-variant rescue) are now codified.
5. **A wrong premise can redirect the whole project — that's a win, not a loss.** A1
   and A9 killed the original plan *early*, before we wasted effort building on sand,
   and pointed us at the achievable path (rebuild from source).