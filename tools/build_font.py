"""English font for the Vita's half-width font page.

Usage: build_font.py [--out build/font] [--preview PNG]

The Vita font (LINKDATA_1ST[2]) has 4 full-width pages and one half-width ASCII page (texture 4, 256x256, 16x32
cells): a thin condensed typewriter face the game never used (tools/build_eboot.py turns its path on). It is
replaced by a 512x512 page of 34x34 cells (15 per row) with Bahnschrift SemiBold Condensed (Windows font): bold,
~0.34 em per lowercase letter, so English fits the boxes without being squeezed. (The PS4 English font was tried:
at the same height it is ~40% wider.)

A cell is one em (34 px). Letters fill rows 1-32; rows 0 and 33 stay empty so the bilinear filter does not bleed
neighbouring glyphs in. Each glyph's pen is at x=1; its width = the font's advance + 1 px. build_eboot.py writes
these widths into the eboot's half-width width table, sets the descriptor's page/cell size and columns and makes
the advance size * width / 34.

Writes <out>/font.g1t (new LINKDATA_1ST[2]) and <out>/widths.json ({"codes": [...], "widths": [...]} in the order
of the eboot's half-width code list, slot 27 = ';' instead of the original duplicate ',').
"""
import argparse
import json
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / 're'))
from linkdata import LinkData            # noqa: E402
from g1t import parse_g1t                 # noqa: E402
from build_images import encode_dxt5      # noqa: E402
from velf import VitaElf                  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'
DESC_VA = 0x81601124          # font descriptor in the 1.00 eboot (same contents in 1.05)
PAGE, CELL, COLS = 512, 34, 15
PT = 30                       # letters fill rows 1-32 of the 34 px cell (rows 0 and 33 stay empty)
FONT = (r'C:\Windows\Fonts\bahnschrift.ttf', b'SemiBold Condensed')


def code_list(elf):
    e = VitaElf(str(elf))
    n = struct.unpack('<H', e.read(DESC_VA + 0x2c, 2))[0]
    codes = list(struct.unpack(f'<{n}I', e.read(e.u32(DESC_VA + 0x18), 4 * n)))
    if codes[27] == 0x2c:     # duplicate ',' where ';' belongs (the list is binary-searched, so it must be sorted)
        codes[27] = 0x3b
    if codes[95] == 0x20:     # a second space after '~': the search (hi = n) then misses '|' '}' '~' (drawn as '?')
        codes[95] = 0xa0
    assert codes == sorted(codes)
    return codes


def load_font():
    ft = ImageFont.truetype(FONT[0], PT)
    ft.set_variation_by_name(FONT[1])
    return ft


def baseline(ft):
    # Tallest ink (brackets, 'l') starts at row 1. With the letters' tops at row 1 the letters sat ~4 px above
    # the cell centre, where Japanese glyphs are centred: English looked 2 screen px high between ruled lines
    # (v0.3.5 hardware). Brackets and '|' reach 4 px higher, so this moves everything down 4 px (letter bodies
    # now centred); the lowest ink ('j', brackets) ends at row 32.
    import string
    ink = string.ascii_letters + string.digits + '()[]{}|'
    asc = -min(ft.getbbox(c, anchor='ls')[1] for c in ink)
    return 1 + asc


# '|' is drawn as a second space: the button guide bar drops ASCII spaces, so its English uses '|' between words
# (tools/build_text.py; other text never has '|', textwrap_vita.FIXUPS turns it into '/').
BLANK = '|'


def build(vita_font: bytes, codes):
    ft = load_font()
    base = baseline(ft)
    page = Image.new('RGBA', (PAGE, PAGE), (255, 255, 255, 0))
    alpha = Image.new('L', (PAGE, PAGE), 0)
    dr = ImageDraw.Draw(alpha)
    widths = []
    for i, c in enumerate(codes):
        w = 0
        if 0x20 <= c < 0x7f:
            ch = chr(c)
            w = min(CELL, round(ft.getlength(' ' if ch == BLANK else ch)) + 1)
            cx, cy = (i % COLS) * CELL, (i // COLS) * CELL
            if cy + CELL <= PAGE and ch not in (' ', BLANK):
                cell = Image.new('L', (CELL, CELL), 0)
                ImageDraw.Draw(cell).text((1, base), ch, font=ft, fill=255, anchor='ls')
                cell.paste(0, (0, 0, CELL, 1))                  # keep the first and last rows empty: the
                cell.paste(0, (0, CELL - 1, CELL, CELL))        # bilinear filter would bleed them into neighbours
                alpha.paste(cell, (cx, cy))
        widths.append(w)
    page.putalpha(alpha)
    # new G1T: texture 4 (the last one) gets the new page; header dims byte and file size updated
    t = parse_g1t(vita_font)['textures'][4]
    p = t['off']
    ext = struct.unpack_from('<I', vita_font, p + 8)[0] if vita_font[p + 7] else 0
    head = bytearray(vita_font[p:p + 8 + ext])
    head[2] = (PAGE.bit_length() - 1) | (PAGE.bit_length() - 1) << 4
    out = bytearray(vita_font[:p] + head + encode_dxt5(page))
    struct.pack_into('<I', out, 8, len(out))
    return bytes(out), widths, page


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=str(ROOT / 'build/font'))
    ap.add_argument('--preview')
    a = ap.parse_args()
    codes = code_list(ROOT / 'dump/eboot/app' / TID / 'eboot.bin.elf')
    v = LinkData(ROOT / 'decrypted/app' / TID / 'Data/LINKDATA_1ST.BIN')
    font, widths, page = build(v.read(2), codes)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'font.g1t').write_bytes(font)
    (out / 'widths.json').write_text(json.dumps({'codes': codes, 'widths': widths}))
    if a.preview:
        bg = Image.new('RGBA', page.size, (60, 60, 90, 255))
        bg.alpha_composite(page)
        bg.save(a.preview)
    print(f'font page {PAGE}x{PAGE}, {sum(1 for w in widths if w)} glyphs -> {out}')


if __name__ == '__main__':
    main()
