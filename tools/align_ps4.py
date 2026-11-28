"""Map Vita LINKDATA entries to the PS4 English LINKDATA_ENG entries.

The PS4 archives hold the same files plus some extra ones, so indexes shift (1ST: +3 at the start, +284 at the
end). Each entry gets a structural signature (magic, or container shape with the magics of known binary
children; string contents are ignored), and difflib aligns the two signature lists. Equal-length runs of
matching or differing signatures are mapped one to one (differing runs are where the text tables are: same
shape, different strings).

Usage: align_ps4.py <vita Data dir> <ps4 Data dir> [-o text/ps4_map.json]
Output: {"1ST": {"<vita index>": <ps4 index>, ...}, ...}  (numbers only, no game data)
"""
import argparse
import difflib
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from linkdata import LinkData, unchunk   # noqa: E402

ARCHIVES = ['1ST', '2ND', 'A', 'B', 'C']
BIN_MAGIC = {'GT1G', '_M1G', 'LHSK', '_S2G', 'BTSC', '_COK', 'KOC_', '_A1G', '_N1G', 'G1CO', '_H1G', 'SLK2'}


def _container(d):
    if len(d) < 12:
        return None
    n, = struct.unpack_from('<I', d)
    if not 0 < n < 5000 or 4 + 8 * n > len(d):
        return None
    items, prev = [], 0
    for k in range(n):
        o, s = struct.unpack_from('<II', d, 4 + 8 * k)
        if s == 0:
            items.append(b'')
            continue
        if o < 4 + 8 * n or o + s > len(d) or o < prev:
            return None
        prev = o
        items.append(d[o:o + s])
    return items


def _magic(d):
    m = d[:4]
    return m.decode() if len(m) == 4 and all(32 < c < 127 for c in m) else None


def signature(d, depth=0):
    m = _magic(d)
    if m and (depth == 0 or m in BIN_MAGIC):
        return m
    u = unchunk(d) if len(d) > 10 else None
    if u is not None:
        return 'z' + signature(u, depth)
    c = _container(d)
    if c and depth < 2:
        return f'C{len(c)}(' + ','.join(signature(x, depth + 1) if x else '-' for x in c[:6]) + ')'
    if c:
        return f'C{len(c)}'
    return 'raw'


def align(vita_path, ps4_path):
    v, p = LinkData(vita_path), LinkData(ps4_path)
    sv = [signature(v.read(i)) for i in range(len(v))]
    sp = [signature(p.read(i)) for i in range(len(p))]
    sm = difflib.SequenceMatcher(None, sv, sp, autojunk=False)
    mp = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ('equal', 'replace') and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                mp[i1 + k] = j1 + k
        elif tag == 'replace':
            # unequal block (PS4 inserted entries): pair in order by container shape (top-level child count)
            j = j1
            for i in range(i1, i2):
                for jj in range(j, j2):
                    if shape(sv[i]) == shape(sp[jj]):
                        mp[i] = jj
                        j = jj + 1
                        break
    return mp, len(v)


def shape(sig):
    """Top-level part of a signature: 'C4(C33(...' -> 'C4', magic stays as is."""
    return sig.split('(', 1)[0] if sig.startswith(('C', 'zC')) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vita')
    ap.add_argument('ps4')
    ap.add_argument('-o', default=str(Path(__file__).parent.parent / 'text' / 'ps4_map.json'))
    a = ap.parse_args()
    out = {}
    for name in ARCHIVES:
        mp, n = align(Path(a.vita) / f'LINKDATA_{name}.BIN', Path(a.ps4) / f'LINKDATA_ENG_{name}.BIN')
        out[name] = {str(k): x for k, x in sorted(mp.items())}
        print(f'{name}: {len(mp)} of {n} Vita entries mapped')
    Path(a.o).parent.mkdir(parents=True, exist_ok=True)
    Path(a.o).write_text(json.dumps(out, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    main()
