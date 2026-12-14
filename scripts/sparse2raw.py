#!/usr/bin/env python3
"""
sparse2raw.py -- Convert Android sparse images to raw disk images.

Pure Python, no third-party dependencies. Implements the format from
AOSP system/core/libsparse/sparse_format.h.

Chunk types handled:
    0xCAC1  RAW        literal data
    0xCAC2  DONT_CARE  zero-filled region (data payload may be absent)

Usage:
    python sparse2raw.py INPUT.img OUTPUT.raw
"""
import argparse
import os
import struct
import sys

SPARSE_MAGIC = 0xED26FF3A
CHUNK_RAW = 0xCAC1
CHUNK_DONT_CARE = 0xCAC2
# Zero-filled region with the payload omitted (total_sz == 12); observed in the
# Lenovo TB3-710F stock system.img at block 32770. Handled like DONT_CARE.
CHUNK_ZERO_NOPAYLOAD = 0xCAC3
CHUNK_HEADER_SIZE = 12


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def convert(src: str, dst: str) -> None:
    src_size = os.path.getsize(src)
    with open(src, "rb") as f:
        hdr = f.read(28)
        if len(hdr) < 20:
            fail("file too small to be a sparse image")
        magic, major, minor, file_hdr_size = struct.unpack("<IHHH", hdr[:10])
        if magic != SPARSE_MAGIC:
            fail(f"not an Android sparse image (magic={magic:#010x})")
        if file_hdr_size != 28:
            fail(f"unexpected file_header_size={file_hdr_size} (expected 28)")

        # Header layout verified empirically against the TB3-710F stock images:
        #   0x0C  blksize            u32  (4096)
        #   0x10  total_file_blocks  u32
        blksize, total_blocks = struct.unpack("<II", hdr[12:20])
        if blksize < 512 or blksize & (blksize - 1):
            fail(f"implausible blksize={blksize}")
        raw_size = total_blocks * blksize
        print(f"sparse: major={major} minor={minor} blksize={blksize} "
              f"total_file_blocks={total_blocks} -> raw {raw_size / 2**30:.2f} GiB "
              f"(sparse file is {src_size / 2**20:.1f} MiB)")

        f.seek(file_hdr_size)
        out_blocks = 0
        next_report_mb = 64
        with open(dst, "wb") as g:
            # New file: truncate() gives us a zero-filled output so DONT_CARE
            # chunks and any gaps are automatically zeros.
            g.truncate(raw_size)
            while True:
                chunk_hdr = f.read(CHUNK_HEADER_SIZE)
                if not chunk_hdr:
                    break
                if len(chunk_hdr) < CHUNK_HEADER_SIZE:
                    fail("truncated chunk header near EOF")
                ctype, _reserved, chunk_sz, total_sz = struct.unpack("<HHII", chunk_hdr)
                data_len = total_sz - CHUNK_HEADER_SIZE
                if total_sz < CHUNK_HEADER_SIZE:
                    fail(f"invalid total_sz={total_sz} for chunk type {ctype:#06x}")
                if out_blocks + chunk_sz > total_blocks:
                    fail(f"chunk at block {out_blocks} overruns image ({total_blocks} blocks)")

                if ctype == CHUNK_RAW:
                    data = f.read(data_len)
                    if len(data) != data_len:
                        fail("truncated RAW chunk data")
                    if data_len != chunk_sz * blksize:
                        fail(f"RAW chunk payload {data_len} != chunk_sz*blksize {chunk_sz * blksize}")
                    if total_sz != CHUNK_HEADER_SIZE + data_len:
                        fail("RAW chunk total_sz inconsistent")
                    g.seek(out_blocks * blksize)
                    g.write(data)
                elif ctype in (CHUNK_DONT_CARE, CHUNK_ZERO_NOPAYLOAD):
                    # Payload may be omitted for zero-fill chunks; skip what's there.
                    if data_len:
                        f.seek(data_len, os.SEEK_CUR)
                    # Zeros already in place from truncate().
                else:
                    fail(f"unsupported chunk type {ctype:#06x} at block {out_blocks}")

                out_blocks += chunk_sz
                written_mb = (out_blocks * blksize) >> 20
                if written_mb >= next_report_mb:
                    print(f"  ... {written_mb} MiB / {raw_size >> 20} MiB written",
                          flush=True)
                    next_report_mb += 64

        if out_blocks != total_blocks:
            print(f"warning: chunks covered {out_blocks}/{total_blocks} blocks; "
                  f"remainder left zero-filled")
        print(f"wrote {dst} ({out_blocks * blksize} bytes)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="Android sparse image")
    ap.add_argument("output", help="raw disk image output path")
    args = ap.parse_args()
    convert(args.input, args.output)


if __name__ == "__main__":
    main()