#!/usr/bin/env python3
"""probe_inode.py -- hexdump an ext4 inode and interpret its i_block under
both candidate extent-header layouts, to settle the on-disk field order."""
import struct
import sys

img = sys.argv[1]
ino = int(sys.argv[2]) if len(sys.argv) > 2 else 2

f = open(img, "rb")
f.seek(1024)
sb = f.read(1024)
fdb = struct.unpack_from("<I", sb, 0x14)[0]
bs = 1024 << struct.unpack_from("<I", sb, 0x18)[0]
ipg = struct.unpack_from("<I", sb, 0x28)[0]
inode_size = struct.unpack_from("<H", sb, 0x58)[0]
f.seek((fdb + 1) * bs)
gdts = f.read(64 * 64)
group, idx = divmod(ino - 1, ipg)
itable = struct.unpack_from("<I", gdts, group * 32 + 8)[0]
off = idx * inode_size
f.seek(itable * bs + off)
raw = f.read(inode_size)

for i in range(0, min(inode_size, 112), 16):
    row = raw[i:i + 16]
    asc = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
    print(f"{i:04X}  {' '.join(f'{b:02x}' for b in row):<47}  {asc}")

mode = struct.unpack_from("<H", raw, 0)[0]
size = struct.unpack_from("<I", raw, 4)[0]
links = struct.unpack_from("<H", raw, 0x1A)[0]
blocks = struct.unpack_from("<I", raw, 0x1C)[0]
flags = struct.unpack_from("<I", raw, 0x20)[0]
print(f"mode={mode:#07o} size={size} links={links} "
      f"blocks(512B sectors)={blocks} flags={flags:#010x}")

ib = raw[0x28:0x64]
print(f"i_block[0:24]: {ib[:24].hex(' ')}")
print(f"Layout A (entries@0,max@2,depth@4,magic@6): "
      f"entries={struct.unpack_from('<H', ib, 0)[0]} "
      f"max={struct.unpack_from('<H', ib, 2)[0]} "
      f"depth={struct.unpack_from('<H', ib, 4)[0]} "
      f"magic={struct.unpack_from('<H', ib, 6)[0]:#06x}")
print(f"Layout B (magic@0,entries@2,max@4,depth@6): "
      f"magic={struct.unpack_from('<H', ib, 0)[0]:#06x} "
      f"entries={struct.unpack_from('<H', ib, 2)[0]} "
      f"max={struct.unpack_from('<H', ib, 4)[0]} "
      f"depth={struct.unpack_from('<H', ib, 6)[0]}")
if size and size <= 60:
    print(f"i_block as inline text: {ib[:size]!r}")