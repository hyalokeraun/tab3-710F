#!/usr/bin/env python3
"""verify_src.py -- verify the extracted Lenovo source tree against the tar
listing, using \\\\?\\ long-path prefixes so deep AOSP paths are walkable."""
import os

TREE = r"D:\vibe_coding\lenovo_tab\extracted\src\tree\Andy-lite-wifi-OSC"
PATHS = r"D:\vibe_coding\lenovo_tab\extracted\src_paths.txt"
OUT = r"D:\vibe_coding\lenovo_tab\extracted\src_verify.txt"

with open(PATHS, encoding="utf-8", errors="replace") as f:
    tar_entries = {ln.rstrip("\n") for ln in f if ln.startswith("Andy-lite-wifi-OSC\\")}

actual = set()
root = "\\\\?\\" + TREE
for r, dirs, files in os.walk(root):
    for name in files + dirs:
        rel = os.path.relpath(os.path.join(r, name), root)
        actual.add("Andy-lite-wifi-OSC\\" + rel.replace("/", os.sep))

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
    kmiss = [m for m in missing if "\\kernel-3.10\\" in m or m.endswith("kernel-3.10")]
    f.write(f"\nkernel-3.10 missing: {len(kmiss)}\n")
    for m in kmiss:
        f.write(f"  KMISS {m}\n")

print(f"tar={len(tar_entries)} disk={len(actual)} missing={len(missing)} "
      f"kernel_missing={len(kmiss)} -> {OUT}")