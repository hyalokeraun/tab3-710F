#!/usr/bin/env python3
"""verify_src.py -- verify the extracted Lenovo source tree against the tar
listing.

Linux version (2026-12-15): native POSIX paths; the tar member list is read
directly from the archive with stdlib tarfile (no separate paths file, no
Windows \\\\?\\ long-path prefix -- Linux has no MAX_PATH limit).
The original Windows version is preserved in git history (commit 3bdee24).
"""
import os
import sys
import tarfile

BASE = "/home/rhn/programming/projects/lenovo_tab"
TREE = os.path.join(BASE, "extracted/src/tree/Andy-lite-wifi-OSC")
TAR = os.path.join(BASE, "extracted/src/lenovo_tab3_7_essential_201601.tar")
OUT = os.path.join(BASE, "extracted/src_verify.txt")

# Tar member list, normalized to posix-style relative paths.
with tarfile.open(TAR, "r:") as tf:
    tar_entries = {m.name.replace("\\", "/").rstrip("/")
                   for m in tf.getmembers()}
# The archive's own root directory member is not a child of TREE, so it can
# never appear in the on-disk walk; exclude it from the comparison.
tar_entries.discard("Andy-lite-wifi-OSC")

# What is actually on disk (files + dirs; symlinks land in one of those
# lists via os.walk, with broken symlinks counted as files).
actual = set()
root = TREE
for r, dirs, files in os.walk(root):
    for name in files + dirs:
        rel = os.path.relpath(os.path.join(r, name), root)
        actual.add("Andy-lite-wifi-OSC/" + rel.replace(os.sep, "/"))

missing = sorted(tar_entries - actual)
extra = sorted(actual - tar_entries)

with open(OUT, "w", encoding="utf-8") as f:
    f.write(f"tar entries:    {len(tar_entries)}\n")
    f.write(f"on disk:        {len(actual)}\n")
    f.write(f"missing:        {len(missing)}\n")
    for m in missing:
        f.write(f"  MISS {m}\n")
    f.write(f"extra:          {len(extra)}\n")
    for e in extra[:50]:
        f.write(f"  EXTRA {e}\n")

    # Kernel-only view: what actually matters for the project
    kmiss = [m for m in missing if "/kernel-3.10/" in m or m.endswith("kernel-3.10")]
    f.write(f"\nkernel-3.10 missing: {len(kmiss)}\n")
    for m in kmiss:
        f.write(f"  KMISS {m}\n")

print(f"tar={len(tar_entries)} disk={len(actual)} missing={len(missing)} "
      f"kernel_missing={len(kmiss)} -> {OUT}")
sys.exit(0 if not missing else 1)