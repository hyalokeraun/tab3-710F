#!/usr/bin/env python3
"""
bootimg_split.py -- Split Android boot/recovery images (header v0, "ANDROID!"
magic, including MTK vendor quirks) into kernel, ramdisk, and second stage.

Pure Python, no third-party dependencies.

Strategy (robust against vendor header quirks, verified against TB3-710F
stock images):
  1. Locate the ramdisk by finding a gzip stream that ACTUALLY DECOMPRESSES to
     cpio magic ("070701"/"070702"/"070707"). Random 1f 8b bytes inside the
     kernel are rejected because they don't inflate to cpio.
  2. Carve the kernel backwards from the ramdisk using the header's
     kernel_size field (exact on these images).
  3. Second stage (if any) follows the ramdisk region.

Usage:
    python bootimg_split.py INPUT.img --outdir DIR
"""
import argparse
import os
import struct
import sys
import zlib

CPIO_MAGICS = (b"070701", b"070702", b"070707")
MTK_HEADER_MAGIC = bytes.fromhex("88168858")  # stored LE at 0x800 on MTK images


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def gunzip_first_stream(buf: bytes) -> bytes:
    """Decompress the first gzip stream in buf; trailing padding is ignored."""
    return zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(buf)


def find_ramdisk(data: bytes) -> int:
    """Return offset of a gzip stream whose output starts with cpio magic."""
    pos = 0
    while True:
        pos = data.find(b"\x1f\x8b\x08", pos)
        if pos < 0:
            return -1
        try:
            d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            out = d.decompress(data[pos:pos + (1 << 20)], 256)
            if out[:6] in CPIO_MAGICS:
                return pos
        except zlib.error:
            pass
        pos += 1


def ascii_runs(data: bytes, lo: int, hi: int, min_len: int = 8):
    """Yield (offset, string) for printable ASCII runs within [lo, hi)."""
    run = None
    for i in range(lo, min(hi, len(data))):
        b = data[i]
        if 32 <= b < 127:
            if run is None:
                run = i
        else:
            if run is not None and i - run >= min_len:
                yield run, data[run:i].decode("ascii")
            run = None
    if run is not None and hi - run >= min_len:
        yield run, data[run:hi].decode("ascii")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="boot.img or recovery.img")
    ap.add_argument("--outdir", required=True, help="directory for extracted parts")
    args = ap.parse_args()

    with open(args.input, "rb") as f:
        data = f.read()
    if data[:8] != b"ANDROID!":
        fail("missing ANDROID! magic -- not a boot image v0")
    os.makedirs(args.outdir, exist_ok=True)
    name = os.path.splitext(os.path.basename(args.input))[0]
    n = len(data)
    print(f"== {os.path.basename(args.input)} ({n} bytes) ==")

    kernel_size = struct.unpack_from("<I", data, 8)[0]
    kernel_addr = struct.unpack_from("<I", data, 12)[0]
    ramdisk_size = struct.unpack_from("<I", data, 16)[0]
    ramdisk_addr = struct.unpack_from("<I", data, 20)[0]
    second_size = struct.unpack_from("<I", data, 24)[0]
    page_size = struct.unpack_from("<I", data, 0x24)[0]
    print(f"  kernel: size={kernel_size} (0x{kernel_size:X}) addr=0x{kernel_addr:08X}")
    print(f"  ramdisk: size={ramdisk_size} (0x{ramdisk_size:X}) addr=0x{ramdisk_addr:08X}")
    print(f"  second_size={second_size} page_size@0x24={page_size}")

    ramdisk_off = find_ramdisk(data)
    if ramdisk_off == -1:
        fail("no gzip->cpio ramdisk stream found in image")
    print(f"  ramdisk gzip stream located @0x{ramdisk_off:X}")

    kernel_off = ramdisk_off - kernel_size
    if kernel_off < 0:
        fail(f"kernel_size {kernel_size} exceeds space before ramdisk @0x{ramdisk_off:X}")
    kernel = data[kernel_off:ramdisk_off]
    ramdisk = data[ramdisk_off:ramdisk_off + ramdisk_size]
    trailing = n - ramdisk_off - len(ramdisk)
    print(f"  kernel @0x{kernel_off:X} ({len(kernel)} bytes)")
    print(f"  ramdisk region ({len(ramdisk)} bytes), {trailing} trailing bytes in file")

    # MTK header sanity check (vendor images carry one at the page_size offset).
    if data[0x800:0x804] == MTK_HEADER_MAGIC:
        mtk_size = struct.unpack_from("<I", data, 0x804)[0]
        mtk_name = data[0x808:0x810].split(b"\x00")[0].decode("ascii", "replace")
        print(f"  MTK header @0x800: name='{mtk_name}' size=0x{mtk_size:X} "
              f"(delta vs android kernel_size: {kernel_size - mtk_size})")

    # Identify kernel format / compression.
    head = kernel[:16]
    print(f"  kernel head: {head.hex(' ')}")
    if head[:4] == b"\x7fELF":
        machine = struct.unpack_from("<H", kernel, 18)[0]
        print(f"  kernel: ELF (machine=0x{machine:X}; 0x28=ARM)")
    elif head[:6] == b"\xfd7zXZ\x00":
        print("  kernel: XZ-compressed payload")
    elif head[:5] == b"\x5d\x00\x00\x00\x00":
        print("  kernel: LZMA-compressed payload (5D header)")
    elif head[:2] == b"\x1f\x8b":
        print("  kernel: gzip-compressed payload")
    else:
        vidx = kernel.find(b"Linux version ")
        if vidx != -1:
            vend = kernel.find(b"\x00", vidx)
            print(f"  kernel: raw, VERSION: {kernel[vidx:vend].decode('ascii', 'replace')}")
        else:
            print("  kernel: raw/unrecognized; no 'Linux version' string "
                  "(likely compressed -- inspect head bytes above)")

    # Carve outputs.
    kpath = os.path.join(args.outdir, f"{name}.kernel")
    rpath = os.path.join(args.outdir, f"{name}.ramdisk.gz")
    with open(kpath, "wb") as f:
        f.write(kernel)
    with open(rpath, "wb") as f:
        f.write(ramdisk)
    print(f"  wrote {kpath}")
    print(f"  wrote {rpath}")

    cpath = os.path.join(args.outdir, f"{name}.ramdisk.cpio")
    try:
        cpio = gunzip_first_stream(ramdisk)
        with open(cpath, "wb") as f:
            f.write(cpio)
        print(f"  ramdisk gunzipped -> {cpath} ({len(cpio)} bytes)")
    except zlib.error as e:
        print(f"  ramdisk gunzip failed: {e}")

    if second_size:
        spath = os.path.join(args.outdir, f"{name}.second")
        second = data[ramdisk_off + ramdisk_size:
                      ramdisk_off + ramdisk_size + second_size]
        with open(spath, "wb") as f:
            f.write(second)
        print(f"  wrote {spath} ({len(second)} bytes)")

    # Header strings (name/cmdline live in the first 0x800 bytes).
    print("  header strings:")
    for off, s in ascii_runs(data, 0x20, 0x800, 6):
        print(f"    @0x{off:X}: {s[:200]}")


if __name__ == "__main__":
    main()