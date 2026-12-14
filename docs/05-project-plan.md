# 05 — Project Plan

This is the **official plan and tracking document** for `tab3linux`. It defines the
phases, the current status of every work item, the decision gates, and the definition
of done for each phase. Update the status markers as work proceeds.

**Status legend:** ⬜ not started · 🟨 in progress · ✅ done · ⛔ blocked · ❌ abandoned

---

## 1. Strategy overview (two viable routes)

Because mainline Linux is not viable (F11), the project offers **two realistic routes**.
They are not mutually exclusive — Route A is the "real Linux, real kernel control" path;
Route B is the "fastest usable Linux software" path.

| | **Route A — Rebuild vendor kernel** | **Route B — Linux userland on Android** |
|---|---|---|
| What | Rebuild the MT8127 kernel from Lenovo source; flash custom `boot.img`; optionally boot a Linux rootfs | Run Debian/Ubuntu (chroot or proot) *inside* stock Android |
| Kernel control | ✅ Full (we build it) | ❌ None (shares Android kernel) |
| Package support (`apt`) | Via a Linux rootfs we install | ✅ Full |
| Hardware support | ✅ WiFi/GPU/display (vendor drivers) | ✅ (uses Android's working drivers) |
| Main risk | Bootloader unlock + bricking | Needs root for chroot; proot is slower |
| Effort | High | Low–Medium |
| "Update kernel" goal | ✅ Satisfiable (manual, from source) | ❌ Not satisfiable |

**Recommended sequencing:** Start with **Route B (proot, no root)** to get a working
Linux userland *quickly and safely*, while **Route A** (kernel rebuild) proceeds in
parallel as the deeper goal. Route A's first milestone is a *baseline* kernel build that
boots — proving the toolchain before any modification.

---

## 2. Current status snapshot (2026-12-14)

| Phase | Title | Status |
|-------|-------|--------|
| 0 | Analysis & source verification | ✅ Done |
| 1 | Build environment (Linux/WSL2 + toolchain) | ⬜ Not started |
| 2 | Baseline kernel build (unmodified) | ⬜ Not started |
| 3 | Boot image repack + flash + verify | ⬜ Not started |
| 4 | Linux userland on device | ⬜ Not started |
| 5 | Kernel customization (modules/drivers) | ⬜ Not started |
| 6 | (Stretch) Native mainline exploration | ❌ Abandoned (F11) |

---

## 3. Phase 0 — Analysis & source verification ✅ DONE

**Goal:** Understand the device, extract the ROM, and confirm we have matching source.

| Task | ID | Status | Output / evidence |
|------|----|--------|-------------------|
| Convert sparse system image to raw | T0.1 | ✅ | `extracted/raw/system.raw.img` (F1) |
| Determine ext4 geometry | T0.2 | ✅ | `probe_ext4.py`/`probe_inode.py` (F2) |
| Build ext4 reader | T0.3 | ✅ | `tools/ext4read.py` (F3, bugs A2/A3/A5 fixed) |
| Split boot/recovery images | T0.4 | ✅ | `extracted/boot/*` (F4) |
| Prove no kernel modules exist | T0.5 | ✅ | F5 (3 independent confirmations) |
| Identify real kernel version | T0.6 | ✅ | 3.10.54 via XZ decompress (F6, corrects A4) |
| Identify GPU / wireless / display | T0.7 | ✅ | F7/F8/F9 |
| Obtain & extract Lenovo GPL source | T0.8 | ✅ | `extracted/src/tree/` (F10) |
| Verify source matches device | T0.9 | ✅ | defconfig/.config/kernel-version match (F10, V4) |
| Audit extraction completeness | T0.10 | ✅ | `verify_src.py` 99.94% (A8) |
| Document everything | T0.11 | ✅ | This `docs/` set |

**Phase 0 exit criteria:** met — device fully characterized, source verified, docs written.

---

## 4. Phase 1 — Build environment ⬜ NOT STARTED

**Goal:** A Linux environment capable of compiling the MT8127 kernel.

**Why it's needed:** The MTK build system (`make`, kernel cross-compile, `mkbootimg`)
is **Linux-only**. Windows cannot run it natively (charter constraint).

| Task | ID | Status | Notes |
|------|----|--------|-------|
| Confirm/enable WSL2 (or provision a Linux host/VM) | T1.1 | ⬜ | Resolves open question Q2 |
| Install build deps (gcc-multilib, make, bc, bison, flex, libssl-dev, etc.) | T1.2 | ⬜ | Standard kernel-build packages |
| Obtain an ARM cross-toolchain (gcc 4.8-era, `arm-linux-gnueabi`/`arm-eabi`) | T1.3 | ⬜ | Tree ships only `arm-none-eabi` (bare-metal) — insufficient (F10) |
| Copy/clone source tree into the Linux environment | T1.4 | ⬜ | From `extracted/src/tree/` |
| Verify toolchain runs (`arm-linux-gnueabi-gcc --version`) | T1.5 | ⬜ | Smoke test |

**Phase 1 exit criteria:** `make ... hq8127_tb_b2b_l_defconfig` succeeds and a cross
compiler is present.

**Decision gate G1:** *Is a Linux environment available?* If **no**, the entire Route A
(kernel rebuild) is blocked; fall back to Route B only. Resolve T1.1 first.

---

## 5. Phase 2 — Baseline kernel build (unmodified) ⬜ NOT STARTED

**Goal:** Prove the toolchain by building the **stock** kernel *exactly as Lenovo
configured it*, before changing anything.

| Task | ID | Status | Notes |
|------|----|--------|-------|
| Build with `hq8127_tb_b2b_l_defconfig` | T2.1 | ⬜ | Must complete without errors |
| Confirm output is a 3.10.54 ARM zImage | T2.2 | ⬜ | Compare `Linux version` string to F6 |
| Sanity-check built `.config` vs `out1/.config` | T2.3 | ⬜ | Should match (both == defconfig) |
| (Optional) Compare rebuilt kernel to stock `boot.kernel` | T2.4 | ⬜ | Not byte-identical expected, but version/config should align |

**Phase 2 exit criteria:** A zImage builds from unmodified source with the vendor config.

**Why "unmodified" first:** Isolates toolchain problems from config problems. If the
baseline build fails, the issue is the environment (Phase 1), not our changes.

---

## 6. Phase 3 — Boot image repack + flash + verify ⬜ NOT STARTED

**Goal:** Turn a built kernel into a flashable `boot.img` and confirm it boots on the
**real device**.

| Task | ID | Status | Notes |
|------|----|--------|-------|
| Extend `bootimg_split.py` with a **repack** path | T3.1 | ⬜ | kernel + ramdisk → new boot.img (header v0 + MTK quirks) |
| Preserve original header params (page size, base, cmdline) | T3.2 | ⬜ | Read from stock boot.img |
| **Determine bootloader unlock status** (open question Q1) | T3.3 | ⛔ | **Gating** — can we flash at all? |
| Flash custom boot.img (fastboot/download mode) | T3.4 | ⬜ | Keep stock boot.img safe for recovery |
| Verify device boots + WiFi + display + touch | T3.5 | ⬜ | Use scrcpy to observe |

**Phase 3 exit criteria:** Device boots our rebuilt kernel with core hardware working.

**Decision gate G2:** *Can the bootloader be unlocked / is flashing allowed?* If **no**,
Route A cannot flash; pivot fully to Route B (userland on stock Android). **Resolve T3.3
/Q1 before investing in T3.1/T3.4.**

**⚠️ Bricking risk:** Always keep the stock `boot.img` and a working recovery path.
Flash via fastboot, never raw-write to partitions. This is the highest-risk phase.

---

## 7. Phase 4 — Linux userland on device ⬜ NOT STARTED

**Goal:** Get a real Linux distribution (with `apt`) running on the tablet.

Two sub-routes (choose based on Phase 3 outcome and root access):

| Task | ID | Status | Notes |
|------|----|--------|-------|
| Determine root access (open question Q3) | T4.1 | ⬜ | Gates chroot vs proot |
| **Route B-a:** proot Debian/Ubuntu (no root) via Termux | T4.2 | ⬜ | Safest, slower; works on stock Android |
| **Route B-b:** chroot Debian armhf (needs root) | T4.3 | ⬜ | Faster, full `/proc`; needs root |
| **Route A rootfs:** boot a Linux rootfs with our kernel | T4.4 | ⬜ | Only if Phase 3 succeeded; most "real Linux" |
| Verify `apt update && apt install` works | T4.5 | ⬜ | The "package support" success criterion |

**Phase 4 exit criteria:** A Linux userland with working package installation.

---

## 8. Phase 5 — Kernel customization (modules & drivers) ⬜ NOT STARTED

**Goal:** Fulfill the *spirit* of the original request — enable loadable modules and
control drivers.

| Task | ID | Status | Notes |
|------|----|--------|-------|
| Enable `CONFIG_MODULES=y` in the build config | T5.1 | ⬜ | Currently `# CONFIG_MODULES is not set` (F5) |
| Rebuild kernel with module support | T5.2 | ⬜ | Requires Phase 2 toolchain |
| Convert a chosen driver from `=y` to `=m` | T5.3 | ⬜ | Pick a low-risk driver first |
| Verify `insmod`/`modprobe` load it on-device | T5.4 | ⬜ | Proves the module path works end-to-end |
| Document the module build/flash workflow | T5.5 | ⬜ | Reproducible steps |

**Phase 5 exit criteria:** At least one out-of-tree-built `.ko` loads on the device.
This is the point where "side-load kernel modules" becomes *true* — by us creating them.

---

## 9. Phase 6 — (Stretch) Native mainline exploration ❌ ABANDONED

**Status:** Abandoned per F11 (no MT8127 device tree, no Utgard GPU driver, no CONSYS
WiFi driver). Revisit **only** if upstream support appears or as a pure learning
exercise with no expectation of GPU/WiFi. Not tracked further.

---

## 10. Master milestone tracker

| Milestone | Definition of done | Depends on | Status |
|-----------|--------------------|-----------|--------|
| **M0 — Understood** | Device + source fully characterized & documented | — | ✅ |
| **M1 — Can build** | Stock kernel compiles in our Linux env | Phase 1 | ⬜ |
| **M2 — Can boot** | Rebuilt kernel boots on device | M1, G2 | ⬜ |
| **M3 — Can use Linux** | `apt`-installable Linux userland running | M2 *or* Route B | ⬜ |
| **M4 — Can extend** | A self-built `.ko` module loads on device | M2 | ⬜ |

**Project "success" = M0 + (M3 via any route) + ideally M4.** (See charter §6.)

---

## 11. Risk register (live)

| Risk | Likelihood | Impact | Mitigation | Status |
|------|-----------|--------|------------|--------|
| Bootloader not unlockable | Medium | Kills Route A flashing | Pivot to Route B (proot) | Open (Q1/T3.3) |
| Bricking during flash | Medium | Device unusable | Keep stock images; fastboot only; recovery plan | Managed (Phase 3) |
| Toolchain/version mismatch | High | Build fails | Pin gcc 4.8-era toolchain in WSL2 | Open (T1.3) |
| No Linux env on machine | Medium | Blocks Route A | Provision WSL2/VM | Open (Q2/T1.1) |
| WiFi driver missing after rebuild | Low | No wireless | Source has CONSYS_8127 driver; verify config | Low risk (F8) |
| Effort exceeds payoff | Medium | Project stalls | Phase gating; stop at any usable milestone | Managed |

---

## 12. Immediate next actions (ordered)

1. **T1.1 / Q2** — Check whether WSL2 or a Linux host is available. *(Unblocks everything.)*
2. **T3.3 / Q1** — Research TB3-710F bootloader unlock method. *(Gates Route A flashing.)*
3. **T4.1 / Q3** — Check device root status. *(Chooses Route B sub-route.)*
4. **T1.3** — Source/pin an ARM cross-toolchain compatible with kernel 3.10 / gcc 4.8.
5. **T2.1** — First baseline kernel build attempt.

> Update this document's status markers (⬜/🟨/✅/⛔/❌) as tasks complete, and append
> entries to `08-worklog.md`.