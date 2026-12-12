#!/usr/bin/env python3
"""Register, match, instantiate and render editable templates."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
import template_match


PACKAGE = Path(__file__).resolve().parents[1]
BUILTIN_SLOTS = {
    "pulse-card": {"title", "accent", "duration"},
    "split-compare": {"left", "right", "dimension", "accent", "duration"},
    "number-card": {"metric", "value", "unit", "accent", "duration"},
}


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
    if (not isinstance(relative, str) or (prefix and not relative.startswith(prefix+"/"))
            or "\\" in relative or ":" in relative):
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


def manifest(root, *, require_match=False):
    path = root / "manifest.json"
    if path.is_symlink():
        raise ValueError("manifest must be a regular file")
    data = load(path)
    allowed = {"id", "version", "backend", "slots", "defaults", "files"}
    if not isinstance(data, dict) or not allowed.issubset(data) or set(data) - allowed - {"description", "previews", "match", "project_layout"}:
        raise ValueError(f"manifest expects exactly {sorted(allowed)}")
    package_path(Path("."), data["id"], data["version"])
    if data["backend"] not in (*BUILTIN_SLOTS, "external"):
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
    if "project_layout" in data and (data["backend"] != "external" or data["project_layout"] != "root"):
        raise ValueError("project_layout=root is only for existing external projects")
    if set(files) & {"manifest.json", "instance.json", "render.json", "preview.mp4"}:
        raise ValueError("source files cannot shadow template metadata or output")
    prefix = None if data.get("project_layout") == "root" else "source"
    for relative in files:
        source_file(root, relative, prefix)
    if data["backend"] in BUILTIN_SLOTS:
        expected = BUILTIN_SLOTS[data["backend"]]
        if set(slots) != expected or "source/layout.json" not in files:
            raise ValueError(f'{data["backend"]} requires {sorted(expected)} and source/layout.json')
    if "match" in data:
        try:
            template_match.validate_record(data["match"], slots)
        except ValueError as exc:
            raise ValueError(f"manifest.json: invalid match: {exc}. See MATCHING.md.") from exc
    elif require_match:
        raise ValueError("manifest.json: 缺少 match，请按 MATCHING.md 补充可核的口播与画面搭配分析后再入库。")
    return data


def settings(data, overrides):
    values = dict(data["defaults"])
    for override in overrides:
        key, separator, value = override.partition("=")
        if not separator or key not in values:
            raise ValueError(f"unknown or malformed override {key!r}")
        values[key] = value
    if data["backend"] in BUILTIN_SLOTS:
        checked(values["accent"], r"#[0-9a-fA-F]{6}", "accent color")
        for key in BUILTIN_SLOTS[data["backend"]] - {"accent", "duration"}:
            if not isinstance(values[key], str) or not values[key].strip() or len(values[key]) > 100:
                raise ValueError(f"{key} must have 1 to 100 characters")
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
            shutil.copyfile(source_file(root, relative, None if data.get("project_layout") == "root" else "source"), target)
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
    if data["backend"] in BUILTIN_SLOTS:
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
            import pulse_card
            pulse_card.render(load(root / "source" / "layout.json"), values, pending, args.font)
        elif data["backend"] in BUILTIN_SLOTS:
            import pairing_cards
            pairing_cards.render(data["backend"], load(root / "source" / "layout.json"), values, pending, args.font)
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
                   "slots":values, "source_sha256":{p:digest(source_file(root, p, None if data.get("project_layout") == "root" else "source")) for p in data["files"]},
                   "frame_count":frames, "fps":video["avg_frame_rate"], "width":video["width"], "height":video["height"],
                   "duration_seconds":float(streams["format"]["duration"]),
                   "audio":any(s["codec_type"]=="audio" for s in streams["streams"]),
                   "file":movie.name, "sha256":digest(pending)}
        if data["backend"] in BUILTIN_SLOTS:
            from PIL import __version__ as pillow_version
            receipt["font"] = {"pillow_version": pillow_version, "source": "builtin"}
            if args.font:
                receipt["font"].update(source="provided", sha256=digest(args.font))
        save(work / "render.json", receipt)
        pending.replace(movie)
        (work / "render.json").replace(root / "render.json")
    print(movie)


def bundled_paths():
    return sorted((PACKAGE / "examples").glob("*/manifest.json")) + sorted(
        (PACKAGE.parent / "examples" / "originals").glob("*/manifest.json")
    )


def scan_catalog(library, bundled):
    paths = [(p, "bundled") for p in bundled_paths()] if bundled else []
    if library is not None:
        if not library.is_dir():
            raise ValueError(f"library directory missing: {library}")
        paths.extend((p, "library") for p in sorted(library.glob("*/*/manifest.json")))
    entries, errors, conflicts = {}, [], set()
    for path, origin in paths:
        try:
            data = manifest(path.parent)
            key = (data["id"], data["version"])
            if origin == "library" and package_path(library, *key) != path.parent:
                raise ValueError("catalog path disagrees with manifest identity")
            if key in entries:
                old_data, _, old_path = entries[key]
                old_files = old_data["files"] + list(old_data.get("previews", {}).values())
                identical = data == old_data and all(
                    digest(path.parent / name) == digest(old_path.parent / name) for name in old_files
                )
                if not identical:
                    conflicts.add(key)
                    raise ValueError(f"conflicting project bytes for {key[0]}@{key[1]}")
            else:
                entries[key] = (data, origin, path)
        except (ValueError, OSError, KeyError) as exc:
            errors.append({"project": path.parent.name, "reason": str(exc)})
    return [entry for key, entry in entries.items() if key not in conflicts], errors


def run_matching(args):
    # The original "route" is an explicit simulation of the combined workflow.
    # New talk plans opt into each additional workflow independently.
    legacy = args.action == "route"
    pin = getattr(args, "template", None)
    use_templates = legacy or bool(pin) or getattr(args, "use_templates", False)
    plan_inserts = legacy or getattr(args, "plan_inserts", False)
    if not (args.library or args.bundled) and (args.action == "match" or use_templates):
        raise ValueError("select --bundled or --library")
    catalog, errors = scan_catalog(args.library, args.bundled)
    entries = [(data, origin) for data, origin, _ in catalog]
    if pin is not None:
        name, _, version = pin.partition("@")
        package_path(Path("."), name, version)
        # Filter before ranking so an older, locked version can win.
        entries = [(data, origin) for data, origin in entries
                   if (data["id"], data["version"]) == (name, version)]
    runtimes = {"portable", *(args.runtime or [])}
    if args.action == "match" and args.query:
        if args.cue or args.aspect:
            raise ValueError("--cue and --aspect apply only to --srt")
        output = template_match.select(load(args.query), entries, runtimes)
    else:
        if not args.aspect:
            raise ValueError("--aspect is required with --srt")
        if args.action == "match" and len(args.cue or []) != 1:
            raise ValueError("match --srt needs exactly one --cue (use plan for a batch)")
        annotations = getattr(args, "annotations", None)
        if annotations and args.cue:
            raise ValueError("use either --annotations or --cue")
        digest, queries = template_match.srt_queries(
            args.srt, args.aspect, args.cue, load(annotations) if annotations else None
        )
        if args.action == "match":
            base, query = queries[0]
            output = {**base, **(template_match.select(query, entries, runtimes) if query else {
                "status": "needs_context", "matches": [], "rejected": [],
            })}
        else:
            if pin and len(queries) != 1:
                raise ValueError("--template needs one segment (use --cue or --annotations)")
            segments = []
            for base, query in queries:
                results = template_match.select(query, entries, runtimes) if query else {}
                decision = template_match.route(base, query, results, use_templates=use_templates,
                                                plan_inserts=plan_inserts, pinned=bool(pin))
                if decision["route"] == "generate":
                    decision["handoff"]["srt_sha256"] = digest
                    decision["handoff"]["shot_id"] = "S" + "-".join(map(str, base["cue_ids"]))
                segments.append(decision)
            output = {"srt_sha256": digest, "segments": segments}
            if legacy:
                output["suggestions_only"] = True
            if pin:
                output["requested_template"] = pin
    payload = json.dumps({**output, "catalog_errors": errors}, ensure_ascii=False, indent=2)
    sys.stdout.buffer.write((payload + "\n").encode("utf-8"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    add = sub.add_parser("add")
    add.add_argument("project", type=Path)
    listing = sub.add_parser("list")
    instantiate = sub.add_parser("instantiate")
    for command in (add, listing, instantiate):
        command.add_argument("--library", type=Path, required=command is not instantiate)
    instantiate.add_argument("--bundled", action="store_true")
    instantiate.add_argument("id")
    instantiate.add_argument("version")
    instantiate.add_argument("--out", type=Path, required=True)
    instantiate.add_argument("--set", action="append", default=[], metavar="SLOT=VALUE")
    run = sub.add_parser("render")
    run.add_argument("instance", type=Path)
    run.add_argument("--font", type=Path, help="local font used by the geometry renderer")
    run.add_argument("--video", type=Path, help="completed output of a trusted external renderer")
    match = sub.add_parser("match", help="find templates and explain rejections")
    sources = match.add_mutually_exclusive_group(required=True)
    sources.add_argument("--query", type=Path)
    sources.add_argument("--srt", type=Path)
    route = sub.add_parser("route", help="legacy combined suggestions only, never authorizes reuse or generation")
    plan = sub.add_parser("plan", help="plan talking-head graphics locally, optional library lookup")
    reuse = plan.add_mutually_exclusive_group()
    reuse.add_argument("--use-templates", action="store_true", help="select compatible versions for reuse")
    reuse.add_argument("--template", metavar="ID@VERSION", help="only this version for one segment")
    plan.add_argument("--plan-inserts", action="store_true", help="allow cutaway planning only, no submission")
    for command in (plan, route):
        command.add_argument("--srt", type=Path, required=True)
        command.add_argument("--annotations", type=Path, help="Agent annotations tied to this SRT fingerprint")
    for command in (match, route, plan):
        command.add_argument("--library", type=Path)
        command.add_argument("--bundled", action="store_true")
        command.add_argument("--aspect")
        command.add_argument("--cue", action="append", type=int)
        command.add_argument("--runtime", action="append", choices=template_match.VOCAB["runtimes"])
    args = cli.parse_args()
    if args.action in {"match", "route", "plan"}:
        run_matching(args)
    elif args.action == "list":
        for path in sorted(args.library.glob("*/*/manifest.json")):
            data = manifest(path.parent)
            print(data["id"], data["version"], data["backend"], ", ".join(data["slots"]), sep="\t")
    elif args.action == "add":
        data = manifest(args.project, require_match=True)
        settings(data, [])
        target = package_path(args.library, data["id"], data["version"])
        copy_project(args.project, target, data)
        print(target)
    elif args.action == "instantiate":
        if args.bundled:
            if args.library:
                raise ValueError("instantiate from either --bundled or --library")
            catalog, errors = scan_catalog(None, True)
            selected = [(data, path.parent) for data, _, path in catalog
                        if (args.id, args.version) == (data["id"], data["version"])]
            if len(selected) != 1:
                raise ValueError(f"bundled version unavailable: {args.id}@{args.version}; {errors}")
            data, path = selected[0]
        else:
            if args.library is None:
                raise ValueError("select --bundled or --library")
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
