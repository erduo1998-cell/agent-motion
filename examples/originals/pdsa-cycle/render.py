"""Render the archived PDSA shot with its editable animation and audio stem."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "共享工程"))
sys.dont_write_bytecode = True
from render_package import make_plan


def render(renderer, output, sample):
    timeline = json.loads((ROOT / "时间线.json").read_text(encoding="utf-8"))
    shot, = timeline["shots"]
    fps = timeline["fps"]
    length = shot["end_f"] - shot["start_f"]
    frames = range(8 * fps, 9 * fps) if sample else range(length)
    package = ROOT / "分包工程" / shot["id"]
    scene_source = runpy.run_path(str(package / "template/render.py"))
    instance = ROOT / "instance.json"
    if instance.is_file():
        labels = json.loads(instance.read_text(encoding="utf-8"))
        for slot, spec in zip(("plan", "do", "study", "act"), scene_source["PDSA_SPECS"]):
            value = labels.get(slot)
            if not isinstance(value, str) or not value.strip() or len(value) > 4:
                raise ValueError(f"{slot} 需要 1–4 个可读字符。")
            spec["zh"] = value
    scene = scene_source[shot["canvas"]]
    if output.exists():
        raise FileExistsError(f"请选择新的输出文件名：{output}")
    if output.suffix.lower() != ".mp4":
        raise ValueError("输出文件须使用 .mp4 扩展名。")
    if not renderer.is_file():
        raise FileNotFoundError(f"找不到渲染器：{renderer}。请先按 README 构建运行时。")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp).resolve()
        plan = make_plan(package, scene(work, length), {}, frames, work)
        video = work / "frames.mp4"
        subprocess.run([renderer, plan, work, video], check=True)
        audio = package / "sound/已混音轨.flac"
        offset = (timeline["trim_in_f"] + frames.start) / fps
        duration = len(frames) / fps
        muxed = work / "result.mp4"
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-i", video,
            "-ss", str(offset), "-t", str(duration), "-i", audio,
            "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "-1",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", muxed,
        ], check=True)
        info = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=nb_frames,r_frame_rate", "-of", "json", muxed,
        ]))
        stream, = info["streams"]
        if int(stream["nb_frames"]) != len(frames) or stream["r_frame_rate"] != f"{fps}/1":
            raise ValueError("渲染帧数或帧率与原时间线不一致。")
        os.link(muxed, output)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="新的 MP4 输出路径")
    parser.add_argument("--renderer", type=Path, default=ROOT / "运行时/evelyn-motion-1440")
    parser.add_argument("--sample", action="store_true", help="只渲染第 8 到 9 秒，检查字母收成环的镜头")
    args = parser.parse_args()
    render(args.renderer.resolve(), args.output.resolve(), args.sample)
