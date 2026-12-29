"""Render independently centered distressed bilingual type on straight alpha."""

from bisect import bisect_right
from functools import lru_cache
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageFont


FONTS = {}  # 由本机字体选择器在创建排版器时注入
BASELINES = {"en": 1407, "zh": 1580}
TRACKING = {"en": 2.9, "zh": 5.5}
INK_RGB = (252, 252, 252)


def load_case():
    spec = importlib.util.spec_from_file_location("case_ink", Path(__file__).with_name("ink.py"))
    ink = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ink)
    ink.FONT = ""
    return ink


sys.dont_write_bytecode = True
INK = load_case()
cv2.setNumThreads(2)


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
    px, py, ink = INK.mask_from_spec(char, (name, index),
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


