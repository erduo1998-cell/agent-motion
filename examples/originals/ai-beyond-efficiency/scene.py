"""Editable foreground of the original 'AI 带来的不一定只有效率' title."""
from math import pi, sin
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

import lettering

FPS = 30
W, H = 1440, 1080
TITLE_LANDED = 69
SWEEP_FRAMES = 49
PARTICLE_FRAMES = 67
DARK_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">'
            '<rect width="1920" height="1080" fill="#100f10"/></svg>')


def ease(x):
    t = max(0, min(1, x))
    return t*t*t*(10+t*(-15+6*t))


def pic(name, filename, bounds, **props):
    return {"id": name, "media": str(filename), "box": list(bounds),
            "space": "screen", "fit": "stretch", **props}


def prepare_atmosphere(folder):
    rng = np.random.default_rng(3817)
    dust = []
    for name, count, radii in (("far", 332, (.40, 1.52)), ("near", 105, (.66, 2.87))):
        plate = Image.new("RGBA", (3200, 1240))
        draw = ImageDraw.Draw(plate)
        for _ in range(count):
            x, y = rng.uniform(8, 3192), rng.uniform(28, 1200)
            r = rng.uniform(*radii)
            lamp = max(np.exp(-((x-395)/415)**2), np.exp(-((x-1930)/655)**2))
            lit = (.37+.63*lamp)*(.62+.38*sin(pi*y/1240))
            ink = round(16+79*rng.random()*lit)
            draw.ellipse((x-r,y-r,x+r,y+r),fill=(216,214,207,ink))
        path = folder/f"in-room-dust-{name}.png"
        plate.save(path, compress_level=1)
        dust.append(path)

    w, h = 576, 264
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x/w, y/h
    broad = cv2.resize(rng.random((19, 28)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    fine = cv2.resize(rng.random((47, 83)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    curl = .65 - x*.33 + .088*np.sin(x*13.1) + .028*np.sin(x*26.2+.9)
    ribbon = np.exp(-((y-curl)/(.087+.045*x))**2)
    skin = np.exp(-((y-curl-.09)/.153)**2) * .4
    ink = np.clip((broad*.69 + fine*.31-.27)*1.53, 0, 1)
    sides = np.sin(np.pi*x)**1.48
    matte = np.uint8(np.clip((ribbon+skin) * sides * ink * 61, 0, 255))
    plume = Image.new("RGBA", (w,h), (168,166,159,0))
    plume.putalpha(Image.fromarray(np.fliplr(matte)))
    cloud = folder / "air-current.png"
    plume.save(cloud)
    return dust, cloud


def wind_frames(portrait, projected_box, folder):
    """Peel the image in a noisy wind front and advect individual grains with drag."""
    ox, oy, w, h = map(round, projected_box)
    with Image.open(portrait) as source:
        figure = source.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
    figure = figure.crop((0, 0, w, min(h, H-oy)))
    w, h = figure.size
    rng = np.random.default_rng(5190)
    alpha = np.asarray(figure.getchannel("A"),dtype=np.float32)
    value = np.asarray(figure.convert("L"),dtype=np.float32)
    value_rgb = np.uint8(np.around(value*.95))
    rgb = Image.fromarray(value_rgb).convert("RGBA")
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    edge = cv2.distanceTransform(np.uint8(alpha > 26), cv2.DIST_L2, 3)
    air = cv2.resize(rng.random((13,19)).astype(np.float32), (w,h), interpolation=cv2.INTER_CUBIC)
    fibers = cv2.resize(rng.random((62,91)).astype(np.float32), (w,h), interpolation=cv2.INTER_LINEAR)
    front = .08 + .48*xx/w + .081*yy/h + .17*np.clip(edge/74,0,1)
    front += .20*(air-.47) + .082*(fibers-.5) + rng.uniform(-.045, .045, alpha.shape)
    release = np.maximum(.046, front)

    grid_y, grid_x = np.mgrid[2:h:5, 2:w:5]
    px = np.clip(grid_x.ravel()+rng.integers(-2,3,grid_x.size), 0, w-1)
    py = np.clip(grid_y.ravel()+rng.integers(-2,3,grid_y.size), 0, h-1)
    active = alpha[py,px] > rng.uniform(19, 210, px.size)
    px, py = px[active], py[active]
    n = px.size
    born = release[py,px] + rng.uniform(-.018, .044, n)
    size = np.clip(rng.lognormal(-.08, .56, n), .43, 3.45)
    drag = .05 + size*.078 + rng.uniform(0, .043, n)
    speed_x = rng.uniform(530, 1095, n) / (1+.095*size)
    speed_y = rng.uniform(80, 365, n)
    phase = rng.uniform(0, 2*pi, n)
    lifetime = rng.uniform(.47, .96, n)
    luminance = np.clip(66 + value[py,px]*.79 + rng.uniform(-21, 39, n), 62, 191)
    max_ink = rng.uniform(87, 214, n) * (alpha[py,px]/255)**.45

    paths = []
    for f in range(PARTICLE_FRAMES):
        # Sample the same drag field more slowly so the last grains remain visible past two seconds.
        display_time = f/FPS
        t = 1.52*f/(PARTICLE_FRAMES-1)
        remnant = Image.new("RGBA", (W,H))
        remain = np.clip((release-t+.025)/.065, 0, 1)
        remain = remain*remain*(3-2*remain)
        rgb.putalpha(Image.fromarray(np.uint8(alpha*remain)))
        remnant.alpha_composite(rgb, (ox,oy))

        age = np.maximum(0, t-born)
        approach = 1-np.exp(-age/drag)
        travel = age-drag*approach
        breeze = np.sin(age*9 + phase)-np.sin(phase)
        drift_x = ox + px - speed_x*travel + 15*breeze*approach
        drift_y = oy + py - speed_y*travel + 47*age**2 + 25*breeze*approach
        tail = np.clip((1-age/lifetime)*2.3,0,1)
        fade = tail*tail*(3-2*tail)
        clear = 1-ease((display_time-1.94)/.26)
        ink = np.uint8(max_ink*np.minimum(1, age/.081)*fade*clear)
        visible = (t>born) & (ink>5) & (drift_x>-10) & (drift_x<W+12) & (drift_y>-12) & (drift_y<H+12)
        grains = Image.new("RGBA", (W,H))
        paint = ImageDraw.Draw(grains)
        for i in np.flatnonzero(visible):
            x, y = float(drift_x[i]), float(drift_y[i])
            trace = size[i]*(.55+.45*fade[i])
            v = int(luminance[i])
            color = (v,v,v,int(ink[i]))
            length = min(9.4, speed_x[i]*approach[i]*.0095)
            if length > 1.3:
                paint.line((x,y,x+length,y+length*(speed_y[i]/speed_x[i])),
                           fill=(v,v,v,int(ink[i]*.56)), width=1 if trace<1.5 else 2)
            if trace < .83:
                paint.point((x,y), fill=color)
            else:
                paint.ellipse((x-trace*.65,y-trace*.51,x+trace*.65,y+trace*.51),fill=color)
        stage = Image.alpha_composite(remnant, grains)
        result = folder / f"wind-grains-{f:03}.png"
        stage.save(result, compress_level=1)
        paths.append(result)
    return paths


class SequenceReviewer:
    """Screen-space title and particles isolated from the episode's original sequence."""

    def __init__(self, directory, content, backdrop=None):
        self.handoff = 251
        self.hold_frames = content["hold_frames"]
        self.shrink_frames = content["shrink_frames"]
        self.final_scale = content["final_scale"]
        self.backdrop = backdrop
        lettering.FONTS.update(content["fonts"])
        captions = {
            "brought_by": (content["brought_by"], content["suffix_ink"]),
            "efficiency": (content["efficiency"], content["second_line_ink"]),
        }
        self.ink = lettering.prep_type(directory, captions)
        self.ai, self.ai_aspect = lettering.prep_ai(directory, content["mark"])
        _, self.plume = prepare_atmosphere(directory)
        # Fixed screen positions of the author's portrait and logo at the single handoff frame.
        # These are placements for the foreground elements, independent of a moving camera.
        projection = (672, 216, 738, 1023)
        self.grains = wind_frames(Path(__file__).parent / "素材/人物.png", projection, directory)
        self.eye_box = (1002.7670681254463, 418.9523904158482, 76.43392678422072, 46.1873461316414)


    def printed(self, layers, key, x, y, height, opacity):
        if opacity:
            file, ratio = self.ink[key]
            size = (height*ratio, height)
            layers.append(pic(key+"-shadow", file, (x+1, y+2, *size), blur=3.2,
                              opacity=.41*opacity, brightness=.14))
            layers.append(pic(key, file, (x, y, *size), opacity=.97*opacity))


    def scene(self, f, content):
        offset = f-self.handoff
        t = offset/FPS
        layers = []
        if offset < 49:
            backdrop = pic("original-room-background", self.backdrop, (0, 0, W, H))
            if self.backdrop.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                backdrop["time"] = offset/FPS
            layers.append(backdrop)
        dark = ease((t-.49)/1.08)
        if dark:
            layers.append({"id":"wind-room-falls-to-black", "space":"screen", "opacity":dark,
                           "svg":DARK_SVG})
        gust = ease((t-.08)/.59)*(1-ease((t-1.28)/.88))
        if gust:
            flow = ease((t-.09)/2.10)
            layers.append(pic("low-smoke-in-the-wind", self.plume,
                              (W*.55-582*flow, H*.42-201*flow, 655+265*flow, 381+79*flow),
                              blur=4.1, opacity=.79*gust))
        if offset < PARTICLE_FRAMES:
            layers.append(pic("portrait-in-the-wind", self.grains[offset], (0, 0, W, H)))

        x, y, w, h = self.eye_box
        p = ease((t-.05)/1.58)
        aim_w = w+(333-w)*p
        aim_h = aim_w/self.ai_aspect
        suffix_h, bottom_h = 88, 81
        gap = 34
        suffix_w = self.ink["brought_by"][1]*suffix_h
        cx = (x+w/2)*(1-p) + W/2*p
        cy = (y+h/2)*(1-p) + H/2*p
        mark_box = cx-aim_w/2, cy-aim_h/2, aim_w, aim_h
        mark = self.ai["red"][min(f, self.handoff+TITLE_LANDED) % SWEEP_FRAMES]
        reduction = ease((offset-TITLE_LANDED-self.hold_frames)/self.shrink_frames)
        scale = 1-(1-self.final_scale)*reduction

        def scaled(box):
            left, top, width, height = box
            return (W/2+(left-W/2)*scale, H/2+(top-H/2)*scale, width*scale, height*scale)

        layers.append(pic("red-ai-tail-glow", mark, scaled(mark_box), opacity=.78, blur=(8.8+8.6*p)*scale))
        layers.append(pic("red-ai-tail-lettering", mark, scaled(mark_box), blur=.35))

        # Reveal each caption in place. The red mark is the anchor throughout the hold and shrink.
        suffix_reveal = ease((t-1.70)/.42)
        reveal = ease((t-1.94)/.36)
        suffix_x = W/2 + 333/2 + gap
        suffix_y = H/2 + (333/self.ai_aspect)/2 - suffix_h - 7
        sx, sy, _, sh = scaled((suffix_x, suffix_y, suffix_w, suffix_h))
        self.printed(layers, "brought_by", sx, sy, sh, suffix_reveal)
        line_w = bottom_h*self.ink["efficiency"][1]
        lx, ly, _, lh = scaled(((W-line_w)/2, 714, line_w, bottom_h))
        self.printed(layers, "efficiency", lx, ly, lh, reveal)
        return layers
