"""English UI textures: replace Vita textures with the PS4 English art, scaled to the Vita's resolution.

Usage: build_images.py [--vita DIR] [--ps4 DIR] [--src LINKDATA_1ST] [--out LINKDATA_1ST] [--only i,j,...]

The PS4 UI textures are twice the Vita's resolution, and the PS4 sizes each label texture to its English text
(e.g. Vita 128x32 '設定完了' -> PS4 128x64 'Exit' = 64x32 at Vita scale). Each listed Vita entry (a one-texture
G1T) gets the PS4 twin's texture scaled by 1/2, re-encoded as Vita DXT5 (Morton-swizzled) with the new size.
The PS4 twin comes from text/ps4_map.json; RANGES only lists runs where the pairing was checked by eye.

Run after build_text.py: --src defaults to the English LINKDATA_1ST it wrote, which is rewritten in place
(entries change size, so the archive is rebuilt).
"""
import argparse
import json
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from linkdata import LinkData, rewrite                 # noqa: E402
from g1t import parse_g1t                               # noqa: E402
from dxt import swizzle_blocks, encode_dxt5_block      # noqa: E402
from ps4tex import decode                               # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'

# Vita LINKDATA_1ST entries -> PS4 twin by text/ps4_map.json (checked side by side)
RANGES = [
    (2616, 2787),    # menu labels (normal + selected), 64-256 x 32
]


def encode_dxt5(im: Image.Image) -> bytes:
    w, h = im.size
    px = im.load()
    out = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            out += encode_dxt5_block([px[bx + x, by + y] for y in range(4) for x in range(4)])
    return swizzle_blocks(bytes(out), w, h, 16)


def log2(n):
    return n.bit_length() - 1


def rebuild_g1t(d: bytes, im: Image.Image) -> bytes:
    """One-texture Vita G1T (DXT5) with a new image (power-of-2 size)."""
    g = parse_g1t(d)
    assert g and len(g['textures']) == 1 and g['textures'][0]['fmt'] == 0x12
    t = g['textures'][0]
    p = t['off']
    head = bytearray(d[:p + 8 + (struct.unpack_from('<I', d, p + 8)[0] if d[p + 7] else 0)])
    head[p + 2] = log2(im.width) | log2(im.height) << 4
    data = encode_dxt5(im.convert('RGBA'))
    out = bytearray(head + data)
    struct.pack_into('<I', out, 8, len(out))
    return bytes(out)


def ps4_image(dp: bytes, size=None, left=0, right=None) -> Image.Image:
    """PS4 twin at half size. With `size` (the Vita texture's size), fit it into a canvas of that size: centred,
    shrunk only when it is larger."""
    g = parse_g1t(dp)
    t = g['textures'][0]
    im = decode(dp, t, ps4=True)
    im = im.resize((max(4, im.width // 2), max(4, im.height // 2)), Image.LANCZOS)
    if size is None:
        return im
    box = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    if im.size == size and (not box or box[2] <= (right or size[0])):
        return im
    return fit(im, size, left, right)


SQUEEZE = 0.6     # narrowest horizontal squeeze before the art is shrunk uniformly
LABEL_MAX = 196   # menu labels: right edge of the art, unless the Japanese label is wider


def fit(im: Image.Image, size, left=0, right=None):
    """Fit label art into a canvas of the Vita texture's size (the layout draws the texture into a fixed rectangle,
    so the size must not change): crop to the visible pixels, squeeze horizontally down to SQUEEZE, then shrink
    uniformly if needed; place it at `left` (where the Japanese ink starts), centred vertically. `right` = where the
    art must end (some menus show only the first ~200 px of a label texture)."""
    box = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    if box:
        im = im.crop(box)
    room = (right or size[0]) - left
    if im.width > room:
        sx = max(SQUEEZE, room / im.width)
        im = im.resize((max(1, round(im.width * sx)), im.height), Image.LANCZOS)
    if im.width > room or im.height > size[1]:
        k = min(room / im.width, size[1] / im.height)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    canvas.paste(im, (left, (size[1] - im.height) // 2))
    return canvas


def ink_left(img: Image.Image):
    box = img.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    return min(box[0], 4) if box else 0


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--ps4', default=str(ROOT / 'dump/ps4/Data'))
    ap.add_argument('--src', default=str(ROOT / 'build/rePatch' / TID / 'Data/LINKDATA_1ST.BIN'))
    ap.add_argument('--only', default='')
    ap.add_argument('--native', action='store_true', help='use the PS4 width (texture size changes)')
    a = ap.parse_args()
    mp = {int(k): v for k, v in json.loads((ROOT / 'text/ps4_map.json').read_text())['1ST'].items()}
    src = Path(a.src)
    tmp = src.with_suffix('.tmp')
    v = LinkData(src)
    p = LinkData(Path(a.ps4) / 'LINKDATA_ENG_1ST.BIN')
    only = {int(x) for x in a.only.split(',') if x}
    changes = {}
    for i in [i for lo, hi in RANGES for i in range(lo, hi + 1)]:
        if only and i not in only:
            continue
        d = v.read(i)
        if d[:4] != b'GT1G' or i not in mp:
            continue
        t = parse_g1t(d)["textures"][0]
        jp = decode(d, t)
        left = ink_left(jp)
        # side menus (castle town, pause menu) clip labels at ~200 px: English may be as wide as the Japanese, or
        # LABEL_MAX, whichever is more
        box = jp.getchannel('A').point(lambda x: 255 if x > 8 else 0).getbbox()
        right = min(t['w'], max(LABEL_MAX, box[2] if box else 0))
        changes[i] = rebuild_g1t(d, ps4_image(p.read(mp[i]), None if a.native else (t["w"], t["h"]), left, right))
    font = ROOT / 'build/font/font.g1t'          # English font page (tools/build_font.py)
    if font.exists() and not only:
        changes[2] = font.read_bytes()
    # other image groups: each module in tools/images_*.py has build(v, p, mp) -> {entry: new G1T bytes},
    # where v/p are the Vita (original) and PS4 LINKDATA_1ST and mp the Vita -> PS4 entry map
    import importlib
    orig = LinkData(ROOT / 'decrypted/app' / TID / 'Data/LINKDATA_1ST.BIN')
    for f in sorted(Path(__file__).parent.glob('images_*.py')):
        mod = importlib.import_module(f.stem)
        got = {i: b for i, b in mod.build(orig, p, mp).items() if not only or i in only}
        clash = set(got) & set(changes)
        if clash:
            raise SystemExit(f'{f.name}: entries already replaced by another group: {sorted(clash)[:10]}')
        changes.update(got)
        print(f'{f.stem}: {len(got)} textures')
    rewrite(v, tmp, changes)
    v.f.close()
    tmp.replace(src)
    print(f'{len(changes)} textures replaced in {src}')


if __name__ == '__main__':
    main()
