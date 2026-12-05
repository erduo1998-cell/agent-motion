#!/usr/bin/env python3
"""Mix one approved picture and a frame-aligned effects stem, without re-encoding video."""
import argparse
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile


def streams(path):
    if not path.is_file():
        raise ValueError(f"Missing local file: {path}")
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path.resolve())],
        check=True, capture_output=True, text=True,
    )
    return json.loads(proc.stdout)["streams"]


def track(items, kind):
    return next((item for item in items if item.get("codec_type") == kind), None)


def seconds(item):
    if item.get("duration_ts") is not None and item.get("time_base"):
        return int(item["duration_ts"]) * Fraction(item["time_base"])
    return Fraction(item["duration"])


def audio_filter(label, gain, duration):
    return (
        f"[{label}:a:0]asetpts=PTS-STARTPTS,aresample=48000,"
        f"aformat=sample_fmts=fltp:channel_layouts=stereo,volume={gain}dB,"
        f"apad,atrim=duration={duration}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("picture", type=Path)
    parser.add_argument("effects", type=Path)
    parser.add_argument("output", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--voice", type=Path, help="Use this local narration in place of picture audio")
    group.add_argument("--effects-only", action="store_true", help="Deliberately omit narration")
    parser.add_argument("--effects-db", type=float, default=0.0)
    args = parser.parse_args()
    target = args.output
    if target.suffix.lower() != ".mp4" or target.exists():
        parser.error("Choose a new MP4 output path")
    if not math.isfinite(args.effects_db):
        parser.error("Gain must be finite")
    picture = streams(args.picture)
    video = track(picture, "video")
    stem = track(streams(args.effects), "audio")
    if not video or not stem:
        parser.error("Expected a video stream in picture and an audio stream in effects")
    if video["codec_name"] not in {"h264", "hevc", "av1", "mpeg4"}:
        parser.error("Input picture needs an MP4-compatible video codec")
    fps = Fraction(video["avg_frame_rate"])
    if fps <= 0:
        parser.error("A known picture frame rate is required")
    duration = seconds(video)
    tolerance = 1 / fps
    if duration <= 0 or abs(seconds(stem) - duration) > tolerance:
        parser.error("Effects stem must match picture duration within one frame")
    voice = track(streams(args.voice), "audio") if args.voice else track(picture, "audio")
    if not args.effects_only and not voice:
        parser.error("Supply --voice for silent picture, or select --effects-only")
    if not args.effects_only and abs(seconds(voice) - duration) > tolerance:
        parser.error("Trim/pad narration to picture duration before mixing")
    if not args.effects_only and not args.voice:
        origin = Fraction(voice.get("start_time", "0")) - Fraction(video.get("start_time", "0"))
        if abs(origin) > Fraction(1, 48000):
            parser.error("Source streams have different starts; align a separate voice track first")
    length = f"{float(duration):.9f}"
    inputs = ["-i", str(args.picture.resolve()), "-i", str(args.effects.resolve())]
    if args.voice:
        inputs += ["-i", str(args.voice.resolve())]
    filters = audio_filter(1, args.effects_db, length)
    if not args.effects_only:
        voice_input = 2 if args.voice else 0
        filters += "[effects];" + audio_filter(voice_input, 0, length) + "[voice];"
        filters += "[voice][effects]amix=inputs=2:duration=first:normalize=0"
    filters += ",alimiter=limit=0.95:level=false:latency=true[mix]"
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        out = Path(tmp) / "mix.mp4"
        subprocess.run([
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", *inputs,
            "-filter_complex", filters, "-map", "0:v:0", "-map", "[mix]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-map_metadata", "-1", "-map_chapters", "-1",
            "-movflags", "+faststart", str(out),
        ], check=True)
        actual = streams(out)
        check_video, check_audio = track(actual, "video"), track(actual, "audio")
        if (not check_video or not check_audio or abs(seconds(check_video) - duration) > tolerance
                or abs(seconds(check_audio) - duration) > tolerance + Fraction(1024, 48000)
                or (video.get("nb_frames") and check_video.get("nb_frames") != video["nb_frames"])):
            raise ValueError("Output streams do not match picture length or frame count")
        os.link(out, target)
    print(json.dumps({"file": target.name, "fps": str(fps), "seconds": float(duration),
                      "frames": check_video.get("nb_frames"), "audio": check_audio["codec_name"]}))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, ZeroDivisionError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
