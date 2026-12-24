#!/usr/bin/env python3
"""Build the four Dino Sync GIF cards from CC BY 3.0 source silhouettes.

Requirements: Pillow and rsvg-convert (brew install librsvg).
    python3 tools/build_art.py
"""
from __future__ import annotations

import math
import random
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
ICONS = ROOT / "art-src" / "icons"
OUT = ROOT / "app" / "art"
W, H = 192, 128          # design canvas, drawn at 2x
OUT_W, OUT_H = 64, 40    # shipped GIF; the badge shows it at scale 3
FRAMES = 12
FRAME_MS = 110
TAU = math.tau


@dataclass(frozen=True)
class Theme:
    source: str
    output: str
    top: tuple[int, int, int]
    bottom: tuple[int, int, int]
    accent: tuple[int, int, int]
    glow: tuple[int, int, int]
    size: int
    seed: int


THEMES = [
    Theme("dinosaur-rex.svg", "rex.gif", (18, 7, 38), (81, 20, 70),
          (255, 184, 76), (255, 77, 116), 119, 101),
    Theme("pterodactylus.svg", "ptero.gif", (2, 22, 40), (10, 73, 78),
          (120, 245, 246), (20, 183, 178), 121, 202),
    Theme("plesiosaurus.svg", "plesio.gif", (16, 11, 58), (69, 31, 95),
          (193, 161, 255), (99, 89, 251), 123, 303),
    Theme("dinosaur-egg.svg", "egg.gif", (28, 10, 9), (94, 34, 21),
          (255, 200, 91), (255, 83, 94), 100, 404),
]


def rgba(color: tuple[int, int, int], alpha: int = 255) -> tuple[int, int, int, int]:
    return (*color, alpha)


def gradient(top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGBA", (W, H))
    pixels = image.load()
    for y in range(H):
        t = y / (H - 1)
        color = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(W):
            pixels[x, y] = (*color, 255)
    return image


def overlay(image: Image.Image, draw_fn) -> Image.Image:
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer, "RGBA"))
    return Image.alpha_composite(image, layer)


def starfield(image: Image.Image, rng: random.Random, phase: float, count: int = 28) -> Image.Image:
    stars = [(rng.randrange(5, W - 5), rng.randrange(4, 86),
              rng.choice((1, 1, 1, 2)), rng.uniform(0, TAU)) for _ in range(count)]

    def draw(d: ImageDraw.ImageDraw) -> None:
        for x, y, radius, offset in stars:
            alpha = round(65 + 120 * (0.5 + 0.5 * math.sin(phase + offset)))
            d.ellipse((x - radius, y - radius, x + radius, y + radius),
                      fill=(255, 255, 255, alpha))
            if radius == 2 and alpha > 130:
                d.line((x - 4, y, x + 4, y), fill=(255, 255, 255, alpha // 2))
                d.line((x, y - 4, x, y + 4), fill=(255, 255, 255, alpha // 2))

    return overlay(image, draw)


def load_icon(theme: Theme) -> Image.Image:
    """Rasterise the white foreground silhouette over transparency."""
    raster = shutil.which("rsvg-convert")
    if not raster:
        raise SystemExit("rsvg-convert is required (brew install librsvg)")
    svg = (ICONS / theme.source).read_text()
    svg = svg.replace('<path d="M0 0h512v512H0z"/>', "")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "silhouette.svg"
        png = Path(tmp) / "silhouette.png"
        source.write_text(svg)
        subprocess.run([raster, "-w", "512", "-h", "512", "-o", str(png), str(source)],
                       check=True)
        icon = Image.open(png).convert("RGBA")
    icon.thumbnail((theme.size, theme.size), Image.Resampling.LANCZOS)
    mask = icon.getchannel("A")
    tinted = ImageOps.colorize(mask, black=theme.accent, white=(255, 255, 255))
    tinted.putalpha(mask)
    return tinted


def paste_glow(canvas: Image.Image, icon: Image.Image, xy: tuple[int, int],
               color: tuple[int, int, int], blur: int, strength: float) -> Image.Image:
    mask = Image.new("L", (W, H), 0)
    mask.paste(icon.getchannel("A"), xy)
    mask = mask.filter(ImageFilter.GaussianBlur(blur)).point(
        lambda v: round(v * strength))
    glow = Image.new("RGBA", (W, H), rgba(color, 0))
    glow.putalpha(mask)
    glow.alpha_composite(icon, dest=xy)
    return Image.alpha_composite(canvas, glow)


def place(canvas: Image.Image, icon: Image.Image, center: tuple[int, int],
          angle: float = 0.0, squash: float = 1.0, glow=None) -> Image.Image:
    part = icon.resize(
        (max(1, round(icon.width / squash)), max(1, round(icon.height * squash))),
        Image.Resampling.BICUBIC)
    if angle:
        part = part.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    x = round(center[0] - part.width / 2)
    y = round(center[1] - part.height / 2)
    if glow:
        return paste_glow(canvas, part, (x, y), glow[0], glow[1], glow[2])
    canvas.alpha_composite(part, dest=(x, y))
    return canvas


def frame_rex(theme: Theme, f: int, rng: random.Random, icon: Image.Image) -> Image.Image:
    phase = TAU * f / FRAMES
    canvas = gradient(theme.top, theme.bottom)

    def sky(d: ImageDraw.ImageDraw) -> None:
        d.ellipse((117, -24, 217, 76), fill=rgba((255, 90, 109), 34))
        d.ellipse((133, -8, 201, 60), fill=rgba((255, 147, 104), 60))
        d.ellipse((104, 91, 200, 187), fill=rgba((255, 198, 110), 15))

    canvas = overlay(canvas, sky)
    canvas = starfield(canvas, rng, phase, 22)

    def ridge(d: ImageDraw.ImageDraw) -> None:
        d.polygon([(0, H), (0, 111), (27, 98), (57, 112), (88, 101),
                   (122, 113), (154, 99), (192, 112), (192, H)],
                  fill=rgba((10, 4, 24), 255))
        d.polygon([(0, H), (0, 119), (38, 110), (75, 123), (112, 115),
                   (151, 122), (192, 116), (192, H)],
                  fill=rgba((6, 3, 17), 255))

    canvas = overlay(canvas, ridge)
    bob = 4 * math.sin(phase)
    tilt = 3.0 * math.sin(phase + 0.8)
    canvas = place(canvas, icon, (94, 67 + round(bob)), tilt,
                   glow=(theme.glow, 11, 0.85))

    def sparks(d: ImageDraw.ImageDraw) -> None:
        for j in range(7):
            sx = 35 + (j * 29 + f * 5) % 132
            sy = 100 - ((j * 19 + f * 7) % 47)
            alpha = 80 + (j * 37 + f * 21) % 130
            d.ellipse((sx, sy, sx + 2, sy + 2), fill=rgba(theme.accent, alpha))

    return overlay(canvas, sparks)


def frame_ptero(theme: Theme, f: int, rng: random.Random, icon: Image.Image) -> Image.Image:
    phase = TAU * f / FRAMES
    canvas = gradient(theme.top, theme.bottom)

    def sky(d: ImageDraw.ImageDraw) -> None:
        d.ellipse((11, 7, 87, 83), fill=rgba((112, 231, 214), 18))
        d.ellipse((19, 15, 79, 75), fill=rgba((190, 255, 234), 66))
        d.ellipse((31, 12, 64, 44), fill=rgba(theme.top, 255))

    canvas = overlay(canvas, sky)
    canvas = starfield(canvas, rng, phase, 20)

    def clouds(d: ImageDraw.ImageDraw) -> None:
        for j, (y, width, speed) in enumerate(((92, 74, 3), (108, 112, 4), (78, 50, 2))):
            x = (j * 49 + f * speed) % (W + width) - width
            d.rounded_rectangle((x, y, x + width, y + 7), radius=4,
                                fill=rgba((124, 228, 222), 24))

    canvas = overlay(canvas, clouds)
    flap = 1.0 + 0.11 * math.sin(phase)
    bob = 4 * math.sin(phase + 0.4)
    tilt = 4.0 * math.sin(phase - 0.5)
    canvas = place(canvas, icon, (103, 61 + round(bob)), tilt, flap,
                   glow=(theme.glow, 12, 0.9))

    def streaks(d: ImageDraw.ImageDraw) -> None:
        offset = (f * 10) % 80
        for j in range(4):
            x = 34 + ((j * 44 + offset) % 145)
            y = 23 + (j * 27) % 74
            d.line((x, y, x + 8, y), fill=rgba(theme.accent, 55 + j * 16), width=1)

    return overlay(canvas, streaks)


def wave(d: ImageDraw.ImageDraw, baseline: int, amplitude: float, phase: float,
         color: tuple[int, int, int, int]) -> None:
    points = [(0, H)]
    for x in range(0, W + 4, 4):
        y = baseline + amplitude * math.sin(x / 19 + phase)
        points.append((x, round(y)))
    points.append((W, H))
    d.polygon(points, fill=color)


def frame_plesio(theme: Theme, f: int, rng: random.Random, icon: Image.Image) -> Image.Image:
    phase = TAU * f / FRAMES
    canvas = gradient(theme.top, theme.bottom)

    def sky(d: ImageDraw.ImageDraw) -> None:
        d.ellipse((132, 12, 175, 55), fill=rgba((255, 221, 169), 42))
        d.ellipse((139, 8, 179, 48), fill=rgba((255, 235, 195), 115))
        d.ellipse((146, 4, 183, 41), fill=rgba(theme.top, 255))
        d.ellipse((85, 14, 128, 57), fill=rgba((131, 107, 240), 20))

    canvas = overlay(canvas, sky)
    canvas = starfield(canvas, rng, phase, 24)

    def distant(d: ImageDraw.ImageDraw) -> None:
        d.arc((34, 69, 218, 173), 197, 344, fill=rgba((171, 143, 255), 65), width=2)
        d.line((0, 96, W, 96), fill=rgba((157, 139, 237), 35), width=1)

    canvas = overlay(canvas, distant)
    bob = 4 * math.sin(phase)
    tilt = 2.0 * math.sin(phase + 0.5)
    canvas = place(canvas, icon, (100, 65 + round(bob)), tilt,
                   glow=(theme.glow, 11, 0.85))

    def water(d: ImageDraw.ImageDraw) -> None:
        wave(d, 104, 1.5, phase, rgba((88, 59, 151), 124))
        wave(d, 109, 2.2, phase + 1.9, rgba((37, 24, 91), 231))
        wave(d, 116, 2.6, phase + 3.4, rgba((19, 13, 56), 255))
        for j in range(7):
            x = 12 + j * 27
            y = 104 + (j % 3)
            d.line((x, y, x + 12, y), fill=rgba((205, 187, 255), 80), width=1)
        for j in range(5):
            bx = 42 + j * 29 + round(5 * math.sin(phase + j))
            by = 84 - ((f * (4 + j) + j * 17) % 47)
            d.ellipse((bx, by, bx + 3, by + 3), outline=rgba(theme.accent, 125), width=1)

    return overlay(canvas, water)


def frame_egg(theme: Theme, f: int, rng: random.Random, icon: Image.Image) -> Image.Image:
    phase = TAU * f / FRAMES
    canvas = gradient(theme.top, theme.bottom)

    def sky(d: ImageDraw.ImageDraw) -> None:
        for j in range(12):
            a = TAU * j / 12 + 0.13
            d.polygon([(96, 67),
                       (96 + 190 * math.cos(a - 0.11), 67 + 190 * math.sin(a - 0.11)),
                       (96 + 190 * math.cos(a + 0.11), 67 + 190 * math.sin(a + 0.11))],
                      fill=rgba((255, 151, 76), 18))
        d.ellipse((42, 13, 150, 121), fill=rgba((255, 164, 82), 30))
        d.ellipse((54, 25, 138, 109), fill=rgba((255, 205, 123), 46))

    canvas = overlay(canvas, sky)
    canvas = starfield(canvas, rng, phase, 18)
    wobble = [0, 4, 9, 12, 8, 3, 0, -4, -9, -12, -8, -3][f]
    bounce = round(-7 * abs(math.sin(phase)))
    canvas = place(canvas, icon, (96, 67 + bounce), wobble,
                   glow=(theme.glow, 12, 0.9))

    def burst(d: ImageDraw.ImageDraw) -> None:
        for j in range(6):
            angle = TAU * j / 6 + phase * 0.25
            distance = 44 + 7 * math.sin(phase + j)
            x = round(96 + distance * math.cos(angle))
            y = round(67 + distance * math.sin(angle))
            r = 2 if (j + f) % 3 else 3
            d.line((x - r, y, x + r, y), fill=rgba(theme.accent, 150), width=1)
            d.line((x, y - r, x, y + r), fill=rgba(theme.accent, 150), width=1)

    return overlay(canvas, burst)


FRAME_FUNCS = {
    "rex.gif": frame_rex,
    "ptero.gif": frame_ptero,
    "plesio.gif": frame_plesio,
    "egg.gif": frame_egg,
}


def rounded_frame(image: Image.Image, color: tuple[int, int, int]) -> Image.Image:
    draw = ImageDraw.Draw(image, "RGBA")
    w, h = image.size
    draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=6,
                           outline=rgba(color, 175), width=1)
    draw.rounded_rectangle((1, 1, w - 2, h - 2), radius=5,
                           outline=rgba((10, 8, 22), 180), width=1)
    return image


def palette_image(frames: list[Image.Image]) -> Image.Image:
    fw, fh = frames[0].size
    sheet = Image.new("RGB", (fw * min(len(frames), 4), fh * math.ceil(len(frames) / 4)))
    for i, frame in enumerate(frames):
        sheet.paste(frame.convert("RGB"), ((i % 4) * fw, (i // 4) * fh))
    return sheet.quantize(colors=128, method=Image.Quantize.MEDIANCUT)


def build(theme: Theme) -> Path:
    rng = random.Random(theme.seed)
    icon = load_icon(theme)
    frames = [FRAME_FUNCS[theme.output](theme, f, rng, icon).resize(
                  (OUT_W, OUT_H), Image.Resampling.LANCZOS)
              for f in range(FRAMES)]
    frames = [rounded_frame(frame, theme.accent) for frame in frames]
    palette = palette_image(frames)
    p_frames = [frame.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE)
                for frame in frames]
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / theme.output
    p_frames[0].save(path, save_all=True, append_images=p_frames[1:],
                     duration=FRAME_MS, loop=0, disposal=2, optimize=True)
    return path


def main() -> None:
    for theme in THEMES:
        path = build(theme)
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
