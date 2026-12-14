#!/usr/bin/env python3
"""probe_ext4.py -- parse the ext4 superblock of a raw image and verify where
the block-group descriptor table (GDT) lives, so the full reader can be built
on confirmed ground truth."""
import struct
import sys

path = sys.argv[1]
with open(path, "rb") as f:
    f.seek(1024)
    sb = f.read(1024)

    (inodes_count, blocks_count, _r_blocks, free_blocks, free_inodes,
     fdb, log_bs, _log_cluster, bpg, _clusters_pg, ipg) = struct.unpack_from("<11I", sb, 0)
    bs = 1024 << log_bs
    magic, _state, _errors, _minor = struct.unpack_from("<HHHH", sb, 0x38)
    rev_level, = struct.unpack_from("<I", sb, 0x4C)
    inode_size, _bg_nr = struct.unpack_from("<HH", sb, 0x58)
    _fc, feat_incompat, _fro = struct.unpack_from("<III", sb, 0x5C)
    vol = sb[0x78:0x88].split(b"\x00")[0].decode("ascii", "replace")
    desc_size = struct.unpack_from("<H", sb, 0xFE)[0] if rev_level >= 1 else 32

    print(f"blocks_count={blocks_count} inodes_count={inodes_count} first_data_block={fdb}")
    print(f"block_size={bs} blocks_per_group={bpg} inodes_per_group={ipg} inode_size={inode_size}")
    print(f"magic={magic:#06x} rev_level={rev_level} desc_size={desc_size}")
    print(f"feature_incompat={feat_incompat:#010x} "
          f"(EXTENTS={bool(feat_incompat & 0x40)}, 64BIT={bool(feat_incompat & 0x80)})")
    print(f"volume_name='{vol}' free_blocks={free_blocks} free_inodes={free_inodes}")
    num_groups = (blocks_count + bpg - 1) // bpg
    print(f"block groups: {num_groups} (GDT = {num_groups * desc_size} bytes)")

    # Raw bytes at both plausible GDT offsets for comparison.
    for off in (2048, (fdb + 1) * bs):
        f.seek(off)
        head = f.read(32)
        print(f"bytes @0x{off:X}: {head.hex(' ')}")

    # Interpret the standard location as descriptors.
    off = (fdb + 1) * bs
    f.seek(off)
    gdt = f.read(min(num_groups, 4) * desc_size)
    use64 = bool(feat_incompat & 0x80)
    for i in range(min(4, num_groups)):
        d = gdt[i * desc_size:(i + 1) * desc_size]
        if use64:
            bb, ib, it = struct.unpack_from("<QQQ", d, 0)
            fb, fi, ud = struct.unpack_from("<HHH", d, 24)
        else:
            bb, ib, it = struct.unpack_from("<III", d, 0)
            fb, fi, ud = struct.unpack_from("<HHH", d, 12)
        print(f"  group {i}: block_bitmap={bb} inode_bitmap={ib} inode_table={it} "
              f"free_blocks={fb} free_inodes={fi} used_dirs={ud}")