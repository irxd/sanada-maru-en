"""Build the English text: Vita LINKDATA_1ST.BIN + the 1.05 update's _ForPatch text files.

Usage: build_text.py [--vita DIR] [--patch DIR] [--ps4 DIR] [--out DIR] [--report FILE]

Sources, in order:
  1. text/own/*.json   our own translations: sha1(Japanese utf-8)[:10] -> English (no Japanese stored)
  2. the official PS4 English string at the same place (entry map text/ps4_map.json, same path in the tree)
  3. the official English of the same Japanese string elsewhere (most common one); used for the 1.05 files and
     for strings whose PS4 twin is still Japanese
Otherwise the Japanese stays.

Checks (a failed check keeps the Japanese and is listed in the report):
  - printf conversions: same sequence as the Japanese
  - placeholders ([0000], [SD], [AG], [9999], ... = bracket tokens other than lowercase style tags): same multiset
  - control bytes (< 0x20 except \\n): same multiset
  - button icons (U+E000-U+E0FF): same multiset, after swapping U+E000/U+E001 in the official English
    (Japan confirms with Circle, the West with Cross)
  - the official English is not "Dummy" (its text for lines the PS4 never shows)
Style tags ([h], [g], [sa], [fb], [/] ...) may differ: the official English places them where the words are.

Output: <out>/Data/LINKDATA_1ST.BIN (all entries kept, changed text entries recompressed) and
<out>/Data/_ForPatch/<path> for the update files that hold text. <out> defaults to build/rePatch/PCSG00954.
"""
import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from linkdata import LinkData, rewrite                     # noqa: E402
from kttext import parse, build, strings, get, put, has_jp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'
FORPATCH_TEXT = ['Data/DataString_Tips.bin', 'Basecamp/SCPACK/BC03_02.bin', 'Basecamp/SCPACK/BC03_03.bin',
                 'Basecamp/SCPACK/SB001.bin']
SKIP_MAGIC = (b'GT1G', b'_M1G', b'LHSK', b'_S2G', b'_A1G')

PRINTF = re.compile(rb'%[-+ #0]*\d*(?:\.\d+)?[hlL]?[diouxXeEfgGcsp%]')
BRACKET = re.compile(rb'\[[^\[\]\n]{1,12}\]')
STYLE = re.compile(rb'\[(?:[a-z]{1,3}|/)\]')     # colour/style tags: [h] [g] [sa] [fb] ... [/]
CTRL = re.compile(rb'[\x00-\x09\x0b-\x1f]')
ICON = re.compile(rb'\xee[\x80-\x83][\x80-\xbf]')       # button icons U+E000-U+E0FF
# Japan confirms with Circle, the West with Cross: the official English has U+E000 and U+E001 swapped
# relative to the Japanese game (which still confirms with Circle on the Vita).
SWAP = {b'\xee\x80\x80': b'\xee\x80\x81', b'\xee\x80\x81': b'\xee\x80\x80'}
DUMMY = {b'dummy'}      # the official English for lines the PS4 never shows


def vita_icons(en: bytes) -> bytes:
    return re.sub(rb'\xee\x80[\x80\x81]', lambda m: SWAP[m.group()], en)


def key(ja: bytes) -> str:
    return hashlib.sha1(ja).hexdigest()[:10]


def problems(ja: bytes, en: bytes):
    out = []
    fmt = lambda b: [c for c in PRINTF.findall(b) if c != b'%%']                             # noqa: E731
    if fmt(ja) != fmt(en):
        out.append('printf')
    ph = lambda b: collections.Counter(t for t in BRACKET.findall(b) if not STYLE.fullmatch(t))   # noqa: E731
    if ph(ja) != ph(en):
        out.append('placeholder')
    if collections.Counter(CTRL.findall(ja)) != collections.Counter(CTRL.findall(en)):
        out.append('control')
    if collections.Counter(ICON.findall(ja)) != collections.Counter(ICON.findall(en)):
        out.append('icon')
    if en.strip().lower() in DUMMY:
        out.append('dummy')
    return out


def load_own():
    own = {}
    for f in sorted((ROOT / 'text' / 'own').glob('*.json')):
        for k, v in json.loads(f.read_text(encoding='utf-8')).items():
            own[k] = v.encode('utf-8')
    return own


class Translator:
    def __init__(self, own):
        self.own, self.official = own, {}
        self.used_own = set()
        self.stats = collections.Counter()
        self.report = []

    def learn(self, ja, en):
        if en.strip().lower() not in DUMMY:
            self.official.setdefault(ja, collections.Counter())[vita_icons(en)] += 1

    def best(self, ja):
        c = self.official.get(ja)
        return c.most_common(1)[0][0] if c else None

    def __call__(self, where, ja, twin):
        k = key(ja)
        if k in self.own:
            self.used_own.add(k)
            cands = [('own', self.own[k])]
        else:
            cands = []
        if twin is not None and not has_jp(twin):
            cands.append(('ps4', vita_icons(twin)))
        alt = self.best(ja)
        if alt is not None:
            cands.append(('same_ja', alt))
        for src, en in cands:
            bad = problems(ja, en)
            if not bad:
                self.stats[src] += 1
                return en
            self.report.append(f'{where}\t{src} rejected ({",".join(bad)})\t{ja!r}\t{en!r}')
        self.stats['japanese'] += 1
        if not cands:
            self.report.append(f'{where}\tno English\t{key(ja)}\t{ja.decode("utf-8", "replace")!r}')
        return None


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--vita', default=str(ROOT / 'decrypted/app' / TID / 'Data'))
    ap.add_argument('--patch', default=str(ROOT / 'decrypted/patch' / TID / 'Data/_ForPatch'))
    ap.add_argument('--ps4', default=str(ROOT / 'dump/ps4/Data'))
    ap.add_argument('--out', default=str(ROOT / 'build/rePatch' / TID))
    ap.add_argument('--report', default=str(ROOT / 'work/build_text_report.tsv'))
    a = ap.parse_args()

    mp = {int(k): v for k, v in json.loads((ROOT / 'text/ps4_map.json').read_text())['1ST'].items()}
    v = LinkData(Path(a.vita) / 'LINKDATA_1ST.BIN')
    p = LinkData(Path(a.ps4) / 'LINKDATA_ENG_1ST.BIN')
    tr = Translator(load_own())

    # pass 1: parse text entries, pair with the PS4 strings, learn official ja -> en
    work = []
    for i in range(len(v)):
        d = v.read(i)
        if d[:4] in SKIP_MAGIC:
            continue
        node = parse(d)
        items = [(path, h, k) for path, h, k in strings(node) if has_jp(get(h, k))]
        if not items:
            continue
        twins = {}
        if i in mp:
            twins = {path: get(h, k) for path, h, k in strings(parse(p.read(mp[i])))}
        for path, h, k in items:
            t = twins.get(path)
            if t is not None and not has_jp(t):
                tr.learn(get(h, k), t)
        work.append((i, d, node, items, twins))

    # pass 2: translate
    changes = {}
    for i, d, node, items, twins in work:
        for path, h, k in items:
            en = tr(f'1ST:{i}{path}', get(h, k), twins.get(path))
            if en is not None:
                put(h, k, en)
        out = build(node)
        if out != d:
            changes[i] = out
    out_dir = Path(a.out) / 'Data'
    out_dir.mkdir(parents=True, exist_ok=True)
    rewrite(v, out_dir / 'LINKDATA_1ST.BIN', changes)
    print(f'LINKDATA_1ST.BIN: {len(changes)} of {len(work)} text entries changed')

    # 1.05 update files
    for rel in FORPATCH_TEXT:
        src = Path(a.patch) / rel
        d = src.read_bytes()
        node = parse(d)
        for path, h, k in strings(node):
            ja = get(h, k)
            if has_jp(ja):
                en = tr(f'_ForPatch/{rel}{path}', ja, None)
                if en is not None:
                    put(h, k, en)
        dst = out_dir / '_ForPatch' / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(build(node))
    print(f'_ForPatch: {len(FORPATCH_TEXT)} files')

    unused = set(tr.own) - tr.used_own
    if unused:
        print(f'warning: {len(unused)} own translations not used (Japanese changed?)')
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text('\n'.join(tr.report) + '\n', encoding='utf-8')
    print('strings:', dict(tr.stats), f'-> report {a.report} ({len(tr.report)} lines)')


if __name__ == '__main__':
    main()
