#!/usr/bin/env python3
"""Register an editable template, instantiate it, render, and record the delivery."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def checked(value, pattern, label):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def package_path(library, name, version):
    checked(name, r"[a-z0-9]+(?:-[a-z0-9]+)*", "template id")
    checked(version, r"\d+\.\d+\.\d+", "numeric version")
    return library / name / version


def source_file(root, relative, prefix="source"):
    if not isinstance(relative, str) or not relative.startswith(prefix+"/") or "\\" in relative:
        raise ValueError(f"file must use a relative {prefix}/ path")
    parts = relative.split("/")
    if any(not part or part.startswith(".") for part in parts):
        raise ValueError(f"hidden or unsafe file path: {relative}")
    path = root
    for part in parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"symbolic links cannot be packaged: {relative}")
    if not path.is_file():
        raise ValueError(f"file missing: {relative}")
    return path


def manifest(root):
    path = root / "manifest.json"
    if path.is_symlink():
        raise ValueError("manifest must be a regular file")
    data = load(path)
    allowed = {"id", "version", "backend", "slots", "defaults", "files"}
    if not isinstance(data, dict) or not allowed.issubset(data) or set(data) - allowed - {"description", "previews"}:
        raise ValueError(f"manifest expects exactly {sorted(allowed)}")
    package_path(Path("."), data["id"], data["version"])
    if data["backend"] not in ("pulse-card", "external"):
        raise ValueError("unsupported backend")
    previews = data.get("previews", {})
    if not isinstance(previews, dict) or (previews and set(previews) != {"original", "replacement"}):
        raise ValueError("previews must contain original and replacement together")
    for relative in previews.values():
        if source_file(root, relative, "previews").suffix.lower() != ".mp4":
            raise ValueError("preview must be an MP4")
    if len(previews) != len(set(previews.values())):
        raise ValueError("original and replacement must use distinct paths")
    slots, files, defaults = data["slots"], data["files"], data["defaults"]
    if not isinstance(slots, list) or not all(isinstance(key, str) for key in slots):
        raise ValueError("slots must contain names")
    for key in slots:
        checked(key, r"[a-z][a-z0-9_]*", "slot")
    if not isinstance(defaults, dict) or set(defaults) != set(slots) or len(set(slots)) != len(slots):
        raise ValueError("defaults must cover the declared slots")
    if not isinstance(files, list) or not files or not all(isinstance(x,str) for x in files) or len(files) != len(set(files)):
        raise ValueError("declare each source file once in files")
    for relative in files:
        source_file(root, relative)
    if data["backend"] == "pulse-card" and (set(slots) != {"title", "accent", "duration"} or "source/layout.json" not in files):
        raise ValueError("pulse-card requires title, accent, duration and source/layout.json")
    return data


def settings(data, overrides):
    values = dict(data["defaults"])
    for override in overrides:
        key, separator, value = override.partition("=")
        if not separator or key not in values:
            raise ValueError(f"unknown or malformed override {key!r}")
        values[key] = value
    if data["backend"] == "pulse-card":
        checked(values["accent"], r"#[0-9a-fA-F]{6}", "accent color")
        if not isinstance(values["title"], str) or not values["title"].strip() or len(values["title"]) > 100:
            raise ValueError("title must have 1 to 100 characters")
        duration = float(values["duration"])
        if not 0.5 <= duration <= 30:
            raise ValueError("duration must be between 0.5 and 30 seconds")
        values["duration"] = duration
    return values


def copy_project(root, destination, data, values=None):
    if destination.exists():
        raise ValueError(f"destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        staged = Path(temporary) / "project"
        staged.mkdir()
        save(staged / "manifest.json", data)
        for relative in data["files"]:
            target = staged / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_file(root, relative), target)
        for relative in data.get("previews", {}).values():
            target = staged / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_file(root, relative, "previews"), target)
        if values is not None:
            save(staged / "instance.json", values)
        staged.rename(destination)


def render(args):
    root = args.instance
    data = manifest(root)
    values = load(root / "instance.json")
    if not isinstance(values, dict) or set(values) != set(data["slots"]):
        raise ValueError("instance.json must contain precisely the declared slots")
    if data["backend"] == "pulse-card":
        sys.dont_write_bytecode = True
        import pulse_card
        if args.video:
            raise ValueError("--video is only used to collect an external render")
        values = settings({**data, "defaults":values}, [])
    elif not args.video:
        raise ValueError("render this external project explicitly, then pass --video PATH")
    movie = root / "preview.mp4"
    with tempfile.TemporaryDirectory(dir=root) as temp:
        work = Path(temp)
        pending = work / movie.name
        if data["backend"] == "pulse-card":
            pulse_card.render(load(root / "source" / "layout.json"), values, pending, args.font)
        else:
            # Remux one video track and optional audio into an actual MP4.
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file", "-f", "mov", "-i", str(args.video.resolve()),
                            "-map", "0:v:0", "-map", "0:a?", "-map_metadata", "-1", "-map_chapters", "-1",
                            "-c", "copy", "-movflags", "+faststart", str(pending)], check=True)
        info = subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
            "stream=codec_type,width,height,avg_frame_rate,nb_read_frames:format=duration",
            "-of", "json", str(pending)])
        streams = json.loads(info)
        video = next(s for s in streams["streams"] if s["codec_type"] == "video")
        frames = int(video["nb_read_frames"])
        if frames < 1:
            raise ValueError("render contains no frames")
        receipt = {"id":data["id"], "version":data["version"], "backend":data["backend"],
                   "slots":values, "source_sha256":{p:digest(source_file(root,p)) for p in data["files"]},
                   "frame_count":frames, "fps":video["avg_frame_rate"], "width":video["width"], "height":video["height"],
                   "duration_seconds":float(streams["format"]["duration"]),
                   "audio":any(s["codec_type"]=="audio" for s in streams["streams"]),
                   "file":movie.name, "sha256":digest(pending)}
        if data["backend"] == "pulse-card":
            from PIL import __version__ as pillow_version
            receipt["font"] = {"pillow_version": pillow_version, "source": "builtin"}
            if args.font:
                receipt["font"].update(source="provided", sha256=digest(args.font))
        save(work / "render.json", receipt)
        pending.replace(movie)
        (work / "render.json").replace(root / "render.json")
    print(movie)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    add = sub.add_parser("add")
    add.add_argument("project", type=Path)
    listing = sub.add_parser("list")
    instantiate = sub.add_parser("instantiate")
    for command in (add, listing, instantiate):
        command.add_argument("--library", type=Path, required=True)
    instantiate.add_argument("id")
    instantiate.add_argument("version")
    instantiate.add_argument("--out", type=Path, required=True)
    instantiate.add_argument("--set", action="append", default=[], metavar="SLOT=VALUE")
    run = sub.add_parser("render")
    run.add_argument("instance", type=Path)
    run.add_argument("--font", type=Path, help="local font used by the geometry renderer")
    run.add_argument("--video", type=Path, help="completed output of a trusted external renderer")
    args = cli.parse_args()
    if args.action == "list":
        for path in sorted(args.library.glob("*/*/manifest.json")):
            data = manifest(path.parent)
            print(data["id"], data["version"], data["backend"], ", ".join(data["slots"]), sep="\t")
    elif args.action == "add":
        data = manifest(args.project)
        settings(data, [])
        target = package_path(args.library, data["id"], data["version"])
        copy_project(args.project, target, data)
        print(target)
    elif args.action == "instantiate":
        path = package_path(args.library, args.id, args.version)
        data = manifest(path)
        if (args.id, args.version) != (data["id"], data["version"]):
            raise ValueError("catalog path disagrees with manifest identity")
        copy_project(path, args.out, data, settings(data, args.set))
        print(args.out)
    else:
        render(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, ImportError, subprocess.SubprocessError) as exc:
        sys.exit(f"template: {exc}")
