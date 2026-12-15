"""Build the English patch and package it as xdelta files (no game data is distributed).

Usage (from the repo root):
    python -P scripts/make_release.py <version> [--no-build]      e.g.  python -P scripts/make_release.py 0.1.0

Needs xdelta3 (tools/bin/xdelta3.exe, D:/Personal/shin-gundam-musou-en/tools/bin/xdelta3.exe or on PATH) and the
local inputs listed in CLAUDE.md: decrypted/app (1.00) and decrypted/patch (1.05) game files, dump/eboot/{app,
patch}/PCSG00954/eboot.bin.elf (FAGDec), dump/ps4 (PS4 English source).

Patches (source the player has -> file in ux0:rePatch/PCSG00954/):
    Data/LINKDATA_1ST.BIN        from the game (1.00; the update doesn't replace it)
    Data/_ForPatch/...           25 files from the 1.05 update (only for 1.05 players)
    MOVIE/*.mp4                  3 movies from the game
    eboot_v1.00 / eboot_v1.05    from the decrypted eboot (FAGDec eboot.bin.elf) of that version

Output: release/sanada-maru-en-<version>/  (+ .zip)
        docs/patcher/patches/  (the same patches + manifest.json, for the web patcher on GitHub Pages)
        build/rePatch/PCSG00954 (1.05) and build/rePatch_100/PCSG00954 (1.00): complete folders, eboot included,
        ready to copy to ux0:rePatch/
--no-build packages the files already in build/ (after a full build by hand).
"""
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'
APP = ROOT / 'decrypted/app' / TID
PATCH = ROOT / 'decrypted/patch' / TID
BUILD = ROOT / 'build/rePatch' / TID            # complete folder for 1.05 players
BUILD_100 = ROOT / 'build/rePatch_100' / TID    # complete folder for 1.00 players
WEB = ROOT / 'docs/patcher/patches'
# game versions: (FAGDec eboot.bin.elf, built eboot)
GAME = {
    '1.00': (ROOT / 'dump/eboot/app' / TID / 'eboot.bin.elf', ROOT / 'build/eboot/100/eboot.bin'),
    '1.05': (ROOT / 'dump/eboot/patch' / TID / 'eboot.bin.elf', ROOT / 'build/eboot/105/eboot.bin'),
}
MOVIES = ('LOGO_CAUTION.mp4', 'LOGO_KT.mp4', 'ENDING.mp4')


def run(*args):
    print('>', ' '.join(str(a) for a in args), flush=True)
    subprocess.run([str(a) for a in args], check=True)


def py(script, *args):
    run(sys.executable, '-P', ROOT / 'tools' / script, *args)


def sha1(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def find_xdelta():
    for p in (ROOT / 'tools/bin/xdelta3.exe', Path(r'D:/Personal/shin-gundam-musou-en/tools/bin/xdelta3.exe')):
        if p.exists():
            return p
    for name in ('xdelta3', 'xdelta'):
        p = shutil.which(name)
        if p:
            return Path(p)
    sys.exit('xdelta3 not found: put xdelta3.exe in tools/bin/ or on PATH')


def build():
    """Everything from the pristine inputs, in order (font -> eboots -> text -> images -> movies)."""
    if BUILD.exists():
        shutil.rmtree(BUILD)
    py('build_font.py')
    py('build_eboot.py')
    py('build_text.py')
    shutil.copy(BUILD / 'Data/LINKDATA_1ST.BIN', ROOT / 'build/text_only_1ST.BIN')
    py('build_images.py')
    py('build_movies.py')


def ready_folders():
    """Complete rePatch folders for both game versions, so each can be copied to a Vita that has nothing yet."""
    shutil.copy(GAME['1.05'][1], BUILD / 'eboot.bin')
    if BUILD_100.exists():
        shutil.rmtree(BUILD_100)
    shutil.copytree(BUILD, BUILD_100, ignore=shutil.ignore_patterns('_ForPatch'))     # 1.05 only
    shutil.copy(GAME['1.00'][1], BUILD_100 / 'eboot.bin')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1:
        sys.exit(__doc__)
    version = args[0]
    xdelta = find_xdelta()
    if '--no-build' not in sys.argv:
        build()
    ready_folders()

    out = ROOT / 'release' / f'sanada-maru-en-{version}'
    if out.exists():
        shutil.rmtree(out)
    (out / 'patches').mkdir(parents=True)
    # (source the player has, our output, patch name, file in rePatch, game version or None, group)
    pairs = [(APP / 'Data/LINKDATA_1ST.BIN', BUILD / 'Data/LINKDATA_1ST.BIN', 'Data/LINKDATA_1ST.BIN.xdelta',
              'Data/LINKDATA_1ST.BIN', None, 'data')]
    for f in sorted((BUILD / 'Data/_ForPatch').rglob('*')):
        if f.is_file():
            rel = f.relative_to(BUILD).as_posix()
            src = PATCH / rel
            assert src.exists(), f'no update original for {rel}'
            pairs.append((src, f, rel + '.xdelta', rel, '1.05', 'update'))
    for m in MOVIES:
        pairs.append((APP / 'MOVIE' / m, BUILD / 'MOVIE' / m, f'MOVIE/{m}.xdelta', f'MOVIE/{m}', None, 'movie'))
    for v, (elf, eboot) in GAME.items():
        pairs.append((elf, eboot, f'eboot_v{v}.xdelta', 'eboot.bin', v, 'eboot'))

    lines, manifest = [], []
    for src, dst, name, rel, game_version, group in pairs:
        # -S none: no secondary (LZMA) compression and -A: no app header, so the web patcher's small VCDIFF
        # decoder (docs/patcher/vcdiff.js) reads the same files that desktop xdelta tools apply
        (out / 'patches' / name).parent.mkdir(parents=True, exist_ok=True)
        run(xdelta, '-e', '-9', '-S', 'none', '-A', '-f', '-s', src, dst, out / 'patches' / name)
        check = out / 'verify.tmp'      # round trip: the patch must recreate our file exactly
        run(xdelta, '-d', '-f', '-s', src, out / 'patches' / name, check)
        ok = sha1(check) == sha1(dst)
        check.unlink()
        assert ok, f'{name}: applying the patch does not reproduce {dst}'
        src_sha, dst_sha = sha1(src), sha1(dst)
        lines.append(f'{name:52} source sha1 {src_sha}  ->  ux0:rePatch/{TID}/{rel}  sha1 {dst_sha}')
        manifest.append({'patch': name, 'group': group, 'gameVersion': game_version,
                         'source': {'name': src.name, 'path': 'eboot.bin.elf' if group == 'eboot' else rel,
                                    'size': src.stat().st_size, 'sha1': src_sha},
                         'target': {'path': f'rePatch/{TID}/{rel}', 'size': dst.stat().st_size, 'sha1': dst_sha}})
    (out / 'checksums.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (out / 'tools').mkdir()                 # players' helpers: English game name (+ the module it uses)
    for name in ('rename_title.py', 'build_sfo.py'):
        shutil.copy(ROOT / 'tools' / name, out / 'tools' / name)
    shutil.copy(ROOT / 'scripts/apply_patches.py', out / 'apply_patches.py')
    shutil.copy(ROOT / 'README.md', out / 'README.md')

    if WEB.exists():
        shutil.rmtree(WEB)
    WEB.mkdir(parents=True)
    for p in (out / 'patches').rglob('*.xdelta'):
        (WEB / p.relative_to(out / 'patches')).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(p, WEB / p.relative_to(out / 'patches'))
    text = json.dumps({'version': version, 'titleId': TID, 'files': manifest}, indent=1) + '\n'
    for d in (WEB, out / 'patches'):       # apply_patches.py reads it from the release's patches/ folder
        (d / 'manifest.json').write_text(text, encoding='utf-8')

    zpath = out.parent / (out.name + '.zip')
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(out.parent))
    total = 0
    for p in sorted((out / 'patches').rglob('*.xdelta')):
        total += p.stat().st_size
    print(f'{len(pairs)} patches, {total / 1048576:.1f} MB; wrote {zpath}')


if __name__ == '__main__':
    main()
