"""Deterministic frame-addressable renderer for the original orbit-and-title example."""
import math
import subprocess


def ease(value):
    t = max(0, min(1, value))
    return t*t*(3 - 2*t)


def rgb(color):
    from PIL import ImageColor
    return ImageColor.getrgb(color)


def blend(a, b, amount):
    return tuple(round(x + (y-x)*amount) for x, y in zip(a, b))


def render(layout, slots, movie, font_path):
    from PIL import Image, ImageDraw, ImageFont

    width, height, fps = (layout[k] for k in ("width", "height", "fps"))
    if not all(type(n) is int for n in (width, height, fps)):
        raise ValueError("width, height and fps must be integers")
    if not (160 <= width <= 3840 and 90 <= height <= 2160 and 1 <= fps <= 60) or width % 2 or height % 2:
        raise ValueError("use even dimensions within 160×90 to 3840×2160 and 1–60 fps")
    enter, leave = layout["enter_until"], layout["exit_from"]
    if not 0 < enter < leave < 1:
        raise ValueError("timing must follow 0 < enter_until < exit_from < 1")
    bg, fg, accent = (rgb(color) for color in (layout["background"], layout["foreground"], slots["accent"]))
    cx, cy = [v*size for v, size in zip(layout["orbit_center"], (width, height))]
    x, y = [v*size for v, size in zip(layout["title_origin"], (width, height))]
    radius = height * layout["orbit_radius"]
    title = slots["title"]
    font_size = max(12, round(height * .125))
    def open_font(size):
        return ImageFont.truetype(str(font_path), size) if font_path else ImageFont.load_default(size=size)
    font = open_font(font_size)
    missing = font.getmask(chr(0x10FFFF))
    missing_shape = (missing.size, bytes(missing))
    for char in set(title):
        if char.isspace():
            continue
        mask = font.getmask(char)
        if (mask.size, bytes(mask)) == missing_shape:
            raise ValueError(f"font lacks glyph {char!r}; select a matching local font with --font")
    available = width * .82
    if font.getlength(title) > available:
        font = open_font(max(1, int(font_size * available/font.getlength(title))))
    total = max(2, round(slots["duration"] * fps))
    command = ["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-f", "rawvideo",
               "-pixel_format", "rgb24", "-video_size", f"{width}x{height}", "-framerate", str(fps),
               "-i", "pipe:0", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
               "-movflags", "+faststart", str(movie)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        try:
            for index in range(total):
                t = index / (total-1)
                opacity = ease(t/enter) * (1-ease((t-leave)/(1-leave)))
                image = Image.new("RGB", (width,height), bg)
                draw = ImageDraw.Draw(image)
                line = blend(bg, accent, opacity)
                for scale in (.64, 1.0, 1.29):
                    r = radius*scale*(.72+.28*opacity)
                    bounds = (cx-r, cy-r, cx+r, cy+r)
                    draw.ellipse(bounds, outline=blend(bg, accent, opacity*.35), width=max(1, round(height/200)))
                phase = math.pi * (1.15 + .92*t)
                dot = (cx + radius*math.cos(phase), cy + radius*math.sin(phase))
                size = height*.017
                draw.ellipse((dot[0]-size, dot[1]-size, dot[0]+size, dot[1]+size), fill=line)
                draw.line((x, y-height*.055, x+width*.13*opacity, y-height*.055),
                          fill=line, width=max(2, round(height*.009)))
                draw.text((x, y+height*.045*(1-opacity)), title, font=font, fill=blend(bg,fg,opacity), anchor="lt")
                encoder.stdin.write(image.tobytes())
        finally:
            encoder.stdin.close()
        if encoder.wait():
            raise ValueError("ffmpeg could not encode the template")
