"""English versions of movies with burned-in Japanese text.

Usage: build_movies.py [--out build/rePatch/PCSG00954] [--ffmpeg PATH] [--preview DIR]

MOVIE/LOGO_CAUTION.mp4 (boot notice 'ご注意', 960x544, 5 s; Japanese on the PS4 too): every frame is replaced
by the English notice, drawn in the original's style (red underlined heading, white body), scaled by the frame's
own brightness so the fade in/out stays. Audio is copied. Encoded with h264_nvenc like the originals need
(Main@3.1, moov first): the only H.264 encoder that works in the bundled ffmpeg here.

MOVIE/LOGO_KT.mp4 (Koei Tecmo logo with the katakana name) and MOVIE/ENDING.mp4 (Japanese credits) are replaced
by the PS4's LOGO_KT_TW.mp4 (Latin logo) and ENDING_NAEU.mp4 (English credits): same length and frame rate,
scaled from 1920x1080 to 960x544, with the Vita file's own stereo audio.
"""
import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

ROOT = Path(__file__).resolve().parent.parent
TID = 'PCSG00954'
FFMPEG = r'C:/Users/krism/AppData/Local/CapCut/Apps/7.1.8.2957/ffmpeg.exe'
ENCODE = ['-c:v', 'h264_nvenc', '-preset', 'p7', '-profile:v', 'main', '-level', '3.1', '-rc', 'vbr',
          '-b:v', '1000k', '-maxrate', '2500k', '-bufsize', '2500k', '-g', '30', '-bf', '2', '-pix_fmt', 'yuv420p',
          '-c:a', 'copy', '-movflags', '+faststart', '-brand', 'mp42', '-video_track_timescale', '30000']
W, H = 960, 544

CAUTION_TITLE = 'Caution'
CAUTION_BODY = [
    'Modifying this game software without the permission of the copyright holder,',
    'or distributing it over the Internet without permission, is prohibited by law.',
    '',
    'Knowingly downloading content that has been distributed illegally over the Internet',
    'is not copying for private use, and is also illegal.',
    '',
    'Thank you for your understanding and cooperation.',
]


def font(names, size):
    for n in names:
        p = Path(r'C:\Windows\Fonts') / n
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def caution_card():
    im = Image.new('RGB', (W, H), (0, 0, 0))
    dr = ImageDraw.Draw(im)
    ft = font(['arialbd.ttf', 'segoeuib.ttf'], 30)
    fb = font(['arial.ttf', 'segoeui.ttf'], 19)
    tw = dr.textlength(CAUTION_TITLE, font=ft)
    x0, y = (W - tw) / 2, 58
    dr.text((x0, y), CAUTION_TITLE, font=ft, fill=(230, 30, 30))
    dr.line((x0, y + 36, x0 + tw, y + 36), fill=(230, 30, 30), width=2)
    y = 128
    for line in CAUTION_BODY:
        if line:
            dr.text(((W - dr.textlength(line, font=fb)) / 2, y), line, font=fb, fill=(255, 255, 255))
        y += 32 if line else 22
    return im


def frames(ffmpeg, src):
    p = subprocess.Popen([ffmpeg, '-v', 'error', '-i', str(src), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield Image.frombytes('RGB', (W, H), b)
    p.wait()


def build_caution(ffmpeg, src, dst, preview=None):
    card = caution_card()
    lum = [ImageStat.Stat(f.convert('L')).mean[0] for f in frames(ffmpeg, src)]
    peak = max(lum) or 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen([ffmpeg, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                            '-r', '30000/1001', '-i', '-', '-i', str(src), '-map', '0:v', '-map', '1:a'] + ENCODE +
                           [str(dst)], stdin=subprocess.PIPE)
    for k, l in enumerate(lum):
        f = ImageChops.multiply(card, Image.new('RGB', (W, H), (round(255 * l / peak),) * 3))
        enc.stdin.write(f.tobytes())
        if preview and k == lum.index(peak):
            f.save(Path(preview) / 'LOGO_CAUTION.png')
    enc.stdin.close()
    if enc.wait():
        raise SystemExit('ffmpeg failed')


PORTS = {'LOGO_KT.mp4': ('LOGO_KT_TW.mp4', '1000k', '2500k'), 'ENDING.mp4': ('ENDING_NAEU.mp4', '1900k', '4000k')}


def port(ffmpeg, ps4, vita, dst, rate, peak):
    enc = ENCODE[:]
    enc[enc.index('-b:v') + 1], enc[enc.index('-maxrate') + 1], enc[enc.index('-bufsize') + 1] = rate, peak, peak
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, '-v', 'error', '-y', '-i', str(ps4), '-i', str(vita), '-map', '0:v', '-map', '1:a',
           '-vf', f'scale={W}:{H}:flags=lanczos,setsar=1', '-r', '30000/1001'] + enc + ['-shortest', str(dst)]
    if subprocess.run(cmd).returncode:
        raise SystemExit(f'ffmpeg failed: {dst.name}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=str(ROOT / 'build/rePatch' / TID))
    ap.add_argument('--ffmpeg', default=FFMPEG)
    ap.add_argument('--ps4', default=str(ROOT / 'dump/ps4'))
    ap.add_argument('--preview')
    a = ap.parse_args()
    src = ROOT / 'decrypted/app' / TID / 'MOVIE/LOGO_CAUTION.mp4'
    dst = Path(a.out) / 'MOVIE/LOGO_CAUTION.mp4'
    build_caution(a.ffmpeg, src, dst, a.preview)
    print(f'{dst} ({dst.stat().st_size} bytes)')
    for name, (ps4, rate, peak) in PORTS.items():
        dst = Path(a.out) / 'MOVIE' / name
        port(a.ffmpeg, Path(a.ps4) / 'MOVIE' / ps4, ROOT / 'decrypted/app' / TID / 'MOVIE' / name, dst, rate, peak)
        print(f'{dst} ({dst.stat().st_size} bytes)')


if __name__ == '__main__':
    main()
