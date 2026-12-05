"""Export the original title and its editable layers, with or without the surrounding edit."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT.parent / "pdsa-cycle"
sys.path.insert(0, str(RUNTIME / "共享工程"))

from render_package import make_plan
from scene import FPS, SequenceReviewer, TITLE_LANDED

LEAD_FRAMES = 387
END_HOLD = 60


def encode_part(source, output, width, height, count, hold=0):
    filters = f"fps={FPS},scale={width}:{height}:flags=lanczos,setsar=1,format=yuv420p"
    if hold:
        filters += f",tpad=stop={hold}:stop_mode=clone"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", source, "-map", "0:v:0", "-an",
        "-map_metadata", "-1", "-vf", filters, "-filter_threads", "3", "-frames:v", str(count),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-threads", "6",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart", output,
    ], check=True)


def verify(video, frames, size):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,nb_frames,r_frame_rate,width,height", "-of", "json", video,
    ]))
    stream, = info["streams"]
    if (stream["codec_type"] != "video" or int(stream["nb_frames"]) != frames
            or stream["r_frame_rate"] != f"{FPS}/1" or (stream["width"], stream["height"]) != size):
        raise ValueError(f"{video.name} 的帧数、帧率或尺寸与工程不一致，请检查素材长度。")


def render(args, content):
    output = args.output.resolve()
    renderer = args.renderer.resolve()
    size = (1440, 1080) if args.size == "native" else (3840, 2880)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="title-", dir=output.parent) as directory:
        work = Path(directory)
        scene = SequenceReviewer(work, content, args.backdrop.resolve())
        frames = range(scene.handoff, scene.handoff + TITLE_LANDED + scene.hold_frames + scene.shrink_frames + 1)
        plan = make_plan(ROOT, scene, {}, frames, work)
        native = work / "native.mp4"
        subprocess.run([renderer, plan, work, native], check=True)
        result = work / "result.mp4"
        if args.title_only:
            encode_part(native, result, *size, len(frames))
            expected_frames = len(frames)
        else:
            lead = work / "lead.mp4"
            title = work / "title.mp4"
            encode_part(args.context.resolve(), lead, *size, LEAD_FRAMES)
            verify(lead, LEAD_FRAMES, size)
            encode_part(native, title, *size, len(frames) + END_HOLD, END_HOLD)
            manifest = work / "cuts.txt"
            manifest.write_text("file 'lead.mp4'\nfile 'title.mp4'\n", encoding="utf-8")
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-f", "concat", "-safe", "1", "-i", manifest,
                "-map", "0:v:0", "-an", "-map_metadata", "-1", "-c:v", "copy", "-movflags", "+faststart", result,
            ], check=True)
            expected_frames = LEAD_FRAMES + len(frames) + END_HOLD
        verify(result, expected_frames, size)
        os.link(result, output)
    print(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="写入一个新 MP4 文件")
    parser.add_argument("--config", type=Path, default=ROOT / "title.json")
    parser.add_argument("--renderer", type=Path, default=RUNTIME / "运行时/evelyn-motion-1440")
    parser.add_argument("--title-only", action="store_true", help="只导出人物散开到题字收小的镜头")
    parser.add_argument("--context", type=Path, default=ROOT / "素材/前段.mp4", help="前段画面，按 30 fps 取前 387 帧")
    parser.add_argument("--backdrop", type=Path, default=ROOT / "素材/无字背景.mp4", help="转场开始的 49 帧背景，也可用静态图片")
    parser.add_argument("--size", choices=["native", "4k"], default="native")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".mp4" or args.output.exists():
        parser.error("请选择尚不存在的 .mp4 输出文件。")
    if not args.renderer.is_file():
        parser.error("找不到原渲染器。请按 README 先构建 1440 版，或用 --renderer 指向它。")
    if not args.backdrop.is_file() or (not args.title_only and not args.context.is_file()):
        parser.error("找不到所选的前段画面或转场背景。")
    content = json.loads(args.config.read_text(encoding="utf-8"))
    if any(not content[key].strip() for key in ("mark", "brought_by", "efficiency")):
        parser.error("三个标题文字都需要填写。")
    if (type(content["hold_frames"]) is not int or content["hold_frames"] < 0 or
            type(content["shrink_frames"]) is not int or content["shrink_frames"] < 1 or
            not 0 < content["final_scale"] <= 1):
        parser.error("停留帧数须为非负整数，收小帧数须为正整数，末尾比例须在 0 到 1 之间。")
    for font, _, _ in content["fonts"].values():
        if not Path(font).is_file():
            parser.error(f"找不到字体 {font}。请在配置中选择本机可用字体。")
    render(args, content)


if __name__ == "__main__":
    main()
