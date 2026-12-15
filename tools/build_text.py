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
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from linkdata import LinkData, rewrite                     # noqa: E402
from kttext import parse, build, strings, get, put, has_jp, Zip, Cont, WList  # noqa: E402
from textwrap_vita import Metrics, fixup                     # noqa: E402


# Text boxes shared by every battle script (Cont of 8 children): child 2 = battle messages (center banner),
# child 3 = battle dialogue. Both are 2 lines; widths = 99th percentile of the Japanese lines over all battles
# (a single script's own lines are often much shorter than the box).
# '/3' was 24.0: a 23 em line ran into the portrait on the right (v0.3.14 hardware), so 22.0
# '/4' = objectives (box text＠HUD line＠title＠...): the Japanese fills 20 em; the box on Objective Results holds
# 27.7 em (v0.3.19 hardware), so a text that needs a third row at 21 em may use 26 (third value).
BATTLE_BOXES = {'/2': (21.0, 2), '/3': (22.0, 2), '/4': (21.0, 2, 26.0)}


# Other known boxes, per 1ST entry: {entry: {parent ('/x/*' = every group under /x/): (width em, lines)}}
ENTRY_BOXES = {
    136: {'/3/*': BATTLE_BOXES['/3']},     # officers' generic battle lines: shown in the battle dialogue box
}


# Name readings (kana under a name in the Chronicles and the speaker info): the PS4 repeats the English name there,
# so the name showed twice. They are drawn blank ('|', tools/build_font.py) and keep a non-empty string.
READINGS = {('1ST:128', '/2'), ('_ForPatch/Data/DataString_Tips.bin', '/2')}


# One-line texts drawn in a fixed space that the English overflows: {(where, parent): width em}. A longer string gets
# FIT_MARK + 2 digits (the width) in front; the eboot (build_eboot.py, FIT) strips it and squeezes the line
# horizontally to that width. Stratagem trigger conditions (1ST 125 /12): battle preparation panel ('?? (...)', the
# Japanese fills 17 em) and the Stratagems screen cards.
FIT = {('1ST:125', '/12'): 17}
FIT_MARK = '\ue03f'      # an unused button icon code (icons are U+E000-U+E01B); 0x0f 0x7f after markup


def wrap_fields(metrics, s, ja, limit):
    """Wrap a string whose parts are separated by '＠' (battle objectives: box text＠HUD line＠title＠...): only the
    first part is box text; a later part is wrapped only if its Japanese has a line break."""
    en_f, ja_f = s.split('＠'), ja.split('＠')
    if len(en_f) != len(ja_f):
        return metrics.wrap(s, limit)
    return '＠'.join(metrics.wrap(e, limit) if i == 0 or '\n' in j else e.replace('\n', ' ')
                     for i, (e, j) in enumerate(zip(en_f, ja_f)))


# Rows of the event / town dialogue boxes (the Japanese uses at most 2)
DIALOG_ROWS = 3


def battle_boxes(node):
    n = node.node if isinstance(node, Zip) else node
    if isinstance(n, Cont) and len(n.kids) == 8 and isinstance(n.kids[2], WList):
        return BATTLE_BOXES
    return {}


def fill(tr, metrics, where, items, twins, boxes=None):
    """Translate the Japanese strings `items` of one entry/file and wrap them.

    Strings are grouped by their parent (one list or table = one kind of text box). A group that has multi-line
    Japanese strings is a text box: all its strings are wrapped (also the ones that are one line in Japanese) to
    the box width = the widest Japanese line, ignoring outliers (lines over 110% of the 95th percentile: a few
    Japanese lines are longer than their box and rely on the engine), and its line limit is the most lines a
    Japanese string has. Groups of single-line strings (labels, names) are not wrapped. `boxes` = {parent:
    (width, lines)} for known boxes."""
    boxes = boxes or {}
    groups = {}
    for path, h, k in items:
        groups.setdefault(path.rsplit('/', 1)[0], []).append((path, h, k))
    for parent, group in groups.items():
        jas = [get(h, k).decode('utf-8') for _, h, k in group]
        widths = sorted(metrics.width(line) for j in map(box_text, jas) if '\n' in j for line in j.split('\n'))
        limit = hard = None
        if widths:
            p95 = widths[min(len(widths) - 1, int(len(widths) * 0.95))]
            limit, hard = max(w for w in widths if w <= p95 * 1.1), widths[-1]
        max_lines = max((j.count('\n') + 1 for j in jas), default=1)
        fixed = next((boxes[b] for b in boxes if parent == b or (b.endswith('/*') and parent.startswith(b[:-1]))),
                     None)
        if fixed:
            limit, max_lines = fixed[:2]
            hard = fixed[2] if len(fixed) > 2 else limit
        elif '/t' in group[0][0] and limit:
            # event/scenario dialogue box (string tables): 3 rows; measured on hardware, 24 em fit the box
            limit, max_lines, hard = min(max(limit, 22.0), 24.0), max(max_lines, DIALOG_ROWS), 25.0
        elif limit and limit >= 24.5 and max_lines == 2:
            # town / base camp talk (134, 132, 9149-9162, _ForPatch Basecamp): the same 3-row dialogue box as the
            # events (about 24.5 em wide); the Japanese only never needed the third row
            max_lines = DIALOG_ROWS
        if (where, parent) in READINGS:
            for path, h, k in group:
                tr.used_own.add(key(get(h, k)))      # own translations of readings are not needed any more
                put(h, k, b'|')
            continue
        for (path, h, k), ja in zip(group, jas):
            en = tr(f'{where}{path}', get(h, k), twins.get(path))
            if en is None:
                continue
            s = fixup(en.decode('utf-8'))
            icon = any('\ue000' <= c <= '\uf8ff' for c in ja)
            if not limit and icon and ('\u3000' in ja or ('\ue000' <= ja[0] <= '\uf8ff' and len(s) <= 24)):
                # button guide (several in one string, or one like '<icon>Close details'): the bar drops spaces;
                # '|' is a blank (build_font)
                s = s.replace(' ', '|')
            if limit:
                one = s
                s = wrap_fields(metrics, one, ja, limit)
                if rows(s) > max_lines and hard > limit:
                    # too many lines at the usual width: use the widest Japanese line instead
                    s = wrap_fields(metrics, one, ja, hard)
                if rows(s) > max_lines:
                    # last resort: the boxes measured on hardware are 2-10% wider than their widest Japanese line
                    s = wrap_fields(metrics, one, ja, hard if fixed and len(fixed) > 2 else max(hard, limit) * SPARE)
                if rows(s) > max_lines:
                    tr.report.append(f'{where}{path}\tLINES {s.count(chr(10)) + 1} > {max_lines}\t{limit:.1f} em\t{s!r}'
                                     f'\t{key(get(h, k))}')
            fit = FIT.get((where, parent))
            if fit and '\n' not in s and metrics.width(s) > fit:
                s = f'{FIT_MARK}{fit:02d}{s}'
            put(h, k, s.encode('utf-8'))


def rows(s):
    """Rows of box text (the part before the first '＠')."""
    return box_text(s).count('\n') + 1


def box_text(s):
    """The part shown in the text box: up to the first '＠' (HUD line, title and ids follow)."""
    return s.split('＠')[0]


SPARE = 1.05            # box width / widest Japanese line assumed safe (fallback for strings that overflow)
SUB_MAGIC = b'\x62\x29\x00\x00'
SUB_EM = 31.0           # widest Japanese subtitle line (em); longer English lines are split in two


def subtitle_records(d: bytes):
    """Cutscene subtitles (1ST 2469-2496): u32 0x2962, u32 n, n x u32 offset; each record = f32 start, f32 end,
    UTF-8 text (Japanese with #reading#kanji# ruby), NUL, zero padding to 4 bytes."""
    n, = struct.unpack_from('<I', d, 4)
    out = []
    for o in struct.unpack_from(f'<{n}I', d, 8):
        out.append((d[o:o + 8], d[o + 8:d.index(b'\0', o + 8)]))
    return out


def subtitles(d: bytes, dp: bytes, metrics, report, where):
    """The PS4 twin's English lines with the Vita timings (same record count required)."""
    a, b = subtitle_records(d), subtitle_records(dp) if dp[:4] == SUB_MAGIC else []
    if len(a) != len(b) or not a:
        report.append(f'{where}\tsubtitles: {len(a)} Vita records, {len(b)} PS4')
        return None
    recs = []
    for (times, ja), (_, en) in zip(a, b):
        s = fixup(en.decode('utf-8').strip())
        w = metrics.width(s)
        if w > SUB_EM:
            s = metrics.wrap(s, max(w / 2 + 1.5, w - SUB_EM))
        recs.append(times + s.encode('utf-8') + b'\0')
    head = 8 + 4 * len(recs)
    offs, body = [], b''
    for r in recs:
        offs.append(head + len(body))
        body += r + b'\0' * (-len(r) % 4)
    return d[:4] + struct.pack(f'<I{len(recs)}I', len(recs), *offs) + body


ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'
# 1.05 update: Data/_ForPatch/<path> replaces LINKDATA_1ST entry <n> (table in the 1.05 eboot, notes/font.md).
# Only the files that hold text are listed.
FORPATCH = {
    'Basecamp/SCPACK/BC03_02.bin': 9163, 'Basecamp/SCPACK/BC03_03.bin': 9164, 'Basecamp/SCPACK/SB001.bin': 9166,
    'Data/DataString_Tips.bin': 128, 'Scenario/JP/DS040.BIN': 226,
    'Scenario/JP/SC001_02.BIN': 142, 'Scenario/JP/SC003_01.BIN': 148, 'Scenario/JP/SC003_04.BIN': 151,
    'Scenario/JP/SC005_01.BIN': 155, 'Scenario/JP/SC006_02.BIN': 159, 'Scenario/JP/SC006_04.BIN': 161,
    'Scenario/JP/SC007_01.BIN': 164, 'Scenario/JP/SC009_00.BIN': 167, 'Scenario/JP/SC009_03.BIN': 170,
    'Scenario/JP/SC009_04.BIN': 171, 'Scenario/JP/SC009_05.BIN': 172, 'Scenario/JP/SC011_01.BIN': 174,
    'Scenario/JP/SC011_02.BIN': 175, 'Scenario/JP/SC011_04.BIN': 177, 'Scenario/JP/SC013_00.BIN': 179,
    'Scenario/JP/SC013_01.BIN': 180, 'Scenario/JP/SC013_02.BIN': 181, 'Scenario/JP/SC015_00.BIN': 183,
    'Scenario/JP/SC015_01.BIN': 184, 'Scenario/JP/SC015_02.BIN': 185,
}
SKIP_MAGIC = (b'GT1G', b'_M1G', b'LHSK', b'_S2G', b'_A1G')

PRINTF = re.compile(rb'%[-+ #0]*\d*(?:\.\d+)?[hlL]?[diouxXeEfgGcsp%]')
BRACKET = re.compile(rb'\[[^\[\]\n]{1,12}\]')
STYLE = re.compile(rb'\[(?:[a-z]{1,3}\d*|/)\]')     # colour/style tags: [h] [h272] [g] [sa] [fb] ... [/]
REF = re.compile(rb'\[\d+\]')                          # numbered reference into the script data
COLOR = re.compile(rb'\x0c[\x00-\xff]|\x10')            # inline colour span: 0x0c <colour> ... 0x10
LEAD = re.compile(rb'^(?:\d{4}|\[\d{4}\])')
TRAIL = re.compile(rb'\xef\xbc\xa0\d+$')              # trailing fullwidth-at id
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
    # numbered references ([0032] = an entry of the battle script's data) must exist in the Japanese; letter
    # tags ([AG] [CP] [NF] [DEATH] ...) only choose how a name is written, and may differ
    refs = lambda b: set(t for t in BRACKET.findall(b) if REF.fullmatch(t))                    # noqa: E731
    if not refs(en) <= refs(ja):
        out.append('placeholder')
    ctrl = lambda b: collections.Counter(CTRL.findall(COLOR.sub(b'', b)))                      # noqa: E731
    if ctrl(ja) != ctrl(en):
        out.append('control')
    if collections.Counter(ICON.findall(ja)) != collections.Counter(ICON.findall(en)):
        out.append('icon')
    if body(en).strip().lower() in DUMMY:
        out.append('dummy')
    return out


def body(b: bytes) -> bytes:
    """Text without the battle-message frame (leading speaker/type id, trailing ＠id)."""
    b = LEAD.sub(b'', b, count=1)
    return TRAIL.sub(b'', b, count=1)


def frame(ja: bytes, en: bytes) -> bytes:
    """Use the Japanese line's leading id (0008 / [0064]) and trailing ＠id (voice/portrait) around the English."""
    lj, le = LEAD.match(ja), LEAD.match(en)
    if lj and le:
        en = lj.group() + en[le.end():]
    tj, te = TRAIL.search(ja), TRAIL.search(en)
    if tj and te:
        en = en[:te.start()] + tj.group()
    return en


def load_own():
    own = {}
    for f in sorted((ROOT / 'text' / 'own').glob('*.json')):
        for k, v in json.loads(f.read_text(encoding='utf-8')).items():
            own[k] = v.encode('utf-8')
    return own


class Translator:
    def __init__(self, own):
        self.own, self.official, self.by_body = own, {}, {}
        self.used_own = set()
        self.stats = collections.Counter()
        self.report = []

    def learn(self, ja, en):
        if body(en).strip().lower() not in DUMMY:
            self.official.setdefault(ja, collections.Counter())[vita_icons(en)] += 1
            # also by the text without the battle-line frame (same line, other speaker/voice id)
            self.by_body.setdefault(body(ja), collections.Counter())[vita_icons(en)] += 1

    def best(self, ja):
        c = self.official.get(ja) or self.by_body.get(body(ja))
        return c.most_common(1)[0][0] if c else None

    def __call__(self, where, ja, twin):
        k = key(ja)
        if k in self.own:
            self.used_own.add(k)
            cands = [('own', self.own[k])]
        else:
            cands = []
        if twin is not None and not has_jp(twin):
            cands.append(('ps4', frame(ja, vita_icons(twin))))
        alt = self.best(ja)
        if alt is not None:
            cands.append(('same_ja', frame(ja, alt)))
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
    metrics = Metrics(ROOT / 'dump/eboot/app' / TID / 'eboot.bin.elf')

    # pass 1: parse text entries, pair with the PS4 strings, learn official ja -> en
    work = []
    subs = {}
    for i in range(len(v)):
        d = v.read(i)
        if d[:4] in SKIP_MAGIC:
            continue
        if d[:4] == SUB_MAGIC and i in mp:
            new = subtitles(d, p.read(mp[i]), metrics, tr.report, f'1ST:{i}')
            if new:
                subs[i] = new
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
    changes = dict(subs)
    for i, d, node, items, twins in work:
        fill(tr, metrics, f'1ST:{i}', items, twins, {**battle_boxes(node), **ENTRY_BOXES.get(i, {})})
        out = build(node)
        if out != d:
            changes[i] = out
    out_dir = Path(a.out) / 'Data'
    out_dir.mkdir(parents=True, exist_ok=True)
    rewrite(v, out_dir / 'LINKDATA_1ST.BIN', changes)
    print(f'LINKDATA_1ST.BIN: {len(changes) - len(subs)} of {len(work)} text entries changed, '
          f'{len(subs)} subtitle entries')

    # 1.05 update files: paired with the PS4 twin of the 1ST entry they replace
    for rel, entry in FORPATCH.items():
        d = (Path(a.patch) / rel).read_bytes()
        node = parse(d)
        twins = {path: get(h, k) for path, h, k in strings(parse(p.read(mp[entry])))} if entry in mp else {}
        items = [(path, h, k) for path, h, k in strings(node) if has_jp(get(h, k))]
        fill(tr, metrics, f'_ForPatch/{rel}', items, twins, battle_boxes(node))
        dst = out_dir / '_ForPatch' / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(build(node))
    print(f'_ForPatch: {len(FORPATCH)} files')

    unused = set(tr.own) - tr.used_own
    if unused:
        print(f'warning: {len(unused)} own translations not used (Japanese changed?)')
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text('\n'.join(tr.report) + '\n', encoding='utf-8')
    print('strings:', dict(tr.stats), f'-> report {a.report} ({len(tr.report)} lines)')


if __name__ == '__main__':
    main()
