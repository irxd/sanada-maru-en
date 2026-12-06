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
# textwrap_vita.SCALE = 1.0; K = SCALE scales the letters (1.125: the Latin art looks small next to kana).
SCALE_VMOV = {1.125: 'f7ee020a', 1.0: 'f7ee000a', 0.9375: 'f6ee0e0a', 0.875: 'f6ee0c0a'}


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


# Latin glyph height. The half-width quad is size * w/34 wide but one em tall, and the English art (cap height 21
# of a 34 px cell) looks much smaller than kana and kanji at the same size. The draw function's quad
# (1.00: y1 = s3 + s19 at 0x81318588, s3 = y0, s19 = em) is sent to a cave that makes it VSCALE em tall, centred
# on the old one. With VSCALE = SCALE the letters grow in proportion (the width is K = SCALE, and textwrap_vita
# measures with SCALE, so wrapping follows). The cave is the ASCII -> full-width conversion block (48 bytes), dead
# since the 'draw' patch nops its only branch.
VSCALE = SCALE
HOOK = 'b8ee400a 71eea93a b8ee422a'        # vcvt.f32.u32 s0,s0; vadd.f32 s7,s3,s19; vcvt.f32.u32 s4,s4
CAVE = '48f2800ec0f2e30eb9f1200f0ed04bf62050c0f2ef0009eb000eb9f1600f05d24bf66040c0f2ef0009eb000e7246'

# Officer names are composed family + given with strcpy/strlen/strcpy (1.00: function 0x810e44c4, two copies), so
# English came out 'SanadaMasayuki'. Both become sprintf(dst, "%s %s", given, family): 'Masayuki Sanada', the
# order of the official English. The movw/movt of the name table and the blx targets differ between versions.
NAME_SEQS = [  # pattern with ?? wildcards, replacement (one table base in r5, family / given loads as the original)
    ('????????????????4019816930 1c????????301c????????e18805eb81018969 3018????????',
     'adds r0, r0, r5; ldr r3, [r0, #0x18]; ldrh r1, [r4, #6]; add.w r1, r5, r1, lsl #2; ldr r2, [r1, #0x18]'),
    ('????????????????4159 301c????????301c????????e188301855f82110????????',
     'ldr r3, [r0, r5]; ldrh r1, [r4, #6]; ldr.w r2, [r5, r1, lsl #2]'),
]


# Title-screen news ticker: downloaded at boot through PSN TSS (sceNpTssGetDataAsync, slot 0) into a global table
# G+0x38: 64 entries of 0x10c bytes (u32 start date, u32 end date, u32, char text[0x100], UTF-8), read only by the
# ticker (text at G + 0x44 + i * 0x10c). Right after the download the title state calls a get-date function
# (r0 = sp) before checking the entries' dates; that 'bl' goes to a cave that first rewrites every non-empty text
# with English from text/ticker.json (a keyword found in the text, matched by FNV-1a hash -> its line; anything
# else -> the default line; all-ASCII texts (empty or already English) are skipped, so running twice changes nothing), then
# tail-calls the date function. The cave is an unreferenced function.
TICKER_HOOK = '0028e2d16420bdf8021001fb00f0bdf8001042f2107201fb0206'   # the 'bl date' is the 4 bytes before
TICKER_READ = '44315ff4867200fb0217'      # adds r1,#0x44; movs.w r2,#0x10c; mla (movw/movt r1, G before it)
TICKER_CAVE = '2de9f04fadf2544dddf8784488460890'                       # dead function (1.00 0x813d19f4)
TICKER_CAVE_SIZE = 0x3c0                  # of 0x4f0 free bytes; NAME_CAVE uses the rest
NAME_CAVE = 0x3c0
# general name builder: add r0,sp,#0; blx strlen; adds r0,r6,r0; add r1,sp,#0x20; blx strcpy; b done
NAME_JOIN = '00a8????????301808a9????????'
TICKER_ASM = '''
    push {{r0-r7, lr}}
    movw r4, #{e0lo}
    movt r4, #{e0hi}
    movs r5, #64
entry:
    add.w r6, r4, #0xc
    mov r1, r6
ascii:
    ldrb r0, [r1], #1
    cbz r0, next
    cmp r0, #0x80
    blo ascii
    movw r7, #{tlo}
    movt r7, #{thi}
key:
    ldr r0, [r7]
    cbz r0, found
    mov r1, r6
scan:
    ldrb r2, [r1]
    cbz r2, nextkey
    movw r2, #0x9dc5
    movt r2, #0x811c
    movw r3, #0x0193
    movt r3, #0x0100
    mov.w r12, #0
hash:
    ldrb.w lr, [r1, r12]
    eor.w r2, r2, lr
    mul r2, r2, r3
    add.w r12, r12, #1
    cmp r12, r0
    blt hash
    ldr r3, [r7, #4]
    cmp r2, r3
    beq found
    adds r1, #1
    b scan
nextkey:
    adds r7, #12
    b key
found:
    ldr r1, [r7, #8]
    mov r0, r6
copy:
    ldrb r2, [r1], #1
    strb r2, [r0], #1
    cmp r2, #0
    bne copy
next:
    add.w r4, r4, #0x10c
    subs r5, #1
    bne entry
    pop {{r0-r7, lr}}
    b.w #{date}
'''


def ticker_patch(elf: bytearray, ks, md):
    info = json.loads((ROOT / 'text/ticker.json').read_text(encoding='utf-8'))
    hook = find_one(elf, TICKER_HOOK, 'ticker-hook') - 4
    bl = next(md.disasm(bytes(elf[hook:hook + 4]), to_va(elf, hook)))
    assert bl.mnemonic == 'bl', bl
    date = int(bl.op_str.lstrip('#'), 16)
    rd = find_one(elf, TICKER_READ, 'ticker-read') - 8
    mov = list(md.disasm(bytes(elf[rd:rd + 8]), to_va(elf, rd)))
    assert [i.mnemonic for i in mov] == ['movw', 'movt'], mov
    g = int(mov[0].op_str.split('#')[1], 16) | int(mov[1].op_str.split('#')[1], 16) << 16
    e0 = g + 0x38
    cave = find_one(elf, TICKER_CAVE, 'ticker-cave')
    cva = to_va(elf, cave)

    def code(table):
        src = TICKER_ASM.format(e0lo=e0 & 0xffff, e0hi=e0 >> 16, tlo=table & 0xffff, thi=table >> 16, date=date)
        return bytes(ks.asm(src, cva)[0])
    n = len(code(cva))
    table_va = cva + (n + 3) // 4 * 4
    msgs = info['messages'] + [{'fnv': '0', 'len': 0, 'en': info['default']}]
    str_va = table_va + 12 * len(msgs)
    table, strs = b'', b''
    for m in msgs:
        en = m['en'].encode('utf-8') + b'\0'
        assert len(en) <= 0x100, m['en']
        table += struct.pack('<III', m['len'], int(m['fnv'], 16), str_va + len(strs))
        strs += en
    blob = code(table_va)
    blob = blob + b'\0' * (table_va - cva - len(blob)) + table + strs
    assert len(blob) <= TICKER_CAVE_SIZE, len(blob)
    elf[cave:cave + len(blob)] = blob
    elf[hook:hook + 4] = bytes(ks.asm(f'bl #{cva}', to_va(elf, hook))[0])
    return cave


def segments(elf):
    phoff, = struct.unpack_from('<I', elf, 28)
    phnum, = struct.unpack_from('<H', elf, 44)
    return [struct.unpack_from('<5I', elf, phoff + 32 * i)[1:5] for i in range(phnum)]    # off, va, pa, fsz


def to_va(elf, off):
    for o, v, _, fs in segments(elf):
        if o <= off < o + fs:
            return v + off - o
    raise ValueError(hex(off))


def find_one(elf, pat, name):
    """Unique match of a hex pattern ('??' = any byte); returns the file offset."""
    rx = re.compile(b''.join(b'.' if pat[i:i + 2] == '??' else re.escape(bytes.fromhex(pat[i:i + 2]))
                             for i in range(0, len(pat), 2)), re.S)
    hits = [m.start() for m in rx.finditer(elf)]
    if len(hits) != 1:
        raise SystemExit(f'patch {name}: pattern found {len(hits)} times (expected once)')
    return hits[0]


def code_patches(elf: bytearray):
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
    ks, md = Ks(KS_ARCH_ARM, KS_MODE_THUMB), Cs(CS_ARCH_ARM, CS_MODE_THUMB)

    def put(off, asm, size):
        code = bytes(ks.asm(asm, to_va(elf, off))[0])
        assert len(code) <= size, (asm, len(code), size)
        elf[off:off + size] = code + b'\x00\xbf' * ((size - len(code)) // 2)

    # taller Latin
    hook = find_one(elf, HOOK.replace(' ', ''), 'height-hook') + 4
    cave = find_one(elf, CAVE, 'height-cave')
    g = VSCALE - 1
    assert g > 0, 'the height cave only grows letters'
    put(hook, f'b.w #{to_va(elf, cave)}', 4)
    put(cave, f'vmov.f32 s7, #{g}; vmul.f32 s6, s7, s19; vmov.f32 s7, #0.5; vmls.f32 s3, s6, s7; '
              f'vadd.f32 s7, s3, s19; vadd.f32 s7, s7, s6; b.w #{to_va(elf, hook + 4)}', 48)
    # name order and space
    fmt = elf.find(b'\0%s %s\0') + 1
    assert fmt > 0
    for n, (pat, loads) in enumerate(NAME_SEQS):
        pat = pat.replace(' ', '')
        at = find_one(elf, pat, f'name-{n}')
        size = len(pat) // 2
        blx = next(md.disasm(bytes(elf[at + 14 - 2 * n:at + 18 - 2 * n]), to_va(elf, at + 14 - 2 * n)))
        assert blx.mnemonic == 'blx', blx
        sprintf = int(blx.op_str.lstrip('#'), 16) - 0x50          # the import stub before strcpy's
        fva = to_va(elf, fmt)
        put(at + 8, f'{loads}; movw r1, #{fva & 0xffff}; movt r1, #{fva >> 16}; adds r0, r6, #0; '
                    f'blx #{sprintf}', size - 8)      # the 'b' back to the loop after the pattern stays
    tcave = ticker_patch(elf, ks, md)
    # the general officer name builder (1.00 0x810e409a; the sequences above are a special case of its caller):
    # strcpy(dst, family) ... strcpy(dst + strlen(family), given) -> jump to a cave: sprintf(dst, fmt, given, family)
    at = find_one(elf, NAME_JOIN, 'name-join')
    br = next(md.disasm(bytes(elf[at + 14:at + 16]), to_va(elf, at + 14)))
    assert br.mnemonic == 'b', br
    done = int(br.op_str.lstrip('#'), 16)
    cave = tcave + NAME_CAVE
    put(cave, f'add r2, sp, #0x20; mov r3, sp; movw r1, #{fva & 0xffff}; movt r1, #{fva >> 16}; mov r0, r6; '
              f'blx #{sprintf}; b.w #{done}', 28)
    put(at, f'b.w #{to_va(elf, cave)}', 14)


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
        code_patches(elf)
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
