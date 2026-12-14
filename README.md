# Lenovo TB3-710F — Kernel Rebuild & Linux Port

> **Project codename:** `tab3linux`
> **Target device:** Lenovo Tab 3 7 Essential (model **TB3-710F**, WiFi-only, 1 GB RAM, 16 GB eMMC)
> **Stock software:** Android 5.0.1 (Lollipop), kernel **Linux 3.10.54** (gcc 4.8, ARM Cortex-A7, MediaTek MT8127)
> **Status:** Phase 1 (build environment) ✅ complete — rootless podman Ubuntu 14.04 container with gcc 4.8.4 (`tab3build`). Phase 2 (baseline kernel build) ✅ complete — zImage **3.10.54** built & verified 2026-12-15.
> **Project status:** ⏸️ **Paused at M1** (2026-12-15) — frozen & published for inspection.
> **Last updated:** 2026-12-15 (publication freeze)

Entry point for the whole project. The `docs/` folder is the single source of
truth: **what we know**, **how we know it**, **what we got wrong and fixed**, and
**what we plan to do next**. New here? Read `docs/README.md`, then
`00-project-charter.md` → `02-findings-and-analysis.md` → `05-project-plan.md`.

## Where things are

| What | Where |
|------|-------|
| Project documentation (index) | `docs/README.md` |
| Stock firmware images (input) | `Stock_ROM/` |
| Converted / split images, decompressed kernel | `extracted/raw/`, `extracted/boot/` |
| Lenovo GPL kernel source (85,403 files, 100% verified) | `extracted/src/tree/Andy-lite-wifi-OSC/kernel-3.10/` |
| Analysis & inspection tools | `tools/`, `scripts/` |
| Installed-software manifest (what's on the host/container, how to remove) | `docs/09-installed-software.md` |
| Reproduction guide (zero → built kernel, exact commands) | `docs/10-reproduction-guide.md` |
| Build logs (primary evidence: F14 failure → OOM → success) | `docs/build-logs/` |
| Release staging (gitignored; regenerate with script) | `release-staging/` |

## Key facts (verified)

| Fact | Value |
|------|-------|
| SoC | MediaTek MT8127, quad-core ARM Cortex-A7 (32-bit) |
| Stock kernel | Linux **3.10.54**, SMP PREEMPT, gcc 4.8, **modules disabled** |
| Defconfig | `hq8127_tb_b2b_l_defconfig` (identical to vendor `.config`, SHA-256 `4eb07d62…`) |
| Source tree verification | **85,403 / 85,403 (100%)** after native Linux re-extraction (finding F13) |
| Build environment | rootless podman `tab3build`: Ubuntu 14.04, gcc 4.8.4 host + `arm-linux-gnueabihf` 4.8.4 (D10) |
| Flashing path (planned) | **mtkclient** over USB BROM (D11) — replaces Windows-only SP Flash Tool |

## Building the kernel (current method)

Automated: `scripts/setup_build_env.sh` then `scripts/build_kernel.sh`.
Full runbook (provenance, troubleshooting, publication handoff):
`docs/10-reproduction-guide.md`. Manual equivalent:

```bash
podman exec tab3build bash -c "cd /home/rhn/programming/projects/lenovo_tab/extracted/src/tree/Andy-lite-wifi-OSC/kernel-3.10 && \
  make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- MTK_PROJECT=hq8127_tb_b2b_l -j2"
```

- `MTK_PROJECT=hq8127_tb_b2b_l` plus the restored `hq8127_tb_b2b_l_mtk_cust.mak`
  are **required** (finding F14 — the lite GPL release omits this generated build glue).
- Use `-j2`, not `-j4`: the host has limited RAM and the xzkern/zImage stage OOMed at `-j4`.

## Important notes

1. **The stock kernel cannot load modules** (`# CONFIG_MODULES is not set`) — all
   drivers are built in. The plan is to rebuild the kernel with modules enabled.
   See `docs/03-assumptions-and-corrections.md`.
2. **The source tar has a known defect (F13):** 25 symlink members are
   unextractable by design; the tree is still 100% verified. Evidence:
   `extracted/src/archive_defect_symlinks.txt`.
3. **Building requires Linux — now satisfied.** Host gcc 16 cannot build a 3.10
   kernel; the era-pinned toolchain lives in the `tab3build` container (D10).
4. Paths in older doc sections refer to the pre-migration Windows layout; the
   project now lives at `/home/rhn/programming/projects/lenovo_tab/`. Historical
   sections are kept as-is.

## Status snapshot

- **M0 (analysis & verification)** ✅ — docs complete, source 100% verified.
- **M1 (can build)** ✅ — zImage built & verified 2026-12-15 (3.10.54, gcc 4.8.4, SMP PREEMPT).
- **Device phase** ⬜ — mtkclient confirmation + boot backup (Q1), root check (Q3);
  needs the physical tablet.

- **Publication** 📦 — **live**: `github.com/hyalokeraun/tab3-710F`, release
  `v0.1.0-m1` with all staged assets. The toolchain image is intentionally NOT
  published — rebuild it anytime with `scripts/setup_build_env.sh` (verified
  end-to-end from bare `ubuntu:14.04`, 2026-12-15).

Full task tracking: `docs/05-project-plan.md`. Chronology: `docs/08-worklog.md`.

## Licensing

- Repo text (docs, scripts, tools): **MIT** — see `LICENSE`.
- The MediaTek/Lenovo kernel source tree (`extracted/`, untracked) is **GPL-2.0** and
  stays under its own license; the restored `hq8127_tb_b2b_l_mtk_cust.mak` is build glue.
- Stock firmware images in the Release assets are Lenovo copyright — distributed as-is
  for reference/recovery purposes.
