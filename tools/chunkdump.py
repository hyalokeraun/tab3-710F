#!/usr/bin/env python3
"""
chunkdump.py -- walk the chunk list of an Android sparse image.

Prints the first few chunks, then stops at the first chunk whose type is not
RAW (0xCAC1) or DONT_CARE (0xCAC2) -- or at a type given on the command line --
and hexdumps its header + payload head so the type can be identified.

Usage:
    python chunkdump.py INPUT.img [TYPE_HEX]
"""
import struct
import sys

KNOWN = {0xCAC1: "RAW", 0xCAC2: "DONT_CARE"}


def main():
    path = sys.argv[1]
    want = int(sys.argv[2], 16) if len(sys.argv) > 2 else None

    with open(path, "rb") as f:
        hdr = f.read(28)
        magic, major, minor, fhs = struct.unpack("<IHHH", hdr[:10])
        if magic != 0xED26FF3A:
            sys.exit(f"not a sparse image: {magic:#010x}")
        blksize, total_blocks = struct.unpack("<II", hdr[12:20])
        print(f"blksize={blksize} total_blocks={total_blocks} "
              f"raw_size={total_blocks * blksize}")

        f.seek(fhs)
        blk = 0
        n = 0
        stopped = False
        while blk < total_blocks:
            ch = f.read(12)
            if len(ch) < 12:
                print(f"!! short chunk header at block {blk} (file ended?)")
                stopped = True
                break
            ctype, resv, csz, tsz = struct.unpack("<HHII", ch)
            if tsz < 12:
                print(f"!! invalid total_sz={tsz} at block {blk}")
                stopped = True
                break
            name = KNOWN.get(ctype, "UNKNOWN")
            interesting = (ctype == want) or (want is None and name == "UNKNOWN")
            if n < 12 or interesting:
                payload_len = tsz - 12
                payload = f.read(min(payload_len, 48))
                if payload_len > len(payload):
                    f.seek(payload_len - len(payload), 1)
                print(f"chunk #{n} @block {blk}: type={ctype:#06x} ({name}) "
                      f"resv={resv:#06x} chunk_sz={csz} total_sz={tsz}")
                print(f"    payload head: {payload.hex(' ')}")
                if interesting and want is None:
                    print(">> stopping at first unknown type")
                    stopped = True
                    break
            else:
                f.seek(tsz - 12, 1)
            blk += csz
            n += 1
        if not stopped:
            print(f"walked all {n} chunks cleanly, ended at block {blk}/{total_blocks}")
        else:
            print(f"stopped after {n} chunks at block {blk}/{total_blocks}")


if __name__ == "__main__":
    main()