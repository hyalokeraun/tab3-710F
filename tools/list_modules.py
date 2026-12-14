#!/usr/bin/env python3
"""list_modules.py -- browse the kernel module tree of system.raw.img and
save a listing to a file (avoids PowerShell redirection mangling)."""
import sys

sys.path.insert(0, r"d:\vibe_coding\lenovo_tab\tools")
from ext4read import Ext4

IMG = r"D:\vibe_coding\lenovo_tab\extracted\raw\system.raw.img"
OUT = r"D:\vibe_coding\lenovo_tab\extracted\modules_listing.txt"

PATHS = ["/lib", "/lib/modules", "/lib/modules/3.4.67+",
         "/lib/modules/3.4.67+/kernel",
         "/lib/modules/3.4.67+/kernel/drivers"]

with open(OUT, "w", encoding="utf-8") as f:
    e = Ext4(IMG)
    for p in PATHS:
        f.write(f"===== ls {p} =====\n")
        try:
            ino = e.resolve(p)
            for child, name, _t in sorted(e.read_dir(ino), key=lambda r: r[1]):
                ci = e.read_inode(child)
                kind = "d" if ci["mode"] & 0o170000 == 0o040000 else "f"
                f.write(f"  [{kind}] {name:<30} {ci['size']:>12,}  ino={ci['ino']}\n")
        except Exception as exc:
            f.write(f"  ERROR: {exc}\n")
    e.close()
print(f"wrote {OUT}")