"""独立旁白轨。取自本项目登月 v4 的中英 A 版排印，时间和留空由当期声音剪辑确定。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unicodedata

from PIL import Image, ImageFilter

from 原版.typography_final import BASELINES, make_typesetter


HERE = Path(__file__).resolve().parent
LETTERING = HERE / "interview.py"


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", *map(str, args)], check=True)


def streams(path):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", path,
    ]))["streams"]


def picture_format(stream):
    fps = Fraction(stream["avg_frame_rate"])
    count = int(stream["nb_frames"])
    if fps <= 0 or count <= 0 or fps != Fraction(stream["r_frame_rate"]):
        raise ValueError("请先锁定恒定帧率的剪辑母片")
    if Fraction(stream["duration_ts"]) * Fraction(stream["time_base"]) != count / fps:
        raise ValueError("母片帧数与时间基不一致，请先检查定稿")
    return (stream["width"], stream["height"]), fps, count


def read_input(cue_path, layout, total):
    cues = json.loads(cue_path.read_text(encoding="utf-8"))

    def spans(key, fields):
        rows = sorted(layout.get(key, []))
        end = 0
        for row in rows:
            if (len(row) != fields or any(type(n) is not int for n in row)
                    or not end <= row[0] < row[1] <= total):
                raise ValueError(f"无效或重叠的 {key} 区间: {row}")
            end = row[1]
        return rows

    ink = spans("ink_ranges", 2)
    narration = spans("narration_ranges", 2)
    if not narration:
        raise ValueError("需要独立的旁白区间 narration_ranges。无旁白时无需生成字幕轨")
    if not isinstance(cues, list) or not cues:
        raise ValueError("已有旁白区间，请提供对应的双语提示点")
    if layout.get("vertical_offsets") or layout.get("ink_offset", 0) != 0:
        raise ValueError("字幕应固定在下沿，请调整画面构图")
    if not 0.88 <= layout.get("english_baseline", 2110) / 2160 < 1:
        raise ValueError("请把统一基线放在下沿")
    blank = spans("blank_ranges", 2)
    outside = []
    end = 0
    for number, cue in enumerate(cues, 1):
        start, stop = cue["start"], cue["end"]
        if (type(start) is not int or type(stop) is not int
                or not end <= start < stop <= total
                or any(start < last and first < stop for first, last in blank)):
            raise ValueError(f"字幕 {number} 时码重叠、超范围或碰到留空区间")
        if not any(a <= start and stop <= b for a, b in narration):
            outside.append(f"第{number}条 [{start},{stop})")
        for lang in ("zh", "en"):
            line = cue[lang]
            categories = "LMNPS"
            if not line.strip() or any(
                c != " " and unicodedata.category(c)[0] not in categories for c in line
            ):
                raise ValueError(f"字幕 {number} 的 {lang} 应为有效单行文字")
        if type(cue.get("x_offset", 0)) is not int:
            raise ValueError(f"字幕 {number} 的水平偏移参数无效")
        end = stop
    if outside:
        raise ValueError(f"{len(outside)} 条字幕越出旁白范围，检查原声、对白或跨界句 " + "，".join(outside[:12]))
    for a, b in narration:
        if not any(a <= cue["start"] and cue["end"] <= b for cue in cues):
            raise ValueError(f"旁白区间 [{a},{b}) 没有对应字幕")
    return cues, ink


def timeline(cues, ink, total):
    changes = sorted({point for row in ink for point in row[:2]})
    states = []
    tail = 0
    for cue in cues:
        start, end = cue["start"], cue["end"]
        if start > tail:
            states.append([tail, start, None, "white", 0])
        points = [start, *(p for p in changes if start < p < end), end]
        for a, b in zip(points, points[1:]):
            dark = any(first <= a < last for first, last in ink)
            states.append([a, b, cue, "ink" if dark else "white", 0])
        tail = end
    if tail < total:
        states.append([tail, total, None, "white", 0])
    return states


def load_type(option=None):
    from 样式 import active
    option = option or active()
    spec = importlib.util.spec_from_file_location("episode_interview_type", LETTERING)
    lettering = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lettering)
    z, e = option["sizes"]
    for key, size in {"zh": z, "en": e, "mixed": z + 6}.items():
        path, index = option["en" if key=="mixed" else key]
        lettering.FONTS[key] = (path, index, size)
    return make_typesetter(lettering, option["tracking"])


def write_srt(path, cues, language, fps):
    def stamp(frame):
        mins, ms = divmod(round(1000 * frame / fps), 60000)
        hrs, mins = divmod(mins, 60)
        sec, ms = divmod(ms, 1000)
        return f"{hrs:02}:{mins:02}:{sec:02},{ms:03}"

    def line(cue):
        return cue["zh"] + "\n" + cue["en"] if language == "both" else cue[language]

    parts = (f'{n}\n{stamp(cue["start"])} --> {stamp(cue["end"])}\n{line(cue)}\n'
             for n, cue in enumerate(cues, 1))
    path.write_text("\n".join(parts), encoding="utf-8")


def place_frame(image, x_offset, scale, english_baseline):
    left, top, right, bottom = image.getbbox()
    lettering = image.crop((left, top, right, bottom))
    if scale != 1:
        scaled_size = tuple(max(1, round(length * scale)) for length in lettering.size)
        lettering = lettering.resize(scaled_size, Image.Resampling.LANCZOS)
    center = image.width / 2
    position = (round(center + (left - center) * scale) + x_offset,
                round(english_baseline + (top - BASELINES["en"]) * scale))
    placed = Image.new("RGBA", image.size)
    placed.alpha_composite(lettering, position)
    return placed


def encode(states, render_frame, size, fps, count, work, prefix, scale, english_baseline):
    # Keep the approved typography on its 2160-high design grid, even on smaller masters.
    width, height = size
    design = (round(width * 2160 / height), 2160)

    def raster(item):
        i, (_, _, cue, style, offset) = item
        image = render_frame(cue, style, design, offset)
        if cue is not None:
            x_offset = cue.get("x_offset", 0)
            if x_offset or scale != 1 or english_baseline != BASELINES["en"]:
                image = place_frame(image, x_offset, scale, english_baseline)
        if size != design:
            image = image.resize(size, Image.Resampling.LANCZOS)
        image.save(work / f"{i:05d}.png", compress_level=1)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for _ in pool.map(raster, enumerate(states)):
            pass
    if prefix == 'portable':
        return encode_portable(states, work, fps, size, count, work / 'subtitle.mov')
    encoded, counts, movie = (work / name for name in ("states.mov", "counts.txt", "subtitle.mov"))
    counts.write_text("".join(f"{b-a}\n" for a, b, *_ in states), encoding="utf-8")
    ffmpeg("-framerate", fps, "-i", work / "%05d.png", "-frames:v", len(states),
           "-an", "-c:v", "prores_ks", "-profile:v", "4", "-pix_fmt", "yuva444p10le",
           "-alpha_bits", "8", "-qscale:v", "7", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-colorspace", "bt709", "-threads", 7, encoded)
    if prefix:
        flags = [f"-I{prefix / 'include'}", f"-L{prefix / 'lib'}",
                 f"-Wl,-rpath,{prefix / 'lib'}", "-lavformat", "-lavcodec", "-lavutil"]
    else:
        flags = shlex.split(subprocess.check_output(
            ["pkg-config", "--cflags", "--libs", "libavformat", "libavcodec", "libavutil"], text=True
        ))
    repeat = work / "repeat_packets"
    subprocess.run(["cc", str(HERE / "repeat_packets.c"), *flags, "-o", str(repeat)], check=True)
    subprocess.run([repeat, encoded, counts, movie, str(count)], check=True)
    output, = streams(movie)
    if (picture_format(output) != (size, fps, count) or int(output["start_pts"]) != 0
            or output["codec_tag_string"] != "ap4h" or not output["pix_fmt"].startswith("yuva")):
        raise ValueError("透明 MOV 未通过尺寸、帧率、帧数、零起点或 Alpha 校验")
    return movie


def encode_portable(states, work, fps, size, count, movie):
    # Repeat the actual PNG packets to preserve fractional frame rates without a C toolchain.
    args=["ffmpeg","-v","error","-f","image2pipe","-framerate",str(fps),"-c:v","png",
          "-i","pipe:0","-frames:v",str(count),"-an","-c:v","prores_ks","-profile:v","4",
          "-pix_fmt","yuva444p10le","-alpha_bits","8","-qscale:v","7","-threads","4",
          "-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709",str(movie)]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        for i,(a,b,*_) in enumerate(states):
            data=(work / f"{i:05d}.png").read_bytes()
            for _ in range(b-a):
                proc.stdin.write(data)
        proc.stdin.close()
        if proc.wait():raise ValueError("FFmpeg 透明轨编码失败")
    output, = streams(movie)
    if (picture_format(output) != (size, fps, count) or int(output["start_pts"]) != 0
        or output["codec_tag_string"] != "ap4h" or not output["pix_fmt"].startswith("yuva")):
        raise ValueError("透明轨帧率、帧数或 Alpha 不正确")
    return movie


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="剪辑锁定后用于对位的母片")
    parser.add_argument("--cues", required=True, type=Path, help="校对好的中英提示点 JSON")
    parser.add_argument("--layout", required=True, type=Path, help="当期旁白区间、炭黑字区间 JSON")
    parser.add_argument("--check-only", action="store_true", help="检查区间、行宽和位置，不渲染文件")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--ffmpeg-prefix", type=Path, default=os.environ.get("FFMPEG_DIR"))
    parser.add_argument("--portable",action="store_true",help="无编译器时使用纯 FFmpeg 透明轨")
    args = parser.parse_args()

    size, fps, count = picture_format(next(s for s in streams(args.source) if s["codec_type"] == "video"))
    layout = json.loads(args.layout.read_text(encoding="utf-8"))
    scale_percent = layout.get("scale_percent", 85)
    english_baseline = layout.get("english_baseline", 2110)
    if type(scale_percent) is not int or not 1 <= scale_percent <= 100:
        parser.error("scale_percent 应为 1 到 100 的整数")
    if type(english_baseline) is not int or not 12 <= english_baseline <= 2148:
        parser.error("english_baseline 应位于 2160 高设计坐标的安全边界内")
    scale = scale_percent / 100
    cues, ink = read_input(args.cues, layout, count)
    states = timeline(cues, ink, count)
    render_frame, measure = load_type()
    widths = []
    design_width = round(size[0] * 2160 / size[1])
    for n, cue in enumerate(cues, 1):
        upper, lower, _ = measure(cue["zh"], cue["en"])
        row_width = (max(upper[1].width, lower[1].width) + 32) * scale
        if row_width > design_width * .88:
            raise ValueError(f"字幕 {n} 过长，请按中英语义一起拆分")
        if row_width + 2 * abs(cue.get("x_offset", 0)) > design_width:
            raise ValueError(f"字幕 {n} 水平偏移后越过画面边界")
        widths.append([n, round(upper[2] * scale), round(lower[2] * scale)])
    for start, _, cue, _, shift in states:
        if cue:
            upper, lower, _ = measure(cue["zh"], cue["en"])
            top = english_baseline + (BASELINES["zh"] - BASELINES["en"] + upper[0] + shift) * scale
            bottom = english_baseline + (lower[0] + lower[1].height + shift) * scale
            if not 12 <= top < bottom <= 2148:
                raise ValueError(f"起始帧 {start} 的两行字越过上下安全边界")

    if args.check_only:
        print(f"已检查 {len(cues)} 组字幕，母片 {count} 帧。范围来自剪辑表，未核实语音角色或译文。")
        return
    prefix = args.ffmpeg_prefix
    if args.portable or not shutil.which("cc") or os.name=="nt":
        prefix="portable"
    elif prefix is None and not (shutil.which("pkg-config") and subprocess.run(
        ["pkg-config","--exists","libavformat","libavcodec","libavutil"]).returncode==0):
        homebrew = Path("/opt/homebrew/opt/ffmpeg")
        prefix = homebrew if (homebrew/"include/libavformat").is_dir() else "portable"
    folder = args.output_dir.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    names = ("中英字幕 Alpha.mov", "中文.srt", "英文.srt", "画面状态与测宽.json", "中英.srt")
    if any((folder / name).exists() for name in names):
        parser.error("请用独立输出目录")
    with TemporaryDirectory(prefix=".字幕渲染-", dir=folder) as temporary:
        work = Path(temporary)
        movie = encode(states, render_frame, size, fps, count, work, prefix, scale, english_baseline)
        write_srt(work / names[1], cues, "zh", fps)
        write_srt(work / names[2], cues, "en", fps)
        write_srt(work / names[4], cues, "both", fps)
        (work / names[3]).write_text(json.dumps({
            "source": str(args.source.resolve()), "fps": str(fps), "frames": count,
            "scale_percent": scale_percent, "english_baseline": english_baseline,
            "design_widths": widths, "states": states,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for staged, target in ((movie, names[0]), *((work / name, name) for name in names[1:])):
            staged.replace(folder / target)
    print(f"{len(cues)} 对字幕，{len(states)} 个画面状态，{count} 帧 @ {fps}：{folder / names[0]}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise SystemExit(str(exc))
