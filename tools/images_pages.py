"""English page images: tutorial pictures, the in-game manual and the character cards.

These are whole pictures, one per texture (Vita half the PS4 resolution, content in the top-left corner):
  tutorial pictures  1ST 2498-2523: Vita 336x192 in 512x256, PS4 672x384 -> scaled by 1/2
  manual pages       1ST 2550-2604: Vita 904x512 in 1024x512, PS4 1920x1080 -> scaled to 904x512
  character cards    1ST 2605-2615: idem
The PS4 twin comes from text/ps4_map.json (checked side by side). Pixels outside the content area keep the Vita
original.

Vita-only pictures have no PS4 twin and are built here:
  2548  second Stratagem picture: the Vita picture shows the same banner as 2507, with a different inset (top
        left). It is the English 2507 (PS4 twin) with the Vita inset pasted over it and the inset's Japanese
        caption replaced by the PS4 caption.
  2550, 2551  'Controls during Battle' / 'Castle Town Controls' show a PS Vita (the PS4 pages show a DualShock
        and other buttons). The Vita page keeps its picture; the header comes from the PS4 page and each label box
        is redrawn in English (Bahnschrift SemiBold Condensed, the font of tools/build_font.py).
  2549  no text.
  2552  'Saving / Loading': the PS4 page lacks the Vita's 'Data Sharing' box (save data shared between the Vita,
        PS4 and PS3 versions). The PS4 page gets the Vita box, its text erased and written in English.

Also here (whole-texture images):
  map names    1ST 2788-2794: the PS4 twin is 1ST(PS4) 2795-2801 (text/ps4_map.json is off by two here), scaled
  ending card  1ST 2795 ('1615 ... the age of war came to an end', Japanese on the PS4 too): drawn in English
  ('To Be Continued...', 2796, is already English)

Encoding a page is slow in Python, so encoded textures are cached in build/cache/pages (key: sha1 of the image).
"""
import hashlib
import os
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from g1t import parse_g1t                                  # noqa: E402
from ps4tex import decode                                  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'build/cache/pages'
FONT = (r'C:\Windows\Fonts\bahnschrift.ttf', b'SemiBold Condensed')

TUTORIAL = range(2498, 2524)
MANUAL = range(2552, 2616)
STRATAGEM_2 = 2548      # second Stratagem picture (Vita only)
STRATAGEM_1 = 2507      # its Vita twin with a PS4 twin

# Controls pages: for each label box (bar rect, body rect) as measured on the Vita page, the English bar label
# and body lines. A bar label starting with '+' keeps the button icon at the left of the bar and is written after
# it. In body lines, {sq} {tri} draw a button icon.
CONTROLS = {
    2550: [
        ((70, 112, 241, 136), (70, 136, 241, 178), 'Rear touch pad',
         ['[Top left] Call horse', '(Keep touching) Mount']),
        ((70, 188, 241, 230), (70, 230, 241, 289), 'Screen\n(Touchscreen)',
         ['[Bottom right] Rage', '[Top right] Switch map', '[Top left] Execute Stratagem']),
        ((70, 299, 241, 324), (70, 324, 241, 383), 'Directional buttons',
         ['[Up] Commands', '[Left/right] Select medicine', '[Down] Use medicine']),
        ((278, 112, 449, 136), (278, 136, 449, 160), '+button', ['Block / Strafe / Flip']),
        ((470, 112, 578, 136), (470, 136, 578, 160), '+button', ['Special Skill']),
        ((598, 112, 818, 136), (598, 136, 818, 178), '+button',
         ['Power Attack (following {sq} button)', 'Hyper Attack']),
        ((630, 186, 834, 211), (630, 211, 834, 253), '+button',
         ['Normal Attack', 'Hyper Power Attack (following {tri})']),
        ((678, 261, 834, 286), (678, 286, 834, 310), '+button', ['Musou Attack']),
        ((678, 318, 834, 343), (678, 343, 834, 385), '+button',
         ['Jump / Mount / Dismount', 'Spirit Charge / Shadow Dodge / Flip']),
        ((230, 393, 337, 418), (230, 418, 337, 442), 'Left stick', ['Move']),
        ((358, 393, 465, 418), (358, 418, 465, 442), 'Right stick', ['Move camera']),
        ((486, 393, 610, 418), (486, 418, 610, 442), 'SELECT button', ['Switch character']),
        ((630, 393, 754, 418), (630, 418, 754, 442), 'START button', ['Show info screen']),
    ],
    2551: [
        ((502, 112, 610, 136), (502, 136, 610, 161), '+button', ['Run (while moving)']),
        ((646, 146, 754, 171), (646, 171, 754, 195), '+button', ['Glossary']),
        ((646, 211, 754, 236), (646, 236, 754, 260), '+button', ['Speaker info']),
        ((646, 275, 754, 300), (646, 300, 754, 324), '+button', ['Talk / Pick up / etc.']),
        ((134, 227, 241, 251), (134, 251, 241, 276), 'Directional buttons', ['Select']),
        ((326, 390, 433, 415), (326, 415, 433, 439), 'Left stick', ['Move']),
        ((454, 390, 562, 415), (454, 415, 562, 439), 'Right stick', ['Move camera']),
        ((598, 390, 722, 415), (598, 415, 722, 439), 'START button', ['Show info screen']),
    ],
}
CONTROLS_TWIN = {2550: 2555, 2551: 2556}       # PS4 pages (for the header)
HEADER = (0, 0, 660, 96)                        # page title (Vita page coordinates), faded out at the right
PLATE = (672, 36, 840, 76)                      # 'Basic Actions' plate

BAR_SIZE, BODY_SIZE = 17, 15
INK = (35, 25, 20)


def font(size):
    ft = ImageFont.truetype(FONT[0], size)
    ft.set_variation_by_name(FONT[1])
    return ft


def g1t_image(d, ps4=False):
    t = parse_g1t(d)['textures'][0]
    return t, decode(d, t, ps4=ps4).convert('RGBA')


def encode(d: bytes, img: Image.Image) -> bytes:
    """Same-size Vita G1T with a new DXT5 image (cached)."""
    from build_images import encode_dxt5
    t = parse_g1t(d)['textures'][0]
    assert t['fmt'] == 0x12 and img.size == (t['w'], t['h'])
    key = hashlib.sha1(img.tobytes()).hexdigest()
    f = CACHE / f'{key}.dxt'
    if f.exists():
        data = f.read_bytes()
    else:
        data = encode_dxt5(img)
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    p = t['off']
    s = p + 8 + (struct.unpack_from('<I', d, p + 8)[0] if d[p + 7] else 0)
    return d[:s] + data + d[s + len(data):]


def content(img):
    a = img.getchannel('A').point(lambda v: 255 if v else 0).getbbox()
    return a or (0, 0) + img.size


def ps4_page(dp, size, fixes=()):
    _, im = g1t_image(dp, ps4=True)
    im = im.crop(content(im))
    for op in fixes:
        FIX_OPS[op[0]](im, *op[1:])
    return im.resize(size, Image.LANCZOS)


# --- PS4 pages that name DualShock buttons ------------------------------------------------------------------------
# Fixed on the 1920x1080 PS4 page before it is scaled down. The Vita wording follows the Japanese Vita manual:
# L1/R1 -> L/R, OPTIONS -> SELECT, touch pad button -> START, L3 -> tap the top left of the screen (Stratagem),
# R3 -> tap the bottom right (Rage), R2 -> tap the top right (minimap zoom), L2 -> rear touch pad top left (horse).
#   ('pill', (x, y), label)          button icon near (x, y) (dark or light rounded box) redrawn with a new label
#   ('para', rect, text, opts)       dark text inside rect replaced by `text` (wrapped to the old text's width)
#   ('caption', rect, lines, top, pitch)   light serif caption text (picture call-outs) replaced, centred

BODY = 'SemiLight Condensed'
TAP_TL, TAP_BR, TAP_TR = 'the top left of the screen', 'the bottom right of the screen', 'the top right of the screen'
PS4_FIXES = {
    2555: [('para', (1255, 755, 1755, 912),
            f'A message will be displayed when you are able to use a stratagem. Tap {TAP_TL} to execute the '
            'stratagem and turn the tide of battle in your favor!', {'font': BODY})],
    2581: [('pill', (272, 220), 'R'), ('pill', (666, 574), 'R'), ('pill', (1622, 600), 'R'),
           ('pill', (562, 870), 'R'), ('pill', (1138, 870), 'R')],
    2582: [('para', (130, 195, 935, 330),
            f'Tap {TAP_BR} when at least one unit of the Spirit Gauge is full to enter Rage mode, which increases '
            'your attack speed, range, and more.', {'font': BODY})],
    2584: [('pill', (304, 298), 'L')],
    2585: [('pill', (268, 292), 'L'), ('pill', (740, 682), 'L'), ('pill', (1610, 646), 'L')],
    2587: [('para', (1020, 410, 1782, 545),
            'Tap the top left of the rear touch pad to summon your horse. Keeping your finger on it will also '
            'enable you to mount the horse while it is still moving.', {'size': 34, 'pitch': 40})],
    2588: [('para', (140, 321, 762, 366), 'Press the SELECT button to switch between',
            {'size': 34, 'last': True})],
    2590: [('para', (135, 190, 1085, 248), 'This is displayed when you press the START button during battle.',
            {'size': 34, 'justify': False})],
    2591: [('para', (152, 455, 474, 572),
            f'This will be displayed when you can use a stratagem. Tap {TAP_TL} to execute it.',
            {})],
    2592: [('para', (150, 776, 642, 920),
            'A single use of the Spirit Charge (or Shadow Dodge) will consume half of the Spirit Gauge. '
            f'Tap {TAP_BR} when at least one unit of the gauge is full to enter Rage mode.',
            {})],
    2593: [('caption', (748, 352, 994, 430), ['Tap top right', 'to zoom in/out'], 357, 40)],
    2596: [('para', (135, 326, 1240, 398),
            f'Tap {TAP_TL} while the notification is displayed to use one of your Six Coins of the Sanada and '
            'execute a stratagem.', {'size': 33, 'pitch': 40}),
           ('caption', (1050, 645, 1205, 684), ['tap top left'], 652, 40)],
}


def lum(c):
    return (c[0] * 3 + c[1] * 6 + c[2]) / 10


def body_font(name, size):
    ft = ImageFont.truetype(FONT[0], size)
    ft.set_variation_by_name(name.encode())
    return ft


def ground(img, rect):
    """Typical brightness of the ground in rect (text is a small part of it)."""
    px = img.load()
    v = sorted(lum(px[x, y]) for y in range(rect[1], rect[3], 2) for x in range(rect[0], rect[2], 2))
    return v[len(v) * 2 // 3]


def ink_box(img, rect):
    px = img.load()
    x0, y0, x1, y1 = rect
    dark = ground(img, rect) - 80
    pts = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if lum(px[x, y]) < dark]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    inks = sorted((px[x, y][:3] for x, y in pts), key=lum)[:max(1, len(pts) // 3)]
    color = tuple(sorted(c[k] for c in inks)[len(inks) // 2] for k in range(3))
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1), color


def fix_para(img, rect, text, opts):
    """Replace a paragraph (dark text on a light ground): same left edge, width and first cap line; justified
    like the PS4 text unless opts['justify'] is False; 'last': True justifies the last line too (one line out of
    a longer paragraph). The font shrinks if the text needs more lines than fit in rect."""
    (ix0, iy0, ix1, iy1), color = ink_box(img, rect)
    ix1 = opts.get('right', ix1)
    g = ground(img, rect)
    erase(img, rect, lambda c: lum(c) < g - 95, grow=3)     # dark letter cores and their soft edges, not art
    name = opts.get('font', 'SemiCondensed')
    size, pitch = opts.get('size', 32), opts.get('pitch', 37)
    while True:
        ft = body_font(name, size)
        lines = wrap(text, ft, ix1 - ix0)
        cap = -ft.getbbox('H', anchor='ls')[1]
        if iy0 + cap + (len(lines) - 1) * pitch + 8 <= rect[3] or size <= 20:
            break
        size -= 1
        pitch = round(pitch * size / (size + 1))
    if os.environ.get('PAGES_DEBUG'):
        print('para', rect, (ix0, iy0, ix1, iy1), size, pitch, len(lines))
    dr = ImageDraw.Draw(img)
    y = iy0 + cap
    for n, ln in enumerate(lines):
        words = ln.split(' ')
        last = n == len(lines) - 1 and not opts.get('last')
        if opts.get('justify', True) and not last and len(words) > 1:
            gap = (ix1 - ix0 - sum(ft.getlength(w) for w in words)) / (len(words) - 1)
            x = ix0
            for w in words:
                dr.text((x, y), w, font=ft, fill=color, anchor='ls')
                x += ft.getlength(w) + gap
        else:
            dr.text((ix0, y), ln, font=ft, fill=color, anchor='ls')
        y += pitch


CAPTION_FONT = r'C:\Windows\Fonts\palab.ttf'      # Palatino Linotype Bold, close to the PS4 call-out serif


def fix_caption(img, rect, lines, top, pitch):
    """Replace light serif text on the red call-out glows (centred lines, first cap line at `top`)."""
    px = img.load()
    x0, y0, x1, y1 = rect
    light = sorted((px[x, y][:3] for y in range(y0, y1) for x in range(x0, x1) if px[x, y][1] > 150), key=lum)
    color = light[len(light) * 3 // 4] if light else (235, 225, 205)
    erase(img, rect, lambda c: c[1] > 125 or (c[0] < 130 and abs(c[0] - c[1]) < 30), grow=2)   # text, icon
    ft = ImageFont.truetype(CAPTION_FONT, 34)
    cap = -ft.getbbox('H', anchor='ls')[1]
    dr = ImageDraw.Draw(img)
    cx = (x0 + x1) / 2
    for n, ln in enumerate(lines):
        y = top + cap + n * pitch
        dr.text((cx + 2, y + 2), ln, font=ft, fill=(60, 20, 10), anchor='ms')
        dr.text((cx, y), ln, font=ft, fill=color, anchor='ms')


def fix_pill(img, at, label, r=34):
    """Redraw a button icon (rounded box with a label such as 'R1') near `at` with a new label."""
    px = img.load()
    ax, ay = at
    best = None
    for dark in (True, False):
        def is_pill(x, y):
            v = lum(px[x, y])
            return v < 45 if dark else (v > 185 and max(px[x, y][:3]) - min(px[x, y][:3]) < 40)
        seen = set()
        for y in range(ay - r, ay + r):
            for x in range(ax - r, ax + r):
                if (x, y) in seen or not is_pill(x, y):
                    continue
                comp, st = [], [(x, y)]
                seen.add((x, y))
                while st:
                    a, b = st.pop()
                    comp.append((a, b))
                    for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                        if (c, d) not in seen and abs(c - ax) < 2 * r and abs(d - ay) < r and is_pill(c, d):
                            seen.add((c, d))
                            st.append((c, d))
                if not best or len(comp) > len(best[1]):
                    best = (dark, comp)
    dark, comp = best
    xs, ys = [p[0] for p in comp], [p[1] for p in comp]
    box = (min(xs), min(ys), max(xs), max(ys))
    fill = tuple(sorted(px[p][k] for p in comp)[len(comp) // 2] for k in range(3))
    ink = (255, 255, 255) if dark else (70, 70, 70)
    dr = ImageDraw.Draw(img)
    h = box[3] - box[1]
    dr.rounded_rectangle(box, radius=h // 2 if dark else h // 4, fill=fill)
    ft = body_font('SemiBold', round(h * 0.8))
    dr.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2 + 1), label, font=ft, fill=ink, anchor='mm')


FIX_OPS = {'para': fix_para, 'caption': fix_caption, 'pill': fix_pill}


def paste_page(vita, page):
    out = vita.copy()
    out.paste(page, (0, 0))
    return out


# --- redrawing text on the controls pages ---------------------------------------------------------------------

def erase(img, rect, is_ink, grow=1):
    """Remove the pixels for which is_ink(rgb) holds (grown by `grow` px) inside rect: each run of them in a row
    is replaced by a linear blend of the pixels at its two ends (the label backgrounds are smooth gradients)."""
    x0, y0, x1, y1 = rect
    px = img.load()
    mask = [[is_ink(px[x, y][:3]) for x in range(x0, x1)] for y in range(y0, y1)]
    grown = [[any(mask[j][i] for j in range(max(0, y - grow), min(len(mask), y + grow + 1))
                  for i in range(max(0, x - grow), min(len(mask[0]), x + grow + 1)))
              for x in range(len(mask[0]))] for y in range(len(mask))]
    for y in range(len(grown)):
        row = grown[y]
        x = 0
        while x < len(row):
            if not row[x]:
                x += 1
                continue
            a = x
            while x < len(row) and row[x]:
                x += 1
            left = px[x0 + a - 1, y0 + y] if a > 0 else None
            right = px[x0 + x, y0 + y] if x < len(row) else None
            left, right = left or right, right or left
            if left is None:            # the whole row is ink: leave it
                continue
            n = x - a + 1
            for k in range(a, x):
                f = (k - a + 1) / n
                px[x0 + k, y0 + y] = tuple(round(l * (1 - f) + r * f) for l, r in zip(left, right))
    return img


def bar_text_px(c):
    r, g, b = c
    return g > 75            # white text and its edges (the bar is dark red, g ~45)


def body_text_px(c):
    r, g, b = c
    return (r + g + b) / 3 < 175


def icon_end(img, bar):
    """First column after the button icon at the left of a bar (the first run of text columns)."""
    x0, y0, x1, y1 = bar
    px = img.load()
    cols = [any(bar_text_px(px[x, y][:3]) for y in range(y0 + 3, y1 - 2)) for x in range(x0 + 6, x1 - 6)]
    i = cols.index(True)
    while cols[i]:
        i += 1
    return x0 + 6 + i


def fit_font(text, size, room, minimum=10):
    while size > minimum and font(size).getlength(text) > room:
        size -= 1
    return font(size)


def draw_icon(dr, x, cy, kind, d=12):
    dr.ellipse((x, cy - d // 2, x + d, cy + d // 2), fill=INK)
    c, s = x + d / 2, d * 0.28
    if kind == 'sq':
        dr.rectangle((c - s, cy - s, c + s, cy + s), outline=(255, 255, 255), width=1)
    else:
        dr.polygon([(c, cy - s - 1), (c - s - 1, cy + s), (c + s + 1, cy + s)], outline=(255, 255, 255))
    return d


def draw_line(dr, x, y, line, ft, room):
    """Body line with {sq}/{tri} icons; squeezed by a smaller font if it does not fit."""
    parts = line.replace('{', '\0{').replace('}', '}\0').split('\0')

    def width(f):
        return sum(14 if p in ('{sq}', '{tri}') else f.getlength(p) for p in parts)
    size = ft.size
    while width(ft) > room and size > 10:
        size -= 1
        ft = font(size)
    asc = ft.getmetrics()[0]
    for p in parts:
        if p in ('{sq}', '{tri}'):
            x += draw_icon(dr, x + 1, y + asc * 0.62, p[1:-1]) + 2
        elif p:
            dr.text((x, y), p, font=ft, fill=INK)
            x += ft.getlength(p)


def controls_page(vita, ps4page, boxes):
    img = vita.copy()
    # header: page title and 'Basic Actions' plate from the PS4 page
    x0, y0, x1, y1 = HEADER
    head = ps4page.crop(HEADER)
    mask = Image.new('L', head.size, 255)
    md = ImageDraw.Draw(mask)
    for i in range(40):           # fade over the last 40 px at the right
        md.line((head.width - 40 + i, 0, head.width - 40 + i, head.height), fill=255 - i * 255 // 40)
    for i in range(10):           # and the last 10 rows
        md.line((0, head.height - 10 + i, head.width - 41 + i, head.height - 10 + i), fill=255 - i * 25)
    img.paste(head, (x0, y0), mask)
    img.paste(ps4page.crop(PLATE), PLATE[:2])
    dr = ImageDraw.Draw(img)
    for bar, body, label, lines in boxes:
        # bar: keep the icon, erase the Japanese, write the English
        bx0, by0, bx1, by1 = bar
        start = icon_end(img, bar) if label.startswith('+') else bx0 + 4
        erase(img, (start + 1, by0 + 2, bx1 - 4, by1), bar_text_px)
        start += 4 if label.startswith('+') else 0
        text = label.lstrip('+')
        rows = text.split('\n')
        ft = fit_font(max(rows, key=len), BAR_SIZE - (2 if len(rows) > 1 else 0), bx1 - 6 - start)
        asc, desc = ft.getmetrics()
        lh = asc + desc - 2
        ty = (by0 + 2 + by1) / 2 - lh * len(rows) / 2
        for r in rows:
            w = ft.getlength(r)
            tx = start if label.startswith('+') else (bx0 + bx1 - w) / 2
            dr.text((tx, ty), r, font=ft, fill=(255, 255, 255))
            ty += lh
        # body
        erase(img, (body[0] + 1, body[1], body[2] - 1, body[3]), body_text_px)
        ft = font(BODY_SIZE)
        asc, desc = ft.getmetrics()
        lh = 18 if len(lines) > 1 else asc + desc
        ty = (body[1] + body[3]) / 2 - lh * len(lines) / 2 - 1
        for ln in lines:
            draw_line(dr, body[0] + 7, ty, ln, ft, body[2] - body[0] - 12)
            ty += lh
    return img


# --- 2552: 'Data Sharing' box on the save/load page ------------------------------------------------------------

SAVE_PAGE = 2552
SHARE_BOX = (515, 217, 837, 443)       # the box with its frame (Vita page coordinates)
SHARE_IN = (523, 223, 830, 436)        # its inside (text erased here)
SHARE_TITLE = 'Data Sharing'
SHARE_TEXT = ('The PlayStation®Vita, PlayStation®4 and PlayStation®3 versions of SAMURAI WARRIORS: '
              'Spirit of Sanada can share save data. Upload your data with "Share Data" on the title menu, then '
              'download it on another system to continue playing there.')
SHARE_NOTE = '*Interim save data cannot be shared.'


def wrap(text, ft, room):
    lines, line = [], ''
    for w in text.split(' '):
        cand = f'{line} {w}' if line else w
        if line and ft.getlength(cand) > room:
            lines.append(line)
            line = w
        else:
            line = cand
    return lines + [line]


def data_share(page, vita):
    img = page.copy()
    img.paste(vita.crop(SHARE_BOX), SHARE_BOX[:2])
    erase(img, SHARE_IN, lambda c: sum(c) / 3 > 115)
    img.paste(img.crop(SHARE_IN).filter(ImageFilter.GaussianBlur(5)), SHARE_IN[:2])   # no streaks
    dr = ImageDraw.Draw(img)
    x0, y0, x1, y1 = SHARE_IN
    ft = font(19)
    dr.text(((x0 + x1 - ft.getlength(SHARE_TITLE)) / 2, y0 + 6), SHARE_TITLE, font=ft, fill=(236, 196, 84))
    ft = font(16)
    y = y0 + 38
    for ln in wrap(SHARE_TEXT, ft, x1 - x0 - 18) + wrap(SHARE_NOTE, ft, x1 - x0 - 18):
        dr.text((x0 + 9, y), ln, font=ft, fill=(240, 234, 222))
        y += 21
    return img


# --- 2548: second Stratagem picture -----------------------------------------------------------------------------

INSET = (0, 0, 134, 104)               # Vita inset (top left), pasted over the English 2507
CAPTION_VITA = (23, 63, 109, 87)       # its Japanese caption (Stratagem name and effect)
CAPTION_PS4 = (28, 29, 114, 53)        # the English caption in the English 2507 (Vita scale)


def stratagem_2(vita2548, english2507):
    img = english2507.copy()
    inset = vita2548.crop(INSET)
    cap = english2507.crop(CAPTION_PS4).resize(
        (CAPTION_VITA[2] - CAPTION_VITA[0], CAPTION_VITA[3] - CAPTION_VITA[1]), Image.LANCZOS)
    inset.paste(cap, (CAPTION_VITA[0] - INSET[0], CAPTION_VITA[1] - INSET[1]))
    img.paste(inset, INSET[:2])
    return img


MAP_NAMES = {i: i + 7 for i in range(2788, 2795)}
ENDING = 2795
ENDING_LINES = [(180, '1615'), (270, 'Under Tokugawa Ieyasu,'), (360, 'the age of war came to an end.')]   # centre y


def ending_card(vita):
    img = vita.copy()
    x0, y0, x1, y1 = 0, 140, 960, 400
    px = img.load()
    light = sorted((px[x, y][:3] for y in range(y0, y1) for x in range(x0, x1, 2) if lum(px[x, y]) > 200), key=lum)
    color = light[len(light) // 2] if light else (240, 240, 240)
    img.paste((0, 0, 0, 255), (x0, y0, x1, y1))
    ft = ImageFont.truetype(r'C:\Windows\Fonts\pala.ttf', 44)
    dr = ImageDraw.Draw(img)
    for cy, ln in ENDING_LINES:
        dr.text((482, cy), ln, font=ft, fill=color, anchor='mm')
    return img


def build(v, p, mp):
    out = {}
    for i, j in MAP_NAMES.items():
        d = v.read(i)
        t, vita = g1t_image(d)
        _, im = g1t_image(p.read(j), ps4=True)
        out[i] = encode(d, im.resize(vita.size, Image.LANCZOS))
    d = v.read(ENDING)
    t, vita = g1t_image(d)
    out[ENDING] = encode(d, paste_page(vita, ending_card(vita.crop((0, 0, 960, 544)))))
    for i in list(TUTORIAL) + list(MANUAL):
        d = v.read(i)
        t, vita = g1t_image(d)
        size = content(vita)[2:]
        page = ps4_page(p.read(mp[i]), size, PS4_FIXES.get(i, ()))
        if i == SAVE_PAGE:
            page = data_share(page, vita.crop((0, 0) + size))
        out[i] = encode(d, paste_page(vita, page))
    for i, j in CONTROLS_TWIN.items():
        d = v.read(i)
        t, vita = g1t_image(d)
        size = content(vita)[2:]
        page = controls_page(vita.crop((0, 0) + size), ps4_page(p.read(j), size), CONTROLS[i])
        out[i] = encode(d, paste_page(vita, page))
    d = v.read(STRATAGEM_2)
    t, vita = g1t_image(d)
    size = content(vita)[2:]
    eng = ps4_page(p.read(mp[STRATAGEM_1]), size)
    out[STRATAGEM_2] = encode(d, paste_page(vita, stratagem_2(vita.crop((0, 0) + size), eng)))
    return out
