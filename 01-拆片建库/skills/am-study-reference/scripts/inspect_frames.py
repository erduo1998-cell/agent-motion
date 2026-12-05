"""Export selected source frames, keeping their presentation times for review."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path


def source_digest(source):
    digest = hashlib.sha256()
    with source.open("rb") as data:
        for block in iter(lambda: data.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def extract(source, target, frames):
    if not source.is_file():
        raise ValueError("Input must be a local media file.")
    if target.exists():
        raise ValueError("Choose a new output directory.")
    if frames[0] < 0:
        raise ValueError("Source frame numbers start at zero.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        output = Path(staging) / "frames"
        output.mkdir()
        selected = "+".join(f"eq(n,{frame})" for frame in frames)
        command = [
            "ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-loglevel", "info",
            "-copyts", "-i", str(source.resolve()), "-map", "0:v:0",
            "-vf", f"select='{selected}',showinfo", "-fps_mode", "passthrough",
            "-frames:v", str(len(frames)), "-start_number", "0", str(output / "%08d.png"),
        ]
        process = subprocess.run(command, capture_output=True, text=True, errors="replace")
        if process.returncode:
            raise ValueError(f"FFmpeg could not decode the requested frames (exit {process.returncode}).")
        samples = re.findall(r"Parsed_showinfo_[^\n]*?\bn:\s*(\d+)\s+pts:\s*\S+\s+pts_time:(\S+)", process.stderr)
        if len(samples) != len(frames):
            raise ValueError("Some frame numbers were unavailable or had no presentation timestamp.")
        records = []
        for index, (source_frame, (output_index, time_value)) in enumerate(zip(frames, samples)):
            if index != int(output_index):
                raise ValueError("Decoded frames did not match the requested order.")
            filename = f"source-{source_frame:08d}.png"
            (output / f"{index:08d}.png").rename(output / filename)
            records.append({"source_frame": source_frame, "pts_seconds": float(time_value), "file": filename})
        manifest = {"source_sha256": source_digest(source), "video_stream": "v:0", "frames": records}
        (output / "frames.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        output.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="new directory for private review evidence")
    parser.add_argument("frames", nargs="+", type=int, help="zero-based displayed source frame numbers")
    args = parser.parse_args()
    try:
        extract(args.source, args.output, sorted(set(args.frames)))
    except (ValueError, OSError) as failure:
        parser.exit(1, f"{failure}\n")


if __name__ == "__main__":
    main()
