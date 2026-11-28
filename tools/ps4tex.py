"""Decode G1T textures: PS4 (BC1/BC3 in 8x8-block tiles, Morton order inside a tile) and Vita (Morton-swizzled
DXT1/DXT5) to Pillow images."""
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from dxt import unswizzle_blocks   # noqa: E402

VITA_FMT = {0x10: (1, 8), 0x12: (3, 16)}                                  # fmt -> (Pillow bcn n, block bytes)
PS4_FMT = {0x59: (1, 8), 0x5b: (3, 16), 0x5f: (1, 8), 0x60: (1, 8), 0x62: (3, 16)}


def _morton3(x, y):
    r = 0
    for i in range(3):
        r |= ((x >> i) & 1) << (2 * i) | ((y >> i) & 1) << (2 * i + 1)
    return r


def deswizzle_ps4(raw, w, h, bs=16):
    bw, bh = max(1, w // 4), max(1, h // 4)
    out = bytearray(bw * bh * bs)
    tw = (bw + 7) // 8
    for ty in range((bh + 7) // 8):
        for tx in range(tw):
            tbase = (ty * tw + tx) * 64
            for i in range(64):
                x, y = i & 7, i >> 3
                bx, by = tx * 8 + x, ty * 8 + y
                if bx >= bw or by >= bh:
                    continue
                src = (tbase + _morton3(x, y)) * bs
                out[(by * bw + bx) * bs:(by * bw + bx + 1) * bs] = raw[src:src + bs]
    return bytes(out)


def data_start(d, t):
    p = t['off']
    return p + 8 + (struct.unpack_from('<I', d, p + 8)[0] if d[p + 7] else 0)


def decode(d, t, ps4=False):
    n, bs = (PS4_FMT if ps4 else VITA_FMT)[t['fmt']]
    s = data_start(d, t)
    raw = d[s:s + max(1, t['w'] // 4) * max(1, t['h'] // 4) * bs]
    raw = deswizzle_ps4(raw, t['w'], t['h'], bs) if ps4 else unswizzle_blocks(raw, t['w'], t['h'], bs)
    return Image.frombytes('RGBA', (t['w'], t['h']), raw, 'bcn', n)
