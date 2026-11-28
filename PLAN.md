# Plan: Samurai Warriors: Spirit of Sanada (Vita) English patch

Status: **Phase 2, text port** (2026-11-28). Dumps in, archives and text formats solved (notes/formats.md):
28,142 Vita strings paired with the official English; 1,364 are Japanese on the PS4 too (1,311 biographies).
Font/eboot research: notes/font.md.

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

- Font: Latin glyphs, fixed or proportional width? Does the renderer word-wrap (the English has no `
`)?
- The 1,311 biographies (1ST 127) have no official English: are they shown in game? Translate or leave?
- Movies: SC00-SC06 exist on both; burned-in subtitles or tables? Vita M00-M27.mp4 vs PS4 BGM/M*_PACK.g1l.

## Phases

### Phase 0: Setup
- [x] Research (notes/research.md), CLAUDE.md, this plan, git repo with allow-list `.gitignore`
- [x] User: Vita dump (1.00 + 1.05 update), FAGDec eboots + self_auth.bin for both, PS4 EU pkg 1.00

### Phase 1: Get at the data (go/no-go)
- [x] Decrypt game + update (`decrypt_vita.ps1`); PCSG00954, app 1.00, patch 1.05
- [x] LINKDATA_*.BIN with chunked zlib (`tools/linkdata.py`); PS4 uses the same format
- [x] PS4 pkg opened (`ps4pkg.py`), LINKDATA_ENG_* extracted
- [x] Vita→PS4 entry map (`align_ps4.py` → `text/ps4_map.json`); text tables have the same shape
- [x] Text containers + string tables, byte-exact round trip (`kttext.py`); 1.05 = 33 `_ForPatch` files, 4 with text
- [x] Text count: 28,142 paired strings (19,261 unique), 1,364 without English
- [ ] Repacked archive loads in Vita3K
- **Go** for the text port. Font: see notes/font.md

### Phase 2: Text port
- [ ] `build_text.py`: official English into the Vita tables, keeping all non-string bytes
- [ ] Format checks (printf, tags, control codes), failing the build on a mismatch
- [ ] Lines with no English: official English of the same Japanese elsewhere, then `text/*.json` (sha1 keys)
- [ ] Works for both 1.00 and latest data files (separate inputs, same translation source)

### Phase 3: Font and layout
- [ ] English renders; proportional Latin (SGM-style eboot hooks if needed, per game version)
- [ ] Word wrap / pre-wrap to box widths; overflow report; shrink or shorten long lines

### Phase 4: Images and movies
- [ ] Texture format (G1T?), copy English sprites from the PS4 textures (SGM `build_images.py` approach)
- [ ] Boot notice, title screen, YES/NO, menu headers, chapter cards, HUD labels
- [ ] Cutscene subtitles (tables or burned-in)

### Phase 5: Eboot text
- [ ] Japanese strings in the eboot rodata, patched in place per version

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
