# Samurai Warriors: Spirit of Sanada (PS Vita) — English Patch

An English translation patch for **戦国無双 ～真田丸～** (Sengoku Musou: Sanada Maru, PS Vita, Japan only,
`PCSG00954`).

The game came out in English only on PS4 and PC, as *SAMURAI WARRIORS: Spirit of Sanada*. This project ports that
**official English localization** onto the Japanese Vita release: menus, story, battle and town dialogue,
officer bios, help, the manual, and the images and movies with text. A few lines the official release left in
Japanese are translated with the official names and terms.

> **Status: test build (v0.3.21; game versions 1.00 and 1.05).** Made for and tested on a real PS Vita.

**Watch it in action:** gameplay on a real PS Vita, in English.

<p align="center"><a href="https://youtu.be/UZB650ZOvXs"><img src="https://img.youtube.com/vi/UZB650ZOvXs/maxresdefault.jpg" width="560" alt="Video: Samurai Warriors Spirit of Sanada PS Vita English, fan translation patch gameplay"></a></p>

<p align="center"><img src="docs/screenshots/07-town-dialogue.png" width="420" alt="Town dialogue in English, on a PS Vita"> <img src="docs/screenshots/09-battle.png" width="420" alt="Battle with English objective and messages, on a PS Vita"></p>

More screenshots: [Screenshots](#screenshots).

## What's translated

- All game text, including the text built into the game program, in a bold English font made for the Vita screen
- Menu labels, title menu, HUD labels, officer name plates, chapter titles, map names, result stamps
- Tutorial pictures and the in-game manual (the Vita button and touch controls, not the PS4 ones)
- Caution screen, Koei Tecmo logo and ending credits movies
- Optional: the English game name on the home screen

Not included: DLC.

## Installation

You patch files from **your own copy** of the game. No game data is included.

### What you need

- **The game:** 戦国無双 ～真田丸～, **PCSG00954**, version **1.00** or **1.05**.
  If the folder `ux0:patch/PCSG00954/` exists on your Vita, you have the 1.05 update.
- **On the Vita:** HENkaku/Ensō, the **rePatch** plugin, **FAGDec** and **VitaShell**.
- **On the PC:** Chrome or Edge for the web patcher, or Python 3.8+ for `apply_patches.py`.

### 1. Get the eboot (with FAGDec)

1. Open FAGDec, select **戦国無双 ～真田丸～** and press ✕.
2. Select the eboot for your version and press ✕:
   - **1.00:** `ux0:app/PCSG00954/eboot.bin`
   - **1.05:** `ux0:patch/PCSG00954/eboot.bin`
3. Press ○, then START, and choose **START DECRYPT (ELF)**.
4. Copy the `eboot.bin.elf` it made to your PC. It is in `ux0:FAGDec/app/PCSG00954/` (1.00) or
   `ux0:FAGDec/patch/PCSG00954/` (1.05).

The patched eboot is required: it switches on the English font.

### 2. Get the game data (with VitaShell)

1. Go to `ux0:app/PCSG00954/`, press △ and choose **Open decrypted**. Copy to your PC:
   - `Data/LINKDATA_1ST.BIN` (about 900 MB)
   - `MOVIE/LOGO_CAUTION.mp4`, `MOVIE/LOGO_KT.mp4` and `MOVIE/ENDING.mp4`
2. **1.05 only:** go to `ux0:patch/PCSG00954/`, open it decrypted too and copy the folder `Data/_ForPatch`.

Use **FTP** (VitaShell: press SELECT) and copy from the folder you opened decrypted. Over USB you get the
still-encrypted files: copy them in VitaShell (△ → Copy) into another folder such as `ux0:data/` first, then
copy them from there.

### 3. Patch the files

**Web patcher:** open the [web patcher](https://irxd.github.io/sanada-maru-en/) in Chrome or Edge, choose your
`eboot.bin.elf` and the files from step 2 (you can pick or drop whole folders), and press **Patch**. Everything
runs in your browser; nothing is uploaded.

**Or with Python:** download the release zip from [Releases](https://github.com/irxd/sanada-maru-en/releases),
unzip it and run, with your own paths:

```
python apply_patches.py eboot.bin.elf "C:\path\to\PCSG00954 game folder" "C:\path\to\PCSG00954 update folder"
```

Leave out the update folder for 1.00. Both ways give you a `rePatch` folder.

### 4. Copy to the Vita

Copy the `rePatch` folder to `ux0:` on the Vita. Start the game. Your files in `ux0:app` and `ux0:patch` are not
changed.

### 5. Optional: English game name on the home screen

1. Don't install or delete apps on the Vita until you've finished these steps.
2. With VitaShell, copy `ur0:shell/db/app.db` to your PC. Keep this file as a backup.
3. Run `python tools/rename_title.py app.db` (in the release zip), or use the web patcher's
   **English game name** box. The icon label becomes **SW: SPIRIT OF SANADA** and the LiveArea title
   **SAMURAI WARRIORS: SPIRIT OF SANADA**.
4. Copy the new `app.db` to `ur0:shell/db/app.db`, replacing it, and restart the Vita.

### Updating to a new patch version

Patch your **original, unpatched** files again and replace the old files in `ux0:rePatch/PCSG00954/`.

### Manual patching (xdelta)

Each file in the release zip's `patches/` folder is an xdelta3 patch for one original file
(`checksums.txt` lists them with SHA-1). Apply each one to the file with the same path and put the result at the
same path in `ux0:rePatch/PCSG00954/`; the eboot patch for your version (`eboot_v1.00` or `eboot_v1.05`) applies
to `eboot.bin.elf` and gives `eboot.bin`. Files under `Data/_ForPatch` are only for 1.05.

### Vita3K

Vita3K may work, but it is not tested. Only a real PS Vita is.

Vita3K's installed files are already decrypted: take the step 2 files from `<Vita3K data>/ux0/app/PCSG00954/`
(and `ux0/patch/PCSG00954/` for 1.05). For the eboot, use FAGDec's `eboot.bin.elf` from a Vita. Vita3K has no
rePatch: back up the originals, then copy the patched files over the installed ones (the patched `eboot.bin` goes
to `ux0/app/PCSG00954/` for 1.00 or `ux0/patch/PCSG00954/` for 1.05). For the English name, run
`rename_title.py` on `sce_sys/param.sfo`.

## Screenshots

Taken on a real PS Vita.

<table>
<tr><td><img src="docs/screenshots/01-title.png" alt="Title screen with the English news ticker"><br><sub>Title screen with the English news ticker</sub></td><td><img src="docs/screenshots/02-cutscene-subtitles.png" alt="Cutscene subtitles"><br><sub>Cutscene subtitles</sub></td><td><img src="docs/screenshots/03-chapter-intro.png" alt="Chapter introduction"><br><sub>Chapter introduction</sub></td></tr>
<tr><td><img src="docs/screenshots/04-tutorial.png" alt="Tutorial"><br><sub>Tutorial</sub></td><td><img src="docs/screenshots/05-town-name.png" alt="Castle town with officer names"><br><sub>Castle town with officer names</sub></td><td><img src="docs/screenshots/06-gameplay-settings.png" alt="Gameplay settings"><br><sub>Gameplay settings</sub></td></tr>
<tr><td><img src="docs/screenshots/07-town-dialogue.png" alt="Town dialogue"><br><sub>Town dialogue</sub></td><td><img src="docs/screenshots/08-map-prompt.png" alt="Exploration map and Yes/No prompt"><br><sub>Exploration map and Yes/No prompt</sub></td><td><img src="docs/screenshots/09-battle.png" alt="Battle with objective and defeat message"><br><sub>Battle with objective and defeat message</sub></td></tr>
</table>

## Building from source

For developers: see [CLAUDE.md](CLAUDE.md) (layout, rules) and [PLAN.md](PLAN.md) (status). The build reads the
Japanese Vita files and the English PS4 release from local dumps and writes `build/rePatch/PCSG00954`;
`scripts/make_release.py <version>` makes the xdelta patches.

## Credits

- Official English localization: Koei Tecmo (SAMURAI WARRIORS: Spirit of Sanada, PS4/PC)
- Patch: irxd

This is a fan project. It is not affiliated with Koei Tecmo. You need your own copy of the game.

## License

The patch tools are MIT licensed (see [LICENSE](LICENSE)). The game and its text belong to Koei Tecmo.
