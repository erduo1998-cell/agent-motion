"""从同版全片初拍截出旁白句段的静音原速画面，并列出原句与全片时间。"""
import argparse
from bisect import bisect_left, bisect_right
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

# Use the producer's SRT clock and hash convention.
sys.dont_write_bytecode = True
from align import sha, stamp


def aligned_cues(srt, alignment):
    report = json.loads(alignment.read_bytes())
    if sha(srt) != report["srt_sha256"]:
        raise ValueError("SRT 的指纹与本版实声对齐记录不符")
    cues, duration = report["cues"], report["duration_ms"]
    sections = re.split(r"\n[ \t]*\n", srt.read_text(encoding="utf-8-sig").strip())
    if not cues or len(sections) != len(cues):
        raise ValueError("SRT 与对齐记录条数不同或缺少原句")
    previous = 0
    for number, (cue, section) in enumerate(zip(cues, sections), 1):
        start, end = cue["start_ms"], cue["end_ms"]
        lines = section.splitlines()
        if (cue["id"] != number or not previous <= start < end <= duration
                or len(lines) < 3 or lines[0].strip() != str(number)
                or lines[1].strip() != f"{stamp(start)} --> {stamp(end)}"
                or "".join("".join(lines[2:]).split()) != "".join(cue["text"].split())):
            raise ValueError(f"SRT 第 {number} 条与实声对齐记录不一致")
        previous = end
    return cues, duration


def frame_clock(video):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames", "-show_entries",
        "stream=time_base,duration_ts:frame=best_effort_timestamp", "-of", "json", str(video),
    ])
    data = json.loads(result)
    if not data["streams"] or not data.get("frames"):
        raise ValueError("缺少可读取的全片画面")
    stream = data["streams"][0]
    tick_ms = 1000 * Fraction(stream["time_base"])
    starts = [int(frame["best_effort_timestamp"]) * tick_ms for frame in data["frames"]]
    end = int(stream["duration_ts"]) * tick_ms
    if starts[0] != 0 or starts[-1] >= end or any(a >= b for a, b in zip(starts, starts[1:])):
        raise ValueError("请选择从全片 0 秒起算、具有递增显示时间的粗拍导出")
    return starts, end


def window(value):
    match = re.fullmatch(r"([1-9]\d*)(?:-([1-9]\d*))?", value)
    if not match:
        raise argparse.ArgumentTypeError("用 28 或 28-29 指定完整 SRT 的编号")
    first, last = match.groups()
    if last and int(first) > int(last):
        raise argparse.ArgumentTypeError("起始编号须小于或等于结束编号")
    return int(first), int(last or first)


def build(args):
    cues, duration = aligned_cues(args.srt, args.alignment or args.srt.with_name("alignment.json"))
    spans = list(dict.fromkeys(args.cue))
    if max(end for _, end in spans) > len(cues) or args.pad_ms < 0:
        raise ValueError("字幕编号越界或前后余量小于零")
    frames, film_end = frame_clock(args.video)
    if abs(film_end - duration) > max(film_end - frames[-1], 1):
        raise ValueError("全片画面与实声整轨时长相差超过一帧，请检查版本或导出范围")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
        raise ValueError("输出目录已含内容，请选择新的审片目录")
    rows = ["# 按实声句段审看画面", "", f"画面来自 `{args.video.resolve()}`。",
            f"全文 SRT 为 `{args.srt.resolve()}`，共 {len(cues)} 条。",
            "各片段以原速静音输出。对照画面记录场内动作首次可见、结果成立或跨场新地点可辨的全片帧。"
            "表中时窗对应整条原句，词点以当集实测对齐为准。", ""]
    with tempfile.TemporaryDirectory(dir=args.out.parent) as temp:
        stage = Path(temp) / "review"
        stage.mkdir()
        for lo, hi in spans:
            start = max(0, cues[lo - 1]["start_ms"] - args.pad_ms)
            end = min(film_end, cues[hi - 1]["end_ms"] + args.pad_ms)
            first = bisect_right(frames, start) - 1
            stop = bisect_left(frames, end)
            offset = frames[first]
            filename = f"cue-{lo:03d}-{hi:03d}.mp4"
            subprocess.run([
                "ffmpeg", "-v", "error", "-nostdin", "-xerror", "-i", str(args.video),
                "-map", "0:v:0", "-an", "-sn", "-dn", "-vf",
                f"trim=start_frame={first}:end_frame={stop},setpts=PTS-STARTPTS",
                "-fps_mode", "passthrough", "-enc_time_base", "demux", "-c:v", "libx264",
                "-preset", "fast", "-crf", "18", "-movflags", "+faststart", str(stage / filename),
            ], check=True)
            rows.extend([f"## SRT {lo}–{hi}", "", f"[原速画面]({filename})，全片零起帧 {first}–{stop-1}，"
                         f"片头对应全片 {float(offset / 1000):.3f} 秒。", "",
                         "| SRT | 全片起止（秒） | 片内起止（秒） | 原句 |", "| --- | --- | --- | --- |"])
            for cue in cues[lo - 1:hi]:
                a, b = cue["start_ms"], cue["end_ms"]
                words = cue["text"].replace("|", "\\|").replace("\n", " ")
                rows.append(f"| {cue['id']} | {a/1000:.3f}–{b/1000:.3f} | "
                            f"{float((a-offset)/1000):.3f}–{float((b-offset)/1000):.3f} | {words} |")
            rows.append("")
        (stage / "index.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
        stage.rename(args.out)
    return args.out / "index.md"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True, help="与该版整轨同步的完整粗拍 MP4")
    parser.add_argument("--srt", type=Path, required=True)
    parser.add_argument("--alignment", type=Path, help="默认为 SRT 同目录 alignment.json")
    parser.add_argument("--cue", type=window, action="append", required=True, help="如 12 或 28-29，可重复")
    parser.add_argument("--pad-ms", type=int, default=500, help="句段两侧保留的毫秒数")
    parser.add_argument("--out", type=Path, required=True, help="新目录或空目录")
    arguments = parser.parse_args()
    try:
        print(build(arguments))
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"审片窗口生成失败：{error}\n")
