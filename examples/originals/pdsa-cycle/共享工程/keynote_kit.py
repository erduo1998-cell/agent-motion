"""Shared authoring helpers used by the archived B16 shot."""
from __future__ import annotations
from math import cos, exp, pi, sin
import os
from pathlib import Path
import numpy as np
from PIL import Image, ImageFont

PROJECT = Path(__file__).resolve().parents[1]

EPISODE = PROJECT

HERO_SERIF_BOLD = Path(os.environ.get("MEMBER_SERIF_BOLD", "/System/Library/Fonts/Supplemental/Songti.ttc"))

HERO_SERIF_SEMIBOLD = Path(os.environ.get("MEMBER_SERIF_SEMIBOLD", "/System/Library/Fonts/Supplemental/Songti.ttc"))

HERO_SERIF_BLACK = Path(os.environ.get("MEMBER_SERIF_BLACK", "/System/Library/Fonts/Supplemental/Songti.ttc"))

SF_MONO = Path("/System/Library/Fonts/SFNSMono.ttf")

IBM_MONO = PROJECT / "字体/IBMPlexMono-Light.ttf"

W, H, FPS = 1440, 1080, 30

def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))

def lerp(a: float, b: float, s: float) -> float:
    return a + (b - a) * s

def ease_inout(x: float) -> float:
    t = clamp(x)
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))

def spring_out(x: float, overshoot: float = 1.04) -> float:
    t = clamp(x)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    c = (overshoot - 1.0) * 14.0
    return 1.0 - exp(-7.2 * t) * (cos(8.5 * t) - (c * 0.12) * sin(8.5 * t))

def cubic_bezier(x: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """Exact After-Effects Graph Editor cubic-bezier easing solver (Newton-Raphson)."""
    t = clamp(x)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    cx = 3.0 * x1
    bx = 3.0 * (x2 - x1) - cx
    ax = 1.0 - cx - bx
    cy = 3.0 * y1
    by = 3.0 * (y2 - y1) - cy
    ay = 1.0 - cy - by
    u = t
    for _ in range(6):
        xu = ((ax * u + bx) * u + cx) * u - t
        dxu = (3.0 * ax * u + 2.0 * bx) * u + cx
        if abs(dxu) < 1e-6:
            break
        u = clamp(u - xu / dxu, 0.0, 1.0)
    return ((ay * u + by) * u + cy) * u

def curve_whip(x: float) -> float:
    """Authentic Whip-Pan speed-ramp: quiet start -> explosive center -> silky lock-in."""
    return cubic_bezier(x, 0.86, 0.0, 0.14, 1.0)

def curve_snap(x: float) -> float:
    """Google Material Emphasized Decelerate: instant punch -> long ultra-soft cushion."""
    return cubic_bezier(x, 0.12, 1.0, 0.24, 1.0)

def whip_blur(x: float, peak: float = 12.0) -> float:
    """Velocity-proportional GPU blur spike peaking at the center of a whip-pan."""
    t = clamp(x)
    return peak * (sin(t * pi) ** 3)

def quad_bezier(p0, p1, p2, t: float):
    u = 1.0 - t
    return (
        u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
        u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1],
    )

def font_hero(size: int, weight: str = "bold") -> ImageFont.FreeTypeFont:
    """Refined editorial serif (Noto Serif SC) EXCLUSIVELY for big display/hero/chapter/finale headlines."""
    p = HERO_SERIF_BOLD
    if weight == "semibold":
        p = HERO_SERIF_SEMIBOLD
    elif weight == "black":
        p = HERO_SERIF_BLACK
    return ImageFont.truetype(str(p), size)

def font_mono(size: int, heavy: bool = False) -> ImageFont.FreeTypeFont:
    """Monospace font for English labels, metrics, paths, code (NEVER pass Chinese glyphs!)."""
    return ImageFont.truetype(str(SF_MONO if heavy else IBM_MONO), size)

def save_png(im: Image.Image, path: Path) -> Path:
    im.save(path, compress_level=2)
    return path

def make_glow_orb(work: Path, name: str, rgb: tuple[int, int, int], size: int = 920, max_alpha: int = 105) -> Path:
    yy, xx = np.mgrid[0:size, 0:size]
    nx = (xx - size / 2) / (size / 2)
    ny = (yy - size / 2) / (size / 2)
    r2 = nx * nx + ny * ny
    alpha = np.exp(-2.6 * r2) * np.clip(1.0 - r2, 0.0, 1.0) * max_alpha
    im = Image.new("RGBA", (size, size), (*rgb, 0))
    im.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    return save_png(im, work / f"orb-{name}.png")
