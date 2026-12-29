from functools import lru_cache
import json
from pathlib import Path
from PIL import Image, ImageFilter

WORK = Path(__file__).parent
TRACKING = {'zh': 6, 'en': 3.25}
MAX_WIDTH = 2495
BASELINES = {'zh': 1935, 'en': 2011}
COLORS = {'ink': (42, 38, 36), 'white': (252, 252, 252)}
def make_typesetter(type_treatment, zh_tracking=6):
    tracking = {**TRACKING, 'zh': zh_tracking}
    def place_glyphs(script, text, expansion):
        gaps = [1.35 if ' ' in text[i:i+2] else 1.0 for i in range(len(text) - 1)]
        extra_per_gap = expansion / sum(gaps) if gaps else 0
        cursor = 0.
        pieces = []
        for i, char in enumerate(text):
            family = 'mixed' if script == 'zh' and char.isascii() else script
            glyph = type_treatment.glyph(family, char)
            if glyph:
                x, y, tile = glyph
                pieces.append((round(cursor) + x, y, tile.getchannel('A')))
            advance = type_treatment.face(family).getlength(char)
            if i < len(gaps):
                cursor += advance + TRACKING[script] + extra_per_gap * gaps[i]
        return pieces

    @lru_cache(maxsize=700)
    def mask_for_row(script, text, expansion=0):
        pieces = place_glyphs(script, text, expansion)
        left = min(x for x, _, _ in pieces)
        right = max(x + tile.width for x, _, tile in pieces)
        top = min(y for _, y, _ in pieces)
        bottom = max(y + tile.height for _, y, tile in pieces)
        alpha = Image.new('RGBA', (right - left, bottom - top))
        for x, y, tile in pieces:
            part = Image.new('RGBA', tile.size)
            part.putalpha(tile)
            alpha.alpha_composite(part, (x - left, y - top))
        mask = alpha.getchannel('A')
        visible = mask.getbbox()
        trimmed = mask.crop(visible)
        core = trimmed.point(lambda level: 255 if level >= 128 else 0).getbbox()
        return top + visible[1], trimmed, core[2] - core[0]

    @lru_cache(maxsize=360)
    def build_cue(zh, en):
        assert all(ch not in zh + en for ch in '\r\n')
        upper = mask_for_row('zh', zh)
        lower = mask_for_row('en', en)
        expansion = max(0, upper[2] + 1 - lower[2])
        if expansion and len(en)>1:
            lower = mask_for_row('en', en, expansion + 1)


        return upper, lower, expansion

    def render_frame(cue, style, size, baseline_offset=0):
        frame = Image.new('RGBA', size)
        if cue is None:
            return frame
        upper, lower, _ = build_cue(cue['zh'], cue['en'])
        for script, (top, mask, _) in zip(('zh','en'), (upper,lower)):
            baseline = BASELINES[script] + baseline_offset
            if style == 'white':
                shadow_mask = Image.new('L', (mask.width + 24, mask.height + 24))
                shadow_mask.paste(mask, (12, 16))
                shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(3))
                shadow = Image.new('RGBA', shadow_mask.size)
                shadow.putalpha(shadow_mask.point(lambda level: round(level * .30)))
                frame.alpha_composite(shadow, ((size[0] - shadow.width) // 2, baseline + top - 12))
            ink = Image.new('RGBA', mask.size, (*COLORS[style], 0))
            ink.putalpha(mask)
            frame.alpha_composite(ink, ((size[0] - ink.width) // 2, baseline + top))
        return frame
    return render_frame, build_cue
