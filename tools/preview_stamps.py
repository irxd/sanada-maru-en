"""Preview the two-sprite result stamps (1ST entry 7) as the game draws them, without playing.

The sprite rectangles are read from the sprite table in the eboot (1.00 and 1.05 must agree with each other and with
STAMPS in images_atlas.py). The texture is built exactly as the release does (DXT5 included) and decoded. Each stamp
is drawn like the game does: the whole 156x156 cells, the second one STAMP_STEP px from the first. Left = Japanese
original (a check of the placement), right = English. Writes one PNG (default build/preview/stamps.png).

    python -P tools/preview_stamps.py [--out file.png] [--bg screenshot.png X Y]
--bg adds the English stamps drawn on a screenshot with the first cell's top-left at (X, Y).
"""
import argparse
import json
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import images_atlas as ia                                   # noqa: E402
from g1t import parse_g1t                                  # noqa: E402
from linkdata import LinkData                              # noqa: E402
from ps4tex import decode                                  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'


def stamp_cells():
    """{(x, y)} of the stamp cells in the eboot's sprite table; both game versions must be the same."""
    got = []
    for ver, off in ia.SPRITE_TABLE.items():
        d = (ROOT / 'dump/eboot' / ver / TID / 'eboot.bin.elf').read_bytes()
        got.append([struct.unpack_from('<8H', d, off + 16 * (ia.STAMP_IDS + k)) for k in range(8)])
    assert got[0] == got[1], 'the sprite tables of 1.00 and 1.05 differ'
    assert all(r[4] == r[5] == ia.STAMP_CELL for r in got[0]), got[0]
    return {(r[2], r[3]) for r in got[0]}


def draw(im, tex, c1, c2, at):
    """Draw the two cells on im like the game: first cell at `at`, second on top, STAMP_STEP away."""
    for c, (x, y) in ((c1, at), (c2, (at[0] + ia.STAMP_STEP[0], at[1] + ia.STAMP_STEP[1]))):
        im.alpha_composite(tex.crop((*c, c[0] + ia.STAMP_CELL, c[1] + ia.STAMP_CELL)), (x, y))
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=str(ROOT / 'build/preview/stamps.png'))
    ap.add_argument('--bg', nargs=3, metavar=('SCREENSHOT', 'X', 'Y'))
    a = ap.parse_args()
    cells = stamp_cells()
    v = LinkData(ROOT / 'decrypted/app' / TID / 'Data/LINKDATA_1ST.BIN')
    p = LinkData(ROOT / 'dump/ps4/Data/LINKDATA_ENG_1ST.BIN')
    mp = {int(k): x for k, x in json.loads((ROOT / 'text/ps4_map.json').read_text())['1ST'].items()}
    built = ia.build(v, p, mp)
    w, h = ia.STAMP_CELL + ia.STAMP_STEP[0] + 16, ia.STAMP_CELL + ia.STAMP_STEP[1] + 16
    rows = []
    for (entry, k), stamps in ia.STAMPS.items():
        jp = decode(v.read(entry), parse_g1t(v.read(entry))['textures'][k])
        en = decode(built[entry], parse_g1t(built[entry])['textures'][k])
        for _, _, _, c1, c2 in stamps:
            assert c1 in cells and c2 in cells, f'cells {c1} {c2} are not in the eboot sprite table'
            row = [draw(Image.new('RGBA', (w, h), (28, 28, 36, 255)), t, c1, c2, (8, 8)) for t in (jp, en)]
            if a.bg:
                x, y = int(a.bg[1]), int(a.bg[2])
                shot = draw(Image.open(a.bg[0]).convert('RGBA'), en, c1, c2, (x, y))
                row.append(shot.crop((x - 8, y - 8, x - 8 + w, y - 8 + h)))
            rows.append(row)
    sheet = Image.new('RGB', ((w + 8) * len(rows[0]), (h + 8) * len(rows)), (0, 0, 0))
    for j, r in enumerate(rows):
        for i, im in enumerate(r):
            sheet.paste(im.convert('RGB'), (i * (w + 8), j * (h + 8)))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(out)


if __name__ == '__main__':
    main()
