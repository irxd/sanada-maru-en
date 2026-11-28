"""Pair every Japanese string of the Vita LINKDATA_1ST with the PS4 English string at the same place.

Usage: extract_text.py <vita LINKDATA_1ST.BIN> <ps4 LINKDATA_ENG_1ST.BIN> [-m text/ps4_map.json] [-o work/text.tsv]
       [--forpatch <decrypted patch Data/_ForPatch dir>]

Output (git-ignored, holds game text): one row per Japanese string
    entry  path  status  ja  en
status: ok          PS4 has English at the same path
        ps4_ja      the PS4 string is still Japanese (left untranslated in the official release)
        missing     no PS4 string at that path (entry unmapped or a different shape)
Strings are written with \\n for line breaks and \\t for tabs, so a row stays on one line.
A summary (counts per status, characters) is printed.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from linkdata import LinkData            # noqa: E402
from kttext import parse, strings, get, has_jp   # noqa: E402


def esc(b: bytes) -> str:
    return b.decode('utf-8', 'replace').replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r')


def text_entries(ld):
    """Indexes of entries that contain Japanese strings (textures and models skipped by magic)."""
    out = []
    for i in range(len(ld)):
        d = ld.read(i)
        if d[:4] in (b'GT1G', b'_M1G', b'LHSK', b'_S2G', b'_A1G'):
            continue
        node = parse(d)
        if any(has_jp(get(h, k)) for _, h, k in strings(node)):
            out.append(i)
    return out


def pair_entry(vd: bytes, pd):
    vn = parse(vd)
    pmap = {}
    if pd is not None:
        pmap = {path: get(h, k) for path, h, k in strings(parse(pd))}
    for path, h, k in strings(vn):
        ja = get(h, k)
        if not has_jp(ja):
            continue
        en = pmap.get(path)
        st = 'missing' if en is None else ('ps4_ja' if has_jp(en) else 'ok')
        yield path, st, ja, en or b''


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    root = Path(__file__).parent.parent
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vita')
    ap.add_argument('ps4')
    ap.add_argument('-m', default=str(root / 'text' / 'ps4_map.json'))
    ap.add_argument('-o', default=str(root / 'work' / 'text.tsv'))
    a = ap.parse_args()
    mp = {int(k): v for k, v in json.loads(Path(a.m).read_text())['1ST'].items()}
    v, p = LinkData(a.vita), LinkData(a.ps4)
    ents = text_entries(v)
    stats, chars, uniq = collections.Counter(), collections.Counter(), collections.defaultdict(set)
    Path(a.o).parent.mkdir(parents=True, exist_ok=True)
    with open(a.o, 'w', encoding='utf-8', newline='\n') as f:
        f.write('entry\tpath\tstatus\tja\ten\n')
        for e in ents:
            pd = p.read(mp[e]) if e in mp else None
            for path, st, ja, en in pair_entry(v.read(e), pd):
                stats[st] += 1
                chars[st] += len(ja.decode('utf-8', 'replace'))
                uniq[st].add(ja)
                f.write(f'{e}\t{path}\t{st}\t{esc(ja)}\t{esc(en)}\n')
    print(f'{len(ents)} text entries -> {a.o}')
    for st in stats:
        print(f'  {st:8} {stats[st]:6} strings ({len(uniq[st]):6} unique), {chars[st]:7} Japanese characters')


if __name__ == '__main__':
    main()
