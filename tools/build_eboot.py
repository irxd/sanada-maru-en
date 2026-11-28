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
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fself import make_fself, authid_from_self_auth   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'
VERSIONS = {'100': 'app', '105': 'patch'}

# (name, pattern hex, offset of the change inside the pattern, new bytes hex)
PATCHES = [
    ('draw',    'dbf84c00 0028 00f05781',             6, 'aff30080'),   # ldr r0,[fp,#0x4c]; cmp r0,#0; beq.w -> nop.w
    ('measure', 'd9f80c00 0028 5ed1',                 6, '5ee0'),       # ldr r0,[sb,#0xc]; cmp r0,#0; bne -> b
    ('texture', '8ded149a cded151a 0523 8ded',        8, '0423'),       # movs r3,#5 -> movs r3,#4
    ('cell',    '00010001 0e001c00 10000900',         4, '10002000'),   # half-width cell 14,28 -> 16,32
]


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


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dump', type=Path, default=ROOT / 'dump/eboot')
    ap.add_argument('--out', type=Path, default=ROOT / 'build/eboot')
    a = ap.parse_args()
    for ver, sub in VERSIONS.items():
        src = a.dump / sub / TID
        elf = apply(bytearray((src / 'eboot.bin.elf').read_bytes()))
        out = a.out / ver
        out.mkdir(parents=True, exist_ok=True)
        (out / 'eboot.bin.elf').write_bytes(elf)
        (out / 'eboot.bin').write_bytes(make_fself(bytes(elf), authid=authid_from_self_auth(src / 'self_auth.bin'),
                                                   compress=False))
        print(f'{ver}: {len(PATCHES)} patches -> {out / "eboot.bin"}')


if __name__ == '__main__':
    main()
