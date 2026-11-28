"""Install the decrypted game into Vita3K for testing, and copy the patched files over it (dev tool only).

    python -P scripts/vita3k_install.py [--ux0 <Vita3K ux0 folder>] [--base] [--v100] [--original]

--base       (re)copy the decrypted game (with update 1.05 merged in, unless --v100), make an fself eboot from
             dump/eboot/{patch|app}/PCSG00954/eboot.bin.elf, and add the NoNpDrm license (Vita3K reads only
             ux0/app and needs the license for the encrypted sce_module files)
--v100       game version 1.00 (no update files, 1.00 eboot)
--original   put the unpatched game files back instead of the patched ones
Without --base, only the files in build/rePatch/PCSG00954 and build/eboot/<ver>/eboot.bin are copied (files the 1.00 game doesn't load, such as
Data/_ForPatch, are skipped with --v100).
"""
import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
from fself import make_fself   # noqa: E402

TID = 'PCSG00954'
CONTENT_ID = 'JP0106-PCSG00954_00-RIVERGAMEJP00000'
DEFAULT_UX0 = Path.home() / 'AppData/Roaming/Vita3K/Vita3K/ux0'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ux0', type=Path, default=DEFAULT_UX0)
    ap.add_argument('--base', action='store_true')
    ap.add_argument('--v100', action='store_true')
    ap.add_argument('--original', action='store_true')
    a = ap.parse_args()
    app = a.ux0 / 'app' / TID
    dec = [ROOT / 'decrypted/app' / TID] if a.v100 else [ROOT / 'decrypted/patch' / TID, ROOT / 'decrypted/app' / TID]
    if a.base:
        if app.exists():
            shutil.rmtree(app)
        for src in reversed(dec):
            print(f'copying {src} -> {app}')
            shutil.copytree(src, app, dirs_exist_ok=True)
        elf = (ROOT / 'dump/eboot' / ('app' if a.v100 else 'patch') / TID / 'eboot.bin.elf').read_bytes()
        (app / 'eboot.bin').write_bytes(make_fself(elf, compress=False))
    built = ROOT / 'build/eboot' / ('100' if a.v100 else '105') / 'eboot.bin'
    if built.is_file() and not a.original:
        shutil.copyfile(built, app / 'eboot.bin')
        print(f'patched eboot.bin ({built.parent.name})')
    elif a.original and not a.base:
        elf = (ROOT / 'dump/eboot' / ('app' if a.v100 else 'patch') / TID / 'eboot.bin.elf').read_bytes()
        (app / 'eboot.bin').write_bytes(make_fself(elf, compress=False))
        print('restored eboot.bin')
        lic = a.ux0 / 'license' / TID / f'{CONTENT_ID}.rif'
        lic.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / 'dump/app' / TID / 'sce_sys/package/work.bin', lic)
    patched = ROOT / 'build/rePatch' / TID
    for f in sorted(p for p in patched.rglob('*') if p.is_file()):
        rel = f.relative_to(patched)
        if a.v100 and rel.parts[:2] == ('Data', '_ForPatch'):
            continue
        if rel.name == 'eboot.bin':
            continue    # eboot variants are handled by --base for now
        src = next((d / rel for d in dec if (d / rel).is_file()), None) if a.original else f
        if src is None:
            continue
        shutil.copyfile(src, app / rel)
        print(f'{"restored" if a.original else "patched"} {rel}')


if __name__ == '__main__':
    main()
