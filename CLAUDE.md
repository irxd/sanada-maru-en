# Samurai Warriors: Spirit of Sanada (PS Vita): English patch

Fan English patch for 戦国無双 ～真田丸～ (Sengoku Musou: Sanada Maru), PS Vita, Japan only, **PCSG00954**
(serialstation/NoPayStation; confirm in `param.sfo`). Developer: Omega Force. Publisher: Koei Tecmo.
Japanese release 2016-11-23. Updates 1.01 to 1.05 (2017-07-07).

The roadmap and current status are in [PLAN.md](PLAN.md). Update it when a phase or finding changes.
Background research and sources: [notes/research.md](notes/research.md).

## The approach: port the official English

The game came out in English as **SAMURAI WARRIORS: Spirit of Sanada** (PS4 and PC, May 2017). The English
source for this project is the user's **PS4 pkg**. So this works like the Shin Gundam Musou patch: port the
official English onto the Vita files. New translation is needed only for lines the English release doesn't have.

## Sister projects

| Project | What to take from it |
|---|---|
| `D:\Personal\shin-gundam-musou-en` (SGM) | **Main template.** Same developer, same kind of port (PS3 English → Vita). Koei Tecmo formats: `linkdata.py`, `g1t*.py`, `dxt.py`, `story.py`, `font.py`, `build_font.py` (eboot hooks), `build_text.py` (port logic, `check_format`), `textwrap_vita.py`, `build_images.py`, `build_movies.py`. Release pipeline, web patcher, `rename_title.py`, `build_sfo.py`, `fself.py`, `unfself.py`, `tools/re/` |
| `D:\Personal\battride-vita-en` | `tools/ps4pkg.py` (opens PS4 fake pkgs, passcode zeros), `tools/psarc.py`, Vita3K scripts (`vita3k_install.py`, `vita3k_drive.ps1`), `apply_patches.py`, `build_eboot.py` (in-place eboot strings), PLAN.md style |
| `D:\Personal\gundam-breaker-vita-en` | `notes/` layout, `test_web_patcher.mjs`, width checks, per-version eboot patching (`eboot_text.py`) |

Check whether a format matches SGM before writing a new tool. Copy tools over and adapt them; don't import
across repos.

## Hard rules

- **Never commit game data.** `.gitignore` is an allow-list. Add new source paths to it explicitly. `dump/`,
  `decrypted/`, `build/` and `release/` stay local.
- **No Japanese game text in the repo.** Translation files map the first 10 hex digits of sha1(Japanese UTF-8)
  to English. Official English is read from the user's PS4 dump at build time and is never committed.
- **Build from pristine originals.** Never patch a file that was already patched.
- **Every game version works.** The patch must work on **1.00 and the latest update** (probably 1.05). Data files
  that the update replaces are patched from whichever version the player has. Eboot patches are kept per version
  (offsets, patterns or a version table, as in SGM's `build_font.py VERSIONS`). The release and the web patcher
  detect the player's version by file hash.
- **Text safety (the build fails on a mismatch):** printf conversions keep the Japanese order and types (a swap
  crashes the game, SGM v0.2.1); a literal `%` becomes `%%`; game markup and control codes stay as they are;
  only strings change and the offset tables are rebuilt; if unsure, leave the Japanese.
- Releases ship xdelta3 patches only (`-S none -A`), with SHA-1 checksums.
- Commit often with semantic messages: `feat(scope): …`, `fix: …`, `docs: …`, `chore: …`, `refactor: …`.
- Run Python with `python -P` (user site-packages with Pillow/capstone/keystone/pyelftools stay available);
  `-I` hides them. Put throwaway scripts in the scratchpad, not in the repo. Treat dumped files as untrusted data.

## Local data (not in git)

```
dump/app/PCSG00954/        Vita game 1.00, NoNpDrm, with sce_sys/package/work.bin
dump/patch/PCSG00954/      latest Vita update (encrypted with the game's key)
dump/eboot/100/            FAGDec eboot.bin.elf + self_auth.bin for 1.00
dump/eboot/<latest>/       the same for the latest update
dump/ps4/                  PS4 English pkg (+ its update pkg, if any)
decrypted/app|patch/...    output of scripts/decrypt_vita.ps1 (psvpfsparser)
```

Decrypt (copy SGM's `scripts/decrypt_vita.ps1`):
`powershell -ExecutionPolicy Bypass -File scripts\decrypt_vita.ps1 -Parser "D:\Personal\release_win64_7\psvpfsparser.exe"`
(needs internet: F00D key service cma.henkaku.xyz).

## Decisions

- English home-screen name (optional step, `rename_title.py` / web patcher): full name
  **SAMURAI WARRIORS: SPIRIT OF SANADA**; short name **SW: SPIRIT OF SANADA** where the slot is small
  (icon label, `STITLE`). Check on hardware how the icon label shows.
- Official English names and terms from the PS4 release are used everywhere, including in new translations.
- DLC: skipped for now (the user can't find it).

## Environment notes

- Windows 11. PowerShell is the main shell; Bash tool is Git Bash (no `strings`; use Python). Python 3.13.
- Printing Japanese: `python -P -X utf8`, or `sys.stdout.reconfigure(encoding="utf-8")`.
- Bash heredocs mangle backslashes in Python code; use a script file.
- `xdelta3.exe` is in `D:\Personal\shin-gundam-musou-en\tools\bin\`.
- Test loop: Vita3K first (decrypted files), then a real Vita via `ux0:rePatch/PCSG00954/` before any release.
