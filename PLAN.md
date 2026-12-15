# Plan: Samurai Warriors: Spirit of Sanada (Vita) English patch

Status: **v0.3.21, first public release (test build)** (2026-12-15): season plates, Victory / Defeat / Failed! stamps, objective text wrap.

v0.1.0 hardware report and what changed:
- Text too small: the Japanese uses the same em, Latin only looks smaller. v0.2.0 made letters 1.125 em tall;
  v0.3.0 (user: still small, make it proportional) scales width too (K = VSCALE = textwrap_vita.SCALE = 1.125).
  Town/base talk boxes get 3 rows like event dialogue, overflowing strings may use 5% more than the widest
  Japanese line, 102 more shortened lines in text/own/short.json: 0 overflows
- Screen headers Japanese (settings, save/load, pause, map, ...): 426 header / name banner / chapter card textures
  from the PS4 (`tools/images_headers.py`); お役目 / 長期合戦 / 合戦 / 達成 / 了 sprites (atlas 17)
- Cutscene dialogue Japanese: subtitle files 1ST 2469-2496 ported from the PS4 with the Vita timings
- Popup / dialogue overflow: every string of a text-box group is wrapped (also the one-line ones); tips 22-24 em
- Names without a space (SanadaMasayuki): composer patched to sprintf("%s %s", given, family) -> Masayuki Sanada
  v0.3.0 test: still no space. The general builder (1.00 0x810e409a, strlen join at 0x810e411a) was the main
  path; it now jumps to a cave doing the same sprintf. These two are the only strlen+strcpy joins in the eboot
  v0.3.1 test: names became '0' and the ticker stayed Japanese: the eboot is ET_SCE_RELEXEC and is not loaded
  at 0x81000000 on hardware, so absolute addresses in new code were wrong. All caves are now position
  independent (pc-relative), the build refuses patches over relocation targets, and an emulator test that
  loads the eboot at other bases and applies all relocations passes for names and ticker (1.00 and 1.05)
- Button guide words run together: the guide bar drops spaces; guide strings use '|', drawn as a blank
  v0.3.0 test: '|' drew as '?'. The glyph search (hi = n) failed for | } ~ because of a second space after '~'
  in the code list; that entry is now 0xA0
- Popup text (autosave notice, Yes/No and save/load prompts) smaller than dialogue: v0.3.1 test. The system message
  window constructors (1.00 0x81340950-0x81342100) store size 30 (UI units, 1920x1080 space) at obj+0x258/+0x25c;
  v0.3.2 writes 40 (POPUP_PATCHES, 7 immediates; the window sizes itself to the text). Line gap stays 18.0.
  Bios, help and tips use layout rectangles and are not changed yet

v0.3.2 hardware report (names, ticker and popup size confirmed fixed) and what changed in v0.3.3:
- Dialogue 3rd row below the frame: the Japanese never uses more than 2 rows. Dialogue window class (1.00
  0x81314058): line gap 12.0 -> 6.0 and text 12 units higher (layout_patches) so 3 rows fit; keyword rectangles
  use the same gap (link-gap). Fallback if this looks bad: DIALOG_ROWS = 2 in build_text.py (220 lines to shorten)
- Keyword underline far right of the blue words: its own width rule counted Latin letters 1 em (link-half, link-K)
- Item popup frame narrower than its text: popup layouts reused a leftover wrap width (popup-maxw, not yet confirmed
  on hardware). Measure/link 'ASCII' test looked at the last UTF-8 byte only (meas-uxtb, link-uxtb)
- Battle objectives wrapped as one paragraph across their '＠' fields (a break landed in the HUD line): only the
  first field is wrapped now (wrap_fields)
- Name readings showed the English name twice (Chronicles, speaker info): drawn blank (READINGS)
- Load screen 'Save date and time' -> 'Saved'; battle menu descriptions kept to one line; 'Close details' guide
- Battle map base-name plates (~7.7 em): 107 names abbreviated (text/own/mapnames.json, 'Mt. Saijo East');
  feats/stratagems over ~22.5 em shortened (36). Feats text size comes from layout data (not changed)
- Sprites: 討 (KO counter) -> KOs; 終了 'Finished!' halves offset 30 px (staggered stamp); Character Development
  header squeezed to 290 px (that screen clips it)
- 主戦場 / 副戦場 battle map list headers: atlas 1ST 18 -> Main / Secondary Battlefield (v0.3.4). Atlas 19 labels
  (無双武将, 武将列伝, ...) are Japanese on the PS4 too

v0.3.4 hardware report and what changed in v0.3.5:
- Town talk text still past the frame: v0.3.3 had patched the battle-prep narration box (pitch 24 -> 21 px on
  hardware), the town / event talk window is another class (1.00 constructor 0x812bd3d0, owner 0x810991f0) with the
  text box defaults: size 30, gap 18.0, origin y 84. Its constructor now sets gap 8.0 and origin y 72 (talk-gap)
- Narration box touching the frame: gap 2.0 and origin 12 units higher in its text-origin setter (dlg-ytop; the old
  dlg-ytop site, a virtual method at 0x8131514a, showed no effect). Both boxes and the keyword rectangles: pitch 38
- Pause menu: 'Log' description on 2 rows over the next item: 3 town menu descriptions shortened to one row
- 'Finished!' halves still ~18 screen px apart: stagger 30 -> 56 texture px (the word is a little smaller)
- v0.3.6: text between ruled lines (tutorials, Chronicles, loading tips) sat ~2 screen px high: the font page had the
  tallest ink at row 1 of the 34 px cell, letter bodies ~4 px above the centre where Japanese glyphs sit. All glyphs
  moved down 4 px (build_font.baseline; nothing clipped)
- v0.3.7: town talk text still 24 px rows at the same place on hardware: the v0.3.5 talk-gap changed text box
  fields this window never reads. Its draw (1.00 0x812bdd54) sets size 36.0 / gap 12.0 on the renderer itself:
  gap -> 2.0 (talk-gap). Origin y 72 from two callers of its setter (0x812bd622) -> 56 (talk-y1, talk-y2); the
  keyword underline uses the same origin, and its rows (link-gap, pitch 38) now match the text rows
- v0.3.8: 成功 / 失敗 badges still Japanese in the battle HUD and on Objective Results: those screens use the copies
  in the battle feedback atlas (1ST 7), not the 1ST 17 ones (already English; no other copy in any archive). Results
  draws the bonus 成功 yellow, likely the same sprite tinted. PS4 art: 成功 -> flag icon, 失敗 -> Failed, 未 -> Locked
- v0.3.9: battle dialogue box (portrait on the right) started the text on its faded left edge: origin x 24 -> 40
  (battle-x; wrong class, see v0.3.19). Musou kanji splashes (真 etc., 1ST 3648-3861): the PS4 keeps the same
  kanji art, left as they are.
  Officer creation atlas (1ST 9, 新武将作成...): a Samurai Warriors 4 leftover, Japanese on the PS4 too, not reachable
- v0.3.10: button guide labels (and the end of a tutorial page) drawn as gaps on busy screens: the renderer holds
  1024 glyphs per frame and skips the rest. Each text draw call now gives its glyphs back after submitting them
  (GLYPH_ROLLBACK, build_eboot.py). Start time 午 etc.: a 12-pointer eboot table, repointed to 'Noon', '2 PM', ...
- v0.3.11: battle rating scroll labels (1ST 20 texture 0, 9 sprites; the PS4 packs them in another order).
- v0.3.12: blue line under the hero panel: the Companion tab sprite was moved up 2 rows into rows the game shows
  there. DXT5 encoder: endpoints from the solid pixels only (faint edge pixels tinted letters red/green/blue).
- v0.3.13: the blue line was the 護衛 -> Protect plate: its rect took in the bottom rows of a panel frame the game
  stretches under the hero panel, cleared them and drew the plate there. Atlas sprites now clear and take only
  their own shapes (split_rect: solid shapes mostly inside the rect); cut-in neighbours stay. Header kanji tops.
- v0.3.14: Finished! second half drawn turned ~8 degrees by the game: counter-turned, shift 56 -> 50 (check).
  Controls 'Call horse: Upper left of rear touch pad' squeezed tiny -> own text 'Call horse: Rear pad top left'.
- v0.3.15: eboot FIT: a string starting with U+E03F + 2 digits is squeezed horizontally to that many em (cave
  between the 4 text draw functions and the string drawer). Used for the stratagem conditions (1ST 125 /12,
  17 em: battle preparation panel and Stratagems cards); the 8 longest got shorter own wording. Battle dialogue
  wrap 24 -> 22 em (portrait on the right). 達成 stamp on the battle list (1ST 5 tex 2) and the yellow bonus
  成功 badge (1ST 7, art from the PS4 atlas 17) -> Cleared.
- v0.3.16: battle dialogue (portrait on the right) text was still on the box's faded left edge: x 40 -> 72 (wrong
  class, see v0.3.19).
- v0.3.17: Finished! stamp: fitted the game's drawing of the two 終了 sprites to a hardware screenshot of known
  art (1:1, unrotated, second sprite at +126,+60 screen px; the earlier tilt and 0.64 px scale guesses were
  wrong). The halves are now laid out so the word is whole on screen; tools/preview_stamps.py renders it.
- v0.3.18: item names with rarity are built in the eboot from "%s（[b]" + "☆"s + "%s[/]）": full-width
  brackets -> " (" and ")". The material popup (1ST 125 /5/92, /5/95) overflowed its box: own wording
  'Acquired:\n"%s" x%d' (name on its own line; %s/%d order kept).
- v0.3.19: town NPC speech bubbles (one line over the NPC) had a ~35 px gap left of the text and the text ran
  past the box's right edge. The 'battle-x' patch (v0.3.9 / v0.3.16) was on these bubbles, not on the battle
  dialogue box: the class with text draw 1.00 0x812bb3be belongs to a manager (0x81095de0, 3 windows) that only
  the town scene creates and calls, and it draws a text-sized frame (measured width + 45 units) with no portrait.
  battle-x removed: the text starts at the game's x 24 again. The battle dialogue box (portrait, name, HP bar)
  is drawn by other code that was never patched: if its text still sits on the faded edge, it needs a new
  screenshot and its own class.
- v0.3.20: season plates on the save slots (春夏秋冬, 1ST 5 texture 2) from the PS4 atlas. Victory stamp fitted to a
  hardware screenshot (1:1, second sprite at +124,+59); its sprite centres are as far apart as in Finished!
  (about +107,+44), so Defeat and Failed! use the same offset (inferred: check on hardware). Objective text
  (battle scripts /4, 'text＠HUD line＠title') ran out of the Objective Results box: the wrap width was measured
  over the fields after '＠' too (up to 37 em). Now 21 em, up to 26 em where needed for 2 rows (box: 27.7 em).
- v0.3.21: UI sprite table found in the eboot (file offset 0x601d80 in 1.00, 0x603dc0 in 1.05, same contents):
  682 x u16 (texture, id, x, y, w, h, texW, texH). Records 285+ = 1ST 7, 475+ = 1ST 5 texture 2 (season plates
  625-628). The stamps are 156x156 cells; in cell terms the Victory and Finished! fits both give a step of exactly
  (+111, +39), so Defeat and Failed! are now computed from their cells (v0.3.20's guess was 1-2 px off).
  tools/preview_stamps.py reads the cells from the eboot and draws them like the game.

- Side menu labels cut (Sanada Clan Chronicles, Return to Title Screen, Hero): labels fitted into 196 px; Hero /
  Companion bars re-cut
  v0.3.0 test: still cut; PS4 art already at the Vita size skipped the fit. 12 labels now squeezed
- Shop: Proficiency -> Prof., Purchase price -> Price (slots clip at ~3.2 em). Green bar spot: not identified,
  maybe a long skill name (126 /5/*), needs a screenshot
- Japanese ticker on the title screen: downloaded through PSN TSS (sceNpTssGetDataAsync slot 0) into a global
  table (64 x 0x10c, text at +0xC). An eboot cave rewrites it after the download: keyword hash -> English line
  (text/ticker.json), anything else -> a generic line. Cave = an unreferenced function (static check only):
  confirm on hardware

## Hardware test checklist (build/rePatch = 1.05; for 1.00 use build/eboot/100/eboot.bin and skip _ForPatch)

- Boot, title, settings, story intro narration (3-line event boxes), first battle (banners = 2 lines, dialogue)
- Biographies / encyclopedia: the engine wraps these itself (no hand breaks): word breaks, right edge, scrolling
- Menu labels and names: 8,644 single-line strings are wider than the Japanese (mostly names in lists);
  report any that leave their slot
- Mini-games (eboot strings), shop, save/load messages
- Result stamps after a battle (Victory / Defeat / Failed! / Finished!, each split over two kanji sprites: check
  the halves join), victory/defeat conditions changed banners
- Manual pages (pause menu), tutorial pictures, map names, ending card and English credits, Koei Tecmo logo
- Home-screen name: how the icon label shows SW: SPIRIT OF SANADA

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
- [x] Page images (`tools/images_pages.py`): tutorial pictures (2498-2523), manual pages and character cards
      (2552-2615) from the PS4; DualShock buttons on 12 pages reworded for the Vita (L/R, SELECT, START, touch);
      Vita-only pages built: controls pages (2550-2551), second Stratagem picture (2548), Data Sharing box (2552)
- [x] Atlases (`tools/images_atlas.py`): title menu (13), HUD labels (5.2), Stratagem banners (7), officer name
      plates (20.1, auto-paired), chapter titles (22.1), Chronicles header (23)
- [x] Result stamps (7): each English word split over the two kanji sprites; condition banners, Feat, Stratagems
- [x] Map names (2788-2794, PS4 twin +7), ending card (2795, drawn)
- [x] Screen headers (9726-10047), name banners (10418-10486), chapter cards (10537-10572), atlas 17
- [x] Season plates on the save slots (5.2)
- [ ] Left Japanese: not used by this game (no help text, Japanese on the PS4 too): 14.1 manor menu / MobileJOY, 10 shop words
      (skill gems, limit break), 9 officer creation, 19
- [x] Movies: only LOGO_CAUTION has burned-in Japanese (also on PS4): English card (`tools/build_movies.py`);
      M00-M27 / SC00-SC06 have no burned-in text; LOGO_KT and ENDING ported from the PS4 (Latin logo, English
      credits) with the Vita audio

### Phase 5: Eboot text
- [x] 219 eboot strings (mini-games, dialogs, 1.05 fixes) in place from `text/eboot.json`; officer names and event
      titles stay (keyword tables for glossary links)

### Phase 6: Release
- [x] `scripts/make_release.py`: full build, xdelta per file (1ST, 25 update files, 3 movies, eboot per version),
      round-trip check, zip, web patcher manifest
- [x] Web patcher (`docs/`): eboot hash picks the version, folders picked or dropped, files matched by name, size
      and SHA-1; `scripts/test_web_patcher.mjs`; `scripts/apply_patches.py` (Python, no other tools); README
- [x] Optional English name: `SAMURAI WARRIORS: SPIRIT OF SANADA` (full), `SW: SPIRIT OF SANADA` (icon label)
      (`tools/rename_title.py`, web patcher)
- [x] Screenshots, public GitHub repo + Pages, first public release v0.3.21 (2026-12-15)
- [ ] Real Vita test of game 1.00 (1.05 is tested)

### Later
- [ ] DLC, if the user finds it

## Decisions

- English source: the official PS4 release. Official names and terms everywhere.
- Support game 1.00 and the latest update.
- Home-screen name: full `SAMURAI WARRIORS: SPIRIT OF SANADA`, short `SW: SPIRIT OF SANADA` for the icon label.
- DLC skipped for now.
