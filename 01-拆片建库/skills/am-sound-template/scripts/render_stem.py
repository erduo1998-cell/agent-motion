"""Render a frame-aligned stereo effects stem from local recordings."""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path


RATE = 48000


def finite_number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return value


def integer(value, label):
    if type(value) is not int:
        raise ValueError(f"{label} must be an integer")
    return value


def ms_to_samples(cue, key, default=0):
    return round(finite_number(cue.get(key, default), key) * RATE / 1000)


def render(spec_path, output):
    if output.suffix.lower() != ".wav" or output.exists():
        raise ValueError("Choose a new .wav output path")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise ValueError("FFmpeg and ffprobe must be installed")
    sheet = json.loads(spec_path.read_text(encoding="utf-8"))
    if not isinstance(sheet, dict) or not isinstance(sheet.get("cues"), list):
        raise ValueError("Expected an object with a cues list")
    fps = Fraction(str(sheet["fps"]))
    frames = integer(sheet["frames"], "frames")
    if fps <= 0 or frames < 1:
        raise ValueError("Expected a positive frame rate and frame count")
    length = round(frames * RATE / fps)
    if length < 1:
        raise ValueError("Timeline is shorter than one sample")
    args = ["ffmpeg", "-hide_banner", "-loglevel", "info", "-nostats", "-nostdin"]
    streams = []
    filters = []
    root = spec_path.resolve().parent
    for row, cue in enumerate(sheet["cues"], 1):
        if not isinstance(cue, dict):
            raise ValueError(f"cue {row} must be an object")
        anchor = integer(cue["frame"], "frame")
        offset = ms_to_samples(cue, "source_in_ms")
        take = ms_to_samples(cue, "length_ms", None)
        attack = ms_to_samples(cue, "attack_ms")
        fade_in = ms_to_samples(cue, "fade_in_ms")
        fade_out = ms_to_samples(cue, "fade_out_ms")
        gain = finite_number(cue.get("gain_db", 0), "gain_db")
        pan = finite_number(cue.get("pan", 0), "pan")
        if not -1 <= pan <= 1:
            raise ValueError(f"cue {row}: pan must be between -1 and 1")
        if not (0 <= anchor < frames and offset >= 0 and 0 <= attack < take):
            raise ValueError(f"cue {row}: frame or source interval out of range")
        if min(fade_in, fade_out) < 0 or fade_in + fade_out > take:
            raise ValueError(f"cue {row}: fades exceed selected audio")
        relative = Path(cue["file"])
        audio = (root / relative).resolve()
        if relative.is_absolute() or root not in audio.parents or not audio.is_file():
            raise ValueError(f"cue {row}: expected a local asset under the sheet directory")
        duration = subprocess.check_output([
            "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-select_streams", "a:0",
            "-show_entries", "stream=duration", "-of", "csv=p=0", str(audio)
        ], text=True)
        if not duration.strip() or offset + take > round(float(duration) * RATE) + 1:
            raise ValueError(f"cue {row}: recording too short or has no measurable audio stream")
        args.extend(["-protocol_whitelist", "file,pipe", "-i", str(audio)])
        start = round(anchor * RATE / fps) - attack
        chain = [
            f"[{row - 1}:a:0]aresample={RATE}",
            "aformat=sample_fmts=fltp:channel_layouts=stereo",
            f"atrim=start_sample={offset}:end_sample={offset + take}",
            "asetpts=PTS-STARTPTS",
            f"volume={gain}dB",
        ]
        # Move the stereo image toward a mono fold-down on the selected side.
        # Leaving pan at zero preserves the source's existing stereo image.
        if pan > 0:
            chain.append(f"pan=stereo|c0={1-pan:.12f}*c0|c1={pan/2:.12f}*c0+{1-pan/2:.12f}*c1")
        elif pan < 0:
            chain.append(f"pan=stereo|c0={1+pan/2:.12f}*c0+{-pan/2:.12f}*c1|c1={1+pan:.12f}*c1")
        if fade_in:
            chain.append(f"afade=t=in:ss=0:ns={fade_in}")
        if fade_out:
            chain.append(f"afade=t=out:ss={take - fade_out}:ns={fade_out}")
        if start < 0:
            chain.extend([f"atrim=start_sample={-start}", "asetpts=PTS-STARTPTS"])
        else:
            chain.append(f"adelay={start}S:all=1")
        label = f"[cue{row}]"
        filters.append(",".join(chain) + label)
        streams.append(label)
    if streams:
        mix = "".join(streams) + f"amix=inputs={len(streams)}:normalize=0,"
    else:
        mix = f"anullsrc=r={RATE}:cl=stereo,"
    filters.append(mix + f"apad=whole_len={length},atrim=end_sample={length},"
                   "aformat=sample_fmts=flt,astats=measure_perchannel=none:measure_overall=Peak_level[out]")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        wav = Path(tmp, "stem.wav")
        process = subprocess.run(args + ["-filter_complex", ";".join(filters), "-map", "[out]",
                                         "-map_metadata", "-1", "-ar", str(RATE), "-c:a", "pcm_s24le",
                                         str(wav)], stderr=subprocess.PIPE, text=True, errors="replace")
        if process.returncode:
            raise ValueError(process.stderr.strip())
        peak = re.search(r"\[Parsed_astats_[^\]]+\]\s+Peak level dB:\s+(-?inf|[-+\d.]+)\s*$",
                         process.stderr, re.MULTILINE)
        if peak is None:
            raise ValueError("FFmpeg did not report the mix sample peak")
        # Exclusive creation prevents concurrent deliveries from overwriting a reviewed stem.
        os.link(wav, output)
        return float(peak[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        peak = render(args.sheet, args.output)
        print(f"Mix sample peak: {peak:.6f} dBFS")
        if peak >= 0:
            print("Mix reached full scale; reduce cue gain to leave headroom.", file=sys.stderr)
    except (KeyError, TypeError, OSError, ValueError, ZeroDivisionError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Cannot render stem: {exc}\n")


if __name__ == "__main__":
    main()
