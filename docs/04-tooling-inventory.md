# 04 — Tooling Inventory

Every script and tool built for this project, what it does, how to run it, and its
current status. All are **pure Python 3** (no third-party dependencies) except where
noted (7-Zip for archive extraction).

**Convention (from F12/A6):** tools that produce text output **write the file
themselves** rather than relying on PowerShell redirection, to avoid UTF-16/garbling.

Legend for **Status**: ✅ working & verified · 🟡 works but has a known caveat ·
🔧 diagnostic/one-off (kept for reproducibility).

---

## A. Transformation scripts (`scripts/`)

### `sparse2raw.py` — ✅
- **Purpose:** Convert an Android **sparse image** to a **raw** disk image.
- **How:** Implements the AOSP `libsparse` format. Handles chunk types RAW (`0xCAC1`),
  DONT_CARE (`0xCAC2`), and a ZERO_NOPAYLOAD (`0xCAC3`) variant observed at block 32770
  of the stock `system.img`.
- **Usage:** `python scripts/sparse2raw.py INPUT.img OUTPUT.raw`
- **Used to produce:** `extracted/raw/system.raw.img` (1.86 GiB).
- **Key insight:** The `0xCAC3` "zero with no payload" chunk is non-standard and was
  discovered by inspecting the actual image (see `chunkdump.py`).

### `bootimg_split.py` — ✅
- **Purpose:** Split an Android **boot/recovery image** (header v0, "ANDROID!" magic,
  including MTK vendor quirks) into **kernel + ramdisk** (+ second stage if present).
- **How:** Finds the ramdisk by locating a gzip stream that *actually decompresses to
  cpio magic* (`070701/070702/070707`) — this rejects random `1f 8b` bytes inside the
  kernel. Carves the kernel backwards using the header's `kernel_size`. Recognizes the
  MTK header magic `88168858` stored LE at offset 0x800.
- **Usage:** `python scripts/bootimg_split.py INPUT.img --outdir DIR`
- **Used to produce:** `extracted/boot/boot.kernel`, `boot.ramdisk.cpio`,
  `recovery.kernel`, `recovery.ramdisk.cpio`, and unpacked ramdisks under
  `extracted/boot/ramdisk-boot/` and `ramdisk-recovery/`.
- **Note:** Currently **split-only**. A *repack* path (kernel + ramdisk → new boot.img)
  is a planned extension (see `05-project-plan`, Phase 3).

---

## B. Filesystem & image inspection tools (`tools/`)

### `ext4read.py` — ✅ (the workhorse)
- **Purpose:** Read-only **ext2/3/4 browser and extractor** for raw disk images.
- **Built/verified against:** TB3-710F `system.raw.img` (4K blocks, 256-byte inodes,
  extent trees, 32-byte group descriptors, no 64-bit).
- **Subcommands:**
  - `ls IMAGE PATH` — list a directory.
  - `walk IMAGE PATH [--max-depth N]` — recursive listing.
  - `stat IMAGE PATH` — inode metadata for one path.
  - `extract IMAGE SRC DST` — pull a single file out.
  - `extract-tree IMAGE SRC OUTDIR [--filter '*.ko,*.bin']` — pull a subtree, optionally
    filtered by glob.
- **Bugs found & fixed during development** (see `03-assumptions` A2/A3/A5):
  - `S_IFDIR` must be **octal** `0o040000` (= `0x4000`), not hex `0x040000`.
  - Extent header: `magic@0x00, entries@0x02, max@0x04, depth@0x06`, entries start at
    `0x0C`; **index** entries are 12 bytes (`logical u32 | leaf_lo u32 | leaf_hi u16 |
    unused u16`); fast-symlink test checks magic at offset 0.
  - Directory entry struct is **`"<IHBB"`** (8 bytes: inode u32, rec_len u16, name_len
    u8, file_type u8).
- **Verified:** `/` lists 20 entries; `/lib` lists ~400 entries; extracted `/build.prop`
  (5,658 B) and `/lib/libMali.so` (1,107,184 B) with correct sizes.

### `probe_ext4.py` — 🔧
- **Purpose:** Parse the ext4 **superblock** and confirm where the block-group descriptor
  table (GDT) lives — "ground truth" before writing the full reader.
- **Usage:** `python tools/probe_ext4.py IMAGE`
- **Output used:** confirmed 4K blocks, 256-byte inodes, extents, no-64bit (F2/V1).

### `probe_inode.py` — 🔧
- **Purpose:** Hexdump a specific ext4 **inode** and interpret its `i_block` under both
  candidate extent-header layouts, to settle the on-disk field order empirically.
- **Usage:** `python tools/probe_inode.py IMAGE [INO]` (default INO=2, the root).
- **Used to:** fix the extent-header layout (A3) by comparing against real bytes.

### `probe_bootimg.py` — 🔧
- **Purpose:** Deep diagnostic for MTK boot images: hex+ASCII dump of the MTK header
  region (0x800..0xC00), locate the "Linux version" string, and **try to gunzip every
  `1f 8b` candidate** (a real ramdisk inflates cleanly; random kernel bytes do not).
- **Usage:** `python tools/probe_bootimg.py IMAGE`
- **Used to:** understand the boot image layout before writing `bootimg_split.py`.

### `chunkdump.py` — 🔧
- **Purpose:** Walk the chunk list of an Android **sparse image**; print the first few
  chunks, then stop at the first unknown type and hexdump its header so it can be
  identified.
- **Usage:** `python tools/chunkdump.py INPUT.img [TYPE_HEX]`
- **Used to:** discover the `0xCAC3` ZERO_NOPAYLOAD chunk type (see `sparse2raw.py`).

---

## C. Analysis driver scripts (`tools/`)

### `list_modules.py` — 🟡 (caveat: stale path)
- **Purpose:** Browse the (non-existent) kernel-module tree of `system.raw.img` and
  **write** the listing to `extracted/modules_listing.txt` directly (avoids PowerShell
  redirection mangling — the F12/A6 convention).
- **Usage:** `python tools/list_modules.py` (no args; paths are hardcoded).
- **Caveat:** It still probes `/lib/modules/3.4.67+` paths — a **stale reference** from
  the corrected kernel-version guess (A4). The real kernel is 3.10.54, and in any case
  `/lib/modules` does not exist (F5), so all those listings come back empty. The tool
  still serves its purpose (proving emptiness) but the hardcoded paths should be updated
  if reused. Kept as-is for historical reproducibility.

### `verify_src.py` — ✅
- **Purpose:** Verify the extracted Lenovo source tree against the tar listing, using
  `\\?\` **long-path prefixes** so deep AOSP paths (>260 chars) are walkable on Windows.
- **Usage:** `python tools/verify_src.py` (paths hardcoded).
- **Output:** `extracted/src_verify.txt` — reports tar entries (85,403), on-disk
  (85,353), missing (50), and a kernel-only missing breakdown (16).
- **Why long-path prefix matters:** plain `os.walk` silently skips paths over MAX_PATH;
  the `\\?\` prefix makes Windows treat them as literal long paths.

### `rescue_case_variants.py` — ✅
- **Purpose:** Recover the **case-collided** tar members that Windows could not create
  alongside their same-path twin (e.g., `xt_DSCP.h` vs `xt_dscp.h`). Each skipped
  variant is written under `extracted/src/case_variants/` preserving its full relative
  path, **content-verified** (SHA-1) against the tar so nothing is silently lost or
  duplicated.
- **Usage:** `python tools/rescue_case_variants.py` (paths hardcoded).
- **Output:** `extracted/case_variants_log.txt` — reports **47 rescued** files.
- **Why:** Windows' case-insensitive filesystem cannot hold two files differing only by
  case; 7-Zip skips the second. This recovers them into a side folder (A8).

---

## D. External tools relied upon

| Tool | Used for | Notes |
|------|----------|-------|
| **7-Zip** (`7z.exe`, scoop shim) | Extracting `.tar.bz2` / `.tar` source archives | Handles long paths via `\\?\`; skips case-collisions & reserved names (hence the rescue tool) |
| **Python 3** (scoop) | All scripts above | No third-party packages — stdlib only (`struct`, `gzip`, `lzma`, `tarfile`, `os`, `re`, `hashlib`) |
| **PowerShell** | Command execution | Output redirection is unreliable (A6); prefer Python-written files |
| **scrcpy** (`scrcpy-win64-v5.0.1/`) | Screen-mirroring the device (for later interactive phases) | Not yet used; present for device-interaction phases |

---

## E. How to re-run the full analysis pipeline (reproducibility)

From `D:\vibe_coding\lenovo_tab\`:

```powershell
# 1. Convert the stock system image (sparse -> raw)
python scripts\sparse2raw.py Stock_ROM\...\system.img extracted\raw\system.raw.img

# 2. Split boot & recovery images
python scripts\bootimg_split.py Stock_ROM\...\boot.img  --outdir extracted\boot
python scripts\bootimg_split.py Stock_ROM\...\recovery.img --outdir extracted\boot

# 3. Browse / extract from the raw system image
python tools\ext4read.py ls    extracted\raw\system.raw.img /
python tools\ext4read.py walk  extracted\raw\system.raw.img /lib
python tools\ext4read.py extract extracted\raw\system.raw.img /build.prop extracted\build.prop

# 4. Decompress the kernel to read its version (XZ stream at 0x3bfc)
python -c "import lzma; d=open(r'extracted\boot\boot.kernel','rb').read(); print(lzma.LZMADecompressor(format=lzma.FORMAT_XZ).decompress(d[0x3bfc:])[:200])"

# 5. Verify / rescue the source tree
python tools\verify_src.py
python tools\rescue_case_variants.py
```

> **Note:** Step 1's exact input path depends on the firmware folder layout under
> `Stock_ROM\TB3_710F_S000028_170316_ROW_DCC_SVC\`. Confirm the image filenames there
> before re-running.