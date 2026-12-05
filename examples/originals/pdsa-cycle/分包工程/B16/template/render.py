#!/usr/bin/env python3
"""
V5.1 Disney-12-Audited Cinema Shot — B16 (f16861–f17162, 301f / 10.03s, STRICT ng_tail_lock=True)
《PDSA 戴明环字母近景弧线横扫展英文 → 蓄力外拉 + 统一顺时针螺旋成 360° 金色飞轮亮中文（严止 NG 前 f17162）》

Disney 12 Principles & Engineering Refinements (V5.1):
  - Solid Drawing (Zero PIL Alpha-Digging): All translucent glass bevels, recessed trays, beacon dots,
    specular arcs, and calibration hairlines composited via dedicated RGBA overlay layers (`blend_draw`).
  - Anticipation & Follow-Through: Separate title + golden filament staggered opener -> filament inward
    compression anticipation -> 4 jewel sparks along upward arcs -> landing ripple + elastic tile pop;
    pre-dive inhale pullback before locking P; outward centrifugal anticipation pull + counter-roll
    before clockwise spiral vortex lock-in.
  - Slow In / Slow Out & Arcs: Eliminated hard V-turn zoom kink at 2.20s (C1 zero-derivative apex);
    all horizontal tracking glides (P->D->S->A) travel along quadratic bezier arcs with mid-glide
    optical zoom breathing (1.45 -> 1.35 -> 1.43) and genuine Z-depth focus pull (active tile floats
    to depth=0.245, non-active recedes to 0.205, locked zero-parallax with English tray & glass sheen).
  - Exact Acoustic Beat Timing (verified against B16 voiceover RMS envelope):
      P-D-S-A gallery piano sheen sweep: 4.32 / 4.46 / 4.60 / 4.74s
      Plan / Do / Study / Act close-up pops: 5.52 / 6.24 / 6.84 / 7.44s
      计划 / 执行 / 研究 / 处置 flywheel crowns: 8.08 / 8.58 / 9.12 / 9.62s (fully settled by 9.88s!)
  - Exaggeration & Secondary Action: Diagonal glass sheen sweeps, 360° golden lock-in shockwave ring,
    medallion squash-and-stretch impulse, and subtle camera impact rebound on flywheel lock-in (8.32s).
"""
from __future__ import annotations

from math import cos, exp, pi, radians, sin
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "共享工程"))
import keynote_kit as k
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PKG_DIR = k.EPISODE / "分包工程/B16"
W, H, FPS = k.W, k.H, k.FPS
START_F, END_F = 16861, 17162


# =============================================================================
# 1. Exact Camera, Blend-Safe PIL & Geometry Utilities
# =============================================================================

def pan_for_world(wx: float, wy: float, depth: float = 0.22) -> tuple[float, float]:
    """Exact shader inverse: returns [pan_x, pan_y] placing world (wx, wy) at screen center (720, 540)."""
    parallax = 1.0 + 0.22 * depth
    return ((W / 2.0 - wx) / parallax, (H / 2.0 - wy) / parallax)


def blend_draw(base: Image.Image, draw_fn) -> Image.Image:
    """Alpha-safe PIL drawing: renders primitives on a transparent RGBA layer and alpha_composites onto base."""
    ov = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(ov))
    base.alpha_composite(ov)
    return base


def draw_text_centered_xy(d: ImageDraw.ImageDraw, cx: float, cy: float, text: str, font, fill):
    """Exact glyph-bbox vertical & horizontal centering (zero eyeballed offsets)."""
    l, t, r, b = font.getbbox(text)
    tw, th = r - l, b - t
    d.text((cx - tw / 2.0 - l, cy - th / 2.0 - t), text, font=font, fill=fill)


def cubic_pt(p0, p1, p2, p3, u: float) -> tuple[float, float]:
    uu = 1.0 - u
    return (
        uu**3 * p0[0] + 3 * uu**2 * u * p1[0] + 3 * uu * u**2 * p2[0] + u**3 * p3[0],
        uu**3 * p0[1] + 3 * uu**2 * u * p1[1] + 3 * uu * u**2 * p2[1] + u**3 * p3[1],
    )


def squash_pop(u: float, amp: float = 0.06) -> float:
    """Organic damped spring scale pop (0 -> slight overshoot -> subtle settle -> 0)."""
    u = k.clamp(u)
    if u <= 0.0 or u >= 1.0:
        return 0.0
    return amp * sin(u * pi * 1.45) * exp(-2.8 * u)


# =============================================================================
# 2. Exquisite 2× Retina PIL Studio Stage & Alpha-Safe Obsidian Glass Primitives
# =============================================================================

def make_v5_obsidian_stage(work: Path) -> Path:
    """Deep studio obsidian stage with delicate radial studio key falloff + precision architectural dot grid."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.50) / (W * 0.62)
    ny = (yy - H * 0.44) / (H * 0.65)
    rad = np.clip(1.0 - 0.42 * (nx * nx + ny * ny), 0.46, 1.0)
    r = np.clip(11.5 * rad + 2.5, 0, 255).astype(np.uint8)
    g = np.clip(14.0 * rad + 3.0, 0, 255).astype(np.uint8)
    b = np.clip(21.5 * rad + 4.5, 0, 255).astype(np.uint8)
    bg = Image.fromarray(np.stack([r, g, b], axis=-1), "RGB")
    d = ImageDraw.Draw(bg)
    for y in range(32, H, 36):
        for x in range(32, W, 36):
            dx = (x - W / 2.0) / (W * 0.52)
            dy = (y - H / 2.0) / (H * 0.52)
            v = max(0.0, 1.0 - 0.65 * (dx * dx + dy * dy))
            if v > 0.15:
                c = int(16 + 22 * v)
                d.point((x, y), fill=(c, c + 3, c + 9))
    return k.save_png(bg, work / "v5-stage.png")


def make_depth_motes(work: Path, key: str, rgb: tuple[int, int, int], seed: int):
    """Delicate out-of-focus studio bokeh dust motes for authentic 3D parallax volume."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(32):
        x = float(rng.uniform(40, W - 40))
        y = float(rng.uniform(40, H - 40))
        r = float(rng.uniform(2.0, 5.2))
        a = int(rng.uniform(26, 78))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(*rgb, a))
    im = im.filter(ImageFilter.GaussianBlur(2.2))
    return k.save_png(im, work / f"motes-{key}.png")


def build_glass_surface(
    w: int,
    h: int,
    radius: int,
    top_rgb: tuple[int, int, int] = (24, 30, 44),
    bot_rgb: tuple[int, int, int] = (11, 14, 22),
    accent_rgb: tuple[int, int, int] = (245, 158, 11),
    accent_strength: float = 0.16,
    border_rgba: tuple[int, int, int, int] = (255, 255, 255, 36),
    top_spec_alpha: int = 125,
    pad: int = 46,
    shadow_alpha: int = 180,
    shadow_blur: int = 26,
    shadow_dy: int = 15,
    accent_rim_alpha: int = 75,
    S: int = 2,
) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """2× Retina frosted obsidian glass card (100% alpha_composite borders — zero alpha-digging!)."""
    W2 = (w + pad * 2) * S
    H2 = (h + pad * 2) * S
    p = pad * S
    cw, ch, rad = w * S, h * S, radius * S

    canvas = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))

    # 1. Multi-pass studio drop shadow
    if shadow_alpha > 0:
        sh = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle(
            [p + 2 * S, p + shadow_dy * S, p + cw - 2 * S, p + ch + shadow_dy * S],
            radius=rad,
            fill=(0, 0, 0, shadow_alpha),
        )
        sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur * S // 2))
        canvas.alpha_composite(sh)

    # 2. Chromatic outer glass rim glow
    if accent_rim_alpha > 0:
        gl = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        ImageDraw.Draw(gl).rounded_rectangle(
            [p - 3 * S, p - 3 * S, p + cw + 3 * S, p + ch + 3 * S],
            radius=rad + 3 * S,
            outline=(*accent_rgb, accent_rim_alpha),
            width=5 * S,
        )
        gl = gl.filter(ImageFilter.GaussianBlur(12 * S))
        canvas.alpha_composite(gl)

    # 3. Card interior: vertical gradient + top-center radial chromatic sheen (solid alpha=248)
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    gy = yy / max(1.0, ch - 1.0)
    rx = (xx / max(1.0, cw - 1.0) - 0.5) * 1.55
    ry = (yy / max(1.0, ch - 1.0) - 0.08) * 1.35
    sheen = np.exp(-2.3 * (rx * rx + ry * ry)) * accent_strength

    arr = np.zeros((ch, cw, 4), dtype=np.uint8)
    for ci in range(3):
        base = top_rgb[ci] * (1.0 - gy) + bot_rgb[ci] * gy
        val = base + (accent_rgb[ci] - base) * sheen
        arr[:, :, ci] = np.clip(val, 0, 255).astype(np.uint8)
    arr[:, :, 3] = 248
    body = Image.fromarray(arr, "RGBA")

    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=rad, fill=255)
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    card.paste(body, (0, 0), mask)

    # 4. Alpha-safe outer & inner dual-rim glass bevel (composited on separate layer!)
    def _draw_bevels(cd: ImageDraw.ImageDraw):
        cd.rounded_rectangle([1, 1, cw - 2, ch - 2], radius=rad, outline=border_rgba, width=max(2, S))
        cd.rounded_rectangle(
            [1 + S, 1 + S, cw - 2 - S, ch - 2 - S],
            radius=max(2, rad - S),
            outline=(255, 255, 255, 22),
            width=max(1, S // 2),
        )
    blend_draw(card, _draw_bevels)

    # 5. Feathered cosine-windowed 1px specular white top highlight
    if top_spec_alpha > 0:
        x_start = int(rad * 0.80)
        x_end = cw - int(rad * 0.80)
        span = max(1, x_end - x_start)
        spec_line = Image.new("RGBA", (cw, 6), (0, 0, 0, 0))
        sp_px = spec_line.load()
        for xi in range(x_start, x_end):
            u = (xi - x_start) / span
            a = int(top_spec_alpha * (sin(u * pi) ** 1.30))
            sp_px[xi, 1] = (255, 255, 255, a)
            sp_px[xi, 2] = (255, 255, 255, int(a * 0.55))
        card.alpha_composite(spec_line, (0, 1))

    canvas.alpha_composite(card, (p, p))
    return canvas, (p, p, p + cw, p + ch)


# =============================================================================
# 3. ACT 1 ASSETS: Split Editorial Headline + Independent Golden Filament + 4 Jewel Sparks
# =============================================================================

def make_opener_title_only(work: Path):
    """2× Retina pure editorial Noto Serif SC Bold opener headline (decoupled from filament for Follow-Through!)."""
    S = 2
    bw, bh = 1220, 170
    im = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    cx, cy = bw * S / 2.0, bh * S / 2.0

    f_hero = k.font_hero(64 * S, "bold")
    sh = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    draw_text_centered_xy(ImageDraw.Draw(sh), cx, cy + 2 * S, "日常实测调优的核心方法", f_hero, (0, 0, 0, 195))
    sh = sh.filter(ImageFilter.GaussianBlur(9 * S))
    im.alpha_composite(sh, (0, 5 * S))

    gl_txt = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    draw_text_centered_xy(ImageDraw.Draw(gl_txt), cx, cy, "日常实测调优的核心方法", f_hero, (245, 158, 11, 72))
    gl_txt = gl_txt.filter(ImageFilter.GaussianBlur(12 * S))
    im.alpha_composite(gl_txt)

    blend_draw(im, lambda d: draw_text_centered_xy(d, cx, cy, "日常实测调优的核心方法", f_hero, (254, 250, 240, 255)))
    return k.save_png(im, work / "opener-title-only.png"), (bw, bh)


def make_opener_filament(work: Path):
    """Independent 2× Retina luminous golden hairline + center diamond jewel (staggers in, compresses for anticipation!)."""
    S = 2
    bw, bh = 460, 60
    im = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    cx, cy = bw * S / 2.0, bh * S / 2.0
    bar_w, bar_h = 360 * S, 5 * S
    bar_x0 = int(cx - bar_w / 2.0)
    bar_y0 = int(cy - bar_h / 2.0)

    gl = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle(
        [bar_x0 - 16 * S, bar_y0 - 4 * S, bar_x0 + bar_w + 16 * S, bar_y0 + bar_h + 4 * S],
        radius=5 * S,
        fill=(245, 158, 11, 145),
    )
    gl = gl.filter(ImageFilter.GaussianBlur(8 * S))
    im.alpha_composite(gl)

    bar_arr = np.zeros((bar_h, bar_w, 4), dtype=np.uint8)
    xs = np.linspace(0.0, 1.0, bar_w, dtype=np.float32)
    fade = np.clip(np.sin(xs * pi), 0.0, 1.0) ** 0.65
    bar_arr[:, :, 0] = 254
    bar_arr[:, :, 1] = 228
    bar_arr[:, :, 2] = 158
    bar_arr[:, :, 3] = np.clip(250 * fade, 0, 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(bar_arr, "RGBA"), (bar_x0, bar_y0))

    dm = 6.5 * S
    blend_draw(im, lambda d: d.polygon(
        [(cx, cy - dm), (cx + dm, cy), (cx, cy + dm), (cx - dm, cy)],
        fill=(255, 252, 238, 255),
    ))
    return k.save_png(im, work / "opener-filament.png"), (bw, bh)


def make_jewel_spark(work: Path, code: str, rgb: tuple[int, int, int]):
    """2× Retina volumetric radial light spark with crisp horizontal/vertical anamorphic lens glint."""
    S = 2
    sz = 180
    W2 = sz * S
    yy, xx = np.mgrid[0:W2, 0:W2].astype(np.float32)
    nx = (xx - W2 / 2.0) / (W2 / 2.0)
    ny = (yy - W2 / 2.0) / (W2 / 2.0)
    r2 = nx * nx + ny * ny

    core = np.exp(-36.0 * r2)
    halo = np.exp(-5.0 * r2) * np.clip(1.0 - r2, 0.0, 1.0)
    flare_h = np.exp(-3.6 * (nx * nx)) * np.exp(-180.0 * (ny * ny)) * 0.88
    flare_v = np.exp(-12.0 * (ny * ny)) * np.exp(-220.0 * (nx * nx)) * 0.48
    flare = np.clip(flare_h + flare_v, 0.0, 1.0)

    arr = np.zeros((W2, W2, 4), dtype=np.uint8)
    arr[:, :, 0] = np.clip(255 * core + rgb[0] * halo + 255 * flare, 0, 255).astype(np.uint8)
    arr[:, :, 1] = np.clip(252 * core + rgb[1] * halo + 248 * flare, 0, 255).astype(np.uint8)
    arr[:, :, 2] = np.clip(242 * core + rgb[2] * halo + 235 * flare, 0, 255).astype(np.uint8)
    arr[:, :, 3] = np.clip(255 * core + 220 * halo + 230 * flare, 0, 255).astype(np.uint8)
    return k.save_png(Image.fromarray(arr, "RGBA"), work / f"spark-{code}.png"), (sz, sz)


# =============================================================================
# 4. ACT 2 ASSETS: 4 Alpha-Safe 2× Retina Jewel Glass Tiles + Diagonal Glass Sheen + Trays
# =============================================================================

W_FW = (720.0, 526.0)   # Elevated 22px for generous bottom subtitle safe zone!
R_ORBIT = 216.0         # Logical px radius of the 360° Golden Orbital Flywheel

PDSA_SPECS = [
    {
        "code": "P", "idx": "01", "en": "Plan", "zh": "计划",
        "rgb": (245, 158, 11), "hi": (254, 240, 180), "top": (34, 27, 18),
        "gallery_x": 300.0,
        "anti_off": (-26.0, 12.0),
        "quad": (W_FW[0], W_FW[1] - R_ORBIT),
        "zh_pos": (W_FW[0], W_FW[1] - 368.0),   # y = 158
        "t_piano": 4.32, "t_en": 5.52, "t_zh": 8.08,
        "sp_start": 7.74, "sp_dur": 0.40,       # lands 8.14s right on "计划"
    },
    {
        "code": "D", "idx": "02", "en": "Do", "zh": "执行",
        "rgb": (59, 130, 246), "hi": (191, 219, 254), "top": (18, 26, 44),
        "gallery_x": 580.0,
        "anti_off": (-10.0, -28.0),
        "quad": (W_FW[0] + R_ORBIT, W_FW[1]),
        "zh_pos": (W_FW[0] + 398.0, W_FW[1]),   # x = 1118
        "t_piano": 4.46, "t_en": 6.24, "t_zh": 8.58,
        "sp_start": 7.76, "sp_dur": 0.43,       # lands 8.19s
    },
    {
        "code": "S", "idx": "03", "en": "Study", "zh": "研究",
        "rgb": (16, 185, 129), "hi": (167, 243, 208), "top": (16, 32, 30),
        "gallery_x": 860.0,
        "anti_off": (16.0, 26.0),
        "quad": (W_FW[0], W_FW[1] + R_ORBIT),
        "zh_pos": (W_FW[0], W_FW[1] + 368.0),   # y = 894 (bottom safe margin > 130px!)
        "t_piano": 4.60, "t_en": 6.84, "t_zh": 9.12,
        "sp_start": 7.78, "sp_dur": 0.46,       # lands 8.24s
    },
    {
        "code": "A", "idx": "04", "en": "Act", "zh": "处置",
        "rgb": (139, 92, 246), "hi": (221, 214, 254), "top": (28, 22, 46),
        "gallery_x": 1140.0,
        "anti_off": (28.0, 18.0),
        "quad": (W_FW[0] - R_ORBIT, W_FW[1]),
        "zh_pos": (W_FW[0] - 398.0, W_FW[1]),   # x = 322
        "t_piano": 4.74, "t_en": 7.44, "t_zh": 9.62,
        "sp_start": 7.80, "sp_dur": 0.49,       # lands 8.29s -> FULL FLYWHEEL LOCK-IN!
    },
]


def make_pdsa_crown(work: Path):
    """Subtle editorial Noto Serif SC Bold crown for Act 2 wide gallery: 戴明环 · PDSA."""
    S = 2
    bw, bh = 960, 132
    im = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    cx = bw * S / 2.0
    f = k.font_hero(48 * S, "bold")

    sh = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    draw_text_centered_xy(ImageDraw.Draw(sh), cx, 50 * S, "戴明环 · PDSA", f, (0, 0, 0, 185))
    sh = sh.filter(ImageFilter.GaussianBlur(7 * S))
    im.alpha_composite(sh, (0, 4 * S))

    blend_draw(im, lambda d: draw_text_centered_xy(d, cx, 48 * S, "戴明环 · PDSA", f, (252, 248, 238, 255)))

    bar_w, bar_h = 156 * S, 4 * S
    bx0, by0 = int(cx - bar_w / 2.0), 102 * S
    gl = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle(
        [bx0 - 8 * S, by0 - 3 * S, bx0 + bar_w + 8 * S, by0 + bar_h + 3 * S],
        radius=4 * S, fill=(245, 158, 11, 120),
    )
    gl = gl.filter(ImageFilter.GaussianBlur(6 * S))
    im.alpha_composite(gl)

    bar_arr = np.zeros((bar_h, bar_w, 4), dtype=np.uint8)
    xs = np.linspace(0.0, 1.0, bar_w, dtype=np.float32)
    fade = np.clip(np.sin(xs * pi), 0.0, 1.0) ** 0.55
    bar_arr[:, :, 0] = 253
    bar_arr[:, :, 1] = 216
    bar_arr[:, :, 2] = 128
    bar_arr[:, :, 3] = np.clip(235 * fade, 0, 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(bar_arr, "RGBA"), (bx0, by0))
    return k.save_png(im, work / "crown-pdsa.png"), (bw, bh)


def make_gallery_spine(work: Path):
    """Delicate horizontal architectural golden-slate filament behind the 4 glass tiles."""
    S = 2
    w, h = 1140, 80
    W2, H2 = w * S, h * S
    im = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    cy = H2 // 2

    xs = np.linspace(0.0, 1.0, W2, dtype=np.float32)
    fade = np.clip(np.sin(xs * pi), 0.0, 1.0) ** 0.65
    arr = np.zeros((4 * S, W2, 4), dtype=np.uint8)
    arr[:, :, 0] = 245
    arr[:, :, 1] = 198
    arr[:, :, 2] = 105
    arr[:, :, 3] = np.clip(92 * fade, 0, 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(arr, "RGBA"), (0, cy - 2 * S))

    def _notches(d: ImageDraw.ImageDraw):
        for mx in (290 * S, 570 * S, 850 * S):
            d.line([(mx, cy - 10 * S), (mx, cy + 10 * S)], fill=(254, 240, 180, 110), width=S)
            d.ellipse([mx - 3 * S, cy - 3 * S, mx + 3 * S, cy + 3 * S], fill=(254, 240, 180, 175))
    blend_draw(im, _notches)
    return k.save_png(im, work / "gallery-spine.png"), (w, h)


def make_jewel_glass_tile(work: Path, spec: dict, lit: bool = False):
    """
    2× Retina Sculptural Dark-Glass Jewel Tile (P / D / S / A) — 100% Alpha-Safe (Zero PIL Digging!):
      - Frosted obsidian-jewel gradient + feathered 1px white specular top rim + soft shadow
      - Top header: crisp SFNSMono index (01..04) + glowing jewel status dot (alpha-composited!)
      - Center: recessed solid dark ceramic circular medallion with calibration ring, inner jewel bloom,
        top-rim white specular crescent, and monumental heavy SFNSMono letter
      - Bottom: SOLID obsidian-dark recessed glass tray + subtle jewel tint overlay when lit (ZERO alpha holes!)
    """
    S = 2
    w, h, pad = 236, 312, 46
    rgb = spec["rgb"]
    hi = spec["hi"]

    im, (x0, y0, x1, y1) = build_glass_surface(
        w, h, radius=28,
        top_rgb=spec["top"],
        bot_rgb=(10, 13, 20),
        accent_rgb=rgb,
        accent_strength=0.30 if lit else 0.17,
        border_rgba=(*rgb, 236 if lit else 124),
        top_spec_alpha=165 if lit else 120,
        pad=pad,
        shadow_alpha=188,
        shadow_blur=26,
        accent_rim_alpha=132 if lit else 62,
        S=S,
    )
    cx = (x0 + x1) / 2.0

    # 1. Top micro header: 01..04 + glowing jewel beacon dot (alpha-safe!)
    dx, dy = x1 - 28 * S, y0 + 31 * S
    def _header(d: ImageDraw.ImageDraw):
        d.text((x0 + 24 * S, y0 + 22 * S), spec["idx"], font=k.font_mono(16 * S, True), fill=(*hi, 240 if lit else 165))
        d.ellipse([dx - 8 * S, dy - 8 * S, dx + 8 * S, dy + 8 * S], fill=(*rgb, 115 if lit else 62))
        d.ellipse([dx - 4 * S, dy - 4 * S, dx + 4 * S, dy + 4 * S], fill=(*hi, 255) if lit else (*rgb, 240))
    blend_draw(im, _header)

    # 2. Center Sculptural Circular Jewel Medallion
    my = y0 + 138 * S
    r_med = 68 * S
    r_outer = 78 * S

    mg = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(mg).ellipse([cx - r_outer, my - r_outer, cx + r_outer, my + r_outer], fill=(*rgb, 128 if lit else 64))
    mg = mg.filter(ImageFilter.GaussianBlur(18 * S))
    im.alpha_composite(mg)

    # Outer precision hairline calibration ring + 4 cardinal ticks (alpha-safe!)
    def _calib_ring(d: ImageDraw.ImageDraw):
        d.ellipse([cx - r_outer, my - r_outer, cx + r_outer, my + r_outer], outline=(*rgb, 138 if lit else 64), width=S)
        for deg in (0, 90, 180, 270):
            ang = radians(deg)
            d.line(
                [
                    (cx + (r_outer - 3 * S) * cos(ang), my + (r_outer - 3 * S) * sin(ang)),
                    (cx + (r_outer + 5 * S) * cos(ang), my + (r_outer + 5 * S) * sin(ang)),
                ],
                fill=(*hi, 205 if lit else 104),
                width=S,
            )
    blend_draw(im, _calib_ring)

    # Recessed SOLID dark ceramic medallion face (alpha=255 body, border alpha-composited!)
    blend_draw(im, lambda d: d.ellipse([cx - r_med, my - r_med, cx + r_med, my + r_med], fill=(9, 12, 19, 252)))
    blend_draw(im, lambda d: d.ellipse([cx - r_med, my - r_med, cx + r_med, my + r_med], outline=(*rgb, 224 if lit else 136), width=2 * S))
    blend_draw(im, lambda d: d.ellipse(
        [cx - r_med * 0.88, my - r_med * 0.88, cx + r_med * 0.88, my + r_med * 0.88],
        fill=(*rgb, 62 if lit else 32),
    ))
    blend_draw(im, lambda d: d.arc(
        [cx - r_med + 3 * S, my - r_med + 3 * S, cx + r_med - 3 * S, my + r_med - 3 * S],
        start=212, end=328, fill=(255, 255, 255, 205 if lit else 130), width=2 * S,
    ))

    # Monumental sculptural letter (P / D / S / A)
    f_let = k.font_mono(92 * S, True)
    lg = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw_text_centered_xy(ImageDraw.Draw(lg), cx, my - 2 * S, spec["code"], f_let, (*rgb, 178 if lit else 98))
    lg = lg.filter(ImageFilter.GaussianBlur(10 * S))
    im.alpha_composite(lg)
    blend_draw(im, lambda d: draw_text_centered_xy(d, cx, my - 2 * S, spec["code"], f_let, (255, 255, 255, 255)))

    # 3. Bottom Recessed Glass Tray — FIXED! Solid deep obsidian base FIRST, then alpha-blended chromatic wash!
    ty0, ty1 = y0 + 236 * S, y1 - 24 * S
    tx0, tx1 = x0 + 22 * S, x1 - 22 * S
    blend_draw(im, lambda d: d.rounded_rectangle([tx0, ty0, tx1, ty1], radius=16 * S, fill=(8, 11, 18, 248)))
    if lit:
        # Subtle jewel glass wash layered cleanly OVER the solid dark tray (never transparent hole!)
        blend_draw(im, lambda d: d.rounded_rectangle([tx0, ty0, tx1, ty1], radius=16 * S, fill=(*rgb, 48)))
    blend_draw(im, lambda d: d.rounded_rectangle(
        [tx0, ty0, tx1, ty1], radius=16 * S,
        outline=(*rgb, 224) if lit else (255, 255, 255, 34),
        width=2 * S if lit else S,
    ))
    blend_draw(im, lambda d: d.line(
        [(x0 + 44 * S, ty0 + 2 * S), (x1 - 44 * S, ty0 + 2 * S)],
        fill=(*hi, 128 if lit else 44), width=S,
    ))

    tag = f"tile-{spec['code']}-lit.png" if lit else f"tile-{spec['code']}-idle.png"
    return k.save_png(im, work / tag), (w + pad * 2, h + pad * 2)


def make_card_sheen_frames(work: Path, n_frames: int = 12):
    """2× Retina clipped 35° diagonal glass sheen sweep sequence for tactile Secondary Action on tiles."""
    S = 2
    w, h, pad = 236, 312, 46
    W2 = (w + pad * 2) * S
    H2 = (h + pad * 2) * S
    p = pad * S
    cw, ch, rad = w * S, h * S, 28 * S

    mask = Image.new("L", (W2, H2), 0)
    ImageDraw.Draw(mask).rounded_rectangle([p + 2, p + 2, p + cw - 2, p + ch - 2], radius=rad, fill=255)

    yy, xx = np.mgrid[0:H2, 0:W2].astype(np.float32)
    # Normalized diagonal coordinate across the card interior
    diag = ((xx - p) / cw) * 0.78 + ((yy - p) / ch) * 0.48  # spans roughly [0.0 .. 1.26]

    paths = []
    for idx in range(n_frames):
        u = idx / max(1, n_frames - 1)
        pos = k.lerp(-0.22, 1.48, u)
        band = np.exp(-((diag - pos) / 0.12) ** 2)
        env = sin(u * pi) ** 0.75
        alpha = np.clip(band * env * 128.0, 0, 255).astype(np.uint8)
        arr = np.zeros((H2, W2, 4), dtype=np.uint8)
        arr[:, :, 0] = 255
        arr[:, :, 1] = 252
        arr[:, :, 2] = 242
        arr[:, :, 3] = alpha
        ov = Image.fromarray(arr, "RGBA")
        out = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        out.paste(ov, (0, 0), mask)
        paths.append(k.save_png(out, work / f"sheen-{idx:02d}.png"))
    return paths, (w + pad * 2, h + pad * 2)


def make_english_tray_label(work: Path, spec: dict):
    """Independent 2× Retina crisp English name (Plan / Do / Study / Act) that unfolds smoothly into the tile tray."""
    S = 2
    w, h = 220, 72
    W2, H2 = w * S, h * S
    im = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    cx, cy = W2 / 2.0, H2 / 2.0

    f_en = k.font_mono(30 * S, True)
    gl = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    draw_text_centered_xy(ImageDraw.Draw(gl), cx, cy, spec["en"], f_en, (*spec["rgb"], 172))
    gl = gl.filter(ImageFilter.GaussianBlur(8 * S))
    im.alpha_composite(gl)

    blend_draw(im, lambda d: draw_text_centered_xy(d, cx, cy, spec["en"], f_en, (255, 255, 255, 255)))
    return k.save_png(im, work / f"en-{spec['code']}.png"), (w, h)


# =============================================================================
# 5. ACT 3 ASSETS: Luxury 2× Retina 360° Golden Orbital Flywheel + Shockwave + Medallions + Crowns
# =============================================================================

def make_flywheel_base(work: Path):
    """2× Retina Luxury 360° Golden Orbital Flywheel Platform — 100% Alpha-Safe."""
    S = 2
    sz = 740
    W2 = sz * S
    cx = cy = W2 // 2
    r_ring = int(R_ORBIT * S)

    im = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))

    # 1. Warm royal-gold ambient under-glow
    gl = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([cx - 270 * S, cy - 270 * S, cx + 270 * S, cy + 270 * S], fill=(245, 158, 11, 52))
    gl = gl.filter(ImageFilter.GaussianBlur(38 * S))
    im.alpha_composite(gl)

    # 2. Dark obsidian ceramic inner disc (radius 164*S) with subtle warm golden bloom
    yy, xx = np.mgrid[0:W2, 0:W2].astype(np.float32)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (166 * S)
    arr = np.zeros((W2, W2, 4), dtype=np.uint8)
    ins = dist <= 1.0
    bloom = np.exp(-2.6 * (dist * dist))
    arr[ins, 0] = np.clip(11 + 28 * bloom[ins], 0, 255).astype(np.uint8)
    arr[ins, 1] = np.clip(14 + 20 * bloom[ins], 0, 255).astype(np.uint8)
    arr[ins, 2] = np.clip(22 + 9 * bloom[ins], 0, 255).astype(np.uint8)
    arr[:, :, 3] = (np.clip((1.0 - dist) * (166 * S) * 0.55, 0.0, 1.0) * 246).astype(np.uint8)
    im.alpha_composite(Image.fromarray(arr, "RGBA"))

    # 3 & 4. Alpha-safe outer 72-tick compass bezel, track groove, and inner calibration hairlines
    def _rings(d: ImageDraw.ImageDraw):
        for i in range(72):
            ang = radians(i * 5.0)
            is_maj = (i % 6 == 0)
            r0 = (258 if is_maj else 265) * S
            r1 = 274 * S
            d.line(
                [(cx + r0 * cos(ang), cy + r0 * sin(ang)), (cx + r1 * cos(ang), cy + r1 * sin(ang))],
                fill=(253, 224, 138, 150 if is_maj else 62),
                width=(2 * S if is_maj else S),
            )
        d.ellipse([cx - 248 * S, cy - 248 * S, cx + 248 * S, cy + 248 * S], outline=(245, 158, 11, 40), width=S)
        d.ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], outline=(245, 158, 11, 96), width=10 * S)
        d.ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], outline=(254, 240, 180, 162), width=2 * S)
        d.ellipse([cx - 160 * S, cy - 160 * S, cx + 160 * S, cy + 160 * S], outline=(245, 158, 11, 56), width=S)
        d.ellipse([cx - 142 * S, cy - 142 * S, cx + 142 * S, cy + 142 * S], outline=(255, 255, 255, 28), width=S)
    blend_draw(im, _rings)

    # 5. Center Editorial Title: 戴明环 (Noto Serif SC Bold) + DEMING CYCLE (SFNSMono, elevated legibility)
    f_center = k.font_hero(60 * S, "bold")
    tg = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    draw_text_centered_xy(ImageDraw.Draw(tg), cx, cy - 16 * S, "戴明环", f_center, (245, 158, 11, 128))
    tg = tg.filter(ImageFilter.GaussianBlur(13 * S))
    im.alpha_composite(tg)

    def _center_txt(d: ImageDraw.ImageDraw):
        draw_text_centered_xy(d, cx, cy - 16 * S, "戴明环", f_center, (254, 248, 228, 255))
        draw_text_centered_xy(d, cx, cy + 44 * S, "DEMING CYCLE", k.font_mono(17 * S, True), (244, 212, 148, 248))
    blend_draw(im, _center_txt)

    return k.save_png(im, work / "flywheel-base.png"), (sz, sz)


def make_flywheel_draw_frame(work: Path, idx: int, prog: float):
    """2× Retina blazing molten-gold 360° quad-arc draw-on sequence (simultaneously igniting all 4 quadrants)."""
    S = 2
    sz = 740
    W2 = sz * S
    cx = cy = W2 // 2
    r_ring = int(R_ORBIT * S)

    im = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    if prog <= 0.01:
        return k.save_png(im, work / f"fw-draw-{idx:03d}.png")

    glow = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    core = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)

    sweep = 90.0 * k.clamp(prog)
    steps = max(8, int(sweep * 0.9))

    for start_deg in (-90.0, 0.0, 90.0, 180.0):
        pts = []
        for s_i in range(steps + 1):
            ang = radians(start_deg + sweep * (s_i / steps))
            pts.append((cx + r_ring * cos(ang), cy + r_ring * sin(ang)))
        gd.line(pts, fill=(245, 158, 11, 220), width=16 * S, joint="curve")
        cd.line(pts, fill=(254, 243, 199, 252), width=4 * S, joint="curve")
        tx, ty = pts[-1]
        gd.ellipse([tx - 16 * S, ty - 16 * S, tx + 16 * S, ty + 16 * S], fill=(254, 240, 138, 240))
        cd.ellipse([tx - 6 * S, ty - 6 * S, tx + 6 * S, ty + 6 * S], fill=(255, 255, 255, 255))

    glow = glow.filter(ImageFilter.GaussianBlur(10 * S))
    im.alpha_composite(glow)
    im.alpha_composite(core)
    return k.save_png(im, work / f"fw-draw-{idx:03d}.png")


def make_flywheel_orbit_arcs(work: Path):
    """2× Retina continuously rotating luminous golden energy arcs + clockwise comet chevrons."""
    S = 2
    sz = 740
    W2 = sz * S
    cx = cy = W2 // 2
    r_ring = int(R_ORBIT * S)

    glow = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    core = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)

    for base_deg in (-90.0, 0.0, 90.0, 180.0):
        pts = []
        for s_i in range(40):
            ang = radians(base_deg + 16.0 + s_i * 1.48)
            pts.append((cx + r_ring * cos(ang), cy + r_ring * sin(ang)))
        gd.line(pts, fill=(245, 158, 11, 205), width=12 * S, joint="curve")
        cd.line(pts, fill=(254, 243, 199, 248), width=7, joint="curve")
        tx, ty = pts[-1]
        gd.ellipse([tx - 12 * S, ty - 12 * S, tx + 12 * S, ty + 12 * S], fill=(254, 240, 138, 230))
        cd.ellipse([tx - 4.5 * S, ty - 4.5 * S, tx + 4.5 * S, ty + 4.5 * S], fill=(255, 255, 255, 255))

    glow = glow.filter(ImageFilter.GaussianBlur(9 * S))
    out = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(core)
    return k.save_png(out, work / "flywheel-orbit.png"), (sz, sz)


def make_flywheel_shockwave(work: Path):
    """2× Retina molten-gold full-ring shockwave halo expanding cleanly at 4-medallion lock-in!"""
    S = 2
    sz = 740
    W2 = sz * S
    cx = cy = W2 // 2
    r_ring = int(R_ORBIT * S)

    im = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    gl = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], outline=(253, 212, 102, 230), width=16 * S)
    gl = gl.filter(ImageFilter.GaussianBlur(14 * S))
    im.alpha_composite(gl)
    blend_draw(im, lambda d: d.ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], outline=(255, 250, 224, 248), width=4 * S))
    return k.save_png(im, work / "fw-shockwave.png"), (sz, sz)


def make_jewel_orbital_medallion(work: Path, spec: dict):
    """2× Retina Independent Jewel-Toned Circular Orbital Medallion (100% alpha-safe, crisp watch-dial legibility!)."""
    S = 2
    sz = 248
    W2 = sz * S
    c = W2 // 2
    r_orb = 60 * S
    rgb = spec["rgb"]
    hi = spec["hi"]

    im = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))

    # 1. Soft chromatic outer jewel halo
    gl = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    gd.ellipse([c - 92 * S, c - 92 * S, c + 92 * S, c + 92 * S], fill=(*rgb, 112))
    gd.ellipse([c - 70 * S, c - 70 * S, c + 70 * S, c + 70 * S], fill=(*hi, 142))
    gl = gl.filter(ImageFilter.GaussianBlur(18 * S))
    im.alpha_composite(gl)

    # 2. Outer fine orbital halo ring + solid opaque obsidian core + jewel inner wash + specular crescent
    blend_draw(im, lambda d: d.ellipse([c - 72 * S, c - 72 * S, c + 72 * S, c + 72 * S], outline=(*hi, 140), width=2 * S))
    blend_draw(im, lambda d: d.ellipse([c - r_orb, c - r_orb, c + r_orb, c + r_orb], fill=(11, 14, 22, 255)))
    blend_draw(im, lambda d: d.ellipse([c - r_orb * 0.88, c - r_orb * 0.88, c + r_orb * 0.88, c + r_orb * 0.88], fill=(*rgb, 76)))
    blend_draw(im, lambda d: d.ellipse([c - r_orb, c - r_orb, c + r_orb, c + r_orb], outline=(*rgb, 252), width=7))
    blend_draw(im, lambda d: d.arc(
        [c - r_orb + 4 * S, c - r_orb + 4 * S, c + r_orb - 4 * S, c + r_orb - 4 * S],
        start=210, end=330, fill=(255, 255, 255, 220), width=2 * S,
    ))

    def _labels(d: ImageDraw.ImageDraw):
        draw_text_centered_xy(d, c, c - 12 * S, spec["code"], k.font_mono(46 * S, True), (255, 255, 255, 255))
        draw_text_centered_xy(d, c, c + 26 * S, spec["en"], k.font_mono(17 * S, True), (*hi, 252))
    blend_draw(im, _labels)

    return k.save_png(im, work / f"medallion-{spec['code']}.png"), (sz, sz)


def make_pulse_ring(work: Path, spec: dict):
    """2× Retina crisp luminous expansion ripple ring firing on tile landing & Chinese quadrant unlock."""
    S = 2
    sz = 260
    W2 = sz * S
    c = W2 // 2
    r = 76 * S
    rgb = spec["rgb"]
    hi = spec["hi"]

    im = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    gl = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([c - r, c - r, c + r, c + r], outline=(*rgb, 220), width=10 * S)
    gl = gl.filter(ImageFilter.GaussianBlur(8 * S))
    im.alpha_composite(gl)
    blend_draw(im, lambda d: d.ellipse([c - r, c - r, c + r, c + r], outline=(*hi, 248), width=3 * S))
    return k.save_png(im, work / f"pulse-{spec['code']}.png"), (sz, sz)


def make_chinese_quadrant_crown(work: Path, spec: dict):
    """2× Retina monumental Noto Serif SC Bold Chinese quadrant crown (计划 / 执行 / 研究 / 处置) + feathered jewel hairline."""
    S = 2
    bw, bh = 240, 114
    im = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    cx = bw * S / 2.0
    rgb = spec["rgb"]
    hi = spec["hi"]

    f_zh = k.font_hero(50 * S, "bold")
    sh = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    draw_text_centered_xy(ImageDraw.Draw(sh), cx, 46 * S, spec["zh"], f_zh, (0, 0, 0, 195))
    sh = sh.filter(ImageFilter.GaussianBlur(7 * S))
    im.alpha_composite(sh, (0, 4 * S))

    gl_t = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    draw_text_centered_xy(ImageDraw.Draw(gl_t), cx, 44 * S, spec["zh"], f_zh, (*rgb, 102))
    gl_t = gl_t.filter(ImageFilter.GaussianBlur(9 * S))
    im.alpha_composite(gl_t)

    blend_draw(im, lambda d: draw_text_centered_xy(d, cx, 44 * S, spec["zh"], f_zh, (254, 253, 250, 255)))

    bar_w, bar_h = 84 * S, 4 * S
    bx0, by0 = int(cx - bar_w / 2.0), 88 * S
    gl = Image.new("RGBA", (bw * S, bh * S), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([bx0 - 6 * S, by0 - 2 * S, bx0 + bar_w + 6 * S, by0 + bar_h + 2 * S], radius=3 * S, fill=(*rgb, 150))
    gl = gl.filter(ImageFilter.GaussianBlur(5 * S))
    im.alpha_composite(gl)

    bar_arr = np.zeros((bar_h, bar_w, 4), dtype=np.uint8)
    xs = np.linspace(0.0, 1.0, bar_w, dtype=np.float32)
    fade = np.clip(np.sin(xs * pi), 0.0, 1.0) ** 0.55
    for ci in range(3):
        bar_arr[:, :, ci] = hi[ci]
    bar_arr[:, :, 3] = np.clip(245 * fade, 0, 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(bar_arr, "RGBA"), (bx0, by0))

    return k.save_png(im, work / f"zh-{spec['code']}.png"), (bw, bh)


# =============================================================================
# 6. Master V5.1 Disney-12 Cinema Canvas — B16
# =============================================================================

class B16GoogleCinemaCanvas:
    SUPPORTS_LIVE_HANDLES = True
    FONT_FILES = [str(k.IBM_MONO), str(k.SF_MONO)]

    def __init__(self, work: Path, total_f: int):
        self.total_f = total_f
        self.D_HERO = 0.22
        self.D_FOCUS = 0.245
        self.D_RECEDE = 0.205
        self.W_FW = W_FW

        # Studio stage + multi-point Google/Gemini lighting orbs + 3D parallax bokeh motes
        self.stage = make_v5_obsidian_stage(work)
        self.orb_gold = k.make_glow_orb(work, "gold", (245, 158, 11), 1120, 118)
        self.orb_blue = k.make_glow_orb(work, "blue", (59, 130, 246), 980, 108)
        self.orb_em = k.make_glow_orb(work, "em", (16, 185, 129), 980, 108)
        self.orb_violet = k.make_glow_orb(work, "violet", (139, 92, 246), 980, 108)
        self.orb_champ = k.make_glow_orb(work, "champ", (253, 218, 130), 860, 78)

        self.motes_far = make_depth_motes(work, "far", (254, 232, 180), seed=16)
        self.motes_near = make_depth_motes(work, "near", (185, 215, 255), seed=29)

        # Act 1 Assets (decoupled headline + golden filament + 4 jewel sparks)
        self.opener_title, self.opener_title_sz = make_opener_title_only(work)
        self.opener_fil, self.opener_fil_sz = make_opener_filament(work)
        self.sparks = [make_jewel_spark(work, sp["code"], sp["rgb"]) for sp in PDSA_SPECS]

        # Act 2 Assets
        self.crown_pdsa, self.crown_sz = make_pdsa_crown(work)
        self.spine, self.spine_sz = make_gallery_spine(work)
        self.tiles_idle = [make_jewel_glass_tile(work, sp, lit=False) for sp in PDSA_SPECS]
        self.tiles_lit = [make_jewel_glass_tile(work, sp, lit=True) for sp in PDSA_SPECS]
        self.sheen_frames, self.sheen_sz = make_card_sheen_frames(work, n_frames=12)
        self.en_labels = [make_english_tray_label(work, sp) for sp in PDSA_SPECS]

        # Act 3 Assets: 360° Golden Orbital Flywheel + 36 draw frames + Shockwave + Medallions + Pulse Rings + Crowns
        self.fw_base, self.fw_sz = make_flywheel_base(work)
        self.fw_orbit, _ = make_flywheel_orbit_arcs(work)
        self.fw_shock, _ = make_flywheel_shockwave(work)
        self.fw_draw_n = 36
        self.fw_draws = [
            make_flywheel_draw_frame(work, i, k.curve_snap(i / (self.fw_draw_n - 1)))
            for i in range(self.fw_draw_n)
        ]
        self.medallions = [make_jewel_orbital_medallion(work, sp) for sp in PDSA_SPECS]
        self.pulses = [make_pulse_ring(work, sp) for sp in PDSA_SPECS]
        self.zh_crowns = [make_chinese_quadrant_crown(work, sp) for sp in PDSA_SPECS]

    def _active_tile_weights(self, t: float) -> list[float]:
        """Smooth spotlight weights [0..1] synchronized to real voiceover Plan / Do / Study / Act peaks."""
        windows = [
            (5.16, 6.02),  # P · Plan  (voice 5.60s)
            (6.08, 6.64),  # D · Do    (voice 6.30s)
            (6.68, 7.24),  # S · Study (voice 6.90s)
            (7.28, 7.68),  # A · Act   (voice 7.50s)
        ]
        ws = []
        for (t0, t1) in windows:
            if t < t0:
                w = 0.0
            elif t < t0 + 0.22:
                w = k.ease_inout((t - t0) / 0.22)
            elif t <= t1:
                w = 1.0
            elif t < t1 + 0.22:
                w = 1.0 - k.ease_inout((t - t1) / 0.22)
            else:
                w = 0.0
            ws.append(w)
        return ws

    def camera(self, f: int, _):
        t = f / FPS
        D = self.D_HERO
        DF = self.D_FOCUS

        # ---- PRE-HANDLE (-2.00..0.00s): Obsidian stage gentle push-in & regal leveling into f=0 (C1 continuous) ----
        if t < 0.0:
            u = k.clamp((t + 2.0) / 2.0)
            s = k.ease_inout(u)
            px0, py0 = pan_for_world(720.0, 562.0, D)
            px1, py1 = pan_for_world(720.0, 540.0, D)
            return {
                "pan": [k.lerp(px0, px1, s), k.lerp(py0, py1, s)],
                "zoom": k.lerp(0.86, 0.94, s),
                "roll": 0.0,
                "tilt": [k.lerp(-0.014, 0.0, s), k.lerp(0.008, 0.0, s)],
                "focus": D, "dof": 1.8,
            }

        # ---- ACT 1A (0.00..1.58s): Regal slow push-in onto Noto Serif SC Bold opener ----
        if t < 1.58:
            px, py = pan_for_world(720.0, 540.0, D)
            s = k.ease_inout(t / 1.58)
            return {
                "pan": [px, py],
                "zoom": k.lerp(0.94, 1.09, s),
                "roll": 0.0,
                "tilt": [k.lerp(0.0, 0.010, s), k.lerp(0.0, -0.006, s)],
                "focus": D, "dof": 1.8,
            }

        # ---- ACT 1B (1.58..2.12s): Smooth C1-apex push dissolving headline into 4 jewel sparks ----
        if t < 2.12:
            px, py = pan_for_world(720.0, 540.0, D)
            s = k.ease_inout((t - 1.58) / 0.54)  # zero derivative at 2.12s -> eliminates V-turn kink!
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.09, 1.28, s),
                "roll": 0.0,
                "tilt": [k.lerp(0.010, 0.0, s), k.lerp(-0.006, 0.0, s)],
                "focus": D, "dof": 1.8,
            }

        # ---- ACT 2A-1 (2.12..2.82s): Smooth elastic pull-back unveiling the 4 jewel glass tiles ----
        if t < 2.82:
            px0, py0 = pan_for_world(720.0, 540.0, D)
            px1, py1 = pan_for_world(720.0, 518.0, D)
            s = k.cubic_bezier((t - 2.12) / 0.70, 0.24, 0.0, 0.20, 1.0)
            return {
                "pan": [k.lerp(px0, px1, s), k.lerp(py0, py1, s)],
                "zoom": k.lerp(1.28, 0.98, s),
                "roll": 0.0,
                "tilt": [k.lerp(0.0, -0.016, s), k.lerp(0.0, 0.009, s)],
                "focus": D, "dof": 2.0,
            }

        # ---- ACT 2A-2 (2.82..5.04s): Gallery breathing drift framing 4 PDSA tiles + crown + P-D-S-A sheen ----
        if t < 5.04:
            px0, py0 = pan_for_world(720.0, 518.0, D)
            px1, py1 = pan_for_world(720.0, 532.0, D)
            s = k.ease_inout((t - 2.82) / 2.22)
            return {
                "pan": [k.lerp(px0, px1, s), k.lerp(py0, py1, s)],
                "zoom": k.lerp(0.98, 1.045, s),
                "roll": 0.0,
                "tilt": [k.lerp(-0.016, 0.014, s), k.lerp(0.009, -0.007, s)],
                "focus": D, "dof": 2.0,
            }

        # ---- ACT 2B-0 (5.04..5.18s): Subtle Anticipation inhale pullback before diving onto P ----
        if t < 5.18:
            s = k.ease_inout((t - 5.04) / 0.14)
            wx = k.lerp(720.0, 748.0, s)
            wy = k.lerp(532.0, 522.0, s)
            px, py = pan_for_world(wx, wy, D)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.045, 1.015, s),
                "roll": k.lerp(0.0, 0.008, s),
                "tilt": [k.lerp(0.014, 0.018, s), k.lerp(-0.007, -0.009, s)],
                "focus": D, "dof": 2.1,
            }

        # ---- ACT 2B-1 (5.18..5.54s): Quadratic Bezier Arc dive onto P (wx=300) + Z-depth focus pull ----
        if t < 5.54:
            s = k.curve_whip((t - 5.18) / 0.36)
            wx, wy = k.quad_bezier((748.0, 522.0), (510.0, 588.0), (300.0, 540.0), s)
            cur_d = k.lerp(D, DF, s)
            px, py = pan_for_world(wx, wy, cur_d)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.015, 1.43, s),
                "roll": k.lerp(0.008, 0.0, s) - 0.016 * sin(s * pi),
                "tilt": [k.lerp(0.018, -0.032, s), k.lerp(-0.009, 0.010, s)],
                "focus": cur_d, "dof": 2.8,
            }

        # ---- ACT 2B-2 (5.54..6.00s): Savor P · Plan (voice 5.60s) ----
        if t < 6.00:
            s = k.ease_inout((t - 5.54) / 0.46)
            wx = k.lerp(300.0, 312.0, s)
            px, py = pan_for_world(wx, 540.0, DF)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.43, 1.455, s),
                "roll": 0.0,
                "tilt": [k.lerp(-0.032, -0.024, s), k.lerp(0.010, 0.008, s)],
                "focus": DF, "dof": 2.8,
            }

        # ---- ACT 2B-3 (6.00..6.28s): Arc Glide P -> D with mid-glide optical zoom breath ----
        if t < 6.28:
            s = k.curve_whip((t - 6.00) / 0.28)
            wx, wy = k.quad_bezier((312.0, 540.0), (446.0, 514.0), (580.0, 540.0), s)
            px, py = pan_for_world(wx, wy, DF)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.455, 1.43, s) - 0.085 * sin(s * pi),
                "roll": 0.015 * sin(s * pi),
                "tilt": [k.lerp(-0.024, -0.010, s), k.lerp(0.008, 0.005, s)],
                "focus": DF, "dof": 2.8,
            }

        # ---- ACT 2B-4 (6.28..6.62s): Savor D · Do (voice 6.30s) ----
        if t < 6.62:
            s = k.ease_inout((t - 6.28) / 0.34)
            wx = k.lerp(580.0, 592.0, s)
            px, py = pan_for_world(wx, 540.0, DF)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.43, 1.455, s),
                "roll": 0.0,
                "tilt": [k.lerp(-0.010, -0.003, s), k.lerp(0.005, 0.003, s)],
                "focus": DF, "dof": 2.8,
            }

        # ---- ACT 2B-5 (6.62..6.88s): Arc Glide D -> S with mid-glide optical zoom breath ----
        if t < 6.88:
            s = k.curve_whip((t - 6.62) / 0.26)
            wx, wy = k.quad_bezier((592.0, 540.0), (726.0, 514.0), (860.0, 540.0), s)
            px, py = pan_for_world(wx, wy, DF)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.455, 1.43, s) - 0.085 * sin(s * pi),
                "roll": 0.015 * sin(s * pi),
                "tilt": [k.lerp(-0.003, 0.011, s), k.lerp(0.003, -0.004, s)],
                "focus": DF, "dof": 2.8,
            }

        # ---- ACT 2B-6 (6.88..7.22s): Savor S · Study (voice 6.90s) ----
        if t < 7.22:
            s = k.ease_inout((t - 6.88) / 0.34)
            wx = k.lerp(860.0, 872.0, s)
            px, py = pan_for_world(wx, 540.0, DF)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.43, 1.455, s),
                "roll": 0.0,
                "tilt": [k.lerp(0.011, 0.019, s), k.lerp(-0.004, -0.006, s)],
                "focus": DF, "dof": 2.8,
            }

        # ---- ACT 2B-7 (7.22..7.48s): Arc Glide S -> A with mid-glide optical zoom breath ----
        if t < 7.48:
            s = k.curve_whip((t - 7.22) / 0.26)
            wx, wy = k.quad_bezier((872.0, 540.0), (1006.0, 514.0), (1140.0, 540.0), s)
            px, py = pan_for_world(wx, wy, DF)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.455, 1.43, s) - 0.085 * sin(s * pi),
                "roll": 0.015 * sin(s * pi),
                "tilt": [k.lerp(0.019, 0.032, s), k.lerp(-0.006, -0.010, s)],
                "focus": DF, "dof": 2.8,
            }

        # ---- ACT 2B-8 (7.48..7.64s): Savor A · Act (voice 7.50s) ----
        if t < 7.64:
            s = k.ease_inout((t - 7.48) / 0.16)
            wx = k.lerp(1140.0, 1150.0, s)
            px, py = pan_for_world(wx, 540.0, DF)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.43, 1.45, s),
                "roll": 0.0,
                "tilt": [k.lerp(0.032, 0.036, s), k.lerp(-0.010, -0.011, s)],
                "focus": DF, "dof": 2.8,
            }

        # ---- ACT 3A-0 (7.64..7.76s): Centrifugal Anticipation inhale + counter-clockwise torque ----
        if t < 7.76:
            s = k.ease_inout((t - 7.64) / 0.12)
            wx = k.lerp(1150.0, 1172.0, s)
            px, py = pan_for_world(wx, 540.0, DF)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.45, 1.48, s),
                "roll": k.lerp(0.0, -0.016, s),
                "tilt": [k.lerp(0.036, 0.042, s), k.lerp(-0.011, -0.013, s)],
                "focus": DF, "dof": 2.7,
            }

        # ---- ACT 3A-1 (7.76..8.34s): Responsive Wide Arc Pull-Back + Clockwise Centrifugal Vortex Torque -> Flywheel! ----
        if t < 8.34:
            # Responsive front-loaded ease keeps ALL 4 spiraling medallions cleanly framed inside the wide shot!
            s = k.cubic_bezier((t - 7.76) / 0.58, 0.24, 0.0, 0.16, 1.0)
            wx, wy = k.quad_bezier((1172.0, 540.0), (920.0, 465.0), self.W_FW, s)
            cur_d = k.lerp(DF, D, s)
            px, py = pan_for_world(wx, wy, cur_d)
            return {
                "pan": [px, py],
                "zoom": k.lerp(1.48, 0.945, s),
                "roll": k.lerp(-0.016, 0.0, s) + 0.044 * sin(s * pi),
                "tilt": [k.lerp(0.042, 0.0, s), k.lerp(-0.013, 0.0, s)],
                "focus": cur_d, "dof": 2.1,
            }

        # ---- ACT 3B (8.34..10.03s): Flywheel Lock-In Impact Rebound + Majestic Breathing Settle (f17162!) ----
        if t <= 10.03:
            px1, py1 = pan_for_world(self.W_FW[0], self.W_FW[1], D)
            s = k.ease_inout((t - 8.34) / 1.69)
            # Subtle elastic camera rebound as 4th medallion locks into the 360° golden track at 8.29s!
            imp_u = k.clamp((t - 8.29) / 0.44)
            imp_pulse = 0.020 * sin(imp_u * pi) * exp(-2.6 * imp_u)
            return {
                "pan": [px1, py1],
                "zoom": k.lerp(0.945, 0.995, s) + imp_pulse,
                "roll": 0.0,
                "tilt": [0.0, 0.0],
                "focus": D, "dof": 1.8,
            }

        # ---- POST-HANDLE (10.03..12.00s): Gentle breathing pull-back framing rotating PDSA flywheel (C1 continuous) ----
        px1, py1 = pan_for_world(self.W_FW[0], self.W_FW[1], D)
        u_post = k.clamp((t - 10.03) / 1.97)
        sp = k.ease_inout(u_post)
        return {
            "pan": [px1, py1],
            "zoom": k.lerp(0.995, 0.942, sp),
            "roll": 0.0,
            "tilt": [0.012 * sin(u_post * pi * 0.85), -0.008 * sin(u_post * pi * 0.75)],
            "focus": D, "dof": 1.8,
        }

    def scene(self, f: int, _):
        t = f / FPS
        D = self.D_HERO
        layers = []

        # =====================================================================
        # 0. Studio Obsidian Stage + Dynamic Multi-Point Chromatic Studio Orbs
        # =====================================================================
        layers.append({"id": "stage", "media": str(self.stage), "box": [0, 0, W, H], "space": "screen", "fit": "stretch", "opacity": 1.0})

        spot_w = self._active_tile_weights(t)
        fw_p = k.curve_snap((t - 7.82) / 0.65) if t >= 7.82 else 0.0
        gal_p = k.curve_snap((t - 2.08) / 0.68) if t >= 2.08 else 0.0
        track_p = k.curve_snap((t - 5.14) / 0.34) * (1.0 - fw_p) if t >= 5.14 else 0.0

        # Lock-in golden flash boost right as 4 medallions snap into the 360° golden ring (8.32s)
        lock_u = k.clamp((t - 8.28) / 0.48) if t >= 8.28 else 0.0
        lock_flash = sin(lock_u * pi) * exp(-2.2 * lock_u) if t >= 8.28 else 0.0

        # Live handle modulators (identically 0.0 across main range f in [0..300], t in [0.00..10.00]!)
        t_post = max(0.0, t - 10.03)
        env_post = k.ease_inout(k.clamp(t_post / 0.35)) if t_post > 0.0 else 0.0
        post_breath = [
            env_post * (0.5 + 0.5 * sin(t_post * 3.14 - idx_b * pi * 0.5)) if env_post > 0.0 else 0.0
            for idx_b in range(4)
        ]

        if t < 0.0:
            u_pre = k.clamp((t + 2.0) / 2.0)
            s_pre = k.ease_inout(u_pre)
            gold_op = k.lerp(0.14, 0.78, s_pre)
            g_sz = 1120.0 * k.lerp(0.70, 1.00, s_pre)
            g_cx = 720.0 + 30.0 * sin(t * 0.55)
            g_cy = 580.0 + 20.0 * cos(t * 0.45)
            layers.append({
                "id": "orb-gold", "media": str(self.orb_gold),
                "box": [g_cx - g_sz / 2.0, g_cy - g_sz / 2.0, g_sz, g_sz],
                "space": "screen", "blend": "screen", "opacity": k.clamp(gold_op, 0.0, 1.0),
            })
            # Delicate champagne core prelude shimmer gathering behind opener center (fades to 0 at t=0.0)
            ch_pre = 0.24 * sin(u_pre * pi)
            if ch_pre > 0.005:
                c_sz = 860.0 * k.lerp(0.75, 1.08, s_pre)
                layers.append({
                    "id": "orb-champ-pre", "media": str(self.orb_champ),
                    "box": [720.0 - c_sz / 2.0, 514.0 - c_sz / 2.0, c_sz, c_sz],
                    "space": "screen", "blend": "screen", "opacity": ch_pre,
                })
            motes_far_op = k.lerp(0.12, 0.36, s_pre)
            motes_near_op = k.lerp(0.08, 0.24, s_pre)
        else:
            gold_op = 0.78 * (1.0 - 0.55 * track_p) + 0.65 * spot_w[0] + 0.26 * fw_p + 0.22 * lock_flash + 0.14 * post_breath[0]
            layers.append({
                "id": "orb-gold", "media": str(self.orb_gold),
                "box": [160 + 30 * sin(t * 0.55), 20 + 20 * cos(t * 0.45), 1120, 1120],
                "space": "screen", "blend": "screen", "opacity": k.clamp(gold_op, 0.0, 1.0),
            })
            motes_far_op = 0.36
            motes_near_op = 0.24

        blue_op = 0.22 * gal_p * (1.0 - track_p) + 0.76 * spot_w[1] + 0.34 * fw_p + 0.14 * post_breath[1]
        em_op = 0.18 * gal_p * (1.0 - track_p) + 0.76 * spot_w[2] + 0.28 * fw_p + 0.14 * post_breath[2]
        vi_op = 0.22 * gal_p * (1.0 - track_p) + 0.78 * spot_w[3] + 0.34 * fw_p + 0.14 * post_breath[3]

        layers.append({
            "id": "orb-blue", "media": str(self.orb_blue),
            "box": [420, -140, 980, 980],
            "space": "screen", "blend": "screen", "opacity": k.clamp(blue_op, 0.0, 1.0),
        })
        layers.append({
            "id": "orb-em", "media": str(self.orb_em),
            "box": [240, 240, 980, 980],
            "space": "screen", "blend": "screen", "opacity": k.clamp(em_op, 0.0, 1.0),
        })
        layers.append({
            "id": "orb-violet", "media": str(self.orb_violet),
            "box": [-220, -60, 980, 980],
            "space": "screen", "blend": "screen", "opacity": k.clamp(vi_op, 0.0, 1.0),
        })
        if fw_p > 0.01:
            layers.append({
                "id": "orb-champ", "media": str(self.orb_champ),
                "box": [self.W_FW[0] - 430.0, self.W_FW[1] - 430.0, 860, 860],
                "space": "screen", "blend": "screen", "opacity": k.clamp(0.56 * fw_p + 0.35 * lock_flash + 0.08 * env_post * sin(t_post * pi), 0.0, 1.0),
            })

        # 3D parallax studio bokeh motes
        layers.append({
            "id": "motes-far", "media": str(self.motes_far),
            "box": [0, 0, W, H], "position": [sin(t * 0.35) * 20, cos(t * 0.28) * 14],
            "depth": 0.06, "blend": "screen", "opacity": motes_far_op,
        })
        layers.append({
            "id": "motes-near", "media": str(self.motes_near),
            "box": [0, 0, W, H], "position": [cos(t * 0.30) * 18, sin(t * 0.24) * 12],
            "depth": 0.38, "blend": "screen", "opacity": motes_near_op,
        })

        # =====================================================================
        # ACT 1 (0.00..2.12s): Staggered Headline + Anticipating Filament -> 4 Jewel Sparks
        # =====================================================================
        # 1A: Editorial Headline (clears cleanly by 2.00s so sparks NEVER collide with crisp text!)
        if 0.0 <= t < 2.04:
            op_in = k.curve_snap(t / 0.46)
            op_diss = k.ease_inout((t - 1.58) / 0.42) if t >= 1.58 else 0.0
            ow, oh = self.opener_title_sz
            sc_o = k.lerp(0.95, 1.00, op_in) * (1.0 + 0.14 * op_diss)
            w_o, h_o = ow * sc_o, oh * sc_o
            layers.append({
                "id": "opener-title", "media": str(self.opener_title),
                "box": [720.0 - w_o / 2.0, 514.0 - h_o / 2.0 + 18.0 * (1.0 - op_in), w_o, h_o],
                "depth": D,
                "blur": 9.0 * op_diss,
                "opacity": op_in * (1.0 - op_diss),
            })

        # 1B: Independent Golden Filament (staggers +3f in; compresses inward at 1.56..1.72s for Anticipation!)
        if 0.08 <= t < 1.84:
            f_in = k.curve_snap((t - 0.08) / 0.44)
            # Inward compression anticipation right before fracturing into 4 sparks!
            f_comp = k.ease_inout((t - 1.54) / 0.18) if t >= 1.54 else 0.0
            f_out = k.ease_inout((t - 1.68) / 0.14) if t >= 1.68 else 0.0
            fw_f, fh_f = self.opener_fil_sz
            sc_x = k.lerp(0.28, 1.00, f_in) * k.lerp(1.00, 0.42, f_comp)
            sc_y = k.lerp(0.75, 1.00, f_in) * (1.0 + 0.55 * f_comp)
            w_f, h_f = fw_f * sc_x, fh_f * sc_y
            layers.append({
                "id": "opener-filament", "media": str(self.opener_fil),
                "box": [720.0 - w_f / 2.0, 594.0 - h_f / 2.0, w_f, h_f],
                "depth": D,
                "brightness": 1.0 + 0.55 * f_comp,
                "opacity": f_in * (1.0 - f_out),
            })

        # 1C: 4 Luminous Jewel Fracture Sparks bursting along graceful upward arcs into the 4 tile slots (1.68..2.46s)
        if 1.68 <= t <= 2.48:
            origin_xs = [645.0, 695.0, 745.0, 795.0]
            for i, (spec, (sp_img, (sw, sh)), ox) in enumerate(zip(PDSA_SPECS, self.sparks, origin_xs)):
                t_sp0 = 1.68 + i * 0.035
                t_sp_dur = 0.42 + i * 0.025
                if t < t_sp0 or t > t_sp0 + t_sp_dur + 0.18:
                    continue
                u = k.clamp((t - t_sp0) / t_sp_dur)
                sp_prog = k.curve_whip(u)
                fade_in = k.curve_snap((t - t_sp0) / 0.10)
                fade_out = 1.0 - k.ease_inout((t - (t_sp0 + t_sp_dur - 0.06)) / 0.22) if t >= (t_sp0 + t_sp_dur - 0.06) else 1.0
                tx = spec["gallery_x"]
                # Graceful quadratic bezier arc from compressed golden filament (y=594) to tile center (y=540)
                mid_x = (ox + tx) * 0.5
                mid_y = 472.0 - 16.0 * (i % 2)
                sx, sy = k.quad_bezier((ox, 594.0), (mid_x, mid_y), (tx, 540.0), sp_prog)
                sc_sp = k.lerp(0.45, 1.36, sin(u * pi))
                w_sp, h_sp = sw * sc_sp, sh * sc_sp
                layers.append({
                    "id": f"spark-{i}", "media": str(sp_img),
                    "box": [sx - w_sp / 2.0, sy - h_sp / 2.0, w_sp, h_sp],
                    "depth": D, "blend": "screen", "opacity": 0.96 * fade_in * fade_out,
                })

        # =====================================================================
        # ACT 2 GALLERY ELEMENTS (2.06..7.82s): Spine + Earlier Editorial Crown
        # =====================================================================
        if 2.10 <= t <= 7.82:
            sp_in = k.curve_snap((t - 2.10) / 0.65)
            sp_out = 1.0 - k.ease_inout((t - 7.56) / 0.24) if t >= 7.56 else 1.0
            sw, sh = self.spine_sz
            layers.append({
                "id": "gallery-spine", "media": str(self.spine),
                "box": [720.0 - sw / 2.0, 540.0 - sh / 2.0, sw, sh],
                "depth": D, "opacity": 0.85 * sp_in * sp_out,
            })

        # Editorial Crown "戴明环 · PDSA" enters earlier at 2.58s (synced to "我自己采用的核心方法是戴明环的 PDSA")
        if 2.58 <= t <= 5.42:
            cr_in = k.curve_snap((t - 2.58) / 0.58)
            cr_out = 1.0 - k.ease_inout((t - 5.04) / 0.34) if t >= 5.04 else 1.0
            cw, ch = self.crown_sz
            # Subtle brightness lift right as voiceover says "戴明环的" (3.70..4.20s)
            cr_lift = 0.16 * sin(k.clamp((t - 3.68) / 0.52) * pi) if 3.68 <= t <= 4.20 else 0.0
            layers.append({
                "id": "crown-pdsa", "media": str(self.crown_pdsa),
                "box": [720.0 - cw / 2.0, 214.0 - ch / 2.0 + 20.0 * (1.0 - cr_in), cw, ch],
                "depth": D, "brightness": 1.0 + cr_lift, "blur": 4.5 * (1.0 - cr_out), "opacity": cr_in * cr_out,
            })

        # =====================================================================
        # ACT 3 FLYWHEEL BASE, 360° MOLTEN-GOLD RING & LOCK-IN SHOCKWAVE (7.86..10.03s)
        # =====================================================================
        if t >= 7.86:
            # Base obsidian-gold calibration platform & center '戴明环' (emerges cleanly AFTER tiles clear center!)
            base_in = k.curve_snap((t - 8.06) / 0.48) if t >= 8.06 else 0.0
            fws, _ = self.fw_sz
            sc_fw = k.lerp(0.84, 1.00, base_in) * (1.0 + 0.025 * lock_flash)
            fw_w, fw_h = fws * sc_fw, fws * sc_fw
            if base_in > 0.005:
                layers.append({
                    "id": "fw-base", "media": str(self.fw_base),
                    "box": [self.W_FW[0] - fw_w / 2.0, self.W_FW[1] - fw_h / 2.0, fw_w, fw_h],
                    "depth": D, "brightness": 1.0 + 0.16 * lock_flash + 0.06 * env_post * sin(t_post * pi * 1.1), "opacity": base_in,
                })

            # 360° Molten-Gold Quad-Arc Draw-On Sequence (7.88..8.34s -> locks in exact sync with 4th medallion!)
            if t < 8.66:
                draw_u = k.clamp((t - 7.88) / 0.46)
                d_idx = int(round(draw_u * (self.fw_draw_n - 1)))
                draw_fade = 1.0 - k.ease_inout((t - 8.34) / 0.30) if t >= 8.34 else 1.0
                layers.append({
                    "id": "fw-draw", "media": str(self.fw_draws[d_idx]),
                    "box": [self.W_FW[0] - fws / 2.0, self.W_FW[1] - fws / 2.0, fws, fws],
                    "depth": D, "blend": "screen", "opacity": draw_fade,
                })

            # Full-Ring Molten-Gold Shockwave Halo on 4-Medallion Lock-In (8.30..8.82s — Exaggeration + Secondary!)
            if 8.30 <= t <= 8.84:
                sh_u = k.clamp((t - 8.30) / 0.52)
                sh_sc = k.lerp(0.96, 1.36, k.curve_snap(sh_u))
                sh_op = (1.0 - sh_u) ** 1.65
                sw_w, sw_h = fws * sh_sc, fws * sh_sc
                layers.append({
                    "id": "fw-shockwave", "media": str(self.fw_shock),
                    "box": [self.W_FW[0] - sw_w / 2.0, self.W_FW[1] - sw_h / 2.0, sw_w, sw_h],
                    "depth": D, "blend": "screen", "opacity": 0.92 * sh_op,
                })

            # Continuously Rotating 2× Retina Golden Orbital Energy Arcs (8.26..10.03s)
            if t >= 8.26:
                orb_in = k.curve_snap((t - 8.26) / 0.38)
                ring_rot = (t - 8.26) * 36.0
                layers.append({
                    "id": "fw-orbit", "media": str(self.fw_orbit),
                    "box": [W / 2.0 - fws / 2.0, H / 2.0 - fws / 2.0, fws, fws],
                    "position": [self.W_FW[0] - W / 2.0, self.W_FW[1] - H / 2.0],
                    "depth": D, "rotation": ring_rot, "blend": "screen", "opacity": orb_in,
                })

        # =====================================================================
        # UNIFIED PDSA HERO OBJECTS: Staggered Birth -> Piano Sheen -> Arc Tracking -> Clockwise Spiral Flywheel!
        # =====================================================================
        # Verified collision-free unified clockwise outer spiral paths (min_pair = 173px > 120px medallion!)
        spiral_paths = [
            # P: anticipation (274, 552) -> upper-left outer arc -> 12 o'clock (720, 310)
            ((274.0, 552.0), (195.0, 270.0), (430.0, 175.0), PDSA_SPECS[0]["quad"]),
            # D: anticipation (570, 512) -> sweeps over upper-right -> 3 o'clock (936, 526)
            ((570.0, 512.0), (630.0, 165.0), (1040.0, 225.0), PDSA_SPECS[1]["quad"]),
            # S: anticipation (876, 566) -> outer-right arc -> 6 o'clock (720, 742)
            ((876.0, 566.0), (960.0, 625.0), (890.0, 790.0), PDSA_SPECS[2]["quad"]),
            # A: anticipation (1168, 558) -> sweeping bottom outer arc -> 9 o'clock (504, 526)
            ((1168.0, 558.0), (1260.0, 1020.0), (380.0, 995.0), PDSA_SPECS[3]["quad"]),
        ]

        # Subtle velocity blur during rapid horizontal arc glides
        glide_blur = 0.0
        for g0, g1 in ((6.00, 6.28), (6.62, 6.88), (7.22, 7.48)):
            if g0 <= t <= g1:
                glide_blur = max(glide_blur, k.whip_blur((t - g0) / (g1 - g0), peak=4.4))

        in_tracking = (
            k.curve_snap((t - 5.14) / 0.24) * (1.0 - k.ease_inout((t - 7.60) / 0.14) if t >= 7.60 else 1.0)
            if t >= 5.14 else 0.0
        )

        if t >= 2.04:
            for i, spec in enumerate(PDSA_SPECS):
                # 1. Staggered crystallization right as sparks land (2.06, 2.13, 2.20, 2.27s)
                t_birth = 2.06 + i * 0.07
                if t < t_birth:
                    continue
                t_in_u = k.clamp((t - t_birth) / 0.46)
                t_in = k.spring_out(t_in_u, overshoot=1.05)  # Organic elastic pop on landing!
                t_op_in = k.curve_snap((t - t_birth) / 0.34)

                # Subtle landing jewel ripple ring right as spark crystallizes into tile (Secondary Action!)
                if t_birth <= t <= t_birth + 0.42:
                    lu = k.clamp((t - t_birth) / 0.40)
                    l_sc = k.lerp(0.55, 1.38, k.curve_snap(lu))
                    l_op = (1.0 - lu) ** 1.60
                    p_img, (pw, ph) = self.pulses[i]
                    layers.append({
                        "id": f"birth-pulse-{i}", "media": str(p_img),
                        "box": [spec["gallery_x"] - pw * l_sc / 2.0, 540.0 - ph * l_sc / 2.0, pw * l_sc, ph * l_sc],
                        "depth": D, "blend": "screen", "opacity": 0.52 * l_op,
                    })

                # 2. Gallery "P-D-S-A" piano-key sheen & subtle bounce synced to 4.32..4.85s voiceover!
                t_pi = spec["t_piano"]
                piano_w = sin(k.clamp((t - t_pi) / 0.30) * pi) if t_pi <= t <= t_pi + 0.30 else 0.0
                # P subtle pre-highlight anticipation right before camera dives onto P (5.04..5.18s)
                pre_p = 0.45 * k.ease_inout((t - 5.04) / 0.14) if (i == 0 and 5.04 <= t < 5.20) else 0.0

                # 3. Centrifugal Anticipation Outward Pull (7.64..sp_start) -> Unified Clockwise Spiral!
                sp_start = spec["sp_start"]
                sp_dur = spec["sp_dur"]
                sp_raw = k.clamp((t - sp_start) / sp_dur) if t >= sp_start else 0.0
                sp_u = k.cubic_bezier(sp_raw, 0.34, 0.0, 0.16, 1.0) if sp_raw > 0.0 else 0.0

                ax_off, ay_off = spec["anti_off"]
                if t < 7.64:
                    cx = spec["gallery_x"]
                    cy = 540.0 + 24.0 * (1.0 - t_in) - 8.0 * piano_w
                    tile_rot = 0.0
                elif t < sp_start:
                    # Outward centrifugal anticipation pull before release!
                    au = k.ease_inout((t - 7.64) / max(0.06, sp_start - 7.64))
                    cx = spec["gallery_x"] + ax_off * au
                    cy = 540.0 + ay_off * au
                    tile_rot = -6.0 * au  # slight counter-clockwise windup before clockwise release!
                else:
                    p0, p1, p2, p3 = spiral_paths[i]
                    cx, cy = cubic_pt(p0, p1, p2, p3, sp_u)
                    # Unified CLOCKWISE kinetic bank torque across all 4 tiles!
                    tile_rot = k.lerp(-6.0, 0.0, k.clamp(sp_u / 0.15)) + 22.0 * sin(sp_u * pi)

                # 4. Real 3D Z-Depth Focus Pull & Optical Spotlighting during Act 2B Tracking Glide
                sw_i = spot_w[i]
                dim_factor = in_tracking * (1.0 - sw_i)
                # Active tile smoothly floats toward camera (0.245), non-active recedes (0.205); returns to 0.22 on spiral
                depth_i = k.lerp(D, k.lerp(self.D_RECEDE, self.D_FOCUS, sw_i), in_tracking)
                bright = k.lerp(1.0, 0.36, dim_factor) + 0.10 * sw_i + 0.16 * piano_w + 0.10 * pre_p
                blur_i = glide_blur * 0.62 + 3.4 * dim_factor

                # Squash & Stretch pop when English tray triggers (Plan / Do / Study / Act)
                t_en_start = spec["t_en"]
                en_pop = squash_pop((t - t_en_start) / 0.34, amp=0.048) if t >= t_en_start else 0.0
                spot_scale = (1.0 + 0.052 * sw_i + 0.032 * piano_w + en_pop)

                # 5. FAST, CLEAN Morph: Rectangular Glass Tile collapses into Circular Jewel Medallion in FIRST 42% of flight!
                #    (Guarantees ZERO big rectangles overlapping the blazing golden ring!)
                morph_out = k.ease_inout(k.clamp((sp_u - 0.08) / 0.34))
                med_in = k.ease_inout(k.clamp((sp_u - 0.16) / 0.30))

                # --- Layer A: Sculptural 2× Retina Glass Tile (Idle + Lit + Sheen + Unfolding English) ---
                if morph_out < 0.995:
                    t_idle_p, (tw, th) = self.tiles_idle[i]
                    t_lit_p, _ = self.tiles_lit[i]
                    sc_tile = k.lerp(0.84, 1.00, t_in) * spot_scale * k.lerp(1.00, 0.42, sp_u)
                    w_t, h_t = tw * sc_tile, th * sc_tile
                    tile_op = t_op_in * (1.0 - morph_out)

                    # Lit blend: gallery piano wave, pre-dive glow, tracking spotlight, or centrifugal launch charge
                    launch_lit = 0.90 * k.ease_inout((t - 7.62) / 0.12) if t >= 7.62 else 0.0
                    lit_mix = k.clamp(sw_i + 0.85 * piano_w + pre_p + launch_lit)

                    t_box = [W / 2.0 - w_t / 2.0, H / 2.0 - h_t / 2.0, w_t, h_t]
                    t_pos = [cx - W / 2.0, cy - H / 2.0]

                    if lit_mix < 0.99:
                        layers.append({
                            "id": f"tile-idle-{i}", "media": str(t_idle_p),
                            "box": t_box, "position": t_pos, "rotation": tile_rot,
                            "depth": depth_i, "brightness": bright, "blur": blur_i,
                            "opacity": tile_op * (1.0 - lit_mix),
                        })
                    if lit_mix > 0.01:
                        layers.append({
                            "id": f"tile-lit-{i}", "media": str(t_lit_p),
                            "box": t_box, "position": t_pos, "rotation": tile_rot,
                            "depth": depth_i, "brightness": bright, "blur": blur_i,
                            "opacity": tile_op * lit_mix,
                        })

                    # Diagonal 35° Glass Specular Sheen Sweep (Secondary Action on piano beat & English unlock!)
                    sheen_u = None
                    if t_pi <= t <= t_pi + 0.34:
                        sheen_u = (t - t_pi) / 0.34
                    elif t_en_start <= t <= t_en_start + 0.38:
                        sheen_u = (t - t_en_start) / 0.38
                    if sheen_u is not None and tile_op > 0.05:
                        sh_idx = int(k.clamp(sheen_u) * (len(self.sheen_frames) - 1))
                        layers.append({
                            "id": f"tile-sheen-{i}", "media": str(self.sheen_frames[sh_idx]),
                            "box": t_box, "position": t_pos, "rotation": tile_rot,
                            "depth": depth_i, "blend": "screen", "opacity": 0.88 * tile_op,
                        })

                    # Unfolding English Full Name (Plan / Do / Study / Act) staggered +2f inside solid recessed tray!
                    t_en_txt = t_en_start + 0.06
                    if t >= t_en_txt:
                        en_p = k.spring_out((t - t_en_txt) / 0.36, overshoot=1.06)
                        en_op = k.curve_snap((t - t_en_txt) / 0.20) * tile_op * (1.0 - 0.45 * dim_factor)
                        en_img, (ew, eh) = self.en_labels[i]
                        w_e, h_e = ew * sc_tile, eh * sc_tile
                        tray_dy = 106.0 * sc_tile + 15.0 * (1.0 - en_p) * sc_tile
                        layers.append({
                            "id": f"en-{i}", "media": str(en_img),
                            "box": [W / 2.0 - w_e / 2.0, H / 2.0 - h_e / 2.0 + tray_dy, w_e, h_e],
                            "position": t_pos, "rotation": tile_rot,
                            "depth": depth_i, "brightness": bright, "blur": blur_i,
                            "opacity": en_op,
                        })

                # --- Layer B: 2× Retina Circular Jewel Orbital Medallion (locks cleanly into 360° Flywheel!) ---
                if med_in > 0.005:
                    m_img, (mw, mh) = self.medallions[i]
                    # Landing squash-and-stretch impulse right when this medallion locks into its quadrant slot!
                    t_land = sp_start + sp_dur
                    land_pop = squash_pop((t - t_land) / 0.34, amp=0.11) if t >= t_land else 0.0
                    # Beat pulse right when its Chinese crown unlocks!
                    t_zh = spec["t_zh"]
                    zh_beat = 0.0
                    zh_pop = 0.0
                    if t >= t_zh:
                        u_b = k.clamp((t - t_zh) / 0.44)
                        zh_beat = sin(u_b * pi)
                        zh_pop = squash_pop(u_b, amp=0.09)
                    pb_i = post_breath[i]
                    sc_m = k.lerp(0.76, 1.00, k.curve_snap(med_in)) * (1.0 + land_pop + zh_pop + 0.032 * pb_i)
                    w_m, h_m = mw * sc_m, mh * sc_m
                    layers.append({
                        "id": f"medallion-{i}", "media": str(m_img),
                        "box": [cx - w_m / 2.0, cy - h_m / 2.0, w_m, h_m],
                        "depth": D,
                        "brightness": 1.0 + 0.24 * zh_beat + 0.20 * max(0.0, land_pop * 6.0) + 0.26 * pb_i,
                        "opacity": med_in,
                    })

                    # Expanding Luminous Jewel Ripple Ring on Chinese beat unlock (finishes cleanly before f17162!)
                    if t_zh <= t <= t_zh + 0.44:
                        u_r = k.clamp((t - t_zh) / 0.42)
                        r_sc = k.lerp(0.80, 1.54, k.curve_snap(u_r))
                        r_op = (1.0 - u_r) ** 1.45
                        p_img, (pw, ph) = self.pulses[i]
                        w_p, h_p = pw * r_sc, ph * r_sc
                        layers.append({
                            "id": f"pulse-{i}", "media": str(p_img),
                            "box": [cx - w_p / 2.0, cy - h_p / 2.0, w_p, h_p],
                            "depth": D, "blend": "screen", "opacity": 0.92 * r_op,
                        })

                # --- Layer C: Monumental Editorial Chinese Quadrant Crown (计划 / 执行 / 研究 / 处置) ---
                t_zh = spec["t_zh"]
                if t >= t_zh:
                    # Snappy radial pop with subtle overshoot (0.28s duration -> "处置" fully crisp at 9.90s!)
                    z_u = k.clamp((t - t_zh) / 0.30)
                    z_p = k.spring_out(z_u, overshoot=1.05)
                    z_op = k.curve_snap((t - t_zh) / 0.22)
                    z_img, (zw, zh) = self.zh_crowns[i]
                    zx, zy = spec["zh_pos"]
                    vx = (zx - self.W_FW[0])
                    vy = (zy - self.W_FW[1])
                    norm = max(1.0, (vx * vx + vy * vy) ** 0.5)
                    off = 24.0 * (1.0 - z_p)
                    sc_z = k.lerp(0.88, 1.00, z_p)
                    w_z, h_z = zw * sc_z, zh * sc_z
                    layers.append({
                        "id": f"zh-{i}", "media": str(z_img),
                        "box": [zx - (vx / norm) * off - w_z / 2.0, zy - (vy / norm) * off - h_z / 2.0, w_z, h_z],
                        "depth": D, "brightness": 1.0 + 0.14 * post_breath[i], "opacity": z_op,
                    })

        return layers






