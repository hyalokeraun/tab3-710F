# 08 — Worklog

Chronological record of work done, session by session. Newest at the bottom. Each
entry lists what was done, key outputs, and decisions/fixes made. Cross-references use
F#/A#/D#/T# identifiers from the other docs.

---

## Session 1 — ROM extraction & tooling bootstrap

**Objective:** Get the stock firmware's contents into readable form on Windows.

- Extracted the stock ROM (`Stock_ROM/TB3_710F_S000028_170316_ROW_DCC_SVC/`).
- Wrote `scripts/sparse2raw.py`; converted `system.img` → `extracted/raw/system.raw.img`
  (**1.86 GiB**, F1). Discovered the non-standard `0xCAC3` zero-no-payload chunk via
  `tools/chunkdump.py`.
- Wrote `scripts/bootimg_split.py`; split boot + recovery into kernel + ramdisk (F4).
  Ramdisks unpacked to `extracted/boot/ramdisk-boot/` (init, fstab, fstab.mt8127,
  file_contexts, sepolicy).
- Wrote diagnostic probes: `probe_ext4.py` (superblock/GDT), `probe_inode.py` (inode-2
  hexdump), `probe_bootimg.py` (MTK header + gunzip-candidate scan).
- Wrote `tools/ext4read.py` (ext4 browser/extractor). **Fixed three bugs** found by
  empirical testing: `S_IFDIR` octal (A2), extent-header layout (A3), directory-entry
  struct `"<IHBB"` (A5).
- Verified: `/` lists 20 entries; `/lib` lists ~400 entries.

**Decisions:** D1 (pure-Python tooling), D2 (verify empirically).

---

## Session 2 — Kernel-module investigation

**Objective:** Answer "why does WiFi/BT/GPS/GPU work if there's no `/lib/modules`?"

- Wrote `tools/list_modules.py` → `extracted/modules_listing.txt` (Python-writes-file
  convention, D6/A6).
- Established: **no `/lib/modules`, no `.ko` files**; the few `insmod` lines in init
  scripts are commented out or reference missing files (harmless no-ops).
- Concluded: drivers are **built into the kernel** (`=y`); GPU userspace libs
  (`libMali.so`, `libEGL.so`, `libGLES*.so`) are present in `/lib`.
- Confirmed ext4 geometry (4K blocks, 256-byte inodes, extents, no-64bit) — V1/V2.

**Outcome:** This seeded the later hard confirmation (F5) that modules don't exist and
can't be loaded.

---

## Session 3 — Goal reframing & source acquisition

**Objective:** Clarify the end goal; obtain and verify kernel source.

- Discussed the "real-time capture / game-crack" idea with the user; explained runtime
  capture can't create drivers or unblock mainline support (no Utgard GPU driver, no
  CONSYS WiFi driver upstream).
- User supplied Lenovo's GPL source: `lenovo_tab3_7_essential_201601.tar.bz2` (264 MB).
- Extracted with 7-Zip: `.tar.bz2` → `.tar` (1.23 GB) → `extracted/src/tree/`
  (**85,403 entries**, F10).
- Scanned for Windows reserved names: only **1** genuine (`nouveau/.../aux.c`).
  Diagnosed the *real* extraction blockers as **49 case-collision pairs** + **long
  paths** (A8).
- Wrote `tools/verify_src.py` (long-path-aware audit) → `extracted/src_verify.txt`:
  **85,353 / 85,403 on disk (99.94%)**.
- Wrote `tools/rescue_case_variants.py`; recovered **47** skipped case-variants into
  `extracted/src/case_variants/` → `extracted/case_variants_log.txt`.
- Decompressed `boot.kernel` (XZ stream at **0x3bfc**, after a decoy at 0x3b14 — A10) →
  `extracted/boot/boot.kernel.decomp` (12.2 MB). Read version: **Linux 3.10.54** (F6),
  **correcting the earlier "3.4.67+" guess** (A4).
- Verified source↔device match: `hq8127_tb_b2b_l_defconfig` ↔ build.prop project path;
  tree kernel 3.10.54 ↔ firmware; `out1/.config` **SHA-256 == defconfig**; both show
  `# CONFIG_MODULES is not set` (F5, V4).
- Identified GPU (Mali-400/450, F7), wireless (CONSYS_8127 + MT6627 FM, F8), display
  (hx8282, F9) from `libMali.so` strings and `.config`.

**Decisions:** D3 (rebuild-from-source), D4 (vendor over mainline), D7 (7-Zip + rescue).

---

## Session 4 — Documentation (this session)

**Objective:** Populate `docs/` with a structured, honest record + official plan.

- Created the full `docs/` set:
  - `README.md` — index, quick facts, repo layout, caveats.
  - `00-project-charter.md` — mission, original vs revised goal, scope, constraints,
    success criteria, risks.
  - `01-hardware-profile.md` — verified hardware facts with source-of-truth column.
  - `02-findings-and-analysis.md` — findings F0–F12 + open questions Q1–Q5.
  - `03-assumptions-and-corrections.md` — A1–A10 (wrong/redirected) + V1–V5 (verified)
    + meta-lessons.
  - `04-tooling-inventory.md` — every script/tool, usage, status, re-run pipeline.
  - `05-project-plan.md` — 2 routes, Phases 0–6, task tracker, milestones, risk
    register, next actions.
  - `06-decision-log.md` — D1–D9 (ADR-style).
  - `07-glossary.md` — plain-English definitions.
  - `08-worklog.md` — this file.
- Fixed a mid-paragraph split and a table typo introduced during authoring.

**Outcome:** Milestone **M0 (Understood)** documented. Next actions queued in
`05-project-plan.md` §12 (resolve Q2/Q1/Q3, then baseline build).

---

## Session 5 — Linux migration, build environment & baseline kernel build (2026-12-15)

**Objective:** Pick the project up on the new Linux host; resolve Q2; stand up the
toolchain; start the Phase 2 baseline kernel build.

- **Environment:** Arch Linux host (gcc 16 — cannot build 3.10). Rootless **podman**
  available → pinned build container `tab3build` from `ubuntu:14.04` (trusty):
  gcc 4.8.4 host+cross, make 3.81, binutils 2.24 (D10). Q2 **resolved** — no WSL2 needed.
  Trusty quirks: still served by archive.ubuntu.com (NOT old-releases.ubuntu.com);
  base-image ESM apt list had to be removed for `apt-get update` to work.
- **Git hygiene:** initialized repo; blobs gitignored + SHA-256 manifest
  `docs/checksums.sha256` (D12); docs/scripts/tools normalized to LF + `.gitattributes`.
- **Source tree repaired to 100%:** re-extracted the 1.2 GB tar natively on Linux →
  **85,403/85,403** (was 85,353/85,403 on Windows). `verify_src.py` rewritten for Linux.
  Discovered **F13**: the Lenovo tar contains 25 unextractable broken-symlink members
  (Dec-2015 overlay colliding with Sep-2015 real files) — evidence in
  `extracted/src/archive_defect_symlinks.txt`. The `case_variants/` workaround is retired.
- **Phase 1 (T1.1–T1.5) ✅:** toolchain verified in container; `hq8127_tb_b2b_l_defconfig`
  generated `.config` — SHA-256 **identical** to `out1/.config` and to the defconfig
  (T2.3 ✅; re-confirms V4 on Linux).
- **Phase 2 (T2.1) 🟨:** first full build hit exactly one error — **F14**: the lite
  release omits the generated `hq8127_tb_b2b_l_mtk_cust.mak` build glue, so
  `drivers/misc/huaqin/hardwareinfo` couldn't find `<cust_gpio_usage.h>`. Restored the
  glue file (paths hardcoded — CONFIG vars don't exist until Makefile line 546, after the
  line-393 include of the cust mak); targeted object now compiles; full incremental
  build running (`/tmp/kernel_build3.log`).
- **Q1 research (D11):** SP Flash Tool is Windows-only; **mtkclient** (Linux, BROM mode:
  vol± + power) identified as the flashing path, including boot-partition backup.
  On-device confirmation pending (needs the physical tablet).
- **Docs:** added `09-installed-software.md` (install/uninstall manifest — user
  requirement: everything installed must be recorded and removable), F13/F14, D10–D12,
  Q2 resolution, plan + worklog updates.

**Outcome:** Milestone **M1 (Can build)** ✅ REACHED 2026-12-15 —
`arch/arm/boot/zImage` (3.8 MB): `Linux version 3.10.54 (gcc version 4.8.4
(Ubuntu/Linaro 4.8.4-2ubuntu1~14.04.1)) #1 SMP PREEMPT`, `UTS_RELEASE "3.10.54"`,
`file` confirms ARM zImage; `.config` unchanged (`4eb07d62...`). Build note:
`-j4` OOMed at the xzkern/zImage stage (host has 3.7 GiB RAM) — use **`-j2`**;
the final incremental pass completed with zero errors.

## Session 6 — Publication freeze: preservation, reproduction docs, release staging (2026-12-15)

**Objective:** pause the project at M1 in a state a stranger can inspect and reproduce.

- **Preservation:** committed the build container to image
  `localhost/tab3build:trusty-gcc48-m1` (437 MB) — the gcc 4.8.4 toolchain had lived
  only in the container's writable layer (one `podman rm` from oblivion). Copied all
  four build logs (`/tmp/kernel_build*.log`) into tracked `docs/build-logs/` — they
  are the primary evidence for F14 and the `-j4` OOM.
- **Reproduction:** new `docs/10-reproduction-guide.md` (prerequisites, provenance,
  extraction, container bootstrap with the trusty quirks, exact build command,
  verification, troubleshooting appendix, resume checklist, publication handoff) plus
  executables `scripts/setup_build_env.sh`, `scripts/build_kernel.sh`,
  `scripts/make_release_assets.sh` (each with a `--check` / regeneration path).
- **Corrections (verified against current mainline, 2026-12-15):** F7/A9/hardware-
  profile claimed "no mainline Utgard driver" — **wrong**: `lima` supports Mali-400/450
  (mainline Kconfig: "LIMA (DRM support for ARM Mali 400/450 GPU)"; binding
  `arm,mali-utgard.yaml` exists). Practical conclusion unchanged (lima needs a KMS
  display pipeline MT8127 lacks upstream). New correction **A11**. F11 re-verified:
  current mainline has **no `mediatek,mt8127*` DT binding** — Phase 6 stays abandoned.
- **Release staging:** `scripts/make_release_assets.sh` populates `release-staging/`
  (gitignored): zImage, vmlinux, boot-image splits, stock boot/recovery.img,
  `m1-build-metadata.tar.gz` (.config, Module.symvers, utsrelease.h, version string,
  MT8127 scatter file, all build logs), SHA256SUMS.txt, release notes.
- **Hygiene:** secret scan clean; LICENSE added (MIT for repo text; kernel tree stays
  GPL-2.0, untracked; stock images in release = Lenovo copyright, reference only);
  git identity kept as-is (docs reference commit `3bdee24`, so no history rewrite);
  checksums manifest extended with zImage/vmlinux hashes; docs index updated (09, 10).
- **Provenance:** the original download URLs for the GPL tar and stock ROM were never
  recorded ("user supplied", Session 3); the owner has since confirmed **safe backups**
  of both exist (2026-12-15) — recorded in doc 10 §1. The GitHub publication push is
  **owner-executed**: owner creates the repo and pushes; assets pre-staged in
  `release-staging/` (regenerate anytime: `scripts/make_release_assets.sh`).

**Outcome:** repository frozen and tagged `v0.1.0-m1`. Remaining handoff (needs the
owner): create the GitHub repo, push, upload release assets, push the toolchain image
to ghcr.io — exact commands in `docs/10-reproduction-guide.md` §8.

### Addendum (2026-12-15, post-publication) — validation pass & image-publish decision

- **Repo is live:** owner pushed `main` + tag `v0.1.0-m1` to
  `github.com/hyalokeraun/tab3-710F` (remote HEAD = `64c9c11`; the tag dereferences
  to it — verified via `git ls-remote`) and uploaded the `release-staging/` assets.
- **ghcr.io image publishing CANCELLED** (owner decision — complexity not worth it;
  the environment is script-rebuildable). The local snapshot
  `localhost/tab3build:trusty-gcc48-m1` remains the preservation copy; the temporary
  ghcr tag was removed.
- **Full-pipeline validation (all passed):**
  - `bash -n` clean on all 3 scripts; all 10 Python tools/scripts byte-compile.
  - Stock-ROM extraction re-run **byte-exact** vs `docs/checksums.sha256`:
    `bootimg_split.py` (boot + recovery kernels/ramdisks), `sparse2raw.py`
    (`system.raw.img` `bb831c9a…`), XZ decomp @0x3bfc (`boot.kernel.decomp`
    `d25f8565…`, 12,212,988 bytes).
  - `setup_build_env.sh` **end-to-end from bare `ubuntu:14.04`** in a throwaway
    container: exit 0, identical toolchain (cross gcc 4.8.4-…~14.04.1, host
    gcc 4.8.4-…~14.04.4, make 3.81, binutils 2.24); the exact build command then
    recompiled the F14 `hardwareinfo` objects in the fresh container. Test
    container/image deleted afterwards.

## Key artifacts produced (index)

| Artifact | Path | Provenance |
|----------|------|------------|
| Raw system image | `extracted/raw/system.raw.img` | Session 1 (F1) |
| Split kernel/ramdisk | `extracted/boot/boot.kernel`, `*.cpio`, `ramdisk-boot/` | Session 1 (F4) |
| Decompressed kernel | `extracted/boot/boot.kernel.decomp` | Session 3 (F6) |
| Module listing (empty proof) | `extracted/modules_listing.txt` | Session 2 (F5) |
| build.prop | `extracted/build.prop` | Session 3 |
| libMali.so | `extracted/libMali.so` | Session 3 (F7) |
| Source tree | `extracted/src/tree/Andy-lite-wifi-OSC/` | Session 3 (F10) |
| Case-variant rescue | `extracted/src/case_variants/` + `case_variants_log.txt` | Session 3 (A8) |
| Source verification | `extracted/src_verify.txt` | Session 3 (F10) |
| Filesystem inventories | `extracted/inv/ls_root.txt`, `walk_full.txt` | Session 1 (F3) |
| **Documentation set** | `docs/` | Session 4 (this) |
| Build logs (evidence: F14 failure / OOM / success) | `docs/build-logs/kernel_build{,2,3,4}.log` | Sessions 5–6 |
| Reproduction guide + build scripts | `docs/10-reproduction-guide.md`, `scripts/*.sh` | Session 6 |
| Toolchain image snapshot | `localhost/tab3build:trusty-gcc48-m1` (podman, 437 MB) | Session 6 |

---

## Current state & immediate next step

- **State:** Phase 1 ✅, Phase 2 ✅ — **M0 ✅, M1 ✅**. Project **paused at M1** and
  frozen for publication (2026-12-15).
- **Blocked on:** nothing locally — device-phase questions (Q1 mtkclient/BROM, Q3 root)
  need the physical tablet over USB.
- **Next action:** publish to GitHub per `docs/10-reproduction-guide.md` §8 handoff,
  then device phase. See `05-project-plan.md` §12.