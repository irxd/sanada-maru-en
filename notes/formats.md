# File formats (Vita PCSG00954, PS4 CUSA07931)

Findings from the dumps (2026-11-28). Tools: `tools/linkdata.py`, `tools/kttext.py`, `tools/align_ps4.py`,
`tools/extract_text.py`.

## Dumps

| | Vita | PS4 EU (English) |
|---|---|---|
| Version | app 01.00 (param VERSION 01.01), patch **01.05** (c_date 2017-06-29) | 01.00 (V0100 pkg) |
| Data | `Data/LINKDATA_{1ST,2ND,A,B,C}.BIN`, `Data/Sound/Voice/VOICE.BIN` | `Data/LINKDATA_ENG_{1ST,2ND,A,B,C,PLAYGO}.BIN`, `Data/Stage/**/*.ZL_` |
| Movies | `MOVIE/{ENDING,LOGO_*,M00-M27,SC00-SC06}.mp4` | `MOVIE/{ENDING_NAEU,LOGO_*,SC00-SC06}.mp4` |
| Other | `ETC/JP/credit.png`, `BGM/BGMLink.g1l` | `Data/System/ENG/credit.png` |

`param.sfo`: TITLE/STITLE = 戦国無双 ～真田丸～ (max 128 / 52 bytes).

## LINKDATA_*.BIN (`tools/linkdata.py`)

Same format on Vita and PS4 (little-endian), not SGM's LINKDATA:

```
u32 magic 0x102a49, u32 count, u32 align 0x800, u32 0
count x { u64 block_offset, u32 stored_size, u32 flag }
```

flag != 0 usually means **chunked zlib**: `u32 uncompressed_size`, then `{u32 chunk_size, zlib stream}`
repeated (0x8000 bytes per chunk, no padding); flag = uncompressed size. Exception: `BTSC` sound banks in C
carry flag 'BTSC' and are stored.

| Archive (Vita) | Entries | Contents |
|---|---|---|
| 1ST | 10,578 | **all text**, textures (GT1G), scripts |
| 2ND | 422 | textures, models |
| A | 732 | data, some textures |
| B | 5,406 | textures (GT1G), models (_M1G) |
| C | 1,096 | sound banks (BTSC), models, KOC_ |

## PS4 ↔ Vita entry map (`tools/align_ps4.py` → `text/ps4_map.json`)

Same files in the same order, with extra PS4 entries in places (1ST: shift +3 at the start, +284 at the end).
Structural signatures + difflib map 1ST 10,452/10,578, 2ND 422/422, A 426/732, B 5,406/5,406, C 412/1,096.
Every Vita text entry is mapped, and the text tables have the **same shape** on both (same string counts).

## The 1.05 update

Not new archives: 33 loose files in `Data/_ForPatch/<path>`. The 1.05 eboot has their `app0:/Data/_ForPatch/...`
paths hard-coded (near file offset 0x609d0f) and loads them instead of the matching LINKDATA entries.
Only 4 hold text: `Data/DataString_Tips.bin` (1,500 strings), `Basecamp/SCPACK/{BC03_02,BC03_03,SB001}.bin`.
All 33 parse and rebuild byte-exact with `kttext.py`. So a 1.05 install needs English versions of these 4 files
too (`rePatch/PCSG00954/Data/_ForPatch/...`).

## Text (`tools/kttext.py`)

UTF-8 everywhere. Two layouts, nested inside entries and inside each other (and inside chunked zlib):

- **Container**: `u32 n, n x (u32 offset, u32 size)`, children (string, container, string table, binary).
  Usually 4-byte aligned; string lists are packed. One family stores the size **without** the NUL and has two
  NULs after each string, so the bytes between children are kept unless the layout is plain alignment.
- **String table**: `u32 1, u32 1, u32 0x20, u32 index_size, u32 count`, 0xEE padding to 0x20; index =
  `count x (name_off, text_off)` + `u32 string_area_size`, 0xDD padding to 16; then NUL-terminated strings.
  Name = speaker (地の文 = narration; empty on PS4).

All 279 text entries (and the 1.05 files) rebuild byte-exact (`kttext.py selftest`).

Markup seen: `[h]…[/]` (highlight), `[g]…[/]` (green), `[SD][0000]`, `[AG][0000]`, `[0015]` (placeholders /
ids), a 4-digit prefix on some battle messages (`0010…`), control bytes `\x0c\x1b…\x10` around names, `＠000`
suffixes. The PS4 English keeps all of them.

Line breaks: the Japanese has hand breaks (`\n`); the **English has none** (PS4 wraps by itself). Whether the
Vita renderer wraps is checked in notes/font.md.

## Text pairing (`tools/extract_text.py` → `work/text.tsv`, git-ignored)

| | Strings | Unique | Japanese characters |
|---|---|---|---|
| Official English at the same place | 28,142 | 19,261 | 421,419 |
| Still Japanese on PS4 | 1,364 | 1,332 | 152,109 |

The untranslated part:
- **1ST 127: 1,311 biographies** (人物 descriptions, long). The PS4 has them only in Japanese (its entry 130);
  no English copy in any PS4 archive. Either unused in the Western release or left untranslated.
- 1ST 9147 (44 lines) / 9148 (3): dialogue, Japanese on PS4 too (maybe unused).
- 1ST 126 (4), 129 (2): single strings.
