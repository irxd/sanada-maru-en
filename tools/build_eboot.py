"""Patch the eboot for English text and write it as a fake-signed SELF, for each game version.

Usage: build_eboot.py [--dump DIR] [--out DIR]
  reads  <dump>/{app,patch}/PCSG00954/eboot.bin.elf + self_auth.bin   (FAGDec output; app = 1.00, patch = 1.05)
  writes <out>/{100,105}/eboot.bin (fself) and eboot.bin.elf (patched ELF, for reference)

Every change is found by a byte pattern that is unique in both versions (the build fails otherwise), so the same
list works for 1.00 and 1.05.

Font (notes/font.md): the text renderer has a proportional half-width path for ASCII (art on page 4 of the font
G1T, LINKDATA_1ST[2], with a per-glyph width table in the eboot), but the game never enables it, so English came
out as full-width letters. Four edits enable it:
  draw      always take the half-width path for ASCII (beq.w -> nop.w)
  measure   the same in the string-measuring function (bne -> b)
  texture   the half-width path draws from texture index 5; the half-width page is texture 4
  cell      the descriptor's half-width cell size 14x28 -> 16x32 (the art's real grid; also the width divisor)

Text: Japanese strings in the eboot (mini-games, dialogs, the 1.05 text fixes) are overwritten in place from
text/eboot.json (sha1 keys, no Japanese stored). Left Japanese on purpose: the officer name list and the 「…」
event titles (keyword tables for linking glossary terms in Japanese text), zodiac hour names, the save-data title.
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fself import make_fself, authid_from_self_auth   # noqa: E402
from textwrap_vita import SCALE                       # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'
VERSIONS = {'100': 'app', '105': 'patch'}

# (name, pattern hex, offset of the change inside the pattern, new bytes hex)
PATCHES = [
    ('draw',    'dbf84c00 0028 00f05781',             6, 'aff30080'),   # ldr r0,[fp,#0x4c]; cmp r0,#0; beq.w -> nop.w
    ('measure', 'd9f80c00 0028 5ed1',                 6, '5ee0'),       # ldr r0,[sb,#0xc]; cmp r0,#0; bne -> b
    ('texture', '8ded149a cded151a 0523 8ded',        8, '0423'),       # movs r3,#5 -> movs r3,#4
    # half-width page 256x256 -> 512x512, cell 14x28 -> 34x34, 16 -> 15 per row (English font, tools/build_font.py)
    ('cell',    '00010001 0e001c00 10000900',         0, '00020002 22002200 0f00'),
    # Line-break check (1.00: 0x8131714c, r1 = next char, returns 1 = a line may break before it). Its ASCII
    # branch (50 bytes from 0x81317214, a tbb table only this function uses) breaks before almost any letter, so
    # boxes the engine wraps itself split English words. Rewritten, position-independent:
    #   never before a space; always at a word start (previous byte a space); after Japanese text only before
    #   letters/digits (not punctuation); never inside a word.
    ('wordwrap', '3e2813dc2e28a1dcb0f12002dfe802f00a0809090909090d090909090c090b0092e793e790e78fe78ee78de73f288ddc8ae7',
     0, '202805d011f8012c202a03d0802a03d200207047012070473028fbd2f8e7' + '00bf' * 10),
]

# Latin glyph advance and quad width = size * K * w / cell_w; K (0.5 in the game) is a VFP immediate in the measure
# and draw functions. With 34 px cells K = 1.0 gives size * w / 34 (w from the new width table) at
# textwrap_vita.SCALE = 1.0; other SCALEs squeeze the letters (K = SCALE).
SCALE_VMOV = {1.0: 'f7ee000a', 0.9375: 'f6ee0e0a', 0.875: 'f6ee0c0a'}


def apply_font(elf: bytearray, font_json):
    """Write the new half-width width table and code list (tools/build_font.py) at the descriptor's pointers.
    The descriptor is found through the 'cell' pattern (it starts 0x20 bytes before it)."""
    info = json.loads(Path(font_json).read_text())
    codes, widths = info['codes'], info['widths']
    pat = bytes.fromhex('00020002 22002200 0f000900'.replace(' ', ''))     # after the 'cell' patch
    hit = elf.find(pat)
    assert hit > 0 and elf.find(pat, hit + 1) < 0
    phoff, = struct.unpack_from('<I', elf, 28)
    phnum, = struct.unpack_from('<H', elf, 44)
    segs = [struct.unpack_from('<5I', elf, phoff + 32 * i)[1:5] for i in range(phnum)]   # off, va, pa, fsz

    def off(va):
        for o, v, _, fs in segs:
            if v <= va < v + fs:
                return o + va - v
        raise ValueError(hex(va))
    desc = hit - 0x20
    codes_va, widths_va = struct.unpack_from('<II', elf, desc + 0x18)
    n, = struct.unpack_from('<H', elf, desc + 0x2c)
    assert n == len(codes) == len(widths)
    co, wo = off(codes_va), off(widths_va)
    elf[co:co + 4 * n] = struct.pack(f'<{n}I', *codes)
    elf[wo:wo + n] = bytes(widths)


def scale_patches(scale):
    new = SCALE_VMOV[scale]
    return [('scale-measure', 'f6ee000a 99ed050a e269', 0, new),     # vmov.f32 s1,#0.5; vldr s0,[sb,#0x14]
            ('scale-draw', 'beee000a 2d90 f6ee000a 00f5a05b', 6, new)]


def apply(elf: bytearray, patches=PATCHES):
    for name, pat, at, new in patches:
        pat, new = bytes.fromhex(pat.replace(' ', '')), bytes.fromhex(new)
        hits = []
        i = elf.find(pat)
        while i >= 0:
            hits.append(i)
            i = elf.find(pat, i + 1)
        if len(hits) != 1:
            raise SystemExit(f'patch {name}: pattern found {len(hits)} times (expected once)')
        elf[hits[0] + at:hits[0] + at + len(new)] = new
    return elf


def apply_text(elf: bytearray, table: dict):
    """Overwrite Japanese strings in place: table = {sha1(Japanese utf-8)[:10]: English}.

    Every NUL-terminated run in the loaded segments is a candidate; a run can start with one or two bytes of the
    data before it (e.g. '?難易度…'), so its tails starting 0-2 bytes in are tried too. The English must fit in the
    Japanese bytes plus the NUL padding up to the next 4-byte boundary (nothing moves). Returns {key: count}."""
    phoff, = struct.unpack_from('<I', elf, 28)
    phnum, = struct.unpack_from('<H', elf, 44)
    done = {}
    for i in range(phnum):
        p_type, off, va, _, fsz = struct.unpack_from('<5I', elf, phoff + 32 * i)
        if p_type != 1:
            continue
        for m in re.finditer(rb'[^\x00]+', bytes(elf[off:off + fsz])):
            run = m.group()
            for k in range(len(run)):
                # a string starts right after a few bytes of other data (k <= 2), or after a pointer table
                # (the 4 bytes before it are an address 0x81xxxxxx and it starts on a 4-byte boundary)
                if k > 2 and not ((va + m.start() + k) % 4 == 0 and k >= 4 and run[k - 1] == 0x81):
                    continue
                ja = run[k:]
                key = hashlib.sha1(ja).hexdigest()[:10]
                if key not in table:
                    continue
                start = off + m.start() + k
                end = off + m.end()                      # the NUL
                cap = (end - start) + (-(va + (end - off) + 1) % 4)
                pad = elf[end:end + 1 + (-(va + (end - off) + 1) % 4)]
                en = table[key].encode('utf-8')
                if len(en) > cap or pad.strip(b'\0'):
                    raise SystemExit(f'eboot text {key}: English ({len(en)} bytes) does not fit in {cap} bytes')
                elf[start:start + cap + 1] = en + b'\0' * (cap + 1 - len(en))
                done[key] = done.get(key, 0) + 1
                break
    return done


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dump', type=Path, default=ROOT / 'dump/eboot')
    ap.add_argument('--out', type=Path, default=ROOT / 'build/eboot')
    a = ap.parse_args()
    table = json.loads((ROOT / 'text/eboot.json').read_text(encoding='utf-8'))
    for ver, sub in VERSIONS.items():
        src = a.dump / sub / TID
        elf = apply(bytearray((src / "eboot.bin.elf").read_bytes()), PATCHES + scale_patches(SCALE))
        apply_font(elf, ROOT / "build/font/widths.json")
        done = apply_text(elf, table)
        print(f'{ver}: {len(done)} of {len(table)} eboot strings translated ({sum(done.values())} places)')
        out = a.out / ver
        out.mkdir(parents=True, exist_ok=True)
        (out / 'eboot.bin.elf').write_bytes(elf)
        (out / 'eboot.bin').write_bytes(make_fself(bytes(elf), authid=authid_from_self_auth(src / 'self_auth.bin'),
                                                   compress=False))
        print(f'{ver}: {len(PATCHES)} patches -> {out / "eboot.bin"}')


if __name__ == '__main__':
    main()
