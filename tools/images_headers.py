"""English screen headers, character name banners and chapter title cards (one texture per entry, PS4 = 2x).

1ST 9726-10047   screen headers, 512x64 (環境設定, ロード, 真田本城, 探索マップ/城下町選択, ...; town/area names)
1ST 10418-10486  character name banners, 512x128
1ST 10537-10572  chapter title cards (three styles), 512x256

The PS4 twin (text/ps4_map.json, checked side by side) is the same picture in English at twice the size, so it is
scaled to the Vita size as it is. Placeholder entries (the same Japanese header repeated, unused) are Japanese on
the PS4 too and come out unchanged. One pair is shifted on the PS4: the English 'Exploration Map / Select Town' is
in the twin of 9739 (a placeholder), so 9746 takes that one, and 9747 (城下町選択 alone) gets its 'Select Town' half.
build(v, p, mp) is called by tools/build_images.py.
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from g1t import parse_g1t                       # noqa: E402
from ps4tex import decode                       # noqa: E402

RANGES = [(9726, 10007), (10009, 10047), (10418, 10486), (10537, 10572)]
SOURCE = {9746: 9739}                 # Vita entry -> Vita entry whose PS4 twin holds its English
SELECT_TOWN = (9747, 9739, 209)       # entry, source entry, x (Vita scale) where 'Select Town' starts
# headers drawn clipped on their screen: entry -> right edge (px) the English must end before (squeezed horizontally)
SQUEEZE_TO = {9783: 290}              # Character Development: that screen shows only ~300 px of the header


def ps4_half(p, mp, k, size):
    d = p.read(mp[k])
    im = decode(d, parse_g1t(d)['textures'][0], ps4=True)
    assert (im.width // 2, im.height // 2) == size, (k, im.size, size)
    return im.resize(size, Image.LANCZOS)


def build(v, p, mp):
    from build_images import rebuild_g1t
    out = {}
    for lo, hi in RANGES:
        for k in range(lo, hi + 1):
            d = v.read(k)
            t = parse_g1t(d)['textures'][0]
            size = (t['w'], t['h'])
            if k == SELECT_TOWN[0]:
                src = ps4_half(p, mp, SELECT_TOWN[1], size)
                im = Image.new('RGBA', size, (0, 0, 0, 0))
                part = src.crop((SELECT_TOWN[2], 0, size[0], size[1]))
                im.paste(part, (4, 0))
            else:
                im = ps4_half(p, mp, SOURCE.get(k, k), size)
                if k in SQUEEZE_TO:
                    box = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
                    art = im.crop(box)
                    w = SQUEEZE_TO[k] - box[0]
                    if art.width > w:
                        im = Image.new('RGBA', size, (0, 0, 0, 0))
                        im.paste(art.resize((w, art.height), Image.LANCZOS), (box[0], box[1]))
            out[k] = rebuild_g1t(d, im)
    return out
