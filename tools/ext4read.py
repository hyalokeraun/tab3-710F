#!/usr/bin/env python3
"""
ext4read.py -- read-only ext2/3/4 browser and extractor for raw disk images.

Pure Python, no dependencies. Built and verified against the TB3-710F stock
system.img (4K blocks, 256-byte inodes, extent trees, 32-byte group
descriptors, no 64bit feature).

Commands:
    python ext4read.py ls IMAGE PATH
    python ext4read.py walk IMAGE PATH [--max-depth N]
    python ext4read.py stat IMAGE PATH
    python ext4read.py extract IMAGE SRC DST
    python ext4read.py extract-tree IMAGE SRC OUTDIR [--filter '*.ko,*.bin']
"""
import argparse
import fnmatch
import os
import struct
import sys

ROOT_INO = 2
EXTENTS_FEAT = 0x040
EXT4_64BIT = 0x080
INLINE_DATA_FL = 0x10000000
EXTENT_MAGIC = 0xF30A
S_IFDIR = 0o040000  # st_mode directory bit is octal 040000 = 0x4000
S_IFLNK = 0o120000


class Ext4Error(Exception):
    pass


class Ext4:
    def __init__(self, path):
        self.f = open(path, "rb")
        self.f.seek(1024)
        sb = self.f.read(1024)
        if struct.unpack_from("<H", sb, 0x38)[0] != 0xEF53:
            raise Ext4Error("bad ext magic at 0x438 -- not an ext2/3/4 image")
        (self.inodes_count, self.blocks_count, _rb, self.free_blocks,
         self.free_inodes, fdb, log_bs, _lc, self.blocks_per_group,
         _cg, self.inodes_per_group) = struct.unpack_from("<11I", sb, 0)
        self.block_size = 1024 << log_bs
        rev = struct.unpack_from("<I", sb, 0x4C)[0]
        self.inode_size = struct.unpack_from("<H", sb, 0x58)[0]
        self.feat_incompat = struct.unpack_from("<I", sb, 0x60)[0]
        if not self.feat_incompat & EXTENTS_FEAT:
            raise Ext4Error("filesystem does not use extents -- unsupported")
        if self.inode_size > self.block_size:
            raise Ext4Error("inode_size > block_size -- unsupported")
        self.desc_size = struct.unpack_from("<H", sb, 0xFE)[0] if rev >= 1 else 32
        self.use64 = bool(self.feat_incompat & EXT4_64BIT)
        self.num_groups = ((self.blocks_count + self.blocks_per_group - 1)
                           // self.blocks_per_group)
        self.f.seek((fdb + 1) * self.block_size)
        gdt = self.f.read(self.num_groups * self.desc_size)
        self.groups = []
        for i in range(self.num_groups):
            d = gdt[i * self.desc_size:(i + 1) * self.desc_size]
            if self.use64:
                bb, ib, it = struct.unpack_from("<QQQ", d, 0)
            else:
                bb, ib, it = struct.unpack_from("<III", d, 0)
            self.groups.append((bb, ib, it))

    def close(self):
        self.f.close()

    def read_block(self, blockno):
        if blockno >= self.blocks_count:
            raise Ext4Error(f"block {blockno} beyond end of image")
        self.f.seek(blockno * self.block_size)
        return self.f.read(self.block_size)

    def read_inode(self, ino):
        if not 1 <= ino <= self.inodes_count:
            raise Ext4Error(f"inode {ino} out of range")
        group, idx = divmod(ino - 1, self.inodes_per_group)
        table = self.groups[group][2]
        off = idx * self.inode_size
        raw = self.read_block(table + off // self.block_size)
        raw = raw[off % self.block_size: off % self.block_size + self.inode_size]
        size = struct.unpack_from("<I", raw, 0x04)[0]
        if self.use64:
            size |= struct.unpack_from("<I", raw, 0x6C)[0] << 32
        return {
            "ino": ino,
            "mode": struct.unpack_from("<H", raw, 0x00)[0],
            "size": size,
            "flags": struct.unpack_from("<I", raw, 0x20)[0],
            "links": struct.unpack_from("<H", raw, 0x1A)[0],
            "block": raw[0x28:0x64],
        }
    def _phys_map(self, inode):
        """Map logical block -> (physical block, unwritten) via the extent tree."""
        ib = inode["block"]
        if struct.unpack_from("<H", ib, 0x00)[0] != EXTENT_MAGIC:
            raise Ext4Error(f"inode {inode['ino']}: no extent header")

        def walk(buf):
            # On-disk header verified against TB3-710F inode 2:
            #   0x00 magic (0xF30A) | 0x02 entries | 0x04 max | 0x06 depth
            #   0x08 generation | entries begin at 0x0C
            if struct.unpack_from("<H", buf, 0x00)[0] != EXTENT_MAGIC:
                raise Ext4Error("bad extent magic inside tree")
            n = struct.unpack_from("<H", buf, 0x02)[0]
            depth = struct.unpack_from("<H", buf, 0x06)[0]
            if depth == 0:
                for i in range(n):
                    ee_block, ee_len, hi, lo = struct.unpack_from("<IHHI", buf, 12 + i * 12)
                    yield ee_block, lo | (hi << 32), bool(ee_len & 0x8000), ee_len & 0x7FFF
            else:
                # Index entry: logical blk u32 | leaf_lo u32 | leaf_hi u16 | unused u16
                for i in range(n):
                    _blk, leaf_lo, leaf_hi, _u = struct.unpack_from("<IIHH", buf, 12 + i * 12)
                    yield from walk(self.read_block(leaf_lo | (leaf_hi << 32)))

        pm = {}
        for ee_block, phys, unwritten, length in walk(ib):
            for k in range(length):
                pm[ee_block + k] = (phys + k, unwritten)
        return pm

    def read_file_data(self, inode, max_bytes=None):
        size = inode["size"] if max_bytes is None else min(inode["size"], max_bytes)
        if inode["flags"] & INLINE_DATA_FL:
            return inode["block"][:size]
        if (inode["mode"] & S_IFLNK
                and struct.unpack_from("<H", inode["block"], 0)[0] != EXTENT_MAGIC):
            return inode["block"][:size]  # fast symlink: target stored inline
        out = bytearray()
        pm = self._phys_map(inode)
        bs = self.block_size
        for lb in range((size + bs - 1) // bs):
            hit = pm.get(lb)
            if hit is None or hit[1]:
                out += b"\x00" * bs
            else:
                out += self.read_block(hit[0])
        return bytes(out[:size])

    def read_dir(self, ino):
        """Yield (child_ino, name, file_type); duplicates (htree) suppressed."""
        data = self.read_file_data(self.read_inode(ino))
        seen = set()
        pos, n = 0, len(data)
        while pos + 8 <= n:
            child, rec_len, name_len, ftype = struct.unpack_from("<IHBB", data, pos)
            if rec_len < 8 or pos + 8 + name_len > n:
                break
            name = data[pos + 8:pos + 8 + name_len].decode("utf-8", "replace")
            pos += rec_len
            if child == 0 or name in (".", "..") or child in seen:
                continue
            seen.add(child)
            yield child, name, ftype

    def resolve(self, path):
        ino = ROOT_INO
        walked = ""
        for comp in (p for p in path.split("/") if p and p != "."):
            inode = self.read_inode(ino)
            if not inode["mode"] & S_IFDIR:
                raise Ext4Error(f"'{walked}/{comp}' is not a directory")
            found = None
            for child, name, _t in self.read_dir(ino):
                if name == comp:
                    found = child
                    break
            if found is None:
                raise Ext4Error(f"'{comp}' not found in '{walked or '/'}'")
            ino = found
            walked = f"{walked}/{comp}"
        return ino


# === CLI ===
def type_char(inode):
    if inode["mode"] & S_IFDIR:
        return "d"
    if inode["mode"] & S_IFLNK:
        return "l"
    return "-"


def cmd_ls(e, args):
    ino = e.resolve(args.path)
    inode = e.read_inode(ino)
    if not inode["mode"] & S_IFDIR:
        print(f"- {inode['size']:>12,}  ino={ino}  {args.path}")
        return
    rows = [(name, e.read_inode(child)) for child, name, _t in e.read_dir(ino)]
    for name, ci in sorted(rows, key=lambda r: r[0].lower()):
        print(f"{type_char(ci)} {ci['size']:>12,}  ino={ci['ino']:<7} {name}")
    print(f"-- {len(rows)} entries")


def cmd_walk(e, args):
    root = e.resolve(args.path)
    prefix = args.path.rstrip("/")
    stats = {"files": 0, "dirs": 0, "links": 0, "bytes": 0}
    visited = set()

    def rec(ino, cur, depth):
        if depth > args.max_depth or ino in visited:
            return
        visited.add(ino)
        for child, name, _t in e.read_dir(ino):
            cpath = f"{cur}/{name}"
            ci = e.read_inode(child)
            if ci["mode"] & S_IFDIR:
                stats["dirs"] += 1
                rec(child, cpath, depth + 1)
            elif ci["mode"] & S_IFLNK:
                stats["links"] += 1
                print(f"l {ci['size']:>12,}  {cpath}")
            else:
                stats["files"] += 1
                stats["bytes"] += ci["size"]
                print(f"- {ci['size']:>12,}  {cpath}")

    rec(root, prefix, 0)
    print(f"-- {stats['files']} files ({stats['bytes']:,} bytes), "
          f"{stats['dirs']} dirs, {stats['links']} symlinks")


def cmd_stat(e, args):
    ino = e.resolve(args.path)
    i = e.read_inode(ino)
    print(f"path:  {args.path}")
    print(f"inode: {ino}")
    print(f"type:  {type_char(i)} (mode {i['mode']:#07o})")
    print(f"size:  {i['size']:,}")
    print(f"flags: {i['flags']:#010x}")


def cmd_extract(e, args):
    ino = e.resolve(args.src)
    inode = e.read_inode(ino)
    if inode["mode"] & S_IFDIR:
        raise Ext4Error(f"{args.src} is a directory -- use extract-tree")
    data = e.read_file_data(inode)
    with open(args.dst, "wb") as f:
        f.write(data)
    print(f"extracted {args.src} -> {args.dst} ({len(data):,} bytes)")


def cmd_extract_tree(e, args):
    root = e.resolve(args.src)
    patterns = ([p.strip() for p in args.filter.split(",")]
                if args.filter else None)
    stats = {"ok": 0, "skip": 0, "bytes": 0}
    os.makedirs(args.outdir, exist_ok=True)

    def rec(ino, rel):
        for child, name, _t in e.read_dir(ino):
            ci = e.read_inode(child)
            cpath = f"{rel}/{name}"
            if ci["mode"] & S_IFDIR:
                rec(child, cpath)
            elif ci["mode"] & S_IFLNK:
                stats["skip"] += 1
            elif patterns and not any(fnmatch.fnmatch(name, p) for p in patterns):
                stats["skip"] += 1
            else:
                dest = os.path.join(args.outdir,
                                    cpath.lstrip("/").replace("/", os.sep))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "wb") as f:
                    f.write(e.read_file_data(ci))
                stats["ok"] += 1
                stats["bytes"] += ci["size"]

    rec(root, "")
    print(f"extracted {stats['ok']} files ({stats['bytes']:,} bytes), "
          f"skipped {stats['skip']} -> {args.outdir}")


COMMANDS = {"ls": cmd_ls, "walk": cmd_walk, "stat": cmd_stat,
            "extract": cmd_extract, "extract-tree": cmd_extract_tree}


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("ls", help="list one directory level")
    p.add_argument("image"); p.add_argument("path")

    p = sub.add_parser("walk", help="recursively list a subtree")
    p.add_argument("image"); p.add_argument("path")
    p.add_argument("--max-depth", type=int, default=99)

    p = sub.add_parser("stat", help="show inode details")
    p.add_argument("image"); p.add_argument("path")

    p = sub.add_parser("extract", help="extract a single file")
    p.add_argument("image"); p.add_argument("src"); p.add_argument("dst")

    p = sub.add_parser("extract-tree", help="recursively extract a subtree")
    p.add_argument("image"); p.add_argument("src"); p.add_argument("outdir")
    p.add_argument("--filter", help="comma-separated name globs, e.g. '*.ko,*.bin'")

    args = ap.parse_args()
    e = Ext4(args.image)
    try:
        COMMANDS[args.cmd](e, args)
    except Ext4Error as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        e.close()


if __name__ == "__main__":
    main()