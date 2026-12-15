from PIL import Image, ImageDraw, ImageFilter
import math, os, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build')
os.makedirs(OUT, exist_ok=True)
S = 1024
canvas = Image.new('RGBA', (S, S), (0, 0, 0, 0))

def lerp(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

# rounded square mask
mask = Image.new('L', (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle((62, 62, 962, 962), radius=270, fill=255)

# deep spruce gradient
bg = Image.new('RGBA', (S, S), (0, 0, 0, 0))
bgpx = bg.load()
for y in range(S):
    for x in range(S):
        t = min(1.0, max(0.0, (x * 0.35 + y * 0.65 - 80) / 880))
        r, g, b = lerp((37, 78, 65), (13, 32, 27), t)
        bgpx[x, y] = (r, g, b, 255)
canvas.paste(bg, (0, 0), mask)

layer = Image.new('RGBA', (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(layer)
# sun halo
for r in range(360, 120, -4):
    t = 1 - (r - 120) / 240
    alpha = int(52 * t * t)
    d.ellipse((512 - r, 448 - r, 512 + r, 448 + r), fill=(255, 197, 113, alpha))
# sun gradient
sun_r = 252
for r in range(sun_r, 0, -3):
    t = r / sun_r
    if t > 0.55:
        c = lerp((245, 182, 82), (231, 123, 76), (t - 0.55) / 0.45)
    else:
        c = lerp((255, 232, 178), (245, 182, 82), t / 0.55)
    d.ellipse((512 - r, 448 - r, 512 + r, 448 + r), fill=c + (255,))
# soft sun highlight arc
d.arc((512 - 214, 448 - 214, 512 + 214, 448 + 214), 200, 280, fill=(255, 247, 226, 95), width=10)
# thin orbit ring
d.ellipse((512 - 304, 448 - 304, 512 + 304, 448 + 304), outline=(255, 240, 212, 46), width=5)

def wave(y_base, amp, phase, color, bottom=1100, step=8):
    pts = [(-10, bottom)]
    for x in range(-10, S + 20, step):
        y = y_base + amp * math.sin(x / S * math.pi * 2.15 + phase) + amp * 0.35 * math.sin(x / S * math.pi * 4.2 + phase * 1.7)
        pts.append((x, y))
    pts.append((S + 10, bottom))
    d.polygon(pts, fill=color)

wave(738, 34, 0.2, (250, 240, 221, 255))
wave(810, 30, 1.25, (232, 164, 72, 252))
wave(874, 26, 2.15, (24, 59, 49, 236))
wave(930, 20, 0.6, (12, 34, 28, 230))
# bright glint on wave crest
wave_pts = [(x, 738 + 34 * math.sin(x / S * math.pi * 2.15 + 0.2) + 34 * 0.35 * math.sin(x / S * math.pi * 4.2 + 0.34) - 12) for x in range(90, 940, 8)]
d.line(wave_pts, fill=(255, 252, 242, 110), width=6)

# composite layer through mask
canvas.paste(layer, (0, 0), Image.composite(layer.split()[3], Image.new('L', (S, S), 0), mask))
# inner rim highlight
rim = Image.new('RGBA', (S, S), (0, 0, 0, 0))
ImageDraw.Draw(rim).rounded_rectangle((78, 78, 946, 946), radius=256, outline=(255, 250, 236, 38), width=5)
canvas = Image.alpha_composite(canvas, rim)

png = canvas.resize((512, 512), Image.LANCZOS)
png.save(os.path.join(OUT, 'icon.png'))
ico = canvas.resize((256, 256), Image.LANCZOS)
ico.save(os.path.join(OUT, 'icon.ico'), format='ICO', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print('icons written', os.path.join(OUT, 'icon.png'), os.path.join(OUT, 'icon.ico'))
