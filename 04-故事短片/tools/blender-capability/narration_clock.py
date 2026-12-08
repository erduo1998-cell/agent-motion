"""Bind a production storyboard to its frozen script, real audio and aligned SRT."""
from hashlib import sha256
from html import escape
import json
import re
import subprocess


def narration_files(manifest, folder):
    inputs = manifest.get("narration")
    if not isinstance(inputs, dict):
        raise ValueError("缺少 narration 原稿、音频、SRT 和对齐记录")
    paths = {}
    for key in ("script", "audio", "srt", "alignment"):
        name = inputs.get(key)
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"narration.{key} 须指向当集实际文件")
        paths[key] = (folder / name).resolve()
    return paths


def digest(path):
    with path.open("rb") as stream:
        hash_value = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hash_value.update(block)
        return hash_value.hexdigest()


def check_narration(manifest, folder):
    paths = narration_files(manifest, folder)
    report = json.loads(paths["alignment"].read_text(encoding="utf-8"))
    for key in ("script", "audio", "srt"):
        if digest(paths[key]) != report.get(key + "_sha256"):
            raise ValueError(f"{key} 与本版配音对齐记录不符，需取同一版原稿、整轨和 SRT")
    # Use the decoded sample clock used by the aligner. Containers may include encoder padding.
    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(paths["audio"]),
               "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as decoder:
        samples_bytes = sum(len(block) for block in iter(lambda: decoder.stdout.read(65536), b""))
        if decoder.wait() or not samples_bytes:
            raise ValueError("不能解码本版原声音轨")
    duration = round(samples_bytes / 32)
    fps = manifest["fps"]
    if not isinstance(report.get("duration_ms"), int) or abs(report["duration_ms"] - duration) > 2:
        raise ValueError("实声音轨时长与字幕对齐记录不符")
    if manifest.get("minimum_seconds") is not None:
        minimum = manifest["minimum_seconds"]
        if type(minimum) not in (int, float) or not 0 < minimum <= duration / 1000:
            raise ValueError("实际整轨未达到本集明订的时长下限，请核对原录音或将缺口报创作者")
    if abs(manifest["frames"] * 1000 - duration * fps) > 1000:
        raise ValueError("分镜总帧数与原声时钟相差超过一帧；请按实际录音排镜")
    cues = report.get("cues")
    if not isinstance(cues, list) or not cues:
        raise ValueError("完整 SRT 的对齐记录缺少字幕")
    sections = re.split(r"\n[ \t]*\n", paths["srt"].read_text(encoding="utf-8-sig").strip())
    if len(sections) != len(cues):
        raise ValueError("SRT 实际条数与对齐记录不符")
    def stamp(ms):
        seconds, millis = divmod(ms, 1000)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"

    previous = 0
    for index, cue in enumerate(cues, 1):
        if not isinstance(cue, dict):
            raise ValueError("字幕记录应含序号、原句和实声时窗")
        a, b = cue.get("start_ms"), cue.get("end_ms")
        if (cue.get("id") != index or not isinstance(cue.get("text"), str) or not cue["text"].strip()
                or type(a) != int or type(b) != int or not previous <= a < b <= duration + 1):
            raise ValueError(f"第 {index} 条字幕的编号、文本或实声时窗无效")
        lines = sections[index - 1].splitlines()
        if (len(lines) < 3 or lines[0].strip() != str(index)
                or lines[1].strip() != f"{stamp(a)} --> {stamp(b)}"
                or "".join("".join(lines[2:]).split()) != "".join(cue["text"].split())):
            raise ValueError(f"第 {index} 条 SRT 的实文或时窗与对齐记录不符")
        previous = b
    group_bounds = {}
    for shot in manifest["shots"]:
        key = shot["group"]
        if key not in group_bounds:
            group_bounds[key] = [shot["start"], shot["end"]]
        group_bounds[key][1] = shot["end"]
    summaries = {}
    first_seen = 1
    covered = 0
    for group in manifest["groups"]:
        group_id = group["id"]
        span = group.get("srt_range")
        if not isinstance(span, list) or len(span) != 2 or any(type(i) != int for i in span):
            raise ValueError(f"{group_id} 需填 srt_range 的首末字幕编号")
        lo, hi = span
        if not first_seen <= lo <= covered + 1 or not max(lo, covered) <= hi <= len(cues):
            raise ValueError(f"{group_id} 字幕范围倒序、遗漏或越界")
        a, b = group_bounds[group_id]
        first, last = cues[lo-1], cues[hi-1]
        if first["end_ms"] * fps <= a * 1000 or last["start_ms"] * fps >= b * 1000:
            raise ValueError(f"{group_id} 的镜组帧窗与所引字幕并未实际相交")
        text = " ".join(escape(cue["text"]) for cue in cues[lo-1:hi])
        summaries[group_id] = (f"SRT {lo}–{hi} · {first['start_ms']/1000:.3f}–"
                               f"{last['end_ms']/1000:.3f} 秒 · {text}")
        first_seen, covered = lo, hi
    if covered != len(cues):
        raise ValueError("镜组没有覆盖到全文 SRT 的最后一条")
    return summaries
