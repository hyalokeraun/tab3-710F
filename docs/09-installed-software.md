# 09 — Installed Software Manifest (reversibility record)

> **Purpose:** every piece of software added to this machine for this project, with
> exact install provenance and exact uninstall commands. Written 2026-12-15 during
> the Windows→Linux migration session. Keep this file up to date whenever something
> new is installed.
>
> **Design principle:** everything lives in isolated layers (podman container,
> Python venvs) so uninstalling is trivial. The only host-level changes are the
> git repo (project-local) and, optionally, three pacman packages.

---

## Layer 0 — Host (Arch Linux): no pacman packages; one SSH keypair (freeze addition)

No pacman packages were installed during the migration session. The kernel build
runs entirely inside the podman container (Layer 1), so the host needs **no**
build toolchain at all.

**SSH keypair (added 2026-12-15, publication push):** `~/.ssh/id_ed25519` + `.pub`
(ed25519, no passphrase, comment `rhn@lunar-tab3linux`), generated for pushing to
`github.com:hyalokeraun/tab3-710F`. The public half is registered in GitHub →
Settings → SSH and GPG keys. Remove: `rm ~/.ssh/id_ed25519 ~/.ssh/id_ed25519.pub`
and revoke the key on GitHub. `~/.ssh/known_hosts` gained github.com's host key
(fingerprint `SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU` — matches
GitHub's published ED25519 value, verified genuine).

**Pending (user-run, optional, for device-interaction phases only):**

| Package | Why | Install | Uninstall |
|---------|-----|---------|-----------|
| `bc` | (only needed if ever building on the host — NOT needed now) | `sudo pacman -S bc` | `sudo pacman -R bc` |
| `android-tools` | adb/fastboot for the physical tablet (Phase 3/4) | `sudo pacman -S android-tools` | `sudo pacman -R android-tools` |
| `scrcpy` | screen-mirroring the tablet (replaces `scrcpy-win64-v5.0.1/`) | `sudo pacman -S scrcpy` | `sudo pacman -R scrcpy` |

If installed together, remove with one command: `sudo pacman -R bc android-tools scrcpy`
(then `sudo pacman -Qtdq` lists any now-orphaned deps; review before `sudo pacman -Rns` them).

## Layer 1 — Podman container `tab3build` (the build environment)

Everything below lives inside the container's filesystem — **the host has no
trace of it**. Removing the container/image removes all of it.

| Item | Value |
|------|-------|
| Image | `docker.io/library/ubuntu:14.04` (ID `13b66b487594`, pulled 2026-12-15) |
| Snapshot image | `localhost/tab3build:trusty-gcc48-m1` (437 MB, committed 2026-12-15) — preserves the installed toolchain independently of the container. **Not published** (owner decision 2026-12-15): rebuild from scratch anytime with `scripts/setup_build_env.sh` — verified end-to-end from bare `ubuntu:14.04` (identical toolchain) |
| Container name | `tab3build` |
| Mount | `/home/rhn/programming/projects/lenovo_tab` → same path inside container |
| Why Ubuntu 14.04 | trusty ships **gcc 4.8.4** — the exact era Lenovo used ("gcc 4.8", F6). Host Arch has gcc 16, which cannot build a 3.10 kernel. |
| EOL handling | `sources.list` rewritten to `archive.ubuntu.com` (trusty is still hosted there; it is NOT on old-releases.ubuntu.com). The base image's `esm.ubuntu.com` list was deleted (it 404s for EOL trusty). |

**Packages installed inside the container (apt "manual" set):**
`build-essential`, `gcc-arm-linux-gnueabihf`, `bc`, `bison`, `flex`, `libssl-dev`
(plus their dependencies and the base image contents).

**Effective toolchain versions (verified 2026-12-15):**

| Tool | Version |
|------|---------|
| `gcc` (host, in container) | 4.8.4-2ubuntu1~14.04.4 |
| `arm-linux-gnueabihf-gcc` (cross) | 4.8.4-2ubuntu1~14.04.1 |
| `arm-linux-gnueabihf-ld` (binutils) | 2.24 |
| `make` | 3.81 |
| `bc` / `bison` / `flex` | 1.06.95 / 3.0.2 / 2.5.35 |

**Uninstall (complete):**
```bash
podman stop tab3build
podman rm tab3build
podman rmi localhost/tab3build:trusty-gcc48-m1   # the preservation snapshot
podman rmi docker.io/library/ubuntu:14.04
podman system prune -f        # optional: clear dangling layers/cache
```

## Layer 2 — mtkclient (NOT yet installed; planned for the device phase)

Planned install method: **Python venv** (isolated) + udev rules.

| Item | Planned value | Uninstall |
|------|---------------|-----------|
| venv | `~/.venv-mtkclient` (or project-local `tools/.venv/`) | `rm -rf` the directory — all pip packages vanish with it |
| udev rules | copy of mtkclient's `Setup/Linux/*.rules` → `/etc/udev/rules.d/` | `sudo rm /etc/udev/rules.d/<the mtk rules files>` + `sudo udevadm control --reload` |
| User groups | `dialout`, `plugdev` (for USB access) | `sudo gpasswd -d $USER dialout; sudo gpasswd -d $USER plugdev` |
| pacman deps | `libusb`, `fuse2` (if not already present) | `sudo pacman -R libusb fuse2` |

## Layer 3 — Project-local files created by the session (data, not software)

| File | What | Reversible by |
|------|------|---------------|
| `.gitignore` | excludes large blobs from git | delete file |
| `docs/checksums.sha256` | SHA-256 manifest of original/large artifacts | delete file |
| `docs/09-installed-software.md` | this file | delete file |
| `tools/verify_src.py` | rewritten for Linux (old Windows version preserved in git history, commit `3bdee24`) | `git checkout 3bdee24 -- tools/verify_src.py` |
| `extracted/src/reextract.log`, `extracted/src/tar_listing.txt`, `extracted/src/archive_defect_symlinks.txt` | re-extraction records (F13 evidence) | delete files |
| Kernel build artifacts under `extracted/src/tree/.../kernel-3.10/` | Phase 2 baseline build output | `make mrproper` in the kernel dir, or re-extract the tar |
| `docs/build-logs/*.log` | build evidence copies (F14 failure / OOM / success) | delete files |
| `docs/10-reproduction-guide.md`, `scripts/setup_build_env.sh`, `scripts/build_kernel.sh`, `scripts/make_release_assets.sh`, `LICENSE` | publication-freeze additions | delete files |
| `release-staging/` | regenerable release assets | delete dir; `scripts/make_release_assets.sh` recreates it |
| `.git/` repo | version control | `rm -rf .git` (destroys history!) |

**Git identity note:** repo-local `user.name=rhn`, `user.email=rhn@lunar` are
placeholders set during init. Change with:
`git config user.name "Your Name"; git config user.email "you@example.com"`.

## Full teardown (order matters)

```bash
cd /home/rhn/programming/projects/lenovo_tab

# 1. Build container + image (removes ALL toolchain software)
podman stop tab3build && podman rm tab3build
podman rmi localhost/tab3build:trusty-gcc48-m1 docker.io/library/ubuntu:14.04

# 2. mtkclient (when installed): delete venv dir, remove udev rules, leave groups
rm -rf ~/.venv-mtkclient
sudo rm -f /etc/udev/rules.d/*mtk*   # adjust to actual rule filenames
sudo udevadm control --reload

# 3. Host artifacts
rm -f ~/.ssh/id_ed25519 ~/.ssh/id_ed25519.pub   # also revoke the key on GitHub

# 4. Host packages (only if the pending Layer-0 installs were done)
sudo pacman -R bc android-tools scrcpy   # errors if not installed; harmless
sudo pacman -Qtdq   # review orphans, then: sudo pacman -Rns <orphans>

# 4. Optional: project data & git history
# rm -rf .git                    # ONLY if you truly want no version control
# rm -f docs/checksums.sha256 .gitignore docs/09-installed-software.md
```

**What is NOT removable this way (pre-existing project data):** `Stock_ROM/`,
`extracted/raw/`, `extracted/boot/`, `lenovo_tab3_7_essential_201601.tar.bz2`,
`extracted/src/lenovo_tab3_7_essential_201601.tar`, `scrcpy-win64-v5.0.1/`,
`platform-tools-latest-windows.zip` — these existed before this session (see
`docs/checksums.sha256`).