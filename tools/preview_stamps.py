"""Preview the two-sprite result stamps (1ST entry 7) as the game draws them, without playing.

The Vita draws a stamp such as 終了 as two sprites; STAMPS in images_atlas.py gives, for stamps that were fitted to a
hardware screenshot, where the second sprite is drawn relative to the first ('at', screen px, 1:1, unrotated).
This builds the patched texture exactly as the release does (DXT5 included), decodes it, and draws each fitted
stamp both ways: the Japanese original (a check of the placement: the kanji must look as in the game) and the
English. Writes one PNG (default build/preview/stamps.png).

    python -P tools/preview_stamps.py [--out file.png] [--bg screenshot.png x y]
--bg draws the English stamp over a crop of a screenshot, with the first sprite's top-left at (x, y).
"""
import argparse
import json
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


def draw(tex, r1, r2, at, bg=(28, 28, 36, 255)):
    a, b = tex.crop(r1), tex.crop(r2)
    dx, dy = at
    x0, y0 = min(0, dx), min(0, dy)
    w = max(a.width, dx + b.width) - x0
    h = max(a.height, dy + b.height) - y0
    im = Image.new('RGBA', (w + 16, h + 16), bg)
    im.alpha_composite(a, (8 - x0, 8 - y0))
    im.alpha_composite(b, (8 + dx - x0, 8 + dy - y0))     # the second sprite is drawn on top
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=str(ROOT / 'build/preview/stamps.png'))
    ap.add_argument('--bg', nargs=3, metavar=('SCREENSHOT', 'X', 'Y'))
    a = ap.parse_args()
    v = LinkData(ROOT / 'decrypted/app' / TID / 'Data/LINKDATA_1ST.BIN')
    p = LinkData(ROOT / 'dump/ps4/Data/LINKDATA_ENG_1ST.BIN')
    mp = {int(k): x for k, x in json.loads((ROOT / 'text/ps4_map.json').read_text())['1ST'].items()}
    built = ia.build(v, p, mp)
    rows = []
    for (entry, k), stamps in ia.STAMPS.items():
        jp = decode(v.read(entry), parse_g1t(v.read(entry))['textures'][k])
        en = decode(built[entry], parse_g1t(built[entry])['textures'][k])
        for pr, r1, r2, *opt in stamps:
            at = (opt[0] if opt else {}).get('at')
            if not at:
                continue
            row = [draw(jp, r1, r2, at), draw(en, r1, r2, at)]
            if a.bg:
                shot = Image.open(a.bg[0]).convert('RGBA')
                x, y = int(a.bg[1]), int(a.bg[2])
                pic = row[1]
                crop = shot.crop((x - 8, y - 8, x - 8 + pic.width, y - 8 + pic.height))
                over = crop.copy()
                over.alpha_composite(en.crop(r1), (8, 8))
                over.alpha_composite(en.crop(r2), (8 + at[0], 8 + at[1]))
                row.append(over)
            rows.append(row)
    w = sum(im.width for im in rows[0]) + 8 * len(rows[0])
    h = sum(r[0].height + 8 for r in rows)
    sheet = Image.new('RGB', (w, h), (0, 0, 0))
    y = 0
    for r in rows:
        x = 0
        for im in r:
            sheet.paste(im.convert('RGB'), (x, y))
            x += im.width + 8
        y += r[0].height + 8
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(out)
    print(out)


if __name__ == '__main__':
    main()
