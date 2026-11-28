# Plan: Samurai Warriors: Spirit of Sanada (Vita) English patch

Status: **images in progress** (2026-11-28). Text complete; new bold English font (Bahnschrift SemiBold
Condensed on the half-width page, no squeeze; first hardware test by the user OK, font was too thin before).
Images: menu labels, title menu, name plates, chapter titles, HUD labels, Stratagem banners, caution movie.

## Hardware test checklist (v0 test build: build/rePatch, 1.05 eboot; build/rePatch_100 = 1.00 eboot only)

- Boot, title, settings, story intro narration (3-line event boxes), first battle (banners = 2 lines, dialogue)
- Biographies / encyclopedia: the engine wraps these itself (no hand breaks): word breaks, right edge, scrolling
- Menu labels and names: 8,644 single-line strings are wider than the Japanese (mostly names in lists);
  report any that leave their slot
- Mini-games (eboot strings), shop, save/load messages

## Goal

A full English patch for the Vita version (PCSG00954), for **game 1.00 and the latest update**: menus, items,
help, story, town and battle dialogue, cutscene subtitles, and images with text. The English is ported from the
official PS4 release. It's delivered like the earlier patches: rePatch folder, xdelta patches, browser web
patcher, and an optional English home-screen name.

## Starting point

| Source | What it gives us |
|---|---|
| Official English, PS4 (EU CUSA07931 / NA / Asia English CUSA08011), PC (Steam 595740) | Nearly all text, in the same engine. The user provides a **PS4 pkg** |
| Shin Gundam Musou patch (SGM) | Same developer and kind of port. Format tools if the formats match, the font hooks, the release pipeline |
| Battride / Gundam Breaker patches | PS4 pkg reader, Vita3K scripts, eboot string patching, web patcher test |
| Fan patches for this game | None found |

## Known facts

- Updates (official site, PS4/PS3/Vita): 1.01 2016-11-23, 1.02 12-01, 1.03 12-22, 1.04 2017-03-23,
  1.05 2017-07-07. Each changed "layout and message text", so **text differs between 1.00 and the latest**.
- DLC: paid costumes, horse, weapon sets. Skipped for now.
- Cross-save between PS4, PS3 and Vita: the platforms share save data, which suggests closely matching data tables.

## Open questions

- The 1,311 biographies (1ST 127, 152k Japanese characters) have no official English (Japanese on the PS4 too):
  are they shown in game? Translate or leave? (user decision)
- 1ST 230-238 (about 1,900 battle lines) are Japanese on the PS4 too: unused copies, or Vita-only?
- About 460 "Dummy" lines on the PS4 hide some real Vita-only lines (button guides, help): need own translations.
- Movies: SC00-SC06 exist on both; burned-in subtitles or tables? Vita M00-M27.mp4 vs PS4 BGM/M*_PACK.g1l.
- Macron vowels (ō, 2,500 uses) are mapped to plain letters; real glyphs need art in the 51 spare half-width slots
  and a change to the draw path's ASCII range check.

## Phases

### Phase 0: Setup
- [x] Research (notes/research.md), CLAUDE.md, this plan, git repo with allow-list `.gitignore`
- [x] User: Vita dump (1.00 + 1.05 update), FAGDec eboots + self_auth.bin for both, PS4 EU pkg 1.00

### Phase 1: Get at the data (go/no-go)
- [x] Decrypt game + update (`decrypt_vita.ps1`); PCSG00954, app 1.00, patch 1.05
- [x] LINKDATA_*.BIN with chunked zlib (`tools/linkdata.py`); PS4 uses the same format
- [x] PS4 pkg opened (`ps4pkg.py`), LINKDATA_ENG_* extracted
- [x] Vita→PS4 entry map (`align_ps4.py` → `text/ps4_map.json`); text tables have the same shape
- [x] Text containers + string tables, byte-exact round trip (`kttext.py`); 1.05 = 33 `_ForPatch` files, 25 with text
- [x] Text count: 45,817 Japanese strings in 539 entries (incl. battle messages) + 25 update files
- [x] Repacked archive loads in Vita3K (1.00 and 1.05)
- **Go** for the text port. Font: see notes/font.md

### Phase 2: Text port
- [x] `build_text.py`: official English into the Vita tables, keeping all non-string bytes (42,113 strings)
- [x] Checks (printf, numbered references, control codes, button icons, "Dummy"); a failed check keeps the
      Japanese and goes to `work/build_text_report.tsv`. ○/✕ icons swapped back (Japan confirms with ○)
- [x] Official English of the same Japanese elsewhere; `text/own/*.json` (sha1 keys) for own translations
- [x] Own translations (`text/own/*.json`): Vita-only lines, battles left Japanese on the PS4, 1,296 biographies
      (translated by two agents with the official glossary)
- [x] 1.00 and 1.05: LINKDATA_1ST for both + the 25 `_ForPatch` text files for 1.05 (paired via the eboot's
      override table)

### Phase 3: Font and layout
- [x] Proportional Latin: `build_eboot.py` enables the unused half-width ASCII path (4 pattern-matched edits,
      same for 1.00 and 1.05)
- [x] Pre-wrap at spaces (`textwrap_vita.py`, width = widest Japanese line of the list/table)
- [x] Overflows: Latin at 84% (eboot constant), battle boxes 2 lines at 21/24 em (widest Japanese lines over all
      battles), event tables 3 lines, 52 shorter English lines (`text/own/short.json`): 0 left
- [x] Engine wrap breaks only between English words (eboot `wordwrap` patch); its measure function does not wrap
      half-width text, so auto-wrapped boxes may lay out as one line (check on hardware)
- [x] Font: 512x512 half-width page, 34x34 cells, Bahnschrift SemiBold Condensed 30 pt (`tools/build_font.py`);
      eboot gets widths, page/cell size, advance size*w/34 (`build_eboot.py`); 190 shortened lines, 0 overflows
- [ ] Optional: ō Ō ū é glyphs (currently o O u e; non-ASCII goes the full-width path)

### Phase 4: Images and movies
- [x] Texture format: G1T (GT1G), Vita DXT1/DXT5 Morton-swizzled; PS4 = 2x size, BC tiled (`tools/ps4tex.py`)
- [x] Texture sizes and sprite positions must not change (the layout draws each texture into a fixed rectangle;
      a narrower texture was stretched). Compressed entries need the zero-size end chunk (else the game hangs)
- [x] 172 menu labels (1ST 2616-2787) from the PS4 art (`tools/build_images.py`), checked in Vita3K
- [ ] Page images: tutorial screenshots (2498-2523), manual pages (2550-2604), character cards (2605-2615);
      Vita-controls pages need overlays (PS4 shows a DualShock)
- [x] Atlases (`tools/images_atlas.py`): title menu (13), HUD labels (5.2), Stratagem banners (7), officer name
      plates (20.1, auto-paired), chapter titles (22.1), Chronicles header (23)
- [ ] Atlases still Japanese: 勝利/敗北/失敗/終了 stamps (7, kanji pairs vs PS4 words), 敗北条件変更, seasons (5.2),
      menu words (14.1, also Japanese on PS4), shop headers (10, idem), creation (9), 19; 環境設定 header (not found yet);
      map names 2788-2796 (pairing shifted)
- [x] Movies: only LOGO_CAUTION has burned-in Japanese (also on PS4): English card (`tools/build_movies.py`);
      M00-M27 / SC00-SC06 have no burned-in text; ENDING credits stay Japanese

### Phase 5: Eboot text
- [x] 219 eboot strings (mini-games, dialogs, 1.05 fixes) in place from `text/eboot.json`; officer names and event
      titles stay (keyword tables for glossary links)

### Phase 6: Release
- [ ] `make_release.py`: build for each game version, xdelta, round-trip check, zip, web patcher manifest
- [ ] Web patcher (`docs/`) detects 1.00 vs latest by hash; README with install steps
- [ ] Optional English name: `SAMURAI WARRIORS: SPIRIT OF SANADA` (full), `SW: SPIRIT OF SANADA` (icon label)
- [ ] Vita3K test, real Vita test (both versions), screenshots

### Later
- [ ] DLC, if the user finds it

## Decisions

- English source: the official PS4 release. Official names and terms everywhere.
- Support game 1.00 and the latest update.
- Home-screen name: full `SAMURAI WARRIORS: SPIRIT OF SANADA`, short `SW: SPIRIT OF SANADA` for the icon label.
- DLC skipped for now.
