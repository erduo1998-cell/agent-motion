"""Glyph rasterization and ink passes from the original episode title program."""
from functools import lru_cache
import math
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

cv = cv2
TRACKING = {"en": 2.9, "zh": 5.5}
INK_RGB = (252, 252, 252)
SWEEP_FRAMES = 49
FONTS = {}


def shape_bitmap(char,name,index,w,h):
    font=ImageFont.truetype(name,370,index=index)
    page=Image.new('L',(610,580))
    ImageDraw.Draw(page).text((55,26),char,fill=255,font=font)
    bounds=page.getbbox()
    if not bounds:
        return np.zeros((h*3,w*3),np.float32)
    mask=page.crop(bounds).resize((w*3,h*3),Image.Resampling.LANCZOS)
    return np.asarray(mask,dtype=np.float32)/255


def mask_from_spec(char,typeface,box,adjustment,seed):
    x,y,w,h=box
    name,index=typeface
    high=shape_bitmap(char,name,index,w,h)
    mask=np.zeros((3*(h+12),3*(w+12)),np.float32)
    mask[18:18+h*3,18:18+w*3]=high
    random=np.random.default_rng(seed)
    hh,ww=mask.shape
    yy,xx=np.mgrid[:hh,:ww].astype(np.float32)
    coarse=(math.ceil(ww/11),math.ceil(hh/11))
    shift=[cv.resize(random.normal(0,1.3,coarse[::-1]).astype(np.float32),(ww,hh),
                     interpolation=cv.INTER_CUBIC) for _ in range(2)]
    for i,delta in enumerate(adjustment):
        shift[i]+=cv.resize(np.asarray(delta,dtype=np.float32)*3,(ww,hh),interpolation=cv.INTER_CUBIC)
    mask=cv.remap(mask,xx+shift[0],yy+shift[1],cv.INTER_CUBIC,borderMode=cv.BORDER_CONSTANT)
    # Rolling press strength adds rounded ink spread. Independent pits roughen edge and fill.
    rounded=cv.getStructuringElement(cv.MORPH_ELLIPSE,(3,3))
    mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,rounded)
    mask=cv.GaussianBlur(mask,(0,0),1.84)
    fibers=cv.resize(random.uniform(0,1,coarse[::-1]).astype(np.float32),(ww,hh),interpolation=cv.INTER_CUBIC)
    fine=random.uniform(.90,1.03,(hh,ww)).astype(np.float32)
    erosion=np.clip((fibers-.58)*1.74,0,.87)*np.clip(1-mask+.15,.12,1)
    mask=np.clip(mask*(1-erosion)*fine,0,1)
    return (x-6,y-6,cv.resize(mask,(w+12,h+12),interpolation=cv.INTER_AREA))


@lru_cache(maxsize=3)
def face(key):
    path, index, px = FONTS[key]
    return ImageFont.truetype(path, px, index=index)


@lru_cache(maxsize=130)
def glyph(key, char):
    font = face(key)
    left, top, _, _ = font.getbbox(char, anchor="ls")
    tight = font.getmask(char, mode="L", anchor="ls").getbbox()
    if tight is None:
        return None
    ink_left, ink_top, ink_right, ink_bottom = tight
    left += ink_left
    top += ink_top
    wide, high = ink_right - ink_left, ink_bottom - ink_top
    name, index, _ = FONTS[key]
    seed = 353721 + ord(char) * 73
    delta = [[0, 0], [0, 0]]
    px, py, ink = mask_from_spec(char, (name, index),
                                   (left, top, wide, high), (delta, delta), seed)
    rng = np.random.default_rng(seed + 37)
    distance = cv2.distanceTransform(np.uint8(ink > .6), cv2.DIST_L2, 3)
    grain = rng.random(ink.shape)
    pores = (grain > .955) & (distance > 1.5)
    ink *= 1 - cv2.GaussianBlur(np.float32(pores) * .16, (0, 0), .39)
    outside = cv2.dilate(np.uint8(ink > .55), np.ones((9, 9), dtype=np.uint8))
    candidates = np.argwhere((outside != 0) & (ink < .07) & (grain > .996))
    for y, x in candidates:
        radius = 1 if rng.random() > .80 else 0
        cv2.circle(ink, (int(x), int(y)), radius, float(rng.uniform(.19, .48)), thickness=-1)
    matte = Image.fromarray(np.uint8(np.clip(ink * 1.12, 0, 1) * 255))
    printed = Image.new("RGBA", matte.size, (*INK_RGB, 0))
    printed.putalpha(matte)
    return px, py, printed


@lru_cache(maxsize=280)
def line(lang, text):
    x = 0.
    pieces = []
    for char in text:
        key = "mixed" if lang == "zh" and char.isascii() else lang
        render = glyph(key, char)
        if render:
            left, top, bitmap = render
            pieces.append((round(x) + left, top, bitmap))
        x += face(key).getlength(char) + TRACKING[lang]
    if not pieces:
        return None
    left = min(a for a, _, _ in pieces)
    right = max(a + bitmap.width for a, _, bitmap in pieces)
    top = min(b for _, b, _ in pieces)
    bottom = max(b + bitmap.height for _, b, bitmap in pieces)
    surface = Image.new("RGBA", (right - left, bottom - top))
    for a, b, bitmap in pieces:
        surface.alpha_composite(bitmap, (a - left, b - top))
    left, trim_top, right, trim_bottom = surface.getbbox()
    letters = surface.crop((left, trim_top, right, trim_bottom))
    padding = 20
    size = (letters.width + padding * 2, letters.height + padding * 2)
    shadow_mask = Image.new("L", size)
    shadow_mask.paste(letters.getchannel("A"), (padding, padding + 6))
    shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(4.2))
    shadow = Image.new("RGBA", size)
    shadow.putalpha(shadow_mask.point(lambda level: round(level * .42)))
    shadow.alpha_composite(letters, (padding, padding))
    return top + trim_top - padding, shadow


def ink_mask(family, copy):
    # Use the actual printed glyphs from this episode's opening titles.
    _, letters = line(family, copy)
    return letters.crop((20, 20, letters.width-20, letters.height-20)).getchannel("A")


def prep_type(directory, captions):
    output = {}
    for key, (copy, rgb) in captions.items():
        mask = ink_mask("zh", copy)
        w, h = mask.size
        rng = np.random.default_rng(1126 + sum(ord(c) for c in copy))
        cells = Image.fromarray(np.uint8(rng.random((max(2, h//6), max(2, w//6))) * 255))
        coarse = np.asarray(cells.resize(mask.size, Image.Resampling.BICUBIC), dtype=np.float32) / 255
        pores = np.clip((coarse - .49) * 2.18, 0, .83)
        wear = (1 - pores) * np.where(rng.random((h, w)) > .942, .45, 1)
        plate = Image.new("RGBA", mask.size, (*rgb, 0))
        plate.putalpha(Image.fromarray(np.uint8(np.asarray(mask) * wear)))
        path = directory / f"printed-{key}.png"
        plate.save(path)
        output[key] = (path, w / h)
    return output


def prep_ai(directory, mark):
    mask = ink_mask("en", mark)
    w, h = mask.size
    maps = {}
    x = np.linspace(0, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]
    for name, base, peak in (("red", (165, 38, 32), (255, 140, 105)),):
        frames = []
        base, peak = np.asarray(base), np.asarray(peak)
        for f in range(SWEEP_FRAMES):
            phase = f / SWEEP_FRAMES * 1.36
            distance = (x + (y-.5)*.17 - phase + .8) % 1.36 - .68
            light = np.exp(-.5 * (distance/.132)**2)
            rgb = np.uint8(base + (peak-base)*light[:, :, None])
            pixels = Image.fromarray(rgb).convert("RGBA")
            pixels.putalpha(mask)
            path = directory / f"ai-light-{name}-{f:02}.png"
            pixels.save(path)
            frames.append(path)
        maps[name] = frames
    return maps, w / h
