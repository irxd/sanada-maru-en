"""DXT5 (BC3) helpers for Vita G1T textures: Morton (Z-order) block (un)swizzle + decode/encode via Pillow."""
from PIL import Image

def _morton(x, y):
    """Interleave bits: y -> even bits, x -> odd bits (Vita order)."""
    r = 0
    for i in range(16):
        r |= ((y >> i) & 1) << (2 * i) | ((x >> i) & 1) << (2 * i + 1)
    return r

def unswizzle_blocks(data, w, h, bsize=16):
    """Vita morton-ordered 4x4 blocks -> linear row-major blocks (square-power-of-2 assumption handled by min dim)."""
    bw, bh = w // 4, h // 4
    out = bytearray(len(data))
    m = min(bw, bh)
    for by in range(bh):
        for bx in range(bw):
            # for non-square textures, Vita tiles squares of size m along the longer axis
            if bw >= bh:
                tile, lx, ly = bx // m, bx % m, by
            else:
                tile, lx, ly = by // m, bx, by % m
            src = (tile * m * m + _morton(lx, ly)) * bsize
            dst = (by * bw + bx) * bsize
            out[dst:dst + bsize] = data[src:src + bsize]
    return bytes(out)

def swizzle_blocks(data, w, h, bsize=16):
    bw, bh = w // 4, h // 4
    out = bytearray(len(data)); m = min(bw, bh)
    for by in range(bh):
        for bx in range(bw):
            if bw >= bh: tile, lx, ly = bx // m, bx % m, by
            else: tile, lx, ly = by // m, bx, by % m
            dst = (tile * m * m + _morton(lx, ly)) * bsize
            src = (by * bw + bx) * bsize
            out[dst:dst + bsize] = data[src:src + bsize]
    return bytes(out)

def decode_dxt5(data, w, h):
    return Image.frombytes('RGBA', (w, h), data, 'bcn', 3)


# ---------------------------------------------------------------- DXT5 encoder (simple, per block)
def _alpha_block(a):
    hi, lo = max(a), min(a)
    if hi == lo:
        return bytes([hi, lo]) + b'\0' * 6
    pal = [hi, lo] + [((7 - k) * hi + k * lo) // 7 for k in range(1, 7)]
    bits = 0
    for i, v in enumerate(a):
        bits |= min(range(8), key=lambda j: abs(pal[j] - v)) << (3 * i)
    return bytes([hi, lo]) + bits.to_bytes(6, 'little')


def _565(c):
    return ((c[0] >> 3) << 11) | ((c[1] >> 2) << 5) | (c[2] >> 3)


def _rgb(v):
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def _encode_pair(px, c0, c1):
    """(alpha-weighted squared error, block bytes) for endpoints c0, c1 (565), 4-colour mode."""
    if c0 < c1:
        c0, c1 = c1, c0
    if c0 == c1:
        a = _rgb(c0)
        err = sum(p[3] * sum((p[t] - a[t]) ** 2 for t in range(3)) for p in px)
        return err, c0.to_bytes(2, 'little') + c1.to_bytes(2, 'little') + b'\0' * 4
    a, b = _rgb(c0), _rgb(c1)
    pal = [a, b, tuple((2 * x + y) // 3 for x, y in zip(a, b)), tuple((x + 2 * y) // 3 for x, y in zip(a, b))]
    bits = err = 0
    for i, p in enumerate(px):
        d = [sum((p[t] - pal[j][t]) ** 2 for t in range(3)) for j in range(4)]
        k = min(range(4), key=d.__getitem__)
        bits |= k << (2 * i)
        err += p[3] * d[k]
    return err, c0.to_bytes(2, 'little') + c1.to_bytes(2, 'little') + bits.to_bytes(4, 'little')


def _color_block(px):
    """px: 16 (r,g,b,a). Colour only matters as much as the pixel is opaque: faint edge pixels (whose colour is
    often noise after resizing) must not pick the endpoints, or the solid pixels get tinted (v0.3.11 header: red,
    green and blue specks on letters). Candidates: the luminance extremes and the ends of the principal colour axis
    of the pixels with at least a quarter of the block's top alpha; the one with the lower weighted error wins."""
    top = max(p[3] for p in px)
    if top == 0:
        px = [p[:3] + (1,) for p in px]
        top = 1
    sig = [p for p in px if p[3] * 4 >= top]
    lum = lambda c: c[0] * 3 + c[1] * 6 + c[2]
    cands = [(_565(max(sig, key=lum)), _565(min(sig, key=lum)))]
    wsum = sum(p[3] for p in sig)
    mean = [sum(p[3] * p[t] for p in sig) / wsum for t in range(3)]
    cov = [[sum(p[3] * (p[i] - mean[i]) * (p[j] - mean[j]) for p in sig) for j in range(3)] for i in range(3)]
    axis = [1.0, 1.0, 1.0]
    for _ in range(8):
        axis = [sum(cov[i][j] * axis[j] for j in range(3)) for i in range(3)]
        n = max(abs(x) for x in axis)
        if n == 0:
            break
        axis = [x / n for x in axis]
    if any(axis):
        n2 = sum(x * x for x in axis)
        proj = [sum((p[t] - mean[t]) * axis[t] for t in range(3)) / n2 for p in sig]
        ends = [tuple(max(0, min(255, round(mean[t] + s * axis[t]))) for t in range(3)) for s in (min(proj), max(proj))]
        cands.append((_565(ends[0]), _565(ends[1])))
    return min((_encode_pair(px, *c) for c in cands), key=lambda r: r[0])[1]


def encode_dxt5_block(px):
    """px: 16 RGBA tuples, row-major -> 16-byte BC3 block."""
    return _alpha_block([p[3] for p in px]) + _color_block(px)
