# 06 — Decision Log

Architecture/Project Decision Records (ADR-style). Each entry: **Context → Decision →
Status → Consequences.** Decisions are numbered **D1, D2, …**. This is the "why we did
it this way" record, complementary to `03-assumptions` (the "what we got wrong" record).

---

## D1. Build dependency-free Python tooling instead of using Linux binaries

- **Context:** The natural tools for this work (`simg2img`, `mkbootimg`, `debugfs`,
  `mount`, `file`) are Linux-only and awkward on the Windows host. Pulling in a Cygwin/
  WSL layer early would add friction before we even understood the device.
- **Decision:** Write **pure-Python 3, stdlib-only** tools (`struct`, `gzip`, `lzma`,
  `tarfile`, `os`, `re`, `hashlib`) for every inspection/conversion task.
- **Status:** ✅ Adopted (all of `scripts/` and `tools/`).
- **Consequences:** (+) Fully portable, reproducible, no install friction, every byte
  offset is explicit and auditable. (−) Slower to write than calling `debugfs`; we had
  to discover ext4/sparse/boot-img layouts ourselves (which surfaced bugs A2/A3/A5 —
  but also deep understanding).

## D2. Verify empirically; never trust a spec or a "typical" value

- **Context:** Early ext4 parsing bugs came from reading the spec loosely and from
  assuming "MediaTek kernels are 3.4.x" (A4). Both produced wrong answers.
- **Decision:** Adopt a rule — **confirm every structural assumption against real bytes
  from the image** (e.g., hexdump inode 2, try all magic-number candidates, compare
  SHA-256 of configs).
- **Status:** ✅ Adopted (F0, V1–V5, A10).
- **Consequences:** (+) High confidence; caught multiple silent errors. (−) More
  upfront effort (probes). Net win.

## D3. Redirect from "extract kernel modules" to "rebuild kernel from source"

- **Context:** The original goal assumed extractable `.ko` modules. F5 proved there are
  none and the kernel can't load any (`CONFIG_MODULES` not set).
- **Decision:** Restate the goal as **rebuilding the kernel from Lenovo's GPL source**,
  enabling modules and controlling drivers ourselves.
- **Status:** ✅ Adopted (charter §3.2, F5, F10, plan Phases 2/5).
- **Consequences:** (+) An achievable path to the *spirit* of the request (module
  control). (−) Higher effort than copying files; requires a Linux build environment.

## D4. Prefer the vendor kernel over mainline Linux

- **Context:** F11 established mainline Linux has no MT8127 DT, no Mali-Utgard GPU
  driver, and no CONSYS_8127 WiFi driver.
- **Decision:** Base the effort on the **vendor 3.10.54 kernel** (which has working
  drivers for all hardware), not an upstream kernel.
- **Status:** ✅ Adopted (plan Route A; Phase 6 mainline abandoned).
- **Consequences:** (+) Hardware keeps working (WiFi/GPU/display). (−) Kernel updates
  are manual/source-based, not `apt`-driven; we're tied to a 3.10 vendor tree.

## D5. Pursue two parallel routes (A: kernel rebuild, B: userland-on-Android)

- **Context:** Route A (rebuild+flash) is the "real" goal but is gated by bootloader
  unlock (Q1) and a Linux build env (Q2). Route B (proot/chroot Linux on stock Android)
  delivers `apt` quickly with less risk.
- **Decision:** Plan **both**; start B-a (proot, no root) for fast safe value while A
  proceeds. Sequence by gating questions.
- **Status:** 🟨 Planned (plan §1, §12).
- **Consequences:** (+) Something usable early; de-risks. (−) Two tracks to manage.

## D6. Have programs write output files; avoid PowerShell redirection

- **Context:** A6/F12 — `>` redirection garbled output (UTF-16) and some commands
  returned empty.
- **Decision:** All tools that emit text **write the file themselves in Python**
  (UTF-8), e.g. `list_modules.py`, `verify_src.py`, `rescue_case_variants.py`.
- **Status:** ✅ Adopted (convention).
- **Consequences:** (+) Reliable, correctly-encoded outputs. (−) Slightly more code per
  tool. Worth it.

## D7. Extract source with 7-Zip + a case-variant rescue step (not Explorer)

- **Context:** A8 — Explorer failed on "protected names"; real causes were case
  collisions (49 pairs) and long paths.
- **Decision:** Use **7-Zip** (long-path aware) for the bulk extract, then
  **`rescue_case_variants.py`** to recover the skipped case-twins into a side folder,
  content-verified.
- **Status:** ✅ Adopted (F10, A8; 99.94% completeness).
- **Consequences:** (+) Near-complete tree with nothing silently lost. (−) Case-variants
  live in a separate folder (`extracted/src/case_variants/`), not in-place.

## D8. Build an UNMODIFIED baseline kernel before any changes

- **Context:** Combining "is the toolchain right?" with "is my config change right?"
  makes build failures ambiguous.
- **Decision:** Phase 2 builds the **stock config** first; only Phase 5 changes it
  (`CONFIG_MODULES=y`, driver `=y`→`=m`).
- **Status:** 🟨 Planned (plan §5, §8).
- **Consequences:** (+) Clean isolation of environment vs. change problems. (−) One
  extra build step. Worth it.

## D9. Defer bootloader-unlock and root questions as explicit gates (don't assume)

- **Context:** Q1 (can we flash?) and Q3 (is it rooted?) determine which routes are
  even possible. Assuming either way risks wasted work or bricking.
- **Decision:** Treat them as **decision gates** (G2, T3.3, T4.1) to resolve *before*
  committing to flashing or chroot work.
- **Status:** ⬜ Open (plan §6, §7, §12).
- **Consequences:** (+) Prevents bricking and dead-ends. (−) Progress on Route A is
  blocked until Q1 is answered.

## D10. Pinned build container: rootless podman + Ubuntu 14.04 (gcc 4.8.4)

- **Context:** The host is Arch Linux with gcc 16 — far too new to build a 3.10 kernel
  (the risk-register item "toolchain/version mismatch", rated High). Lenovo built with
  "gcc 4.8". Alternatives considered: Linaro 4.9 tarball on the host (host-gcc-16 would
  still break kernel build scripts), crosstool-NG custom build (hours, glibc bootstrap
  pitfalls), host `gcc48` AUR packages (unmaintained).
- **Decision:** Build inside a **rootless podman container from `ubuntu:14.04`** (trusty):
  gcc 4.8.4 host + `gcc-arm-linux-gnueabihf` 4.8.4 cross, make 3.81, binutils 2.24 —
  the exact era. Fully isolated, trivially removable (`docs/09-installed-software.md`),
  reproducible (one image + one apt command). trusty is still served by
  archive.ubuntu.com (it is NOT on old-releases.ubuntu.com — verified 2026-12-15).
- **Status:** ✅ Adopted (Phase 1 complete; baseline build running with it).
- **Consequences:** (+) Zero host pollution; exact toolchain era; uninstall = `podman rm`.
  (−) EOL distro (frozen packages — fine for a build env); one more layer to understand.
  Optional follow-up: build a custom kernel-only gcc toolchain (no glibc needed for kernel
  builds) to remove the archive dependency permanently.

## D11. mtkclient as the flashing/unlock path (Q1)

- **Context:** Q1 (can we flash a custom boot.img?) gated all of Route A. The traditional
  MediaTek path is SP Flash Tool — **Windows-only**. The device is MT8127 (BROM-era chip,
  pre-DA-auth hardening).
- **Decision:** Use **mtkclient** (GPL-3.0, Linux-native): BROM mode via vol±+power USB
  connect; read back the stock `boot` partition as a backup *before* any custom flash;
  flash via `writea`/`w`. No traditional bootloader-unlock command needed — BROM-level
  access supersedes it. Verify empirically with `mtk.py info` when the tablet is available.
- **Status:** 🟨 Planned — install deferred to the device-interaction phase (needs USB +
  udev rules; see `09-installed-software.md` Layer 2).
- **Consequences:** (+) Entire flash path stays on Linux; backup/restore built in
  (anti-brick). (−) Requires physical access + one-time sudo for udev rules; MT8127
  support to be confirmed on-device.

## D12. Git for source-of-truth files; blobs stay out of git (checksummed instead)

- **Context:** User asked for version control, then whether the large binary blobs
  (stock ROM ~3.5 GB, GPL tar 1.2 GB, raw image 2 GB) should be saved in git too.
- **Decision:** `git init` on the project; track **docs/, scripts/, tools/, .gitignore,
  .gitattributes, checksums** only. Blobs are **gitignored** (git history is permanent —
  a 2 GB image could never be removed later) but protected by a tracked
  **SHA-256 manifest** (`docs/checksums.sha256`) + this docs set as the reference for
  any external backup the user makes. Repo-local placeholder identity (`rhn <rhn@lunar>`)
  — user to replace.
- **Status:** ✅ Adopted (2026-12-15).
- **Consequences:** (+) Full history/diffs/reverts of everything textual; tiny repo;
  blob integrity verifiable. (−) Blobs need a separate backup strategy (external drive /
  cloud) — manifest makes that safe to do.

---

## Decision index

| ID | Decision | Status |
|----|----------|--------|
| D1 | Pure-Python stdlib tooling | ✅ |
| D2 | Verify empirically | ✅ |
| D3 | Rebuild-from-source instead of extract-modules | ✅ |
| D4 | Vendor kernel over mainline | ✅ |
| D5 | Two parallel routes (A/B) | 🟨 |
| D6 | Python writes output files | ✅ |
| D7 | 7-Zip + case-variant rescue | ✅ |
| D8 | Unmodified baseline build first | 🟨 |
| D9 | Gate on unlock/root questions | ⬜ |
| D10 | Pinned podman trusty container (gcc 4.8.4) | ✅ |
| D11 | mtkclient as flashing path | 🟨 |
| D12 | Git for text; blobs checksummed, not committed | ✅ |