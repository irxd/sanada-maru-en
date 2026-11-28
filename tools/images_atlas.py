"""English sprites inside UI atlases (textures holding many sprites, cut out by fixed rectangles).

The PS4 atlases are twice the size and often arranged differently, so each Japanese sprite is replaced one by one:
the PS4 English sprite (rectangle given in Vita-scale coordinates, i.e. on the PS4 texture scaled to the Vita size)
is cropped to its visible pixels and fitted into the Vita sprite's rectangle, which is cleared first. Texture sizes
and sprite rectangles never change; only the DXT5 blocks that touch a changed rectangle are re-encoded.

SPRITES: {(entry, texture): [(vita_rect, ps4_rect, align), ...]}, rects as (x0, y0, x1, y1), align 'l'/'c'/'r'.
build(v, p, mp) is called by tools/build_images.py.
"""
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from g1t import parse_g1t                                  # noqa: E402
from ps4tex import decode, data_start                      # noqa: E402
from dxt import unswizzle_blocks, swizzle_blocks, encode_dxt5_block   # noqa: E402

SQUEEZE = 0.6

SPRITES = {
    # title screen (1ST 13): menu words, normal (grey) and selected (orange); copyright line.
    # The logo and 'Press start button' stay (the PS4 one says 'Press touch pad button').
    (13, 0): [
        ((461, 599, 555, 621), (497, 596, 590, 614), 'c'),    # はじめから -> New Game
        ((461, 635, 555, 658), (506, 632, 581, 650), 'c'),    # つづきから -> Continue
        ((461, 670, 557, 694), (737, 668, 831, 686), 'c'),    # データ共有 -> Share Data
        ((585, 596, 687, 625), (621, 593, 719, 617), 'c'),    # selected
        ((585, 631, 687, 661), (629, 629, 710, 653), 'c'),
        ((585, 667, 688, 697), (859, 665, 960, 689), 'c'),
        ((706, 638, 821, 662), (751, 632, 840, 650), 'c'),    # ダウンロード -> Download
        ((724, 675, 802, 698), (728, 704, 840, 726), 'c'),    # 終章から -> From Epilogue
        ((832, 635, 952, 665), (875, 629, 969, 653), 'c'),    # selected
        ((849, 672, 933, 701), (851, 701, 969, 729), 'c'),
        ((48, 736, 553, 773), (37, 692, 684, 725), 'l'),      # copyright
    ],
    # HUD / common atlas (1ST 5, texture 2), approximate rects ('~' = tighten to the visible pixels)
    (5, 2): [
        ((3, 607, 98, 638), (872, 582, 990, 618), '~c'),      # (-)待機 -> (-)Wait
        ((3, 640, 62, 667), (930, 638, 984, 668), '~c'),      # はい (grey) -> Yes
        ((172, 638, 224, 670), (343, 648, 392, 674), '~c'),   # はい (red) -> Yes
        ((452, 640, 518, 667), (796, 647, 838, 672), '~c'),   # いいえ (grey) -> No
        ((887, 640, 962, 672), (417, 653, 458, 680), '~c'),   # いいえ (red) -> No
        ((492, 600, 590, 634), (497, 593, 608, 624), '~c'),   # 護衛 -> Protect
        ((612, 596, 698, 624), (707, 596, 793, 624), '~c'),   # 合戦中 -> In Battle
        ((709, 596, 792, 624), (238, 600, 327, 630), '~c'),   # 探索中 -> Exploring
        ((812, 596, 908, 627), (238, 568, 348, 599), '~c'),   # 任意 -> Free
        ((872, 568, 968, 597), (607, 596, 707, 624), '~c'),   # 城下町 -> Castle Town
        ((432, 666, 522, 682), (626, 668, 718, 686), '~c'),   # メイン -> Hero
        ((677, 670, 763, 687), (732, 676, 818, 694), '~c'),   # パートナー -> Companion
        ((572, 651, 636, 676), (473, 666, 547, 690), '~c'),   # 一手 badge -> STRATAGEM
        # season bars (夏/秋/冬) stay: they include a picture and the PS4 bars are shaped differently
    ],
    # battle feedback (1ST 7). The 勝利/敗北/失敗/終了 stamps are pairs of single-kanji sprites on the Vita but
    # whole words on the PS4 (another layout): left as they are for now.
    (7, 0): [
        ((975, 100, 1291, 216), (970, 110, 1334, 209), 'c'),  # 次の一手! -> Stratagem
        ((942, 527, 1027, 557), (1800, 503, 1950, 532), 'l'), # 次の一手 (small) -> Stratagems
        ((1486, 527, 1585, 561), (1348, 534, 1460, 560), 'l'),  # 一手発動! -> Stratagem triggered!
    ],
}


# Atlases with the same layout on both platforms: sprites are found automatically (clusters of visible pixels)
# and each Vita sprite takes the PS4 sprite that overlaps it most. {(entry, texture): (region, align)}
AUTO = {
    (20, 1): ((0, 0, 2048, 2048), 'c'),      # officer name plates (brush) -> English plates
}


def find_boxes(im, region, grow=3, thr=24):
    """Bounding boxes of clusters of visible pixels (alpha > thr, joined within `grow` px) inside region."""
    from PIL import ImageFilter
    a = im.crop(region).getchannel('A').point(lambda x: 255 if x > thr else 0)
    a = a.filter(ImageFilter.MaxFilter(2 * grow + 1))
    w, h = a.size
    px = a.load()
    seen = bytearray(w * h)
    out = []
    for y in range(h):
        for x in range(w):
            if px[x, y] and not seen[y * w + x]:
                st = [(x, y)]
                seen[y * w + x] = 1
                x0 = x1 = x
                y0 = y1 = y
                while st:
                    cx, cy = st.pop()
                    x0, x1, y0, y1 = min(x0, cx), max(x1, cx), min(y0, cy), max(y1, cy)
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < w and 0 <= ny < h and px[nx, ny] and not seen[ny * w + nx]:
                            seen[ny * w + nx] = 1
                            st.append((nx, ny))
                if (x1 - x0) * (y1 - y0) >= 60 and x1 - x0 < 700 and y1 - y0 < 200:   # not a picture
                    out.append((region[0] + x0, region[1] + y0, region[0] + x1 + 1, region[1] + y1 + 1))
    return out


def auto_pairs(vita_img, ps4_img, region, align):
    def iou(a, b):
        ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
        inter = ix * iy
        return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)
    vb, pb = find_boxes(vita_img, region), find_boxes(ps4_img, region)
    out = []
    for b in vb:
        best = max(pb, key=lambda c: iou(b, c), default=None)
        if best is not None and iou(b, best) > 0.3:
            out.append((b, best, align))
    return out


def fit(im, size, align):
    box = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    if box:
        im = im.crop(box)
    w, h = size
    if im.width > w:
        im = im.resize((max(1, round(im.width * max(SQUEEZE, w / im.width))), im.height), Image.LANCZOS)
    if im.width > w or im.height > h:
        k = min(w / im.width, h / im.height)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    x = {'l': 0, 'c': (w - im.width) // 2, 'r': w - im.width}[align]
    return im, (x, (h - im.height) // 2)


def tighten(img, rect, pad=1):
    """Shrink an approximate rectangle to the visible pixels inside it (plus `pad`)."""
    box = img.crop(rect).getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    if not box:
        return rect
    return (max(rect[0], rect[0] + box[0] - pad), max(rect[1], rect[1] + box[1] - pad),
            min(rect[2], rect[0] + box[2] + pad), min(rect[3], rect[1] + box[3] + pad))


def patch_texture(d: bytes, t, sprites, ps4_img):
    """Return new raw texture data (Vita-swizzled DXT5) with the sprites replaced."""
    assert t['fmt'] == 0x12, 'only DXT5 atlases are handled'
    w, h = t['w'], t['h']
    s = data_start(d, t)
    blocks = bytearray(unswizzle_blocks(d[s:s + w * h], w, h, 16))
    im = decode(d, t)
    touched = set()
    for vr, pr, align in sprites:
        if align.startswith('~'):          # approximate rectangles: tighten both to the visible pixels
            align = align[1:]
            vr, pr = tighten(im, vr), tighten(ps4_img, pr)
        x0, y0, x1, y1 = vr
        im.paste(Image.new('RGBA', (x1 - x0, y1 - y0), (0, 0, 0, 0)), (x0, y0))
        art, (dx, dy) = fit(ps4_img.crop(pr), (x1 - x0, y1 - y0), align)
        im.alpha_composite(art, (x0 + dx, y0 + dy))
        touched |= {(bx, by) for by in range(y0 // 4, (y1 + 3) // 4) for bx in range(x0 // 4, (x1 + 3) // 4)}
    px = im.load()
    bw = w // 4
    for bx, by in touched:
        blk = [px[bx * 4 + x, by * 4 + y] for y in range(4) for x in range(4)]
        blocks[(by * bw + bx) * 16:(by * bw + bx + 1) * 16] = encode_dxt5_block(blk)
    return swizzle_blocks(bytes(blocks), w, h, 16)


def build(v, p, mp):
    out = {}
    for key in sorted(set(SPRITES) | set(AUTO)):
        entry, k = key
        d = out.get(entry) or v.read(entry)
        dp = p.read(mp[entry])
        t = parse_g1t(d)['textures'][k]
        tp = parse_g1t(dp)['textures'][k]
        ps4 = decode(dp, tp, ps4=True).resize((t['w'], t['h']), Image.LANCZOS)
        sprites = list(SPRITES.get(key, []))
        if key in AUTO:
            sprites += auto_pairs(decode(d, t), ps4, *AUTO[key])
        new = patch_texture(d, t, sprites, ps4)
        s = data_start(d, t)
        out[entry] = d[:s] + new + d[s + len(new):]
    return out
