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
        ((0, 605, 98, 638), (872, 582, 990, 612), '~c'),      # (-)待機 -> (-)Wait (the plate starts at x 1)
        ((3, 640, 62, 667), (930, 638, 984, 668), '~c'),      # はい (grey) -> Yes
        ((172, 638, 224, 670), (343, 648, 392, 674), '~c'),   # はい (red) -> Yes
        ((452, 640, 518, 667), (796, 647, 838, 672), '~c'),   # いいえ (grey) -> No
        ((887, 640, 962, 672), (417, 653, 458, 680), '~c'),   # いいえ (red) -> No
        # 護衛 -> Protect: plate rows 609-633. Rows 596-602 belong to a panel frame the game stretches under the hero
        # panel: v0.3.11/12 cleared them and drew the plate into them (the blue line under the box)
        ((492, 608, 590, 635), (497, 593, 608, 624), "~c"),
        ((612, 596, 698, 624), (707, 596, 793, 624), '~c'),   # 合戦中 -> In Battle
        ((709, 596, 792, 624), (238, 600, 327, 630), '~c'),   # 探索中 -> Exploring
        ((812, 596, 908, 627), (238, 568, 348, 599), '~c'),   # 任意 -> Free
        ((872, 568, 968, 597), (607, 596, 707, 624), '~c'),   # 城下町 -> Castle Town
        ((430, 666, 524, 678), (625, 674, 719, 689), 'c'),    # メイン -> Hero (bar rows 668-676)
        # パートナー -> Companion: bar rows 674-685 exactly. The game shows the rows just above it under the hero
        # panel (empty in the Japanese art), so the bar must not move up (v0.3.11 had it 2 rows higher: a blue line)
        ((675, 674, 765, 686), (720, 676, 814, 691), 'c'),
        ((572, 651, 636, 676), (473, 666, 547, 690), '~c'),   # 一手 badge -> STRATAGEM
        ((337, 583, 387, 630), (0, 608, 60, 662), '~c'),   # 達成 stamp (battle list) -> Cleared
        # season plates (save slots): whole plate with its picture, same shape on both platforms
        ((961, 378, 1021, 398), (373, 686, 435, 706), 'l'),   # 春 -> Spring
        ((241, 666, 301, 686), (817, 686, 879, 706), 'l'),    # 夏 -> Summer
        ((889, 670, 949, 690), (439, 692, 501, 712), 'l'),    # 秋 -> Autumn
        ((953, 674, 1013, 694), (625, 692, 687, 712), 'l'),   # 冬 -> Winter
    ],
    # chapter titles and chapter numbers (1ST 22, texture 1): same order on both platforms
    (22, 1): [
        ((6, 9, 138, 76), (4, 3, 200, 33), '+c'),
        ((150, 5, 282, 77), (244, 3, 438, 33), '+c'),
        ((299, 7, 427, 77), (484, 3, 597, 33), '+c'),
        ((439, 5, 570, 78), (724, 3, 869, 33), '+c'),
        ((580, 6, 713, 76), (4, 45, 191, 75), '+c'),
        ((728, 7, 857, 76), (244, 45, 420, 75), '+c'),
        ((871, 5, 1001, 79), (484, 45, 690, 80), '+c'),
        ((9, 92, 134, 159), (724, 45, 956, 80), '+c'),
        ((149, 90, 282, 162), (4, 87, 201, 117), '+c'),
        ((297, 89, 427, 161), (244, 87, 416, 122), '+c'),
        ((438, 91, 568, 161), (484, 87, 679, 117), '+c'),
        ((585, 89, 714, 163), (724, 87, 907, 117), '+c'),
        ((727, 91, 857, 161), (4, 129, 141, 159), '+c'),
        ((870, 89, 1001, 162), (244, 129, 378, 164), '+c'),
        ((7, 173, 134, 246), (484, 129, 684, 159), '+c'),
        ((152, 173, 280, 246), (723, 129, 861, 159), '+c'),
        ((298, 172, 426, 247), (4, 171, 186, 201), '+c'),
        ((460, 172, 577, 223), (257, 171, 386, 198), 'c'),
        ((608, 172, 725, 223), (407, 171, 539, 197), 'c'),
        ((756, 172, 873, 223), (557, 171, 689, 197), 'c'),
        ((904, 172, 1021, 223), (707, 171, 839, 197), 'c'),
        ((460, 232, 577, 283), (857, 171, 989, 197), 'c'),
        ((608, 232, 725, 283), (257, 201, 389, 227), 'c'),
        ((756, 232, 873, 283), (407, 201, 539, 227), 'c'),
        ((904, 232, 1021, 283), (557, 201, 689, 227), 'c'),
        ((28, 256, 145, 307), (707, 201, 839, 227), 'c'),
        ((176, 256, 293, 307), (843, 201, 990, 227), 'c'),
        ((299, 292, 441, 342), (3, 213, 146, 239), 'c'),
        ((447, 292, 589, 342), (153, 231, 299, 257), 'c'),
        ((595, 292, 737, 342), (303, 231, 449, 257), 'c'),
        ((743, 292, 885, 342), (453, 231, 599, 257), 'c'),
        ((3, 316, 145, 366), (603, 231, 749, 257), 'c'),
        ((151, 316, 293, 366), (753, 231, 899, 257), 'c'),
        ((360, 353, 441, 402), (21, 243, 149, 270), 'c'),
    ],
    # task / long battle atlas (1ST 17; PS4 twin 20, another layout)
    (17, 0): [
        ((759, 9, 1001, 79), (751, 30, 1008, 77), 'c'),       # 長期合戦 -> Multi-Stage Battle
        ((758, 222, 875, 267), (766, 92, 859, 137), 'c'),     # お役目 (orange) -> Task
        ((758, 272, 875, 316), (893, 93, 984, 137), 'c'),     # お役目 (grey) -> Task
        ((490, 221, 618, 291), (626, 293, 758, 348), 'c'),    # 合戦 (outline) -> Battle
        ((624, 222, 749, 290), (496, 294, 625, 347), 'c'),    # 合戦 -> Battle
        ((393, 240, 459, 322), (379, 313, 486, 368), 'c'),    # 達成 -> Cleared
        ((5, 224, 115, 359), (702, 165, 965, 245), 'c'),      # 了 (white) -> Complete
        ((904, 163, 1016, 300), (401, 167, 671, 242), 'c'),   # 了 (orange) -> Complete
        ((636, 358, 676, 395), (639, 363, 683, 396), 'c'),    # 成功 badge -> Cleared
        ((960, 358, 1000, 395), (690, 362, 730, 396), 'c'),   # 成功 badge (red) -> Cleared
        ((4, 370, 44, 407), (888, 380, 926, 414), 'c'),       # 失敗 badge -> Failed
        ((52, 368, 91, 408), (936, 376, 976, 416), 'c'),      # 未 badge -> Locked
    ],
    # battle map list headers (1ST 18)
    (18, 0): [
        ((5, 391, 175, 415), (5, 427, 175, 451), 'c'),       # 主戦場 -> Main Battlefield
        ((5, 417, 175, 440), (185, 428, 355, 453), 'c'),     # 副戦場 -> Secondary Battlefield
    ],
    # battle rating scroll labels (1ST 20 texture 0; the PS4 packs them in another order)
    (20, 0): [
        ((0, 251, 147, 275), (0, 252, 156, 276), '~l'),       # 護衛被ダメージ -> Damage sustained by wards
        ((190, 251, 258, 275), (0, 324, 52, 348), '~l'),      # 撃破数 -> K.O.s
        ((335, 251, 442, 275), (277, 252, 385, 276), '~l'),   # 武将撃破数 -> Officer K.O.s
        ((0, 276, 144, 299), (0, 277, 140, 300), '~l'),       # ミッション達成 -> Objectives completed
        ((145, 276, 250, 299), (276, 277, 405, 300), '~l'),   # 被ダメージ -> Damage sustained
        ((288, 276, 392, 299), (0, 301, 48, 322), '~l'),      # クリア時間 -> Time
        ((0, 300, 144, 324), (142, 301, 286, 322), '~l'),     # 味方武将敗走数 -> Allied officers defeated
        ((145, 300, 230, 324), (287, 301, 395, 322), '~l'),   # 味方士気 -> Allied morale
        ((288, 301, 392, 330), (157, 252, 276, 282), '~l'),   # 総合評価 -> Overall rating
    ],
    # Sanada Clan Chronicles header (1ST 23)
    (23, 0): [
        # the kanji reach row 1 (v0.3.12 left their tops: two dots); the PS4 crest starts right after the 's'
        ((763, 0, 912, 52), (763, 10, 919, 52), '~l'),
    ],
    # battle feedback (1ST 7). The 勝利/敗北/失敗/終了 stamps are pairs of single-kanji sprites on the Vita but
    # whole words on the PS4 (another layout): left as they are for now.
    (7, 0): [
        ((975, 100, 1291, 216), (970, 110, 1334, 209), 'c'),  # 次の一手! -> Stratagem
        ((942, 527, 1027, 557), (1800, 503, 1950, 532), 'l'), # 次の一手 (small) -> Stratagems
        ((1486, 527, 1585, 561), (1348, 534, 1460, 560), 'l'),  # 一手発動! -> Stratagem triggered!
        ((1, 483, 206, 506), (2, 484, 208, 508), 'c'),         # 勝利条件変更 -> Victory conditions changed
        ((1125, 491, 1330, 514), (212, 484, 418, 508), 'c'),   # 敗北条件変更 -> Defeat conditions changed
        ((209, 499, 414, 522), (1208, 493, 1414, 516), 'c'),   # 手柄 banner -> Feat
        ((417, 499, 622, 522), (1784, 501, 1990, 526), 'c'),   # 次の一手 banner -> Stratagems
        ((1310, 597, 1348, 631), (1652, 556, 1692, 584), '~c'),  # 討 (KO counter) -> KOs
        # objective badges next to the battle HUD objective line (the PS4 draws a flag for 成功)
        ((874, 552, 910, 591), (1220, 550, 1262, 595), '~c'),    # 成功 badge -> flag icon
        ((1713, 555, 1751, 590), (1999, 480, 2031, 506), '~c'),  # 失敗 badge -> Failed
        ((1761, 553, 1798, 591), (1550, 522, 1594, 558), '~c'),  # 未 badge -> Locked
        # bonus objective cleared (yellow; Objective Results): the PS4 atlas 7 has only the red 'Cleared', the yellow
        # one is in its atlas 17
        ((1355, 537, 1398, 576), (17, 0, (639, 363, 683, 396)), '~c'),  # 成功 (yellow) -> Cleared
    ],
}


# Result stamps (1ST 7): the Vita draws each result as two kanji sprites (勝+利, 敗+北, 失+敗, 終+了), the PS4 as
# one English word. The word is cut at a letter gap and the halves go into the two sprites at one common scale.
# {(entry, texture): [(ps4_word_rect, first_kanji_rect, second_kanji_rect[, {'at': (dx, dy)}]), ...]}
# (Vita-scale rects). Without 'at' the first half is right-aligned and the second left-aligned, so they join up
# when the game draws the sprites side by side. 'at' is where the game draws the second sprite's top-left corner
# relative to the first's, in screen px (the sprites are drawn 1:1, unrotated): the halves are then laid out so
# the word is whole on screen. 終了 and 勝利 were fitted to hardware screenshots: both put the second sprite's centre at
# about (+107, +44) from the first's, so 敗北 and 失敗 use that too (inferred). tools/preview_stamps.py shows the result.
STAMPS = {
    (7, 0): [
        ((1574, 282, 1853, 368), (1725, 367, 1864, 516), (1738, 231, 1845, 350), {'at': (124, 59)}),   # 勝利 -> Victory
        ((1283, 285, 1536, 365), (1885, 317, 2018, 465), (1293, 299, 1401, 417), {'at': (120, 59)}),   # 敗北 -> Defeat
        ((1568, 185, 1803, 267), (1904, 7, 2030, 149), (1909, 179, 2017, 297), {'at': (116, 56)}),     # 失敗 -> Failed!
        ((962, 219, 1258, 303), (1135, 222, 1263, 364), (994, 243, 1083, 354), {'at': (126, 60)}),  # 終了 -> Finished!
    ],
}


def _ink_box(im):
    return im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()


def split_word(word, r1, r2, at=None):
    """Cut `word` (cropped art) in two for sprites r1 and r2: returns [(r1, art1, align), (r2, art2, align)]."""
    word = word.crop(_ink_box(word))
    w1, h1, w2, h2 = r1[2] - r1[0], r1[3] - r1[1], r2[2] - r2[0], r2[3] - r2[1]
    if at:
        return _split_at(word, (w1, h1), (w2, h2), at, r1, r2)
    target = word.width * w1 / (w1 + w2)
    a = word.getchannel('A').load()
    ink = [sum(1 for y in range(word.height) if a[x, y] > 200) for x in range(word.width)]   # letter cores
    lo, hi = int(word.width * 0.3), int(word.width * 0.7)
    cut = min(range(lo, hi), key=lambda x: ink[x] * 20 + abs(x - target))
    parts = [word.crop((0, 0, cut, word.height)), word.crop((cut, 0, word.width, word.height))]
    k = min(w1 / parts[0].width, w2 / parts[1].width, h1 / word.height, h2 / word.height)
    parts = [im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS) for im in parts]
    return [(r1, parts[0], 'r'), (r2, parts[1], 'l')]


def _split_at(word, size1, size2, at, r1, r2):
    """Largest scale (at most 1:1) and a letter-gap cut at which the word, drawn whole on screen, has its left part
    inside sprite 1 and its right part inside sprite 2 (drawn at offset `at` from sprite 1); centred in the room."""
    (w1, h1), (w2, h2), (dx, dy) = size1, size2, at
    for k in [1 - n / 100 for n in range(60)]:
        im = word.resize((max(1, round(word.width * k)), max(1, round(word.height * k))), Image.LANCZOS)
        a = im.getchannel('A').load()
        ink = [sum(1 for y in range(im.height) if a[x, y] > 200) for x in range(im.width)]
        cuts = sorted(range(int(im.width * 0.3), int(im.width * 0.7)), key=lambda x: (ink[x], abs(x - im.width / 2)))
        best = None
        for cut in cuts[:12]:
            lb = _ink_box(im.crop((0, 0, cut, im.height)))
            rb = _ink_box(im.crop((cut, 0, im.width, im.height)))
            if not lb or not rb:
                continue
            rb = (rb[0] + cut, rb[1], rb[2] + cut, rb[3])
            xr = (max(-lb[0], dx - rb[0]), min(w1 - lb[2], dx + w2 - rb[2]))
            yr = (max(-lb[1], dy - rb[1]), min(h1 - lb[3], dy + h2 - rb[3]))
            if xr[0] <= xr[1] and yr[0] <= yr[1]:
                score = (ink[cut], -min(xr[1] - xr[0], yr[1] - yr[0]))    # cleanest cut, then most room
                if best is None or score < best[0]:
                    best = (score, cut, (xr[0] + xr[1]) // 2, (yr[0] + yr[1]) // 2)
        if best:
            _, cut, x, y = best
            a1, a2 = Image.new('RGBA', size1, (0, 0, 0, 0)), Image.new('RGBA', size2, (0, 0, 0, 0))
            a1.paste(im.crop((0, 0, cut, im.height)), (x, y))
            a2.paste(im.crop((cut, 0, im.width, im.height)), (x + cut - dx, y - dy))
            return [(r1, a1, 'l'), (r2, a2, 'l')]
    raise SystemExit(f'stamp {r1} {r2}: the word does not fit the two sprites')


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
    if '+' in align:              # grow small art to ~75% of the box height (titles)
        k = min(w / im.width, 0.75 * h / im.height, 1.8)
        if k > 1:
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x = {'l': 0, 'c': (w - im.width) // 2, 'r': w - im.width}[align.strip('+')]
    return im, (x, (h - im.height) // 2)


def split_rect(img, rect, margin=40, core=64, reach=3):
    """Sort the shapes a rectangle touches into the sprite's own (at least half their pixels inside it) and the
    neighbours' (pieces of other sprites the rectangle cuts into). Shapes are 4-connected solid pixels
    (alpha > core), so faint glows don't join a sprite to its neighbour; a faint pixel (alpha > 8) inside the
    rect belongs to a neighbour when a neighbour's solid pixel is within `reach` px, otherwise to the sprite.
    Returns (bbox of own pixels or None, list of neighbour pixels inside rect)."""
    x0, y0, x1, y1 = rect
    wx0, wy0 = max(0, x0 - margin), max(0, y0 - margin)
    wx1, wy1 = min(img.width, x1 + margin), min(img.height, y1 + margin)
    a = img.crop((wx0, wy0, wx1, wy1)).getchannel('A').load()
    w, h = wx1 - wx0, wy1 - wy0
    lab = [[-1] * w for _ in range(h)]
    comps = []
    for y in range(h):
        for x in range(w):
            if a[x, y] <= core or lab[y][x] >= 0:
                continue
            k = len(comps)
            pix, st = [], [(x, y)]
            lab[y][x] = k
            while st:
                cx, cy = st.pop()
                pix.append((cx + wx0, cy + wy0))
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and lab[ny][nx] < 0 and a[nx, ny] > core:
                        lab[ny][nx] = k
                        st.append((nx, ny))
            comps.append(pix)
    inside = lambda p: x0 <= p[0] < x1 and y0 <= p[1] < y1
    own, foreign, fcore, ocore = [], [], set(), set()
    for pix in comps:
        ins = [p for p in pix if inside(p)]
        if 2 * len(ins) >= len(pix):
            own.extend(ins)
            ocore.update(ins)
        else:
            foreign.extend(ins)
            fcore.update(pix)
    near = lambda x, y, s: any((x + dx, y + dy) in s for dy in range(-reach, reach + 1) for dx in range(-reach, reach + 1))
    for y in range(max(y0, wy0), min(y1, wy1)):
        for x in range(max(x0, wx0), min(x1, wx1)):
            if 8 < a[x - wx0, y - wy0] <= core:
                if near(x, y, fcore):
                    foreign.append((x, y))
                elif near(x, y, ocore):        # stray faint pixels (resize noise) don't widen the box
                    own.append((x, y))
    if not own:
        return None, foreign
    xs, ys = [p[0] for p in own], [p[1] for p in own]
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1), foreign


def tighten(img, rect, pad=1):
    """Shrink an approximate rectangle to the sprite's own visible pixels inside it (plus `pad`); pieces of
    neighbouring sprites it cuts into don't count (v0.3.12: 護衛 took in a stretched panel frame's bottom rows)."""
    box, _ = split_rect(img, rect)
    if not box:
        return rect
    return (max(rect[0], box[0] - pad), max(rect[1], box[1] - pad),
            min(rect[2], box[2] + pad), min(rect[3], box[3] + pad))


def ps4_crop(img, rect):
    """PS4 art inside rect, without pieces of neighbouring sprites."""
    _, foreign = split_rect(img, rect)
    c = img.crop(rect)
    px = c.load()
    for x, y in foreign:
        px[x - rect[0], y - rect[1]] = (0, 0, 0, 0)
    return c


def patch_texture(d: bytes, t, sprites, ps4_img):
    """Return new raw texture data (Vita-swizzled DXT5) with the sprites replaced."""
    assert t['fmt'] == 0x12, 'only DXT5 atlases are handled'
    w, h = t['w'], t['h']
    s = data_start(d, t)
    blocks = bytearray(unswizzle_blocks(d[s:s + w * h], w, h, 16))
    im = decode(d, t)
    orig = im.copy()
    opx = orig.load()
    touched = set()
    for vr, pr, align in sprites:
        src = ps4_img
        if isinstance(pr, tuple) and isinstance(pr[0], Image.Image):   # art from another PS4 texture
            src, pr = pr
        if align.startswith('~'):          # approximate rectangles: tighten both to the sprite's own pixels
            align = align[1:]
            vr = tighten(orig, vr)
            if not isinstance(pr, Image.Image):
                pr = tighten(src, pr)
        x0, y0, x1, y1 = vr
        _, foreign = split_rect(orig, vr)  # pieces of neighbouring sprites inside the rect stay as they are
        im.paste(Image.new('RGBA', (x1 - x0, y1 - y0), (0, 0, 0, 0)), (x0, y0))
        if isinstance(pr, Image.Image):    # ready-made art (STAMPS)
            art = pr
            dx = {'l': 0, 'c': (x1 - x0 - art.width) // 2, 'r': x1 - x0 - art.width}[align]
            dy = (y1 - y0 - art.height) // 2
        else:
            art, (dx, dy) = fit(ps4_crop(src, pr), (x1 - x0, y1 - y0), align)
        im.alpha_composite(art, (x0 + dx, y0 + dy))
        ipx = im.load()
        for x, y in foreign:
            ipx[x, y] = opx[x, y]
        touched |= {(bx, by) for by in range(y0 // 4, (y1 + 3) // 4) for bx in range(x0 // 4, (x1 + 3) // 4)}
    px = im.load()
    bw = w // 4
    for bx, by in touched:
        blk = [px[bx * 4 + x, by * 4 + y] for y in range(4) for x in range(4)]
        blocks[(by * bw + bx) * 16:(by * bw + bx + 1) * 16] = encode_dxt5_block(blk)
    return swizzle_blocks(bytes(blocks), w, h, 16)


def ps4_texture(v, p, mp, entry, k):
    """The PS4 twin of Vita texture (entry, k), scaled to the Vita texture's size."""
    t = parse_g1t(v.read(entry))['textures'][k]
    dp = p.read(mp[entry])
    return decode(dp, parse_g1t(dp)['textures'][k], ps4=True).resize((t['w'], t['h']), Image.LANCZOS)


def build(v, p, mp):
    out = {}
    for key in sorted(set(SPRITES) | set(AUTO) | set(STAMPS)):
        entry, k = key
        d = out.get(entry) or v.read(entry)
        dp = p.read(mp[entry])
        t = parse_g1t(d)['textures'][k]
        tp = parse_g1t(dp)['textures'][k]
        ps4 = decode(dp, tp, ps4=True).resize((t['w'], t['h']), Image.LANCZOS)
        # a PS4 rect given as (entry, texture, rect) is taken from that entry's PS4 twin (Vita-scale coordinates)
        sprites = [(vr, (ps4_texture(v, p, mp, pr[0], pr[1]), pr[2]) if len(pr) == 3 else pr, al)
                   for vr, pr, al in SPRITES.get(key, [])]
        if key in AUTO:
            sprites += auto_pairs(decode(d, t), ps4, *AUTO[key])
        for pr, r1, r2, *opt in STAMPS.get(key, []):
            sprites += split_word(ps4.crop(pr), r1, r2, **(opt[0] if opt else {}))
        new = patch_texture(d, t, sprites, ps4)
        s = data_start(d, t)
        out[entry] = d[:s] + new + d[s + len(new):]
    return out
