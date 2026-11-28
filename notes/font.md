# Font, text layout and eboot text (research, 2026-11-28)

Addresses are for the **1.00** eboot (`dump/eboot/app/.../eboot.bin.elf`) unless marked 1.05. "1ST[n]" = entry n of
`LINKDATA_1ST.BIN` (Vita), "ENG_1ST[n]" = PS4 `LINKDATA_ENG_1ST.BIN`. Throwaway scripts and rendered PNGs are in the
session scratchpad (`.../scratchpad/font/`), not in the repo.

## Summary / verdict

- **One font**, 1ST[2]: G1T with 4 × 1024² DXT5 pages of **32×32** cells (3816 "full-width" glyphs) + one 256² DXT5
  page of **half-width ASCII** (16×32 art). The glyph code lists, a per-glyph **width table for the half-width set**
  and all atlas geometry are in the **eboot** (descriptor at VA `0x81601124`; 1.05: `0x81603164`). Sizes are
  scaled from this one atlas (default size 42.0, set per text object).
- Latin exists twice: full-width ＡＢＣ (fixed advance = 1 em, serif) and a half-width ASCII set with widths 6–14.
  **But the half-width path looks dead on Vita**: the draw code is only taken when a per-text-object flag
  (`obj+0x144c`) is set, otherwise ASCII is converted to full-width (U+FF01…) before lookup; and the descriptor's
  half-width cell geometry (14×28) does not match the atlas art (16×32), so it could not render correctly. Needs a
  Vita3K check, but assume **English would come out full-width monospace** (≈ 2× too wide), and `'` `"` `` ` `` `^` `|`
  have no full-width glyph (falls back to `?`).
- Missing glyphs needed by the PS4 English: **ō Ō ū é ï** (ō alone: 2534 uses). No curly quotes or dashes are
  needed (the English uses ASCII `'` `"` and `...`).
- PS4 font (ENG_1ST[6]) = 6 × 1024² BC3 pages, **36×36** cells; page 0 is a proportional sans Latin page (ASCII,
  Latin-1, Œœß, ĀāĒēĪīŌōŪū, ♡®©™℠□△○♪). Its widths/code list are in the PS4 eboot (not in our dump), but glyphs are
  left-aligned (ink from x≈1–2), so widths can be measured from the atlas. Format differs (PS4-tiled BC3, 36 px
  cells) but transplanting is a re-pack job, not a blocker.
- Wrapping: the Vita renderer **does auto-wrap** when a box width is set, but **per character** (Japanese kinsoku
  rules, no word boundaries). Japanese source text is also hand-broken with `\n`; the PS4 English has **no `\n`
  except paragraph breaks** (PS4 wraps by word). → the build must **pre-wrap English with `\n`** (SGM
  `textwrap_vita.py` approach) or a hook must make the wrap break only at spaces.
- **Verdict: English needs eboot changes, but probably small ones.** Cheapest route found: revive the built-in
  half-width proportional path: patch the two flag branches so ASCII always uses it, fix/replace the half-width
  geometry in the descriptor (data), put new glyphs on that page (e.g. PS4 Latin, re-packed) and use the 51 spare
  half-list slots for é ï ō Ō ū etc., and change the 0.5 em max-advance constant if wide glyphs (W, M, m) need more
  than ½ em. That is a few instruction/data edits per version, not SGM-style code-cave hooks. Fallback = SGM route on
  the full-width path (width table + hooks in the glyph quad/advance code). Plus pre-wrapping in the text build.

## 1. Vita font

### Atlas: 1ST[2] (stored compressed, 4,259,948 bytes unpacked)

| tex | size | fmt | content |
|---|---|---|---|
| 0–3 | 1024×1024 | 0x12 DXT5 (Morton) | full-width glyphs, 32×32 cells, 32 per row, 1024 per page; glyph k → page k//1024, row (k%1024)//32, col k%32 |
| 4 | 256×256 | 0x12 DXT5 | half-width ASCII 0x20–0x7F, art on a 16×32 grid, 16 per row, rows 0–5 used (rows 6–7 empty) |

White glyphs with alpha (outline/shadow baked in). Same G1T in 1.05 (not in `_ForPatch`). 1ST[3] (512×256) and
1ST[4] (256×256) are button-icon sheets for the PUA icon chars U+E000–E01B, not font.

Glyph art notes: half-width set is a condensed typewriter serif; its `'` `"` `` ` `` `\` cells hold ’ ” ‘ ¥ shapes,
cell 0x7F is a solid block. In the full-width code list, ①–⑥ (and ⑤/③ in text) are drawn as icons/marks
(♡ ® © ™ ℠); "PlayStation⑤Network" in the English text relies on that.

### Descriptor in the eboot (VA `0x81601124`, 1.05 `0x81603164`, identical contents)

| off | value | meaning |
|---|---|---|
| +0x00 | `0x81631f3c` (1.05 `0x81634f94`) | full-width code list: u32 UTF-8 byte values, **sorted ascending**, binary-searched |
| +0x08 | 1024, 1024 | full-width page size |
| +0x0c/+0x10 | 32,32 / 32,32 | full-width cell size |
| +0x14 | 3816 (u16), +0x16 1024 | glyph count, glyphs per page |
| +0x18 | `0x815fdb00` (1.05 `0x815ffb40`) | half-width code list (146 × u32) |
| +0x1c | `0x81635adc` (1.05 `0x81638b34`) | half-width width table (146 bytes) |
| +0x20 | 256, 256 | half-width page size |
| +0x24/+0x26 | 14, 28 | half-width cell w/h used for UVs (u0 = (k%16)·14, v0 = (k/16)·28) and the width divisor |
| +0x28 | 16 | half-width columns per row |
| +0x2c | 146 (u16) | half-width count (binary-search upper bound) |

Full-width list (3816): ´ × Greek Α–ω, Ю п ю, ―’“”…″※ⅠⅡ←↑→↓⇒①–⑳ ■□▲△▼▽◆◇○●★☆♪♯, U+3000、。々「」『』【】, kana, ㎞,
~3,500 kanji, then full-width ！＃＄％＆（）＊＋，－．／０–９：；＜＝＞？＠Ａ–Ｚ［＼］＿ａ–ｚ｛｝～￥ (no ＂ ＇ ＾ ｀ ｜).
No é ï ō Ō ū, no —/–.

Half-width list (146): idx 0–94 = ASCII 0x20–0x7E (idx 27 holds `,` instead of `;`), idx 95 = 0x20 again (cell is the
0x7F block), idx 96–145 = raw single bytes 0xA1–0xD2 (legacy half-width-kana codes, no art) → **51 reusable slots**.
Widths (px in the art): space 8, most 12, `%&@GMOQW` 14, `I i l |` 6, `J` 10, `f r t {}` 8, `j x` 9, `s` 10,
`y z` 11, `m n o w` 14.

### Code paths (1.00)

| VA | what |
|---|---|
| `0x81317618` | binary search in a code list (r1 = desc+0 or desc+0x18); not found → retries with r3 (`0x3f` '?') |
| `0x81317668` | markup preprocessor: `#…#` ruby → 0x0b, U+E080–E0FF → 0x0f+code, `[x]` tags → control bytes 0x0c/0x10/0x18–0x1b/0x86 |
| `0x81317f6a` | measure string (width/lines). ASCII 0x20–0x7D: if `[obj+0x144c]`==0 → advance = size, else half-width: advance = size·0.5·w/14 (`vmov.f32 s1,#0.5` at `0x813181e6`) |
| `0x8131833c` | draw string. At `0x813184c8`: `ldr r0,[fp,#0x4c]` (= obj+0x144c); `beq 0x81318780` → ASCII converted to full-width (space→U+3000, c<0x60 → c+0xEFBC60, else c+0xEFBD20). Half-width quad/UV code at `0x813184d2–0x813185da` |
| `0x81318706` | **auto-wrap**: if x + 2·adv > `[obj+0x1464]` (box width; init 0x7FFFFFFF = off) and `0x8131714c(next char)` allows a break → new line |
| `0x8131714c` | kinsoku check: no break before 、。」 etc. (UTF-8 ranges + `tbb` tables); ASCII handled per char, no word logic |
| `0x813195c8` | text object init: size 42.0 (+0x1454/+0x1458), line gap 3.0 (+0x1460), wrap width off (+0x1464) |

No writer of `obj+0x144c` was found (it is not in the init); combined with the 14×28 vs 16×32 mismatch this is why the
half-width path is believed unused. **To verify in Vita3K** (show a string with ASCII, or watch obj+0x144c).

## 2. Latin coverage (sample renders in scratchpad)

- `sample_half_text.png`: Vita half-width set laid out with its width table: legible, narrow, typewriter look.
- `sample_full.png`: full-width ’“”…―※！？ＡＢａｂ１２: 1 em per letter, far too wide for English.
- `sample_ps4_text.png`: PS4 Latin page with measured ink widths: clean proportional sans.

Characters the PS4 English uses outside ASCII (all ENG_1ST text, 24,777 strings): ō 2534, Ō 424, ū 256, é 16, ï 1,
plus ones the Vita already has: U+3000, PUA button icons U+E000–E01B, ⑤ ③ (as ™/®), ◆ ☆ ・ 【】 ％ ＠.

## 3. PS4 English font: ENG_1ST[6]

| tex | size | fmt | content |
|---|---|---|---|
| 0 | 1024² | 0x62 (BC3, PS4 8×8-block-tiled, Morton inside a tile) | **Latin page**: 36×36 cells, 28 per row, 178 cells: idx 0–94 ASCII 0x20–0x7E, then ¡¿ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏ (gap) ÐÑÒÓÔÕÖ×ØÙÚÛÜÝŒß àáâãäåæçèéêëìíîïðñòóôõö øùúûüýœ ĀāĒēĪīŌōŪū ♡®©™℠□△○♪ ■ |
| 1–5 | 1024² | 0x62 | Japanese set (same order as Vita's, starts ´×ΑΒ…), 36×36 cells, more glyphs (~4,690) |

Glyph ink starts at x≈1–2 in each cell; ink widths 4 (`l`) to 32 (`W`, `M`) px at a 36 px em. The PS4 code list and
width/kerning table live in the PS4 eboot, which is not in `dump/ps4` (only Data, MOVIE, sce_sys), so widths would be
measured from the atlas (as SGM did). Entries ENG_1ST[0–5] are shaders, not font tables.

Transplant: same container family (G1T) but different swizzle (PS4 tiled vs Vita Morton), cell size (36 vs 32/16)
and descriptor (PS4 eboot vs Vita eboot). Decoding works (`ps4g1t.py` in scratchpad), so the glyphs can be scaled
and re-packed into a Vita page; metrics come from the Vita-side table we write.

## 4. Text layout and markup

- **Line breaks**: Vita Japanese is hand-broken with `\n` (bios, tips, event dialogue every ~20–30 chars). PS4
  English has `\n` only between paragraphs; e.g. 1ST[128] bio 0xfc0 has 5 `\n`, the English (ENG_1ST[131]) 2.
  Scenario dialogue 1ST[8576+] JP lines have `\n`; ENG_1ST[8680+] (first one +104; the offset grows, last is
  9398 ↔ 9682) have none.
- **Index offsets** seen: Vita 1ST[127..137] ↔ PS4 ENG_1ST[130..140] (+3) at the tables; scenario 8576–9398 ↔
  8680–9682 (251 entries each, not a constant offset); battle scripts 1ST[136+] ↔ ENG_1ST[141+]; font 2 ↔ 6.

| syntax | meaning / where |
|---|---|
| `\n` | line break |
| `[g]…[/]`, `[r]…[/]`, `[y]…[/]` | colour spans (green/red/yellow): tips 1ST[129], help 1ST[125] |
| `[sa]` `[se]` `[ss]` …`[/]` | ally / enemy / location highlight (objectives, tips) |
| `[h]…[/]`, `[hNNN]…[/]` | highlighted term, NNN = glossary id (dialogue 1ST[132], 9149+) |
| `[b]` | in eboot strings (`%s（[b]`) |
| `[fb]` `[fr]` | 1ST[125] only (2 each) |
| `NNNN…＠NNNN` | battle messages (1ST[136–185]): 4-digit prefix + `＠`+4-digit suffix (portrait/voice ids) |
| `[AG] [CP] [PL] [SD] [NF] [FS] [GT] [PT] [PY] [WL] [WA] [DEATH]` + `[0024]`-style ids | battle-message substitutions (officer, unit, place…) |
| `\x0c` + colour byte (0x19, 0x1b…) … `\x10` | raw inline colour span (also used inside English, e.g. `[CP][0090]\x0c\x19s\x10`) |
| `#漢字#よみ#` | ruby (Japanese only) |
| U+E000–U+E01B | button icons |
| U+3000 | separator in button guides |
| printf | `%s %d %02d %2d %03d %04d` (also one `%B`, one `%%` in English) |

## 5. Eboot text

- Japanese UTF-8 strings (≥1 kana/kanji/full-width char, NUL-terminated): **697** in 1.00, **707** in 1.05 (1.05
  adds 10; none removed). Rough split (1.05 VAs):

| VA range | count | content |
|---|---|---|
| `0x815d3974…` | 27 | dialogs (`時間変更しますか？`, `『%s』に行けるようになりました`), zodiac signs, 1.05 text fixes |
| `0x815f1…0x815fd…` | 263 | mini-games (神経衰弱, 丁半, チンチロリン, ブラックジャック, おいちょかぶ…), their prompts and results with `%d` |
| `0x815fe…` | 19 | menu messages (`素材を入手しました！`, `所持品はありません`) |
| `0x815ffd8c–0x81601290` | 342 | officer names (full + short) and terms: probably lookup keys (to check before translating) |
| `0x816012a0–0x816017a8` | 46 | event/encyclopedia titles `「長篠の戦い」` |
| rest | 10 | `戦場選択に戻りますか？`, `%d個`, save data title `戦国無双 ～真田丸～`, save descriptions |

- 37 contain printf conversions. The 10 strings only in 1.05 are fixed lines (`[se]柴田勝家[/]の撃破`,
  `[h181]諏訪湖[/]から…`, `妻女山突破戦`…) at `0x815d4b58–0x815d4d10`: the update fixes some data text from the eboot.
- PS4 eboot: not in the dump; skipped.

### 1.05 `_ForPatch` override table

Strings at file offset `0x609d04…` (VA `0x81609c24…`). Lookup function `0x813b2bd0` (1.05): if the patch flag
(`[0x820cceb0]`) is set, linear search of **33 u32 global file ids at VA `0x81609ba0`**; on a hit returns the path
from the parallel **pointer table at VA `0x81639ac4`** (33 × char*). Global id = position across the archives in the
order of the name table at `0x81639aa0`: A (0–731), B (732–6137), C (6138–7233), **1ST (7234–17811)**, 2ND (17812–).
So **1ST index = id − 7234**; all 33 are 1ST entries (checked by content: identical or same size/layout). The 1.00
eboot has no `_ForPatch` strings.

| # | id | 1ST | file |
|---|---|---|---|
| 0 | 10603 | 3369 | Action/ActData/M0401_J4_Yukimura_Elder0_ce_eff.bin |
| 1 | 10455 | 3221 | Action/ActData/059_sasuke_act.bin |
| 2 | 10502 | 3268 | Action/ActData/202_sword3_act.bin |
| 3 | 10518 | 3284 | Action/ActData/206_spear3_act.bin |
| 4 | 16397 | 9163 | Basecamp/SCPACK/BC03_02.bin |
| 5 | 16398 | 9164 | Basecamp/SCPACK/BC03_03.bin |
| 6 | 16400 | 9166 | Basecamp/SCPACK/SB001.bin |
| 7 | 7326 | 92 | Battle/CutInParam/CUTIN_66.BIN |
| 8 | 7329 | 95 | Data/DataFixed_Common.dat |
| 9 | 7362 | 128 | Data/DataString_Tips.bin |
| 10 | 15572 | 8338 | Event/TALK_EVENT/SCRIPT/TALK_EVX122.bin |
| 11 | 7376 | 142 | Scenario/JP/SC001_02.BIN |
| 12 | 7382 | 148 | Scenario/JP/SC003_01.BIN |
| 13 | 7385 | 151 | Scenario/JP/SC003_04.BIN |
| 14 | 7389 | 155 | Scenario/JP/SC005_01.BIN |
| 15 | 7393 | 159 | Scenario/JP/SC006_02.BIN |
| 16 | 7395 | 161 | Scenario/JP/SC006_04.BIN |
| 17 | 7398 | 164 | Scenario/JP/SC007_01.BIN |
| 18 | 7401 | 167 | Scenario/JP/SC009_00.BIN |
| 19 | 7404 | 170 | Scenario/JP/SC009_03.BIN |
| 20 | 7405 | 171 | Scenario/JP/SC009_04.BIN |
| 21 | 7406 | 172 | Scenario/JP/SC009_05.BIN |
| 22 | 7408 | 174 | Scenario/JP/SC011_01.BIN |
| 23 | 7409 | 175 | Scenario/JP/SC011_02.BIN |
| 24 | 7411 | 177 | Scenario/JP/SC011_04.BIN |
| 25 | 7413 | 179 | Scenario/JP/SC013_00.BIN |
| 26 | 7414 | 180 | Scenario/JP/SC013_01.BIN |
| 27 | 7415 | 181 | Scenario/JP/SC013_02.BIN |
| 28 | 7417 | 183 | Scenario/JP/SC015_00.BIN |
| 29 | 7418 | 184 | Scenario/JP/SC015_01.BIN |
| 30 | 7419 | 185 | Scenario/JP/SC015_02.BIN |
| 31 | 7460 | 226 | Scenario/JP/DS040.BIN |
| 32 | 16577 | 9343 | WarMapIntroduction/SCRIPT/MI042.bin |

The `_ForPatch` files are stored raw (uncompressed). Text-bearing ones: DataString_Tips (= 1ST[128], 152,628 vs
152,640 bytes), the 20 `Scenario/JP/SC*` battle scripts (battle messages), DS040, TALK_EVX122, MI042, SCPACK. On 1.05
the game reads these instead of the 1ST entries, so the patch must translate both copies (1ST entry for 1.00,
`_ForPatch` file for 1.05).

## 6. What the eboot changes would need to do

Route A (preferred, small):
1. Force the half-width path for ASCII: draw `0x813184ce` (`beq` on flag==0) and measure `0x8131810e` (`bne` on
   flag!=0) → always half-width. Look for other measure/draw copies (e.g. callers of `0x81317f6a`) when testing.
2. Rewrite the half-width descriptor fields (+0x20 page size, +0x24/+0x26 cell, +0x28 columns, +0x2c count) to match
   a new half-width page (art from PS4 Latin, scaled), extend the half list into slots 95–145 (é ï ō Ō ū, maybe
   ‘’“”—, keep sorted) and their widths. Data edits only; per version addresses (1.00 / 1.05 above).
3. Max advance is ½·size·w/cell_w (constant 0.5 at `0x813181e6` and the 0.5 stored at `0x8131836a` in draw). For a
   proper Latin face, either keep glyphs ≤ ½ em (condensed) or change both 0.5 constants and cell_w together.
4. Word wrap: pre-wrap English with `\n` in the text build using the same width table (simplest), or patch the
   break check `0x8131714c` so ASCII only breaks after a space (needs look-ahead; more work).

Route B (SGM style): stay on the full-width path; add Latin glyphs to the full-width list (replacing Greek/unused
cells keeps the list sorted: é ï Ō ō Ū ū sort between × and Α), map/supply ＂＇, and hook the glyph quad + advance to
use a width table (as SGM `build_font.py` hooks A/B/C).

Open checks for Vita3K: is obj+0x144c ever non-zero (does any screen use half-width)? box widths of the dialogue,
tips and bio windows (for pre-wrapping); whether all UI text goes through `0x8131833c`.
