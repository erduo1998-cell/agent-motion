"""Compile spoken beats to a bilingual SRT and burn fixed PingFang SC lines into a clean master."""
import argparse
from dataclasses import dataclass
from difflib import SequenceMatcher
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unicodedata

from PIL import Image, ImageDraw, ImageFont
from stage_runtime import require_stage_job

from align import sha, spoken, stamp, words_and_times

# Detect syntax before punctuation cleanup so a template never turns into ordinary screen text.
TEMPLATE = re.compile(r"[{}｛｝]|\$[A-Za-z_(]|@@?\w+@@?|%\([^)]+\)|%[sdf]\b|%\d*\$[sdf]|"
                      r"<[^<>]+>|\[\[|\]\]|\[[^\]]*(?:填|变量|TODO|NAME)[^\]]*\]|"
                      r"\\[Nnht]|\b(?:TODO|TBD|PLACEHOLDER)\b|待填(?:写)?|待翻译", re.I)
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]")
NUMBER = r"[0-9]+(?:\.[0-9]+)?"
AMBIGUOUS = re.compile(r"(?<=\d)[/:：﹕,，‑–—~～-](?=\d)|(?<![A-Za-z0-9])[−+\-](?=\d)|"
                       r"(?<=[A-Za-z])[’'](?=[A-Za-z])|(?:[A-Za-z]\.){2,}|"
                       r"\d+(?:\.\d+){2,}|(?<![\dA-Za-z])\.\d+|(?<=\d)\s+[/:–—~+-]\s*(?=\d)")


SAFE_WIDTH = .74
ZH_CENTER_Y = .70
ZH_TRACKING_1080 = 4
STYLE_ID = "pingfang-sc-static-beat-v3"


@dataclass(frozen=True)
class Caption:
    start: int
    end: int
    zh: str
    en: str


def single_line(value, label):
    if (not isinstance(value, str) or not value.strip() or len(value.splitlines()) != 1
            or any((unicodedata.category(c).startswith("C") or unicodedata.category(c) in {"Zl", "Zp"}) for c in value)):
        raise ValueError(f"{label} 应为非空的单行文字")
    if TEMPLATE.search(unicodedata.normalize("NFKC", value)):
        raise ValueError(f"{label} 含变量、控制标记或待填内容")
    return value.strip()


def display_text(raw, language, readings=()):
    value = single_line(raw, language)
    for entry in readings:
        source, display = entry["source"], single_line(entry["display"], language)
        if (not isinstance(source, str) or value.count(source) != 1
                or not any(unicodedata.category(c)[0] in "PS" for c in source)
                or any(not (c.isalnum() or c.isspace() or unicodedata.category(c).startswith("M"))
                       for c in display)):
            raise ValueError(f"{language} 的符号读法须对应唯一原词并用无标点文字表示")
        value = value.replace(source, display, 1)
    value = unicodedata.normalize("NFKC", value)
    # Numbers such as 3.5% retain both the decimal and the percentage.
    def number(match):
        numeral = match[1].replace(".", "点" if language == "zh" else " point ")
        if not match[2]:
            return numeral
        return "百分之" + numeral if language == "zh" else numeral + " percent"

    if AMBIGUOUS.search(value):
        raise ValueError(f"{language} 的数值、缩写或撇号需要明确无符号读法")
    value = re.sub(r"(" + NUMBER + r")(\s*%)?", number, value)
    if any(unicodedata.category(c).startswith("S") or c in "%#&*@/\\_" for c in value):
        raise ValueError(f"{language} 含有语义的符号，须译出含义或提供对应读法")
    value = " ".join("".join(" " if unicodedata.category(c).startswith("P") else c for c in value).split())
    if not any(c.isalnum() for c in value):
        raise ValueError(f"{language} 清理后没有可显示的字")
    if language == "en" and (HAN.search(value) or not re.search("[a-zA-Z]", value) and not value.replace(" ", "").isdecimal()):
        raise ValueError("每个节拍均需对应英文译文")
    return value


def verify_clock(srt, alignment):
    content = srt.read_text(encoding="utf-8-sig").strip()
    blocks = re.split(r"\n[ \t]*\n", content)
    cues = alignment["cues"]
    if (alignment.get("srt_sha256") != sha(srt) or not cues or len(cues) != len(blocks)):
        raise ValueError("冻结 SRT、对齐记录的指纹或条数不符")
    previous = 0
    for index, (block, cue) in enumerate(zip(blocks, cues), 1):
        lines = block.splitlines()
        a, b = cue["start_ms"], cue["end_ms"]
        if (type(a) != int or type(b) != int or not previous <= a < b <= alignment["duration_ms"] + 1
                or cue["id"] != index or lines[:2] != [str(index), f"{stamp(a)} --> {stamp(b)}"]
                or "".join("".join(lines[2:]).split()) != "".join(cue["text"].split())):
            raise ValueError(f"第 {index} 条中文或实声起止时间与 SRT 不符")
        previous = b


def observed_positions(alignment, observations):
    if not observations:
        raise ValueError("句内分拍需要同版词时间，提供 --observations 或该句实声 words")
    record = json.loads(observations.read_bytes())
    if (alignment.get("observation_sha256") != sha(observations)
            or not record.get("audio_sha256") or alignment.get("audio_sha256") != record["audio_sha256"]):
        raise ValueError("词时间与该版录音或对齐记录不符")
    actual, times = words_and_times(record)
    source = "".join(spoken(cue["text"]) for cue in alignment["cues"])
    accepted = {(d["source_index"], d["expected"], d["observed"]): d for d in alignment.get("recognition_differences", [])}
    positions = []
    for op, a, b, i, j in SequenceMatcher(None, source, actual, autojunk=False).get_opcodes():
        if op == "equal":
            positions.extend(times[i:j])
        elif op == "replace" and (a, source[a:b], actual[i:j]) in accepted:
            positions.extend(times[i:j] if b-a == j-i else [(times[i][0], times[j-1][1])] * (b-a))
        elif op == "delete" and source[a:b] == "儿" and positions and (a, source[a:b], "") in accepted:
            rec = accepted[(a, source[a:b], "")]
            span = positions[-1]
            if (rec.get("start_ms"), rec.get("end_ms")) != span:
                raise ValueError("对齐记录中的儿化音时间窗与实声前字不符")
            positions.append(span)
        else:
            raise ValueError("对齐记录未确认该处识别差异，无法据此拆拍")
    return positions


def words_in_cue(cue):
    words = cue["words"]
    if not isinstance(words, list) or "".join(spoken(w["text"]) for w in words) != spoken(cue["text"]):
        raise ValueError("实声 words 未完整覆盖该句")
    positions = []
    previous = cue["start_ms"]
    for w in words:
        a, b = w["start_ms"], w["end_ms"]
        if type(a) != int or type(b) != int or not previous <= a < b <= cue["end_ms"]:
            raise ValueError("实声 words 时窗重叠或越界")
        positions.extend([(a, b)] * len(spoken(w["text"])))
        previous = b
    return positions


def compile_beats(srt, alignment_path, beat_path, observations=None):
    alignment = json.loads(alignment_path.read_bytes())
    verify_clock(srt, alignment)
    spec = json.loads(beat_path.read_bytes())
    if spec.get("srt_sha256") != alignment["srt_sha256"]:
        raise ValueError("译文绑定的 SRT 版本已变")
    groups = [[] for _ in alignment["cues"]]
    previous = 0
    for beat in spec["beats"]:
        cid = beat["cue"]
        if type(cid) != int or not max(1, previous) <= cid <= len(groups):
            raise ValueError("译文的源 cue 编号越界或倒序")
        if set(beat) - {"cue", "zh", "en", "zh_readings", "en_readings", "en_groups"}:
            raise ValueError("译文含未知字段，时间由实声记录给出")
        single_line(beat["zh"], "zh")
        groups[cid-1].append(beat)
        previous = cid
    rows, offset, all_times = [], 0, None
    for cue, beats in zip(alignment["cues"], groups):
        original = cue["text"]
        if (not beats or "".join("".join(b["zh"].split()) for b in beats) != "".join(original.split())):
            raise ValueError(f"SRT {cue['id']} 的中文须按原文完整、依次分拍")
        positions = []
        if len(beats) > 1:
            if "words" in cue:
                positions = words_in_cue(cue)
            else:
                if all_times is None:
                    all_times = observed_positions(alignment, observations)
                positions = all_times[offset:offset+len(spoken(original))]
        offset += len(spoken(original))
        start, cursor = cue["start_ms"], 0
        for index, beat in enumerate(beats):
            cursor += len(spoken(beat["zh"]))
            end, next_start = cue["end_ms"], None
            if index < len(beats)-1:
                if not 0 < cursor < len(positions):
                    raise ValueError("口播分拍点需要落在可辨的语词之间")
                end, next_start = positions[cursor-1][1], positions[cursor][0]
                if not start < end <= next_start < cue["end_ms"]:
                    raise ValueError("分拍点位于同一个实声词窗内部，需调整短句边界")
            if not start < end:
                raise ValueError("实声字幕时窗为空或倒序")
            row = Caption(start, end, display_text(beat["zh"], "zh", beat.get("zh_readings", ())),
                          display_text(beat["en"], "en", beat.get("en_readings", ())))
            # Older author tables may supply English phrase groups. They describe the
            # same translation and do not change the two lines' common display window.
            if "en_groups" in beat:
                parts = beat["en_groups"]
                if (not isinstance(parts, list) or not parts
                        or " ".join(display_text(part, "en") for part in parts) != row.en):
                    raise ValueError("英文短语须按顺序还原完整译文")
            rows.append(row)
            start = next_start
    return rows


def pingfang(size):
    match = subprocess.run(["fc-match", "-f", "%{file}\n%{index}", "PingFang SC:style=Regular"],
                           check=True, capture_output=True, text=True).stdout.splitlines()
    if len(match) == 2:
        font = ImageFont.truetype(match[0], size, index=int(match[1]))
        if font.getname() == ("PingFang SC", "Regular"):
            return font
    raise ValueError("未找到苹方-简常规体 PingFang SC Regular")


class Layout:
    def __init__(self, width, height):
        self.width = width
        self.fonts = [pingfang(max(1, round(width * size/1080))) for size in (42, 32)]
        self.zh_tracking = width * ZH_TRACKING_1080 / 1080
        self.center = round(height * ZH_CENTER_Y)
        self.gap = max(1, round(width * 5/1080))
        # Render only the strip containing the two lines; centering uses final ink bounds per beat.
        self.top = self.center - 2*self.fonts[0].size
        self.height = 3*self.fonts[0].size + 2*self.fonts[1].size + self.gap
        if self.top < 0 or self.top + self.height > height:
            raise ValueError("画幅高度不足以容纳双语字幕")

    def check(self, rows):
        for row in rows:
            self.lines(row)

    @staticmethod
    def line(text, font, tracking=0):
        """Shape Latin and numeric runs intact. Apply extra space only at Han boundaries."""
        runs = []
        start = 0
        previous_han = False
        if tracking:
            for i, char in enumerate(text):
                if unicodedata.category(char).startswith("M"):
                    continue  # Combining marks and variation selectors belong to their base.
                is_han = HAN.fullmatch(char) is not None
                if i and (previous_han or is_han):
                    runs.append(text[start:i])
                    start = i
                previous_han = is_han
        runs.append(text[start:])

        positions, bounds = [], []
        advance = 0.
        for i, run in enumerate(runs):
            if i and not (runs[i-1][-1].isspace() or run[0].isspace()):
                advance += tracking
            positions.append(advance)
            left, top, right, bottom = font.getbbox(run, anchor="ls")
            bounds.append((advance+left, top, advance+right, bottom))
            advance += font.getlength(run)
        left = math.floor(min(box[0] for box in bounds))-1
        top = min(box[1] for box in bounds)-1
        right = math.ceil(max(box[2] for box in bounds))+1
        bottom = max(box[3] for box in bounds)+1
        mask = Image.new("L", (right-left,bottom-top))
        draw = ImageDraw.Draw(mask)
        for x, run in zip(positions,runs):
            # Keep fractional accumulated offsets until each run is rasterized.
            draw.text((x-left,-top),run,font=font,anchor="ls",fill=255)
        ink = mask.getbbox()
        if not ink:
            raise ValueError(f"苹方无法绘制字幕：{text}")
        return mask.crop(ink)

    def lines(self, row):
        lines = []
        for text, font, tracking in zip((row.zh,row.en),self.fonts,(self.zh_tracking,0)):
            mask = self.line(text,font,tracking)
            if mask.width > self.width*SAFE_WIDTH:
                raise ValueError(f"{stamp(row.start)} 单行超出安全宽度，请按词点拆拍或精简英文：{text}")
            if not lines:
                y = self.center-self.top-mask.height//2
            else:
                y = lines[0][1][1]+lines[0][0].height+self.gap
            lines.append((mask, ((self.width-mask.width)//2,y)))
        return lines

    def png(self, lines=()):
        alpha = Image.new("L",(self.width,self.height))
        for shape, pos in lines:
            alpha.paste(shape,pos)
        # Only glyph coverage has opacity; no stroke, shadow, backplate or second layer.
        im = Image.new("RGBA",alpha.size,"white")
        im.putalpha(alpha)
        output = BytesIO()
        im.save(output, format="PNG", compress_level=2)
        return output.getvalue()


def probe(video):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=width,height,avg_frame_rate,r_frame_rate,duration,sample_aspect_ratio",
                                   "-of", "json", str(video)], text=True)
    stream = json.loads(raw)["streams"][0]
    fps = Fraction(stream["avg_frame_rate"])
    if fps <= 0 or fps != Fraction(stream["r_frame_rate"]) or stream.get("sample_aspect_ratio", "1:1") not in {"1:1", "N/A"}:
        raise ValueError("请交恒定帧率、方形像素的合成底片")
    return stream["width"], stream["height"], fps, Fraction(stream["duration"])


def audio_codec(path):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                                   "stream=codec_name", "-of", "default=nw=1:nk=1", str(path)], text=True)
    if not raw.strip():
        raise ValueError("底片没有音轨，请用 --audio 指定完整的同版配音")
    return raw.strip()


def burn(video, output, rows, alignment, audio=None, start_frame=None, end_frame=None, *, camera_preview=False):
    require_stage_job('camera' if camera_preview else 'assembly', output)
    if camera_preview and (audio or start_frame is not None or end_frame is not None):
        raise ValueError("摄影签审使用全片静音预演")
    if video.resolve() == output.resolve():
        raise ValueError("字幕版须另存，保留可盲审的干净底片")
    width, height, fps, duration = probe(video)
    styles = Layout(width, height)
    styles.check(rows)
    if audio and sha(audio) != alignment.get("audio_sha256"):
        raise ValueError("指定的声音文件与冻结对齐版指纹不同")
    if start_frame is None:
        if abs(duration - Fraction(alignment["duration_ms"],1000)) > 1/fps:
            raise ValueError("整集底片与冻结整轨时长不符；预裁片段请给全片帧窗")
        first_frame, stop_frame = 0, round(fps * duration)
    else:
        first_frame, stop_frame = start_frame, end_frame
        if not 0 <= first_frame < stop_frame <= math.ceil(fps*alignment["duration_ms"]/1000) + 1:
            raise ValueError("样片帧窗超出实声全片")
        if round(duration*fps) != stop_frame-first_frame:
            raise ValueError("底片实际长度须等于指定的全片帧窗")
    # Unlike video stream-copy, trimming audio mid-packet requires decoding once.
    codec = None if camera_preview else audio_codec(audio or video)
    select = [] if camera_preview else ["-map", "0:a:0"]
    audio_filter = ""
    copyable = codec in {"aac", "mp3", "alac", "ac3", "eac3"}
    if audio:
        select = ["-map", "2:a:0"]
        if start_frame is not None:
            a, b = float(first_frame/fps), float(stop_frame/fps)
            audio_filter = f";[2:a:0]atrim=start={a:.9f}:end={b:.9f},asetpts=PTS-STARTPTS[a]"
            select = ["-map", "[a]"]
            copyable = False
    encode_audio = ["-c:a", "copy"] if copyable else ["-c:a", "aac", "-b:a", "192k"]
    if camera_preview:
        encode_audio = ["-an"]
    blank = styles.png()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        staged = Path(folder) / "captioned.mp4"
        command = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-f", "image2pipe", "-framerate",
                   str(fps), "-c:v", "png", "-i", "pipe:0"]
        if audio:
            command.extend(["-i", str(audio)])
        command += ["-filter_complex", f"[0:v:0][1:v:0]overlay=x=0:y={styles.top}:eof_action=pass[v]" + audio_filter,
                    "-map", "[v]", *select, "-c:v", "libx264", "-crf", "17", "-preset", "fast",
                    "-pix_fmt", "yuv420p", *encode_audio,
                    "-movie_timescale", str(fps.numerator * 1000), "-movflags", "+faststart", str(staged)]
        process = subprocess.Popen(command, stdin=subprocess.PIPE)
        try:
            frame = first_frame
            for row in rows:
                first = math.ceil(fps * row.start / 1000)
                stop = math.ceil(fps * row.end / 1000)
                if stop <= first:
                    raise ValueError(f"{stamp(row.start)} 的节拍短于可显示的一帧")
                first, stop = max(first_frame, first), min(stop_frame, stop)
                if first >= stop:
                    continue
                for _ in range(frame, first):
                    process.stdin.write(blank)
                picture = styles.png(styles.lines(row))
                for _ in range(first,stop):
                    process.stdin.write(picture)
                frame = stop
            process.stdin.write(blank)
            process.stdin.close()
            if process.wait():
                raise ValueError("FFmpeg 字幕烧录失败，请核输入视频与音频编码")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            if not process.stdin.closed:
                process.stdin.close()
        os.replace(staged, output)
    local = []
    origin = 1000*first_frame/fps
    length = round(1000*(stop_frame-first_frame)/fps)
    for row in rows:
        if first_frame < math.ceil(fps*row.end/1000) and math.ceil(fps*row.start/1000) < stop_frame:
            local.append(Caption(max(0, round(row.start-origin)), min(length,round(row.end-origin)), row.zh, row.en))
    return local, {"source_frame_window":[first_frame,stop_frame], "width":width, "height":height,
                   "fps":str(fps), "font":"PingFang SC Regular", "font_sizes_px":[font.size for font in styles.fonts],
                   "style_id":STYLE_ID, "safe_width_ratio":SAFE_WIDTH, "alignment_x":"full-line ink center",
                   "zh_center_y_ratio":ZH_CENTER_Y, "zh_center_y_px":styles.center, "visible_gap_px":styles.gap,
                   "color":"#FFFFFF", "stroke_px":0, "shadow":False, "backplate":False,
                   "display_mode":"complete bilingual beat", "clock":"frozen SRT; observed words for split cues",
                   "zh_tracking_px":styles.zh_tracking, "en_tracking_px":0,
                   "rendered_beats":len(local), "total_beats":len(rows)}


def srt_text(rows):
    return "".join(f"{i}\n{stamp(r.start)} --> {stamp(r.end)}\n{r.zh}\n{r.en}\n\n"
                   for i, r in enumerate(rows, 1))


def write_srt(rows, output, *, camera_preview=False):
    require_stage_job('camera' if camera_preview else 'assembly', output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        tmp = Path(folder) / "render.srt"
        tmp.write_bytes(srt_text(rows).encode("utf-8"))
        os.replace(tmp, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("srt", "alignment", "beats"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--observations", type=Path)
    parser.add_argument("--srt-out", type=Path)
    parser.add_argument("--video", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--audio", type=Path, help="同版完整音轨，未指定时沿用输入视频的音轨")
    parser.add_argument("--start-frame", type=int, help="已预裁底片在全片中的零起起帧")
    parser.add_argument("--end-frame", type=int, help="已预裁底片的终帧，不含此帧")
    parser.add_argument("--receipt", type=Path, help="该次实际烧录的输入、输出指纹及字号")
    parser.add_argument("--camera-preview", action="store_true", help="在摄影工作单生成全片静音双语审查预演")
    args = parser.parse_args()
    if args.camera_preview and (not all((args.video, args.output, args.srt_out, args.receipt))
                                or args.audio or args.start_frame is not None or args.end_frame is not None):
        parser.error("--camera-preview 须交全片静音 --video --output --srt-out --receipt")
    if (args.start_frame is None) != (args.end_frame is None):
        parser.error("预裁底片请同时给 --start-frame 和 --end-frame")
    if (args.start_frame is not None or args.audio or args.receipt) and not args.video:
        parser.error("样片帧窗、指定音轨和回执适用于 --video 实际烧录")
    if bool(args.video) != bool(args.output):
        parser.error("--video 和 --output 需成对使用")
    inputs = [p.resolve() for p in (args.srt,args.alignment,args.beats,args.observations,args.video,args.audio) if p]
    outputs = [p.resolve() for p in (args.srt_out,args.output,args.receipt) if p]
    require_stage_job('camera' if args.camera_preview else 'assembly', *outputs)
    if set(inputs) & set(outputs) or len(set(outputs)) != len(outputs):
        parser.error("导出路径不能覆盖输入或另一份交件")
    rows = compile_beats(args.srt,args.alignment,args.beats,args.observations)
    Layout(1080,1920).check(rows)
    if args.video:
        rows, receipt = burn(args.video, args.output, rows, json.loads(args.alignment.read_bytes()),
                             args.audio, args.start_frame, args.end_frame, camera_preview=args.camera_preview)
        if args.receipt:
            inputs = {"clean_video":args.video, "captioned_video":args.output, "alignment":args.alignment,
                      "srt":args.srt, "beats":args.beats, "audio":args.audio, "observations":args.observations}
            receipt["sha256"] = {key:sha(path) for key,path in inputs.items() if path}
            receipt["sha256"]["display_srt"] = sha256(srt_text(rows).encode("utf-8")).hexdigest()
            args.receipt.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=args.receipt.parent) as folder:
                tmp = Path(folder)/"receipt.json"
                tmp.write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
                os.replace(tmp,args.receipt)
    if args.srt_out:
        write_srt(rows,args.srt_out, camera_preview=args.camera_preview)
    print(f"{len(rows)} 个实声节拍，苹方-简，中文在上、英文在下，各一行")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, IndexError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"字幕未通过：{error}")
