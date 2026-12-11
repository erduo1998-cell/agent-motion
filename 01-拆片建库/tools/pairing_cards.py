"""Frame-addressable comparison and numeric cards."""
from pulse_card import blend, dimensions, ease, fit_font, rgb, write_movie


def render(kind, layout, slots, movie, font_path):
    from PIL import Image, ImageDraw

    width, height, fps = dimensions(layout)
    background = rgb(layout["background"])
    ink = rgb(layout["ink"])
    panel = rgb(layout["panel"])
    accent = rgb(slots["accent"])
    total = max(2, round(slots["duration"] * fps))
    comparison = kind == "split-compare"
    if comparison:
        fields = [
            ("dimension", .5, .22, .08, .74, ink), ("left", .28, .56, .102, .32, ink),
            ("right", .72, .56, .102, .32, ink),
        ]
    else:
        fields = [
            ("metric", .50, .24, .075, .72, ink), ("value", .42, .54, .23, .40, accent),
            ("unit", .73, .58, .084, .18, ink),
        ]
    labels = [(slots[key], x, y, fit_font(slots[key], font_path, round(size * height), limit * width), color)
              for key, x, y, size, limit, color in fields]

    def frames():
        for i in range(total):
            time = i / (total - 1)
            state = ease(time / .23) * (1 - ease((time - .86) / .14))
            image = Image.new("RGB", (width, height), background)
            draw = ImageDraw.Draw(image)
            radius = max(4, round(height * .035))
            columns = ((.095, .465), (.535, .905)) if comparison else ((.12, .88),)
            for left, right in columns:
                draw.rounded_rectangle((width*left, height*.34, width*right, height*.75), radius,
                                       fill=blend(background, panel, state))
            # The line is a shared baseline for both entries, or a single divider below the value.
            draw.line((width*.15, height*.79, width*(.15 + .70*state), height*.79),
                      fill=blend(background, accent, state), width=max(2, round(width*.005)))
            for text, x, y, font, color in labels:
                draw.text((width*x, height*(y + .028*(1 - state))), text, font=font,
                          fill=blend(background, color, state), anchor="mm")
            yield image

    write_movie(width, height, fps, movie, frames())
