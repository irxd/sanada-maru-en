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
# ticker (text at G + 0x44 + i * 0x10c). After the download the title state checks the entries' dates; its
# 'adds.w r2, r1, #0x38' (r1 = G, loaded by relocated movw/movt) becomes a b.w to a cave that rewrites every text
# with English from text/ticker.json (a keyword found in the text, matched by FNV-1a hash -> its line; anything
# else -> the default line; all-ASCII texts, empty or already English, are skipped), then does the 'adds.w' and
# jumps back. The cave is an unreferenced function.
#
# Code caves must be position independent: the eboot is ET_SCE_RELEXEC and is not always loaded at 0x81000000
# (absolute addresses in new code broke on hardware), so new code only uses pc-relative addresses, and nothing may
# be written over a relocation target (the loader rewrites those): see check_relocs().
TICKER_HOOK = '11f138023c3100251468'      # adds.w r2,r1,#0x38; adds r1,#0x3c; movs r5,#0; ldr r4,[r2]
TICKER_CAVE = '2de9f04fadf2544dddf8784488460890'                       # dead function (1.00 0x813d19f4)
TICKER_AT, TICKER_SIZE = 0x170, 0x1d0     # relocations in the dead function end at +0x16c; the blob is 0x1ca
NAME_CAVE = 0x3f0                         # up to 0x4f0

# Glyph budget. The text renderer (1.00 struct 0x81a0cd94) keeps one pointer per glyph in a 1024-entry array that is
# only emptied once per frame (1.00 0x8131706c); a glyph past the 1024th is skipped (1.00 0x81317400) while the pen
# still moves on. English needs ~3x the glyphs of the Japanese, so busy screens (battle map overview + a tutorial
# popup) lost the last texts of the frame: the button guide bar was drawn with gaps instead of words. Each of the 4
# text draw functions (1.00 0x81319166, 0x8131924c, 0x81319328, 0x8131941a) lays out its string, submits its glyphs
# (0x813ad064) and only then counts the string; nothing reads the array afterwards (the per-string records keep only
# a count). So after the string count update each one now also puts the glyph count back to its value before the
# string: the 1024 limit applies per string. The site 'str.w r0, [base, #8|#0x408]' becomes a bl to a 16-byte cave
# (lr is not needed any more there; r1 is reloaded right after) that does the store, the rollback and returns.
GLYPH_CAVE = 0x420                        # in the ticker cave, after the name join (ends at 0x414); 3 x 16 bytes
# Battle start time (battle map overview, 'Start Time'): one kanji of the twelve two-hour periods, from a table of 12
# pointers (1.00 0x8162c840, read only by 0x810e4ba6) to 4-byte strings. The English is the clock time used by the
# official '... (Noon)' lines. The strings go to the ticker cave after the glyph caves; the pointers are relocated
# (long SCE relocations, addend = offset from segment 0), so the 12 relocation addends are repointed (and the
# stored pointers, which the loader rewrites anyway, are kept in step).
HOURS_CAVE = 0x450                        # up to NAME_CAVE's end, 0x4f0
HOURS_JA = '子丑寅卯辰巳午未申酉戌亥'
HOURS_EN = ['Midnight', '2 AM', '4 AM', '6 AM', '8 AM', '10 AM', 'Noon', '2 PM', '4 PM', '6 PM', '8 PM', '10 PM']
GLYPH_ROLLBACK = [  # (pattern, site offset in it, cave code, matches)
    # 0x81319166: count at sl + 8 (sl = struct + 0x1400), start index sb; glyph count at sl - 0x3fc
    ('daf808e0 0ef10100 caf80800 5846', 8, 'str.w r0, [sl, #8]; subw r1, sl, #0x3fc; str.w sb, [r1]; bx lr', 1),
    # 0x8131924c and 0x8131941a: count at r8 + 8 (r8 = struct + 0x1400), start index r7
    ('c8f80800 ddf80414', 0, 'str.w r0, [r8, #8]; subw r1, r8, #0x3fc; str r7, [r1]; bx lr', 2),
    # 0x81319328: count at sb + 0x408 (sb = struct + 0x1000), start index r8; glyph count at sb + 4
    ('c9f80804 ddf80414', 0, 'str.w r0, [sb, #0x408]; str.w r8, [sb, #4]; bx lr', 1),
]
# Fit to width. A string that starts with the button icon U+E03F (unused; markup makes it 0x0f 0x7f) and two digits
# NN is squeezed horizontally to at most NN em (em = the text size): the 4 text draw functions call the string drawer
# (1.00 0x8131833c: r0 text object, r1 marked-up string, r2 -1, s0-s2 position) through a cave that strips the
# marker, measures the rest (1.00 0x81317f6a: obj, str, &w, &h, &lines, 0 = already marked up), lowers the
# horizontal size (obj + 0x1454) for this one string when it is wider, draws it and puts the size back.
# build_text.py FIT adds the marker (stratagem conditions, v0.3.15). The cave follows the ticker blob (the dead
# function ends at +0x4f0; live code follows it).
FIT_CAVE, FIT_SIZE = 0x340, 0xb0
DRAW_FN = '2de9f04f2ded088ac7b0'             # push.w {r4-fp,lr}; vpush {s16-s23}; sub sp,#0x11c
MEASURE_FN = '2de9b04f2ded048aadf2284d'      # push.w {r4,r5,r7-fp,lr}; vpush {s16-s19}; subw sp,sp,#0x428
FIT_ASM = """
    ldrb r3, [r1]
    cmp r3, #0x0f
    bne plain
    ldrb r3, [r1, #1]
    cmp r3, #0x7f
    beq fit
plain:
    b.w #{draw}
fit:
    push {{r4, r5, r6, r7, lr}}
    vpush {{s0, s1, s2}}
    sub sp, #24
    mov r4, r0
    ldrb r5, [r1, #2]
    subs r5, #0x30
    ldrb r6, [r1, #3]
    subs r6, #0x30
    add.w r5, r5, r5, lsl #2
    add.w r5, r6, r5, lsl #1
    adds r6, r1, #4
    mov r7, r2
    mov r1, r6
    add r2, sp, #16
    str r2, [sp]
    movs r2, #0
    str r2, [sp, #4]
    add r2, sp, #8
    add r3, sp, #12
    bl #{measure}
    add.w r3, r4, #0x1400
    vldr s1, [r3, #0x54]
    vmov s2, r5
    vcvt.f32.s32 s2, s2
    vmul.f32 s2, s2, s1
    vldr s0, [sp, #8]
    vmov r5, s1
    vcmp.f32 s0, s2
    vmrs APSR_nzcv, fpscr
    ble keep
    vmul.f32 s3, s1, s2
    vdiv.f32 s3, s3, s0
    vstr s3, [r3, #0x54]
keep:
    add sp, #24
    vpop {{s0, s1, s2}}
    mov r0, r4
    mov r1, r6
    mov r2, r7
    bl #{draw}
    add.w r3, r4, #0x1400
    str r5, [r3, #0x54]
    pop {{r4, r5, r6, r7, pc}}
"""
# general name builder: add r0,sp,#0; blx strlen; adds r0,r6,r0; add r1,sp,#0x20; blx strcpy; b done
NAME_JOIN = '00a8????????301808a9????????'
TICKER_ASM = """
    push {{r0-r7, lr}}
    add.w r4, r1, #0x38
    movs r5, #64
entry:
    add.w r6, r4, #0xc
    mov r1, r6
ascii:
    ldrb r0, [r1], #1
    cbz r0, next
    cmp r0, #0x80
    blo ascii
    adr.w r7, #{table}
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
    add r1, r7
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
    adds.w r2, r1, #0x38
    b.w #{back}
"""


def ticker_patch(elf: bytearray, ks, md, put):
    """Returns the file offset of the dead function used as cave."""
    info = json.loads((ROOT / 'text/ticker.json').read_text(encoding='utf-8'))
    hook = find_one(elf, TICKER_HOOK, 'ticker-hook')
    cave = find_one(elf, TICKER_CAVE, 'ticker-cave')
    at = cave + TICKER_AT
    cva, hva = to_va(elf, at), to_va(elf, hook)

    def code(table):
        return bytes(ks.asm(TICKER_ASM.format(table=table, back=hva + 4), cva)[0])
    n = len(code(cva + 0x100))
    table_va = cva + (n + 3) // 4 * 4
    assert len(code(table_va)) == n
    msgs = info['messages'] + [{'fnv': '0', 'len': 0, 'en': info['default']}]
    table, strs = b'', b''
    base = 12 * len(msgs)
    for k, m in enumerate(msgs):
        en = m['en'].encode('utf-8') + b'\0'
        assert len(en) <= 0x100, m['en']
        table += struct.pack('<III', m['len'], int(m['fnv'], 16), base - 12 * k + len(strs))   # from the entry
        strs += en
    blob = code(table_va)
    blob = blob + b'\0' * (table_va - cva - len(blob)) + table + strs
    assert len(blob) <= TICKER_SIZE, len(blob)
    check_relocs(elf, at, len(blob))
    elf[at:at + len(blob)] = blob
    put(hook, f'b.w #{cva}', 4)
    return cave


def reloc_targets(elf):
    """VAs the loader rewrites: targets of the SCE relocations (segments of type 0x60000000, prx2 format)."""
    phoff, = struct.unpack_from('<I', elf, 28)
    n, = struct.unpack_from('<H', elf, 44)
    ph = [struct.unpack_from('<8I', elf, phoff + 32 * i) for i in range(n)]
    out = set()
    for p in ph:
        if p[0] != 0x60000000:
            continue
        o, end = p[1], p[1] + p[4]
        while o < end:
            w0, = struct.unpack_from('<I', elf, o)
            datseg = (w0 >> 16) & 0xf
            if w0 & 0xf:                                    # short entry
                w1, = struct.unpack_from('<I', elf, o + 4)
                out.add(ph[datseg][2] + ((w0 >> 20) | ((w1 & 0x3ff) << 12)))     # addend = w1 >> 10
                o += 8
            else:
                off, = struct.unpack_from('<I', elf, o + 8)
                out.add(ph[datseg][2] + off)
                if (w0 >> 20) & 0xff:                       # second relocation dist2 halfwords further
                    out.add(ph[datseg][2] + off + ((w0 >> 28) & 0xf) * 2)
                o += 12
    return out


_RELOCS = {}


def check_relocs(elf, off, size):
    key = id(elf)
    if key not in _RELOCS:
        _RELOCS[key] = reloc_targets(elf)
    va = to_va(elf, off)
    hit = [t for t in _RELOCS[key] if va - 3 <= t < va + size]
    if hit:
        raise SystemExit(f'patch at {va:#x} (+{size}) overlaps relocation targets {[hex(t) for t in hit]}')


def segments(elf):
    phoff, = struct.unpack_from('<I', elf, 28)
    phnum, = struct.unpack_from('<H', elf, 44)
    return [struct.unpack_from('<5I', elf, phoff + 32 * i)[1:5] for i in range(phnum)]    # off, va, pa, fsz


def to_va(elf, off):
    for o, v, _, fs in segments(elf):
        if o <= off < o + fs:
            return v + off - o
    raise ValueError(hex(off))


def hours_patch(elf, cave):
    """Repoint the 12 start-time strings to English written at file offset `cave` (see HOURS_EN)."""
    ja = b''.join(c.encode() + b'\0' for c in HOURS_JA)
    src = find_one(elf, ja.hex(), 'hours-table')
    data = b''.join(h.encode() + b'\0' for h in HOURS_EN)
    assert cave + len(data) <= cave - HOURS_CAVE + 0x4f0
    check_relocs(elf, cave, len(data))
    elf[cave:cave + len(data)] = data
    base = segments(elf)[0][1]                      # segment 0 VA (the addends are offsets from it)
    old = [to_va(elf, src) + 4 * k - base for k in range(12)]
    new, pos = [], to_va(elf, cave)
    for h in HOURS_EN:
        new.append(pos - base)
        pos += len(h) + 1
    phoff, = struct.unpack_from('<I', elf, 28)
    n, = struct.unpack_from('<H', elf, 44)
    ph = [struct.unpack_from('<8I', elf, phoff + 32 * i) for i in range(n)]
    done = 0
    for p in ph:
        if p[0] != 0x60000000:
            continue
        o, end = p[1], p[1] + p[4]
        while o < end:
            w0, = struct.unpack_from('<I', elf, o)
            if w0 & 0xf:
                o += 8
                continue
            addend, off = struct.unpack_from('<II', elf, o + 4)
            if (w0 >> 4) & 0xf == 0 and addend in old:
                k = old.index(addend)
                struct.pack_into('<I', elf, o + 4, new[k])
                t = ph[(w0 >> 16) & 0xf][2] + off            # the stored pointer (target VA -> file offset)
                fo = next(sg[0] + t - sg[1] for sg in segments(elf) if sg[1] <= t < sg[1] + sg[3])
                assert struct.unpack_from('<I', elf, fo)[0] == base + old[k]
                struct.pack_into('<I', elf, fo, base + new[k])
                done += 1
            o += 12
    assert done == 12, f'hours: {done} relocations'


def find_all(elf, pat):
    p = bytes.fromhex(pat.replace(' ', ''))
    return [m.start() for m in re.finditer(re.escape(p), elf)]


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

    def asm(src, off):
        return bytes(ks.asm(src, to_va(elf, off))[0])

    def put(off, src, size, data=b''):
        code = asm(src, off)
        assert len(code) + len(data) <= size, (src, len(code), size)
        if data:
            code += b'\x00\xbf' * ((size - len(code) - len(data)) // 2) + data
        out = code + b'\x00\xbf' * ((size - len(code)) // 2)
        check_relocs(elf, off, len(out))
        elf[off:off + len(out)] = out

    def pcrel(reg, target, at):
        """movw/movt/add pc loading `target` (a VA in the same segment) at file offset `at`; position independent."""
        d = target - (to_va(elf, at) + 8 + 4)                # 'add reg, pc' is 8 bytes in; it reads pc = itself + 4
        return f'movw {reg}, #{d & 0xffff}; movt {reg}, #{(d >> 16) & 0xffff}; add {reg}, pc'

    # taller Latin
    hook = find_one(elf, HOOK.replace(' ', ''), 'height-hook') + 4
    cave = find_one(elf, CAVE, 'height-cave')
    g = VSCALE - 1
    assert g > 0, 'the height cave only grows letters'
    put(hook, f'b.w #{to_va(elf, cave)}', 4)
    put(cave, f'vmov.f32 s7, #{g}; vmul.f32 s6, s7, s19; vmov.f32 s7, #0.5; vmls.f32 s3, s6, s7; '
              f'vadd.f32 s7, s3, s19; vadd.f32 s7, s7, s6; b.w #{to_va(elf, hook + 4)}', 48)
    # name order and space (special case in the caller of the general builder)
    fva = to_va(elf, elf.find(b'\0%s %s\0') + 1)
    assert fva > 1
    for n, (pat, loads) in enumerate(NAME_SEQS):
        pat = pat.replace(' ', '')
        at = find_one(elf, pat, f'name-{n}')
        size = len(pat) // 2
        blx = next(md.disasm(bytes(elf[at + 14 - 2 * n:at + 18 - 2 * n]), to_va(elf, at + 14 - 2 * n)))
        assert blx.mnemonic == 'blx', blx
        sprintf = int(blx.op_str.lstrip('#'), 16) - 0x50          # the import stub before strcpy's
        lo = len(asm(loads, at + 8))
        put(at + 8, f'{loads}; {pcrel("r1", fva, at + 8 + lo)}; adds r0, r6, #0; blx #{sprintf}',
            size - 8)                                             # the 'b' back to the loop after the pattern stays
    tcave = ticker_patch(elf, ks, md, put)
    # the general officer name builder (1.00 0x810e409a): strcpy(dst, family) ... strcpy(dst + strlen(family),
    # given) -> jump to a cave: sprintf(dst, "%s %s", given, family), with its own format string
    at = find_one(elf, NAME_JOIN, 'name-join')
    br = next(md.disasm(bytes(elf[at + 14:at + 16]), to_va(elf, at + 14)))
    assert br.mnemonic == 'b', br
    done = int(br.op_str.lstrip('#'), 16)
    cave = tcave + NAME_CAVE
    fmt_va = to_va(elf, cave) + 28
    put(cave, f'add r2, sp, #0x20; mov r3, sp; adr.w r1, #{fmt_va}; mov r0, r6; blx #{sprintf}; b.w #{done}',
        36, data=b'%s %s\0\0\0')
    assert elf[cave + 28:cave + 34] == b'%s %s\0'
    put(at, f'b.w #{to_va(elf, cave)}', 14)
    hours_patch(elf, tcave + HOURS_CAVE)
    # glyph budget: each text draw call rolls the glyph count back after submitting its glyphs (GLYPH_ROLLBACK)
    for n, (pat, at_in, asm_src, count) in enumerate(GLYPH_ROLLBACK):
        sites = find_all(elf, pat)
        assert len(sites) == count, (pat, len(sites))
        gcave = tcave + GLYPH_CAVE + 16 * n
        put(gcave, asm_src, 16)
        for s in sites:
            put(s + at_in, f'bl #{to_va(elf, gcave)}', 4)
    # fit to width: the string drawer's 4 callers go through the FIT cave
    draw = to_va(elf, find_one(elf, DRAW_FN, 'draw-string'))
    measure = to_va(elf, find_one(elf, MEASURE_FN, 'measure-string'))
    fcave = tcave + FIT_CAVE
    put(fcave, FIT_ASM.format(draw=draw, measure=measure), FIT_SIZE)
    start = find_one(elf, DRAW_FN, 'draw-string')
    sites = [o for o in range(start, start + 0x1400, 2)
             for x in md.disasm(bytes(elf[o:o + 4]), to_va(elf, o), count=1)
             if x.mnemonic == 'bl' and x.op_str == f'#{draw:#x}']
    assert len(sites) == 4, [hex(to_va(elf, s)) for s in sites]
    for s in sites:
        put(s, f'bl #{to_va(elf, fcave)}', 4)


# System message windows (autosave notice, Yes/No and save/load prompts; 1.00 0x81340950-0x81342100): every
# constructor writes the text size 30 (UI units of 1/2 px: a 15 px em) into the window's size fields. The window
# measures its text and resizes itself, so a larger size needs no other change: 40 = about the dialogue text size.
POPUP_SIZE = 40
POPUP_PATCHES = [  # (name, pattern, offset, new, expected matches)
    ('popup-1', 'e163083221641e2360635ff0', 6, '%02x23', 2),            # movs r3,#30 (two identical constructors)
    ('popup-3', 'c3f6196084f844101e22a1635ff08146', 8, '%02x22', 1),    # movs r2,#30
    ('popup-4', 'c3f6196084f844101e22a1635ff08145', 8, '%02x22', 1),
    ('popup-5', 'a163c3f61960e1631e2221645ff0ff33', 8, '%02x22', 1),
    ('popup-6', 'c3f61960c4f83c905ff01e0ac4f84090', 8, '5ff0%02x0a', 1),  # movs.w sl,#30
    ('popup-7', 'c3f61960c4f838805ff01e0921635ff0', 8, '5ff0%02x09', 1),  # movs.w sb,#30
]


# Text layout fixes (bytes in place, no new code; each pattern found `count` times in 1.00 and 1.05):
#   Two dialogue windows; the Japanese uses 2 rows, the English needs 3. Line pitch = size field + gap (units of
#   1/2 px); both windows get pitch 38 (19 px) and the text 12-16 units higher, so 3 rows sit inside the frame:
#   - Narration box (battle preparation map; 1.00 constructor 0x81314058): size 36, gap 12.0 -> 2.0 (dlg-gap). Its
#     text origin goes through a setter only this class calls (1.00 0x81340b82): it now subtracts 12 from y and
#     falls through into the next function's 'return 0/1' (r0 is not used by either caller) (dlg-ytop).
#   - Town / event talk window (portrait and name plate; 1.00 class 0x812bd3d0): its text draw (1.00 0x812bdd54)
#     ignores the text box fields and sets the renderer itself: size 36.0, gap 12.0 -> 2.0 (talk-gap). The text
#     origin (+0x4a88/+0x4a8c, also used by the keyword underline) comes from a setter (1.00 0x812bd622) whose two
#     callers pass x 126, y 72 -> y 56 (talk-y1, talk-y2): 16 units higher, rows fit the frame with the font's
#     centred letters. (v0.3.5 patched the text box fields of this class: no effect on hardware.)
#   The keyword (link) rectangles are computed with size 36 and their own gap (link-gap): 2.0 keeps pitch 38.
#   Not patched: the speech bubbles over town NPCs (1.00 manager 0x81095de0, 3 windows created at 0x81095a02 by the
#   town scene; text draw 0x812bb3be, size 30, gap 9.0). The box is the measured text + 45 units wide and the text
#   starts at x 24 (set at 0x81095a70), so the game's own values fit English. v0.3.9 / v0.3.16 had moved that x to
#   40 / 72 believing it was the battle dialogue box: on hardware (v0.3.18) the town bubble text then started ~35 px
#   in and ran past the box's right edge, and the battle dialogue box is drawn by other code.
#   Keyword rectangles (1.00 0x813199b8) keep their own width rule: Latin letters counted 1 em wide (the underline
#   was far right of the blue words) -> the same half-width branch and K as the 'measure'/'draw' patches.
#   Popup layouts (3 functions, 1.00 0x81340bd2 / 0x813414fa / 0x81341a3e) measure with whatever wrap width another
#   screen left set, so a popup with full-width characters could be measured wrapped and get a narrow frame: the
#   wrap width is reset to the maximum (0xffff) before measuring.
#   uxtb: the measure and link code test only the last byte of a UTF-8 character for 'ASCII' (... ・ ♪ é counted
#   half-width but drawn 1 em): test the whole code.
def layout_patches(scale):
    k = 'b' + SCALE_VMOV[scale][1:]          # vmov.f32 s0,#K (SCALE_VMOV encodes s1)
    return [
        ('dlg-gap', 'c4f85802 0021 c4f85c02 c4f24011 c4f86012', 10, 'c4f20001', 1),      # movt r1,#0x4000 (2.0)
        # subs r2,#12; str.w r1,[r0,#0x24c]; str.w r2,[r0,#0x250] (the bx lr is dropped)
        ('dlg-ytop', 'c0f84c12 c0f85022 7047 d0f87012', 0, '0c3a c0f84c12 c0f85022', 1),
        ('talk-gap', '0af5a351 0990 0020 c4f24010 0860', 8, 'c4f20000', 1),              # movt r0,#0x4000 (2.0)
        ('talk-y1', '281c 7e21 4822', 4, '3822', 1),                                     # movs r2,#72 -> #56
        ('talk-y2', '7e21 8058 4822', 4, '3822', 1),
        ('link-gap', '0022 4942 e318 c4f24012 c260', 6, 'c4f20002', 1),                  # movt r2,#0x4000 (2.0)
        ('popup-maxw', '0024c2ed010a95ed980a02945b420394', 0, 'c2ed010a95ed980a6ff000445b421461', 3),
        ('link-half', 'd8f84c00 c0b9 9ded040a', 4, '18e0', 1),                           # cbnz -> b
        ('link-K', 'b6ee000a d8ed150a', 0, k, 1),                                        # vmov.f32 s0,#0.5 -> #K
        ('meas-uxtb', 'd1b2 ddf82094 03f10108', 0, '1146', 1),                           # uxtb r1,r2 -> mov r1,r2
        ('link-uxtb', '5ffa82fe ddf80080 bef1200f', 0, '964600bf', 1),                   # uxtb.w lr,r2 -> mov lr,r2
    ]


def counted_patches(elf: bytearray, patches):
    for name, pat, at, new, count in patches:
        pat, new = bytes.fromhex(pat.replace(' ', '')), bytes.fromhex(new)
        hits = [m.start() for m in re.finditer(re.escape(pat), elf)]
        if len(hits) != count:
            raise SystemExit(f'patch {name}: pattern found {len(hits)} times (expected {count})')
        for h in hits:
            check_relocs(elf, h + at, len(new))
            elf[h + at:h + at + len(new)] = new


def popup_patches(elf: bytearray, size=POPUP_SIZE):
    for name, pat, at, new, count in POPUP_PATCHES:
        pat, new = bytes.fromhex(pat), bytes.fromhex(new % size)
        hits = [m.start() for m in re.finditer(re.escape(pat), elf)]
        if len(hits) != count:
            raise SystemExit(f'patch {name}: pattern found {len(hits)} times (expected {count})')
        for h in hits:
            check_relocs(elf, h + at, len(new))
            elf[h + at:h + at + len(new)] = new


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
        popup_patches(elf)
        counted_patches(elf, layout_patches(SCALE))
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
