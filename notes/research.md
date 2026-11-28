# Samurai Warriors: Spirit of Sanada (PS Vita) English patch: starting notes

Web research (2026-11-28) and lessons from the earlier Vita patches:
`D:\Personal\shin-gundam-musou-en` ("SGM"), `D:\Personal\battride-vita-en` ("Battride"),
`D:\Personal\gundam-breaker-vita-en` ("GB").

## 1. The game

| | |
|---|---|
| Title | 戦国無双 ～真田丸～ (Sengoku Musou: Sanada Maru) |
| English title | Samurai Warriors: Spirit of Sanada |
| Developer / publisher | Omega Force / Koei Tecmo (same house as SGM) |
| Vita release | 2016-11-23, Japan only (with PS4 and PS3) |
| Vita title ID | **PCSG00954** (serialstation, NoPayStation). Confirm in `sce_sys/param.sfo` |
| Updates | 1.01 (2016-11-23), 1.02 (12-01), 1.03 (12-22), 1.04 (2017-03-23), 1.05 (2017-07-07). The official page lists them for PS4/PS3/Vita. The final Vita version is probably 1.05: check `ux0:patch/PCSG00954` |
| DLC | Paid only: costumes, a horse, weapon sets (Vol.1-5, 2016-11 to 2017-03). The page doesn't say which platforms get them. Probably little text (item names). The Vol.1/2/4 items were delisted in 2018-06 |
| Cross-save | PS4 / PS3 / Vita |

## 2. Official English exists (this is an SGM-style port)

| Version | ID | Notes |
|---|---|---|
| PC (Steam) | app 595740 | 2017-05-23. Plain files on disk, no decryption, probably little-endian like the Vita. **Best source** |
| PS4 Europe | CUSA07931 | 2017-05-26 |
| PS4 North America | (look up) | 2017-05-23 |
| PS4 Asia English | CUSA08011 | There is also a Chinese version |

So most of the text can be **ported** from the official English, as SGM ported Gundam Reborn PS3 → Vita.
That makes it far less work than Battride and GB, which needed new translations. Expected issues:
- Entry indexes may be shifted between the PC/PS4 and Vita builds (SGM: Vita index + 2 = PS3 index).
- Vita-only or version-specific lines with no English → reuse the official English of the same Japanese line
  elsewhere in the game, then our own translations in `text/*.json` (sha1 keys, no Japanese in the repo).
- PC/PS4 may hold extra languages or different table layouts. Match by structure, then by line count.

No existing fan patch for the Vita version was found (GameBrew, general searches). One forum post (undated)
lists Sanada Maru and Gundam Reborn as Japanese-only Vita games nobody has patched.

## 3. Formats: what to expect (to be checked on the dump)

- Koei Tecmo 2015-17 Vita games (SW4, SW4-II, SGM 2014) use **LINKDATA** archives and **G1T** textures
  (Morton-swizzled DXT on Vita). If Sanada Maru does too, SGM's `linkdata.py`, `g1t*.py`, `dxt.py`,
  `story.py`, `font.py` and `build_text.py` apply almost directly. That's the first thing to check.
- The PC version may package files differently (some KT PC ports use their own archives or compression). If
  the English is in a different container, we only need a reader for it, not a writer.
- Font: SGM's Latin glyphs were full-width and needed eboot hooks for proportional text. Check this game's font
  atlas and glyph list first. The PC version's font may already have good Latin glyphs we can borrow.
- Movies: check for burned-in subtitles vs subtitle tables (SGM: tables, PS3 English slot → Vita slot).
- Images with Japanese text: SGM copied the PS3 sprites onto the Vita atlases (`build_images.py`). Same idea
  here, with PC/PS4 textures as the source.

## 4. Go/no-go checklist (first thing on the dump)

1. File layout + magic bytes under `app/PCSG00954/` (look for LINKDATA, `GT1G`, string tables).
2. Compression (zlib, KT's own) on Vita and on PC.
3. Find a known Japanese line in the Vita data and its English in the PC data. Do the tables line up?
4. Font: Latin glyphs, widths, line wrapping.
5. Text count: story, town dialogue, missions, menus, help, encyclopedia.
6. Images, movies, eboot strings.

**Go** = Vita text can be rebuilt, PC/PS4 English can be read and matched, and the font can show Latin text.

## 5. Reuse

- From SGM as-is: `scripts/decrypt_vita.ps1`, `tools/fself.py`, `tools/unfself.py`, `tools/re/`,
  `tools/build_sfo.py`, `tools/rename_title.py`, `docs/` web patcher, `scripts/make_release.py` (structure).
- From SGM if the formats match: `linkdata.py`, `g1t.py`, `g1t_decode.py`, `dxt.py`, `story.py`,
  `textwrap_vita.py`, `build_text.py` (port logic + `check_format`), `build_font.py` (ideas), `build_images.py`.
- From Battride: `scripts/vita3k_install.py`, `vita3k_drive.ps1`, `apply_patches.py`, `tools/ps4pkg.py`
  (if the English source is a PS4 pkg), `build_eboot.py` (in-place eboot strings).
- From GB: `scripts/test_web_patcher.mjs`, `check_widths.py` ideas, notes layout.

## 6. Rules carried over

Allow-list `.gitignore`, never commit game data or Japanese text, xdelta `-S none -A` with SHA-1 checksums,
build from pristine originals, printf/tag checks fail the build, one eboot patch per game version,
Vita3K first, then a real Vita via rePatch.

Sources: [Wikipedia](https://en.wikipedia.org/wiki/Samurai_Warriors:_Spirit_of_Sanada),
[serialstation](https://serialstation.com/games/f30e7b22-b8e7-4fef-92fa-6e048532e7ff),
[NoPayStation compat packs](https://gitlab.com/nopaystation_repos/nps_compati_packs/-/commit/8c9c2e8dd4da23478899ea37118da7d4fc2e6420),
[Gamecity official](https://www.gamecity.ne.jp/sanadamaru/), [updates](https://www.gamecity.ne.jp/sanadamaru/update.html),
[DLC](https://www.gamecity.ne.jp/sanadamaru/dlc.html), [Steam 595740](https://store.steampowered.com/app/595740),
[PS Store Asia English CUSA08011](https://store.playstation.com/en-sg/product/UP4108-CUSA08011_00-ASIARGAME0000000),
[PS Store EU CUSA07931](https://store.playstation.com/en-gb/product/EP4108-CUSA07931_00-RIVERGAME0000000),
[Gematsu: West release](https://www.gematsu.com/2017/02/samurai-warriors-spirit-sanada-ps4-pc-launches-may-23-north-america-may-26-europe).
