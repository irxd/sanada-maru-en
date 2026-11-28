"""Apply the English patch on a PC (no other tools needed: Python 3.8+ only).

Usage:
    python apply_patches.py <eboot.bin.elf> <decrypted game folder> [<decrypted update folder>] [--out <folder>]

eboot.bin.elf: FAGDec's "DECRYPT (ELF)" output of the game's eboot (ux0:FAGDec/app/PCSG00954/eboot.bin.elf for
1.00, ux0:FAGDec/patch/PCSG00954/eboot.bin.elf for the 1.05 update). Required: it decides the game version and
the patched eboot switches on the English font.
Folders: the decrypted copies of ux0:app/PCSG00954 (game) and, for 1.05, ux0:patch/PCSG00954 (update), e.g.
copied from VitaShell's "Open decrypted" over FTP. Each file is matched by its path and SHA-1, then patched.

Output: <out>/rePatch/PCSG00954/... (default out: the current folder). Copy that rePatch folder to ux0: on the
Vita (needs the rePatch plugin).

The patches and manifest.json are read from the patches/ folder next to this script (or ../patches).
The VCDIFF decoder below handles what `xdelta3 -e -S none -A` writes (same as the web patcher).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

VCD_SOURCE, VCD_TARGET, VCD_ADLER32 = 1, 2, 4
NOOP, ADD, RUN, COPY = 0, 1, 2, 3


def _code_table():
    t = [(RUN, 0, 0, NOOP, 0, 0), (ADD, 0, 0, NOOP, 0, 0)]
    t += [(ADD, s, 0, NOOP, 0, 0) for s in range(1, 18)]
    for m in range(9):
        t.append((COPY, 0, m, NOOP, 0, 0))
        t += [(COPY, s, m, NOOP, 0, 0) for s in range(4, 19)]
    for m in range(6):
        t += [(ADD, a, 0, COPY, c, m) for a in range(1, 5) for c in range(4, 7)]
    for m in range(6, 9):
        t += [(ADD, a, 0, COPY, 4, m) for a in range(1, 5)]
    t += [(COPY, 4, m, ADD, 1, 0) for m in range(9)]
    assert len(t) == 256
    return t


CODE_TABLE = _code_table()


class PatchError(Exception):
    pass


class Reader:
    def __init__(self, buf, pos=0, end=None):
        self.buf, self.pos, self.end = buf, pos, len(buf) if end is None else end

    def byte(self):
        if self.pos >= self.end:
            raise PatchError('patch file is truncated or damaged')
        self.pos += 1
        return self.buf[self.pos - 1]

    def varint(self):
        v = 0
        while True:
            b = self.byte()
            v = v * 128 + (b & 0x7f)
            if not b & 0x80:
                return v

    def bytes(self, n):
        if self.pos + n > self.end:
            raise PatchError('patch file is truncated or damaged')
        self.pos += n
        return self.buf[self.pos - n:self.pos]


def adler32(buf):
    import zlib
    return zlib.adler32(buf) & 0xffffffff


def decode_window(src, tlen, data, inst, addr):
    out = bytearray(tlen)
    slen = len(src)
    near, same = [0, 0, 0, 0], [0] * 768
    nxt = 0
    t = 0

    def decode_addr(mode):
        nonlocal nxt
        here = slen + t
        if mode == 0:
            a = addr.varint()
        elif mode == 1:
            a = here - addr.varint()
        elif mode < 6:
            a = near[mode - 2] + addr.varint()
        else:
            a = same[(mode - 6) * 256 + addr.byte()]
        near[nxt] = a
        nxt = (nxt + 1) & 3
        same[a % 768] = a
        return a

    while inst.pos < inst.end:
        c = CODE_TABLE[inst.byte()]
        for typ, size, mode in ((c[0], c[1], c[2]), (c[3], c[4], c[5])):
            if typ == NOOP:
                continue
            if size == 0:
                size = inst.varint()
            if t + size > tlen:
                raise PatchError('patch writes past the end of a window (damaged patch)')
            if typ == ADD:
                out[t:t + size] = data.bytes(size)
            elif typ == RUN:
                out[t:t + size] = bytes([data.byte()]) * size
            else:
                a = decode_addr(mode)
                if a >= slen + t:
                    raise PatchError('bad copy address (damaged patch)')
                n, d = size, t
                if a < slen:
                    k = min(n, slen - a)
                    out[d:d + k] = src[a:a + k]
                    a += k
                    d += k
                    n -= k
                if n > 0:
                    s = a - slen
                    if s + n <= d:
                        out[d:d + n] = out[s:s + n]
                    else:
                        for i in range(n):
                            out[d + i] = out[s + i]
            t += size
    if t != tlen:
        raise PatchError('window size mismatch (damaged patch)')
    return out


def apply_patch(patch, src_file, out_file):
    r = Reader(patch)
    if bytes([r.byte(), r.byte(), r.byte()]) != b'\xd6\xc3\xc4':
        raise PatchError('not an xdelta / VCDIFF patch')
    r.byte()
    hdr = r.byte()
    if hdr & 3:
        raise PatchError('unsupported patch (secondary compression or custom code table)')
    if hdr & 4:
        r.bytes(r.varint())
    total = 0
    while r.pos < r.end:
        win = r.byte()
        if win & VCD_TARGET:
            raise PatchError('target-referencing windows are unsupported')
        src = b''
        if win & VCD_SOURCE:
            ln, pos = r.varint(), r.varint()
            src_file.seek(pos)
            src = src_file.read(ln)
            if len(src) != ln:
                raise PatchError('original file is too short (wrong file?)')
        r.varint()
        tlen = r.varint()
        if r.byte() != 0:
            raise PatchError('compressed patch sections are unsupported')
        dl, il, al = r.varint(), r.varint(), r.varint()
        want = int.from_bytes(r.bytes(4), 'big') if win & VCD_ADLER32 else None
        data = Reader(patch, r.pos, r.pos + dl); r.pos += dl
        inst = Reader(patch, r.pos, r.pos + il); r.pos += il
        addr = Reader(patch, r.pos, r.pos + al); r.pos += al
        out = decode_window(src, tlen, data, inst, addr)
        if want is not None and adler32(out) != want:
            raise PatchError('checksum mismatch: the original file does not match this patch')
        out_file.write(out)
        total += len(out)
    return total


def sha1(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def find(e, inputs):
    """The input file for manifest entry e: matched by path (or name) and size, then SHA-1."""
    rel, size, want = e['source']['path'], e['source']['size'], e['source']['sha1']
    for item in inputs:
        cands = [item] if item.is_file() else [item / rel, item / rel.split('/', 1)[-1]]
        for c in cands:
            if c.is_file() and c.stat().st_size == size and sha1(c) == want:
                return c
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('inputs', nargs='+', type=Path,
                    help='eboot.bin.elf (FAGDec), the decrypted game folder and, for 1.05, the update folder')
    ap.add_argument('--out', type=Path, default=Path('.'))
    ap.add_argument('--patches', type=Path, help='folder with manifest.json (default: patches/ next to this script)')
    a = ap.parse_args()
    here = Path(__file__).resolve().parent
    pdir = a.patches or next((p for p in (here / 'patches', here.parent / 'patches') if (p / 'manifest.json').exists()),
                             None)
    if not pdir:
        sys.exit('patches/manifest.json not found next to this script; use --patches')
    man = json.loads((pdir / 'manifest.json').read_text(encoding='utf-8'))
    tid = man['titleId']
    # the eboot decides the game version (and is required: it switches on the English font)
    eboots = [e for e in man['files'] if e['group'] == 'eboot']
    version = None
    for e in eboots:
        if find(e, [p for p in a.inputs if p.is_file()]):
            version = e['gameVersion']
            break
    if not version:
        sys.exit('eboot.bin.elf not found or not an original (needed: FAGDec "DECRYPT (ELF)" output of version '
                 + ' or '.join(e['gameVersion'] for e in eboots) + '; SHA-1 '
                 + ', '.join(e['source']['sha1'] for e in eboots) + ')')
    print(f'game version {version}')
    jobs = [e for e in man['files'] if e['gameVersion'] in (None, version)]
    bad = 0
    for i, e in enumerate(jobs, 1):
        tag = f'[{i}/{len(jobs)}]'
        src = find(e, a.inputs)
        if not src:
            where = 'the update 1.05 folder' if e['group'] == 'update' else 'eboot.bin.elf' \
                if e['group'] == 'eboot' else 'the game folder'
            print(f'{tag} MISSING {e["source"]["path"]} (from {where}, SHA-1 {e["source"]["sha1"]})')
            bad += 1
            continue
        dst = a.out / e['target']['path']
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(src, 'rb') as sf, open(dst, 'wb') as of:
                apply_patch((pdir / e['patch']).read_bytes(), sf, of)
            if sha1(dst) != e['target']['sha1']:
                raise PatchError('patched file has the wrong checksum')
        except PatchError as err:
            print(f'{tag} FAILED {e["source"]["path"]}: {err}')
            dst.unlink(missing_ok=True)
            bad += 1
            continue
        print(f'{tag} ok {e["target"]["path"]}')
    if bad:
        sys.exit(f'{bad} file(s) not patched, see above')
    print(f'done: copy {a.out / "rePatch"} to ux0: on your Vita (it holds the folder {tid})')


if __name__ == '__main__':
    main()
