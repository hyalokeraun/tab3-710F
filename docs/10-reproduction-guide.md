# 10 — Reproduction Guide (bare Linux → built kernel → release)

> **Purpose:** every command needed to reproduce milestone **M1** (stock vendor kernel
> 3.10.54 built from source) from scratch, plus provenance, troubleshooting, and the
> publication/resume handoff. Written 2026-12-15 for the publication freeze.
> **Executable companions:** `scripts/setup_build_env.sh`, `scripts/build_kernel.sh`,
> `scripts/make_release_assets.sh` (each supports `--check` / regeneration).
> **Status at writing:** project paused at M1; device phase (Q1/Q3) needs the tablet.

---

## 0. Prerequisites

| Need | Value |
|------|-------|
| Host OS | Linux (developed on Arch; any distro with rootless **podman** works) |
| Host tools | `podman`, `git`, `python3`, `tar`, `sha256sum` — **no** host compiler needed |
| RAM | ≥4 GB recommended; the build runs at **`-j2`** (a `-j4` build OOMs at the xzkern/zImage stage on 3.7 GiB hosts — see §6) |
| Disk | ~10 GB free (tar 276 MB + tree ~2.8 GB + build outputs) |

## 1. Provenance — where the input artifacts come from

| Artifact | Size | Origin |
|----------|------|--------|
| `lenovo_tab3_7_essential_201601.tar.bz2` | 276 MB → 1.23 GB tar | Lenovo **official GPL source release** (Jan 2016, MediaTek "Andy" drop) for this exact board (F10). Supplied by the project owner, who has kept a **safe backup** (confirmed 2026-12-15). Exact download URL never recorded — canonical portal: `https://pcsupport.lenovo.com/<locale>/support/gpl` (blocks non-browser fetches; use a browser). |
| `Stock_ROM/TB3_710F_S000028_170316_ROW_DCC_SVC/` | 1.7 GB | Stock firmware (SP Flash Tool scatter layout), build `S000028` (2017-03-16). Supplied by the project owner, who has kept a **safe backup** (confirmed 2026-12-15). URL never recorded. |
| `platform-tools-latest-windows.zip` | — | Google Android developer site (Windows copy kept for history; Linux: `sudo pacman -S android-tools`) |
| `scrcpy-win64-v5.0.1/` | — | Genymobile GitHub releases (Windows copy kept for history; Linux: `sudo pacman -S scrcpy`) |

SHA-256 for all of the above: **`docs/checksums.sha256`** (also lists regenerable
intermediates and their generator scripts).

## 2. Extract the source tree

```bash
mkdir -p extracted/src/tree
tar xjf lenovo_tab3_7_essential_201601.tar.bz2 -C extracted/src/tree/
python3 tools/verify_src.py        # acceptance test: 85,403 / 85,403 (100%)
```

Expect tar warnings about **25 unextractable symlink members** — that is the archive
defect **F13** (Lenovo's own tar; Dec-2015 symlinks collide with Sep-2015 real files).
Evidence: `extracted/src/archive_defect_symlinks.txt`. The acceptance test is
`verify_src.py` = 100%, not tar's exit code.

### Stock-ROM binary extraction (analysis artifacts)

```bash
# system.img (Android sparse) -> raw ext4 image:
python3 scripts/sparse2raw.py \
  Stock_ROM/TB3_710F_S000028_170316_ROW_DCC_SVC/system.img \
  extracted/raw/system.raw.img
# boot / recovery images -> kernel + ramdisk splits:
python3 scripts/bootimg_split.py Stock_ROM/TB3_710F_S000028_170316_ROW_DCC_SVC/boot.img \
  --outdir extracted/boot/
python3 scripts/bootimg_split.py Stock_ROM/TB3_710F_S000028_170316_ROW_DCC_SVC/recovery.img \
  --outdir extracted/boot/
# XZ-decompress the stock kernel (real stream starts at offset 0x3bfc — F6/A10):
python3 -c "import lzma; d=open('extracted/boot/boot.kernel','rb').read(); open('extracted/boot/boot.kernel.decomp','wb').write(lzma.decompress(d[0x3bfc:]))"
```

Acceptance test: `sha256sum -c docs/checksums.sha256` — every `extracted/*` entry
must match (re-verified byte-exact on 2026-12-15, post-freeze).

## 3. Build environment (pinned container — D10)

Automated: `scripts/setup_build_env.sh` (idempotent; `--check` inspects state).
Manual equivalent (trusty quirks encoded — see §6):

```bash
podman pull docker.io/library/ubuntu:14.04
podman run -dit --name tab3build -v "$PWD":"$PWD" docker.io/library/ubuntu:14.04 sleep infinity
podman exec tab3build bash -c 'rm -f /etc/apt/sources.list.d/*'   # ESM lists 404 on EOL trusty
podman exec tab3build apt-get update                              # archive.ubuntu.com serves trusty
podman exec tab3build apt-get install -y build-essential gcc-arm-linux-gnueabihf bc bison flex libssl-dev
podman exec tab3build arm-linux-gnueabihf-gcc --version           # expect 4.8.4
```

**Preservation snapshot** (the toolchain otherwise lives only in the container layer):

```bash
podman commit tab3build localhost/tab3build:trusty-gcc48-m1        # 437 MB image, exists since 2026-12-15
```

Verified end-to-end 2026-12-15: `setup_build_env.sh` rebuilds an identical toolchain
from bare `ubuntu:14.04` in a throwaway container (exit 0; the exact build command
then recompiled the F14 driver objects there).

## 4. Kernel build (the M1 recipe)

```bash
scripts/build_kernel.sh              # or manually, inside the container:
cd extracted/src/tree/Andy-lite-wifi-OSC/kernel-3.10
make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- hq8127_tb_b2b_l_defconfig
sha256sum .config                    # expect 4eb07d623de16e94... (== vendor out1/.config, T2.3)
make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- MTK_PROJECT=hq8127_tb_b2b_l -j2
```

- `MTK_PROJECT=hq8127_tb_b2b_l` **and** the restored `hq8127_tb_b2b_l_mtk_cust.mak`
  (tracked in git, force-added past the `extracted/` ignore) are **required** — F14.
- **`-j2`, never `-j4`** on small-RAM hosts (OOM at `piggy.xzkern`, §6).
- Full build time: roughly 30–60 min at `-j2` depending on host.

## 5. Verification (M1 acceptance)

```bash
cat include/generated/utsrelease.h         # #define UTS_RELEASE "3.10.54"
file arch/arm/boot/zImage                  # Linux kernel ARM boot executable zImage (<v3.17), little-endian
strings vmlinux | grep -m1 "Linux version"
# Linux version 3.10.54 (...) (gcc version 4.8.4 (Ubuntu/Linaro 4.8.4-2ubuntu1~14.04.1) ) #1 SMP PREEMPT ...
sha256sum -c docs/checksums.sha256         # run from repo root, for blobs you possess
```

M1 release hashes (zImage `ea5dceb0…`, vmlinux `be9983b9…`) are in
`docs/checksums.sha256`. **Note:** kernel builds embed a timestamp, so a fresh rebuild
will NOT match byte-for-byte — the hashes identify the published M1 artifacts.

## 6. Troubleshooting appendix (every trap actually hit)

| Symptom | Cause | Fix |
|---------|-------|-----|
| `fatal error: cust_gpio_usage.h: No such file or directory` in `drivers/misc/huaqin/hardwareinfo/` | **F14**: lite GPL release omits the generated per-project glue `hq8127_tb_b2b_l_mtk_cust.mak` | File is tracked in git; also pass `MTK_PROJECT=hq8127_tb_b2b_l`. **Do not** make the glue use `CONFIG_*` vars — `include/config/auto.conf` is parsed at Makefile line 546, *after* the glue is included at line 393 (paths must be hardcoded) |
| Build dies in `arch/arm/boot/compressed/` with `wait: No child processes. Stop.` / `Deleting file piggy.xzkern` | **OOM** (xzkern/lzma stage; 3.7 GiB host at `-j4`) | Re-run at `-j2` (or `-j1`); add swap if needed. Incremental resume is safe |
| `apt-get update` fails (404 on `esm.ubuntu.com`) | EOL-trusty ESM list baked into the base image | `rm -f /etc/apt/sources.list.d/*`; trusty is served by **archive.ubuntu.com** (NOT old-releases) |
| tar reports errors/skips while extracting the GPL tar | **F13**: 25 broken-symlink members in Lenovo's own archive | Expected; accept via `tools/verify_src.py` = 100% |
| `podman exec`: "can only create exec sessions on running containers" | Container stopped | `podman start tab3build` first (the scripts do this automatically) |
| Host gcc fails mysteriously on 3.10 sources | Host toolchain too new (Arch ships gcc 16) | Always build inside `tab3build` (gcc 4.8.4) — D10 |

## 7. When you resume (device phase — needs the physical tablet)

1. **Q1 (gating):** install mtkclient in a venv (`docs/09` Layer 2 has the plan), add
   udev rules, enter BROM (vol± + power), `mtk.py info` → confirm MT8127, then
   **read back the stock `boot` partition as a backup** (D11).
2. **Q3:** root-status check on device.
3. **T3.1/T3.2:** extend `scripts/bootimg_split.py` with a repack path; preserve stock
   header params (page size, base, cmdline) — stock `boot.img`/`recovery.img` ship in
   the v0.1.0-m1 release assets as references.
4. **Phase 5 (M4):** `CONFIG_MODULES=y` rebuild; first module candidate = convert
   `drivers/misc/huaqin/hardwareinfo` to `=m` (small, self-contained — the F14 driver).
5. Mainline kernel remains a dead end (F11 re-verified 2026-12-15; correction A11).

Full task tracking: `docs/05-project-plan.md` §12.

## 8. Publication (GitHub) handoff

> **Status: DONE 2026-12-15** — repo live at `github.com/hyalokeraun/tab3-710F`;
> `main` + tag `v0.1.0-m1` pushed (remote HEAD `64c9c11`); release assets uploaded
> by the owner from `release-staging/`. Commands below kept for reference.

Repo text lives in git; binaries do **not** (D12). **Execution: project owner**
(2026-12-15 decision — owner creates the GitHub repo and pushes). Release assets are
staged by
`scripts/make_release_assets.sh` into `release-staging/` (gitignored, regenerable):
`zImage`, `vmlinux`, stock boot-image splits, stock `boot.img`/`recovery.img`,
`m1-build-metadata.tar.gz` (`.config`, `Module.symvers`, `utsrelease.h`, version
string, MT8127 scatter file, all four build logs), `SHA256SUMS.txt`, release notes.

```bash
# Repo created by the owner 2026-12-15: https://github.com/hyalokeraun/tab3-710F
# (remote pre-configured; the machine SSH key ~/.ssh/id_ed25519 must be registered
#  in GitHub -> Settings -> SSH and GPG keys — recorded in docs/09-installed-software.md)
git push -u origin main
git push origin v0.1.0-m1
# Release assets (gh CLI: sudo pacman -S github-cli && gh auth login):
gh release create v0.1.0-m1 release-staging/zImage release-staging/vmlinux \
    release-staging/boot.kernel release-staging/boot.kernel.decomp \
    release-staging/boot.ramdisk.cpio release-staging/recovery.kernel \
    release-staging/recovery.ramdisk.cpio release-staging/stock-boot.img \
    release-staging/stock-recovery.img release-staging/m1-build-metadata.tar.gz \
    release-staging/SHA256SUMS.txt \
    --title "M1 — baseline kernel 3.10.54 (frozen 2026-12-15)" \
    --notes-file release-staging/RELEASE-NOTES-v0.1.0-m1.md
# Toolchain image: intentionally NOT published (owner decision 2026-12-15).
# It stays local as localhost/tab3build:trusty-gcc48-m1 and can always be rebuilt
# from scratch with scripts/setup_build_env.sh (verified end-to-end from bare
# ubuntu:14.04 — identical toolchain, see §3).
```

No-`gh` fallback: push with the two `git push` commands above, then create a Release
from tag `v0.1.0-m1` in the web UI and upload `release-staging/*` there (paste
`RELEASE-NOTES-v0.1.0-m1.md` into the description).