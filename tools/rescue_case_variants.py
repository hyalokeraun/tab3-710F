#!/usr/bin/env python3
"""rescue_case_variants.py -- extract the case-collided tar members that
Windows could not create alongside their same-path twin. Each skipped
variant is written under extracted/src/case_variants/ preserving its full
relative path, so nothing from Lenovo's release is silently lost."""
import hashlib
import os
import tarfile

TAR = r"D:\vibe_coding\lenovo_tab\extracted\src\lenovo_tab3_7_essential_201601.tar"
TREE = r"D:\vibe_coding\lenovo_tab\extracted\src\tree"
OUT = r"D:\vibe_coding\lenovo_tab\extracted\src\case_variants"
LOG = r"D:\vibe_coding\lenovo_tab\extracted\case_variants_log.txt"

import collections

with tarfile.open(TAR) as t:
    members = [m for m in t.getmembers() if m.isfile()]

    # group by case-insensitive path
    groups = collections.defaultdict(list)
    for m in members:
        groups[m.name.lower()].append(m)

    log_lines = []
    rescued = 0
    for key, ms in sorted(groups.items()):
        if len(ms) < 2:
            continue
        # what is on disk (case-insensitively) at that path?
        disk_rel = ms[0].name.replace("/", os.sep)
        disk_path = os.path.join(TREE, disk_rel)
        disk_hash = None
        if os.path.isfile(disk_path):
            with open(disk_path, "rb") as f:
                disk_hash = hashlib.sha1(f.read()).hexdigest()
        for m in ms:
            with t.extractfile(m) as f:
                h = hashlib.sha1(f.read()).hexdigest()
            if h == disk_hash:
                continue  # this variant is what's on disk (or identical)
            dest = os.path.join(OUT, m.name.replace("/", os.sep))
            try:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with t.extractfile(m) as f, open(dest, "wb") as o:
                    o.write(f.read())
                rescued += 1
                log_lines.append(f"RESCUED {m.name} ({m.size} bytes)")
            except OSError as e:
                log_lines.append(f"FAILED  {m.name}: {e}")

with open(LOG, "w", encoding="utf-8") as f:
    f.write("\n".join(log_lines) + f"\n\ntotal rescued: {rescued}\n")
print(f"rescued {rescued} case-variant files -> {LOG}")