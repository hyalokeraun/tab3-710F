#!/usr/bin/env python3
"""probe_bootimg.py -- deep diagnostic for MTK boot images.

1. Hex+ASCII dump of the MTK header region (0x800..0xC00)
2. Locate the "Linux version" string
3. Try to actually gunzip EVERY 1f 8b candidate in the file (a real ramdisk
   decompresses cleanly; random bytes inside the kernel do not)
4. Inspect candidate ramdisk offsets and the file tail
"""
import gzip
import io
import struct
import sys

path = sys.argv[1]
data = open(path, "rb").read()
n = len(data)
print(f"file size: {n} (0x{n:X})")


def hexdump(off, length):
    for i in range(off, min(off + length, n), 16):
        chunk = data[i:i + 16]
        hexpart = " ".join(f"{b:02x}" for b in chunk)
        ascpart = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  {i:08X}  {hexpart:<47}  {ascpart}")


print("\n== MTK header region 0x800..0x900 ==")
hexdump(0x800, 0x100)

print("\n== around 0xB60..0xB80 (candidate kernel start) ==")
hexdump(0xB60, 0x20)

vidx = data.find(b"Linux version ")
if vidx != -1:
    vend = data.find(b"\x00", vidx)
    print(f"\n'Linux version' string @0x{vidx:X}: {data[vidx:vend].decode('ascii', 'replace')}")
else:
    print("\nNo 'Linux version' string found")

print("\n== gzip decompression trial over ALL 1f 8b candidates ==")
pos = 0
tried = ok = 0
while True:
    pos = data.find(b"\x1f\x8b", pos)
    if pos < 0 or pos + 64 > n:
        break
    tried += 1
    # Only attempt when there is plausible room for a ramdisk-sized payload
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(data[pos:pos + 4 * 1024 * 1024])) as g:
            out = g.read(200)
        if out[:6] in (b"070701", b"070702") or out[:4] == b"\x7fELF":
            print(f"  !! gzip stream @0x{pos:X} decompresses to: {out[:32].hex(' ')}")
            ok += 1
    except Exception:
        pass
    pos += 1
print(f"  tried {tried} candidates, {ok} produced cpio/ELF")

print("\n== candidate ramdisk offsets ==")
kernel_size = struct.unpack_from("<I", data, 8)[0]
ramdisk_size = struct.unpack_from("<I", data, 16)[0]
mtk_kernel_size = struct.unpack_from("<I", data, 0x804)[0]
print(f"android kernel_size={kernel_size} (0x{kernel_size:X}) ramdisk_size={ramdisk_size} (0x{ramdisk_size:X})")
print(f"mtk header kernel_size=0x{mtk_kernel_size:X} (delta={kernel_size - mtk_kernel_size})")
for label, off in (
    ("EOF - ramdisk_size", n - ramdisk_size),
    ("0xB6C + android kernel_size", 0xB6C + kernel_size),
    ("0xB6C + mtk kernel_size", 0xB6C + mtk_kernel_size),
    ("0x800 + android kernel_size", 0x800 + kernel_size),
):
    if 0 <= off < n:
        print(f"  {label} = 0x{off:X}: {data[off:off + 16].hex(' ')}")

print("\n== file tail ==")
hexdump(n - 64, 64)
print(f"last 4096 bytes all zero: {data[-4096:].count(0) == 4096}")