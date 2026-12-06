"""Text metrics and word wrap for the Vita renderer with the half-width ASCII path enabled (tools/build_eboot.py).

Widths are in em (the text object's size): a full-width glyph (kana, kanji, icons) advances 1 em, an ASCII glyph
advances size * 0.5 * w / 16 = w / 32 em, with w from the half-width width table in the eboot (descriptor
VA 0x81601124 in 1.00: +0x18 code list, +0x1c widths; the table is the same in 1.05).

Markup takes no room: [x] tags and [NNNN] references (tags such as [CP][0011] are replaced by a name: counted as
NAME_EM), inline colour spans (0x0c <colour> ... 0x10), the battle line frame (leading 0008 / [0064], trailing
＠id). The renderer also wraps by itself when a box width is set, but per character (no word boundaries), so the
English is wrapped here at spaces.
"""
import json
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 're'))
from velf import VitaElf   # noqa: E402

DESC_VA = 0x81601124        # 1.00 eboot
SCALE = 1.125               # Latin glyph scale: eboot K = SCALE (width) and VSCALE (height), tools/build_eboot.py
NAME_EM = 4.5               # an officer/place name substituted for a tag like [CP][0011]

# characters the font lacks -> what to write instead
FIXUPS = {
    'ō': 'o', 'Ō': 'O', 'ū': 'u', 'Ū': 'U', 'ā': 'a', 'Ā': 'A', 'ī': 'i', 'ē': 'e',
    'é': 'e', 'è': 'e', 'ï': 'i', 'ü': 'u', 'á': 'a', 'à': 'a',
    '’': "'", '‘': "'", '“': '"', '”': '"', '—': '-', '–': '-', '|': '/',
}

TAG = re.compile(r'(?:\[(?:AG|CP|PL|GT|PT|PY|SD|NF|FS|WL|WA|DEATH)\])+\[\d+\]')   # name substitution
MARK = re.compile(r'\[[^\[\]\n]{1,12}\]|\x0c.|[\x00-\x09\x0b-\x1f]', re.S)
LEAD = re.compile(r'^(?:\d{4}|\[\d{4}\])')
TRAIL = re.compile('＠\\d+$')


def fixup(s: str) -> str:
    return ''.join(FIXUPS.get(c, c) for c in s)


class Metrics:
    def __init__(self, elf_path, font_json=None):
        """Half-width widths: from tools/build_font.py's widths.json (the English font, advance = w / 32 em),
        else from the eboot's original table."""
        font_json = Path(font_json or Path(__file__).resolve().parent.parent / 'build/font/widths.json')
        if font_json.exists():
            info = json.loads(font_json.read_text())
            codes, widths = info['codes'], info['widths']
        else:
            e = VitaElf(str(elf_path))
            n = struct.unpack('<H', e.read(DESC_VA + 0x2c, 2))[0]
            codes = struct.unpack(f'<{n}I', e.read(e.u32(DESC_VA + 0x18), 4 * n))
            widths = e.read(e.u32(DESC_VA + 0x1c), n)
        self.half = {chr(c): widths[i] / (34 if font_json.exists() else 32) * SCALE
                     for i, c in enumerate(codes) if 0x20 <= c < 0x7f and widths[i]}

    def char(self, c: str) -> float:
        if c in self.half:
            return self.half[c]
        if ord(c) < 0x20:
            return 0.0
        return 1.0

    def width(self, line: str) -> float:
        """Width of one line (no newlines) in em."""
        line = TRAIL.sub('', LEAD.sub('', line))
        n_names = len(TAG.findall(line))
        line = MARK.sub('', TAG.sub('', line))
        return sum(self.char(c) for c in line) + n_names * NAME_EM

    def wrap(self, text: str, limit: float) -> str:
        """Greedy word wrap of every paragraph to `limit` em. Existing newlines are kept."""
        lead = LEAD.match(text)
        head = lead.group() if lead else ''
        out = []
        for para in text[len(head):].split('\n'):
            line = ''
            for word in para.split(' '):
                cand = f'{line} {word}' if line else word
                if line and self.width(cand) > limit:
                    out.append(line)
                    line = word
                else:
                    line = cand
            out.append(line)
        return head + '\n'.join(out)
