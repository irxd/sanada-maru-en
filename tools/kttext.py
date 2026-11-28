"""Text containers inside LINKDATA_1ST entries (Vita and PS4 English share the layout).

Two layouts hold the game's text:

* **Container** ("C"): u32 n, n x (u32 offset, u32 size), children. Offsets are absolute within the container.
  A child can be a string (UTF-8, NUL-terminated), another container, a string table, or binary data, and
  may itself be chunked zlib (linkdata.unchunk). Most containers align children to 4 bytes; string lists are
  packed, and some keep extra bytes after each string (e.g. size without the NUL, then two NULs), so the bytes
  between children are kept as they are unless the layout is plain 4-byte alignment. Empty children have offset
  0 and size 0.
* **String table** ("T"): header u32 1, u32 1, u32 0x20, u32 index_size, u32 count, 0xEE padding to 0x20;
  index: count x (u32 name_offset, u32 text_offset), u32 string_area_size, 0xDD padding to a multiple of 16
  (index_size); then the NUL-terminated
  strings (offsets relative to the string area). Used by scenario, narration and event dialogue. `name` is the
  speaker (地の文 = narration).

`Node` trees keep every byte needed to rebuild. Only string leaves (`Str`) and string-table entries change;
`build(node)` must give back the original bytes when nothing changed (checked by `selftest`).

Usage:
    kttext.py selftest <LINKDATA_1ST.BIN> [entry ...]    rebuild every text entry, compare bytes
"""
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from linkdata import LinkData, unchunk, chunk   # noqa: E402

JP_RE = re.compile(rb'\xe3[\x81-\x83][\x80-\xbf]|[\xe4-\xe9][\x80-\xbf]{2}')   # kana, CJK ideographs


def has_jp(b: bytes) -> bool:
    """Kana or kanji (full-width spaces and punctuation alone don't count)."""
    return JP_RE.search(b) is not None


# ------------------------------------------------------------------ node types
@dataclass
class Raw:
    data: bytes


@dataclass
class Str:
    text: bytes          # without the terminating NUL
    tail: bytes = b'\0'  # NUL (+ any trailing bytes kept as is)


@dataclass
class Table:
    head: bytes          # the 0x20-byte header with its 0xEE padding (count/index size are rewritten)
    lines: list          # [(name bytes, text bytes)]
    index_pad: int       # index area alignment (16)
    tail: bytes          # bytes after the last string (padding)
    layout: list = field(default_factory=list)   # original (name_off, text_off) pairs, for shared strings
    end: int = None      # string-area end stored after the index, when it differs from the real end


@dataclass
class Cont:
    kids: list           # nodes or None (empty child)
    gaps: list           # bytes after each child (the last one is the container's tail); None = recompute
    aligned: bool        # children start on 4-byte boundaries (gaps recomputed as zero padding)


@dataclass
class WList:
    """String list whose size field is not the byte length (battle messages): each child is UTF-8 text + two NULs,
    size = Shift-JIS length + 1 on the Japanese Vita, character count + 1 on the PS4 English. The game reads up to
    the NUL. Unchanged strings keep their size; changed ones get UTF-8 length + 1 (never smaller than the text)."""
    kids: list           # Str (tail = b'\\0\\0')
    sizes: list          # original size fields
    origs: list          # original texts
    tail: bytes


@dataclass
class Zip:
    node: object         # chunked-zlib wrapper around a node
    orig: bytes          # original compressed bytes (reused when the inner node is unchanged)
    inner: bytes


# ------------------------------------------------------------------ parsing
def _is_string(b: bytes) -> bool:
    if len(b) < 1 or b[-1] != 0:
        return False
    t = b[:-1]
    if b'\0' in t:
        return False
    try:
        t.decode('utf-8')
    except UnicodeDecodeError:
        return False
    return True


def _container(d: bytes):
    if len(d) < 12:
        return None
    n, = struct.unpack_from('<I', d)
    if not 0 < n < 20000 or 4 + 8 * n > len(d):
        return None
    spans, prev = [], 4 + 8 * n
    for k in range(n):
        o, s = struct.unpack_from('<II', d, 4 + 8 * k)
        if s == 0:
            if o != 0:
                return None
            spans.append(None)
            continue
        if o < prev or o + s > len(d) or o - prev > 3:
            return None
        spans.append((o, s))
        prev = o + s
    if not any(spans):
        return None
    return spans


def _wide_list(d: bytes):
    if len(d) < 16:
        return None
    n, = struct.unpack_from('<I', d)
    if not 0 < n < 20000 or 4 + 8 * n > len(d):
        return None
    hdr = [struct.unpack_from('<II', d, 4 + 8 * k) for k in range(n)]
    if hdr[0][0] != 4 + 8 * n:
        return None
    texts, pads = [], []
    for k, (o, s) in enumerate(hdr):
        e = d.find(b'\0\0', o)
        if e <= o or s == 0:
            return None
        nxt = hdr[k + 1][0] if k + 1 < n else e + 2
        if nxt < e + 2 or d[e:nxt].strip(b'\0'):      # 2+ NULs before the next string (Vita: always 2)
            return None
        pads.append(d[e:nxt])
        t = d[o:e]
        if b'\0' in t:
            return None
        try:
            t.decode('utf-8')
        except UnicodeDecodeError:
            return None
        if s > len(t) + 1:
            return None
        texts.append(t)
    end = hdr[-1][0] + len(texts[-1]) + 2
    return WList([Str(t, p) for t, p in zip(texts, pads)], [s for _, s in hdr], list(texts), d[end:])


def _table(d: bytes):
    if len(d) < 0x28 or d[:12] != b'\1\0\0\0\1\0\0\0\x20\0\0\0':
        return None
    isz, cnt = struct.unpack_from('<II', d, 12)
    base = 0x20 + isz
    if base > len(d) or 8 * cnt > isz or d[20:32] != b'\xee' * 12:
        return None
    pairs = [struct.unpack_from('<II', d, 0x20 + 8 * i) for i in range(cnt)]
    sarea = d[base:]

    def at(o):
        e = sarea.index(b'\0', o)
        return sarea[o:e], e + 1

    lines, end = [], 0
    for no, to in pairs:
        nm, e1 = at(no)
        tx, e2 = at(to)
        lines.append((nm, tx))
        end = max(end, e1, e2)
    send, = struct.unpack_from('<I', d, 0x20 + 8 * cnt)
    return Table(d[:0x20], lines, 16, sarea[end:], pairs, send if send != end else None)


def parse(d: bytes, depth=0):
    if depth < 8:
        u = unchunk(d) if len(d) > 10 and d[4:5] != b'' else None
        if u is not None:
            return Zip(parse(u, depth + 1), d, u)
        t = _table(d)
        if t is not None:
            return t
        w = _wide_list(d)
        if w is not None:
            return w
        spans = _container(d)
        if spans is not None:
            kids = [None if sp is None else d[sp[0]:sp[0] + sp[1]] for sp in spans]
            strings = all(k is None or _is_string(k) for k in kids)
            nodes = []
            for k in kids:
                if k is None:
                    nodes.append(None)
                elif strings:
                    nodes.append(Str(k[:-1], b'\0') if k[-1:] == b'\0' else Str(k, b''))
                else:
                    nodes.append(parse(k, depth + 1))
            real = [sp for sp in spans if sp]
            ends = [o + s for o, s in real]
            starts = [o for o, _ in real[1:]] + [len(d)]
            gaps = [d[e:st] for e, st in zip(ends, starts)]
            aligned = (all(o % 4 == 0 for o, _ in real) and all(g == b'\0' * len(g) for g in gaps[:-1])
                       and all(len(g) == -e % 4 for g, e in zip(gaps[:-1], ends)))
            return Cont(nodes, gaps, aligned)
    return Raw(d)


# ------------------------------------------------------------------ building
def build(node) -> bytes:
    if isinstance(node, Raw):
        return node.data
    if isinstance(node, Str):
        return node.text + node.tail
    if isinstance(node, Zip):
        inner = build(node.node)
        return node.orig if inner == node.inner else chunk(inner)
    if isinstance(node, Table):
        return build_table(node)
    if isinstance(node, WList):
        n = len(node.kids)
        pos = 4 + 8 * n
        head, body = [struct.pack('<I', n)], []
        for k, s, o in zip(node.kids, node.sizes, node.origs):
            size = s if k.text == o else len(k.text) + 1
            head.append(struct.pack('<II', pos, size))
            body.append(k.text + k.tail)
            pos += len(k.text) + len(k.tail)
        return b''.join(head + body) + node.tail
    if isinstance(node, Cont):
        n = len(node.kids)
        pos = 4 + 8 * n
        head, body = [struct.pack('<I', n)], []
        real = [k for k in node.kids if k is not None]
        r = 0
        for k in node.kids:
            if k is None:
                head.append(struct.pack('<II', 0, 0))
                continue
            b = build(k)
            head.append(struct.pack('<II', pos, len(b)))
            body.append(b)
            pos += len(b)
            last = r == len(real) - 1
            gap = node.gaps[r] if (last or not node.aligned) else b'\0' * (-pos % 4)
            body.append(gap)
            pos += len(gap)
            r += 1
        return b''.join(head + body)
    raise TypeError(node)


def build_table(t: Table) -> bytes:
    unchanged_layout = t.layout and len(t.layout) == len(t.lines)
    sarea, offs, seen = bytearray(), [], {}
    # Strings are laid out in the order of first use; identical strings at the same original offset stay shared.
    for i, (nm, tx) in enumerate(t.lines):
        pair = []
        for j, s in enumerate((nm, tx)):
            key = (t.layout[i][j], s) if unchanged_layout else None
            if key is not None and key in seen:
                pair.append(seen[key])
                continue
            pair.append(len(sarea))
            if key is not None:
                seen[key] = len(sarea)
            sarea += s + b'\0'
        offs.append(tuple(pair))
    cnt = len(t.lines)
    isz = 8 * cnt + 4
    isz += -isz % t.index_pad
    head = bytearray(t.head)
    struct.pack_into('<II', head, 12, isz, cnt)
    index = b''.join(struct.pack('<II', *p) for p in offs) + struct.pack('<I', t.end if t.end is not None else len(sarea))
    index += b'\xdd' * (isz - len(index))
    return bytes(head) + index + bytes(sarea) + t.tail


# ------------------------------------------------------------------ walking
def strings(node, path=''):
    """Yield (path, holder, key) for every string: holder[key] is the bytes. Table lines give two keys."""
    if isinstance(node, Zip):
        yield from strings(node.node, path)
    elif isinstance(node, (Cont, WList)):
        for i, k in enumerate(node.kids):
            if isinstance(k, Str):
                yield f'{path}/{i}', k, 'text'
            elif k is not None:
                yield from strings(k, f'{path}/{i}')
    elif isinstance(node, Table):
        for i in range(len(node.lines)):
            yield f'{path}/t{i}n', node, (i, 0)
            yield f'{path}/t{i}', node, (i, 1)


def get(holder, key) -> bytes:
    if isinstance(holder, Str):
        return holder.text
    i, j = key
    return holder.lines[i][j]


def put(holder, key, value: bytes):
    if isinstance(holder, Str):
        holder.text = value
    else:
        i, j = key
        line = list(holder.lines[i])
        line[j] = value
        holder.lines[i] = tuple(line)
        holder.layout = []      # offsets are recomputed


def selftest(path, entries=None):
    ld = LinkData(path)
    bad = 0
    idx = entries or range(len(ld))
    n_txt = 0
    for i in idx:
        d = ld.read(i)
        node = parse(d)
        if not any(has_jp(get(h, k)) for _, h, k in strings(node)) and not entries:
            continue
        n_txt += 1
        if build(node) != d:
            bad += 1
            print('MISMATCH', i)
    print(f'{n_txt} text entries checked, {bad} mismatches')
    return bad == 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) >= 3 and sys.argv[1] == 'selftest':
        ok = selftest(sys.argv[2], [int(x) for x in sys.argv[3:]] or None)
        sys.exit(0 if ok else 1)
    sys.exit(__doc__)
