"""Build the original fframes scene plan for a local package."""
from collections import defaultdict
import json
import math
import subprocess

FPS = 30

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf-8")

def package_file(package, filename):
    path = (package / filename).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    return path

def source_key(layer, package, frame):
    has_svg, has_media = "svg" in layer, "media" in layer
    if has_svg == has_media:
        raise ValueError(f"f{frame}, {layer['id']}: specify either svg or media")
    if has_svg:
        return ("svg", layer.pop("svg"))
    path = package_file(package, layer.pop("media"))
    time = layer.pop("time", None)
    if time is None:
        if path.suffix.lower() == ".svg":
            return ("svg-file", path)
        return ("still", path)
    if not math.isfinite(time) or time < 0:
        raise ValueError(f"f{frame}, {layer['id']}: video time must be a finite positive offset or zero")
    return ("video", path, math.floor(time * FPS + 0.5))

def decode_video(source, indexes, destination):
    destination.mkdir()
    run_ffmpeg([
        "-threads", "2", "-i", str(source), "-map", "0:v:0", "-an",
        "-vf", f"fps={FPS}:round=near", "-frames:v", str(max(indexes) + 1),
        "-pix_fmt", "rgba", "-threads", "2", "-compression_level", "1",
        "-start_number", "0", str(destination / "%06d.png"),
    ])
    images = sorted(destination.glob("*.png"))
    if not images:
        raise ValueError(f"video did not decode any frames: {source}")
    return {index: images[min(index, len(images) - 1)] for index in indexes}

def make_plan(package, module, content, indexes, directory):
    source_indexes = {}
    videos = defaultdict(set)
    frames = []
    for frame in indexes:
        camera = module.camera(frame, content) if hasattr(module, "camera") else {}
        layers = []
        ids = set()
        for definition in module.scene(frame, content):
            layer = dict(definition)
            identifier = layer.pop("id", "")
            if not identifier or identifier in ids:
                raise ValueError(f"f{frame}: missing or repeated layer ID {identifier!r}")
            ids.add(identifier)
            if layer.get("opacity", 1) <= 0:
                continue
            layer["id"] = identifier
            key = source_key(layer, package, frame)
            if key[0] == "video":
                videos[key[1]].add(key[2])
            layer["source"] = source_indexes.setdefault(key, len(source_indexes))
            layers.append(layer)
        frames.append({"camera": camera, "layers": layers})

    decoded = {
        path: decode_video(path, wanted, directory / f"video-{index:03}")
        for index, (path, wanted) in enumerate(videos.items())
    }
    sources = []
    for key, index in source_indexes.items():
        kind, value = key[:2]
        if kind == "svg":
            path = directory / f"source-{index:06}.svg"
            path.write_text(value, encoding="utf-8")
        elif kind == "video":
            path = decoded[value][key[2]]
        else:
            path = value
        sources.append(str(path))

    fonts = [str(package_file(package, font)) for font in getattr(module, "FONT_FILES", [])]
    plan = directory / "plan.json"
    write_json(plan, {"sources": sources, "fonts": fonts, "frames": frames})
    return plan

def run_ffmpeg(arguments):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *arguments], check=True)
