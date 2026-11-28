"""LINKDATA_*.BIN archives (Vita and PS4, little-endian).

Header : u32 magic (0x102a49), u32 count, u32 align (0x800), u32 0
Entries: u64 block_offset, u32 stored_size, u32 flag
Data   : each entry starts on an `align` boundary.

flag = 0: entry stored as is. Otherwise the entry is usually compressed ("chunked zlib") and flag equals its
uncompressed size (some stored entries carry a flag too, e.g. 'BTSC' banks in LINKDATA_C, so a compressed
entry is recognised by its layout, not by the flag alone):
    u32 uncompressed_size
    repeat: u32 chunk_size, zlib stream (chunk_size bytes) -> up to 0x8000 bytes, no padding
    u32 0 (end marker; part of the stored size)

Usage:
    linkdata.py info <archive>
    linkdata.py extract <archive> <outdir> [index ...]     (decompressed, <index>.<ext>)
"""
import struct
import sys
import zlib
from pathlib import Path

MAGIC = 0x102a49
ALIGN = 0x800
CHUNK = 0x8000


def unchunk(d: bytes):
    """Decompress chunked zlib; None if `d` is not in that layout."""
    if len(d) < 10:
        return None
    usz, = struct.unpack_from('<I', d)
    pos, out = 4, []
    total = 0
    try:
        while total < usz:
            cs, = struct.unpack_from('<I', d, pos)
            pos += 4
            if d[pos] != 0x78 or pos + cs > len(d):
                return None
            part = zlib.decompress(d[pos:pos + cs])
            out.append(part)
            total += len(part)
            pos += cs
    except (zlib.error, struct.error, IndexError):
        return None
    return b''.join(out) if total == usz else None


def chunk(d: bytes, level=9) -> bytes:
    out = [struct.pack('<I', len(d))]
    for i in range(0, len(d), CHUNK):
        z = zlib.compress(d[i:i + CHUNK], level)
        out += [struct.pack('<I', len(z)), z]
    out.append(struct.pack('<I', 0))    # end marker: a chunk of size 0 (the game needs it)
    return b''.join(out)


class LinkData:
    def __init__(self, path):
        self.path = Path(path)
        self.f = open(path, 'rb')
        magic, count, self.align, _ = struct.unpack('<4I', self.f.read(16))
        if magic != MAGIC:
            raise ValueError(f'{path}: not a LINKDATA_*.BIN archive (magic {magic:#x})')
        self.entries = [struct.unpack('<QII', self.f.read(16)) for _ in range(count)]

    def __len__(self):
        return len(self.entries)

    def raw(self, i):
        off, size, _ = self.entries[i]
        self.f.seek(off * self.align)
        return self.f.read(size)

    def is_compressed(self, i):
        return self.entries[i][2] != 0 and unchunk(self.raw(i)) is not None

    def read(self, i):
        """Entry data, decompressed when it is chunked zlib."""
        d = self.raw(i)
        if self.entries[i][2]:
            u = unchunk(d)
            if u is not None:
                return u
        return d


def write_linkdata(path, entries, align=ALIGN):
    """entries: list of (stored_bytes, flag). Use `chunk()` + len(original) as flag for compressed entries."""
    def pad(n):
        return (n + align - 1) // align * align

    header = pad(16 + 16 * len(entries))
    with open(path, 'wb') as f:
        f.write(struct.pack('<4I', MAGIC, len(entries), align, 0))
        pos, table = header, []
        for data, flag in entries:
            table.append((pos // align, len(data), flag))
            pos = pad(pos + len(data))
        for t in table:
            f.write(struct.pack('<QII', *t))
        f.write(b'\0' * (header - f.tell()))
        for (off, size, _), (data, _) in zip(table, entries):
            f.seek(off * align)
            f.write(data)
            f.write(b'\0' * (pad(size) - size))


def rewrite(src: 'LinkData', path, changes: dict):
    """Copy `src` to `path`, replacing entries: changes = {index: new uncompressed bytes}.
    A replaced entry is chunk-compressed when the original was compressed, else stored. Other entries are copied
    as they are (same stored bytes and flag); offsets are recomputed."""
    align = src.align

    def pad(n):
        return (n + align - 1) // align * align

    stored = {}
    for i, data in changes.items():
        if src.is_compressed(i):
            stored[i] = (chunk(data), len(data))
        else:
            stored[i] = (data, src.entries[i][2])
    header = pad(16 + 16 * len(src))
    table, pos = [], header
    for i, (_, size, flag) in enumerate(src.entries):
        if i in stored:
            size, flag = len(stored[i][0]), stored[i][1]
        table.append((pos // align, size, flag))
        pos = pad(pos + size)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4I', MAGIC, len(src), align, 0))
        for t in table:
            f.write(struct.pack('<QII', *t))
        f.write(b'\0' * (header - f.tell()))
        for i, (off, size, _) in enumerate(table):
            data = stored[i][0] if i in stored else src.raw(i)
            f.write(data)
            f.write(b'\0' * (pad(size) - size))


def ext_of(d: bytes):
    m = d[:4]
    if m.isascii() and all(32 < c < 127 for c in m):
        return m.decode().strip('_').lower() or 'bin'
    return 'bin'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, path = sys.argv[1], sys.argv[2]
    ld = LinkData(path)
    if cmd == 'info':
        n_flag = sum(1 for e in ld.entries if e[2])
        print(f'{path}: {len(ld)} entries, {n_flag} flagged')
    elif cmd == 'extract':
        out = Path(sys.argv[3])
        out.mkdir(parents=True, exist_ok=True)
        idx = [int(x) for x in sys.argv[4:]] or range(len(ld))
        for i in idx:
            d = ld.read(i)
            (out / f'{i:05}.{ext_of(d)}').write_bytes(d)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
