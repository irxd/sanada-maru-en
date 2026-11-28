# Plan: Samurai Warriors: Spirit of Sanada (Vita) English patch

Status: **Phase 0, waiting for the dumps** (2026-11-28). Research is done (notes/research.md). The user is
downloading the Vita dump and the PS4 English pkg.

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

## Open questions (answered by Phase 1)

- Does the Vita use LINKDATA + G1T like SGM? Is anything compressed?
- Which files does the update replace? Only data, only the eboot, or both?
- How does the PS4 package its data (LINKDATA little-endian? other archives?), and do its tables line up with
  the Vita's by index, with a fixed shift, or only by content?
- Font: Latin glyphs, fixed or proportional width? Is there a glyph list in the eboot as in SGM?
- Movies: burned-in subtitles, or subtitle tables like SGM?

## Phases

### Phase 0: Setup
- [x] Research (notes/research.md), CLAUDE.md, this plan, git repo with allow-list `.gitignore`
- [ ] User: Vita dump (1.00 + latest update, NoNpDrm with work.bin), FAGDec eboots + self_auth.bin for both
      versions, PS4 English pkg (+ update pkg)

### Phase 1: Get at the data (go/no-go)
- [ ] Bring over `decrypt_vita.ps1`, decrypt game + update; read `param.sfo` (title ID, versions)
- [ ] File layout and magic bytes; compare the 1.00 and update file lists
- [ ] Open the PS4 pkg (`ps4pkg.py`), list the data files
- [ ] Bring over or write the archive reader/writer, with byte-identical round-trip tests
- [ ] Find one Japanese line on the Vita and its English on the PS4; decide how to match tables
- [ ] Repacked archive loads in Vita3K
- [ ] Count the text; record go/no-go here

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
