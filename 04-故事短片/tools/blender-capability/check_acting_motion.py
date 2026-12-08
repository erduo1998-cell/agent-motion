"""机械核验连续动作流畅度、灯光/天气柔和过渡曲线与全片逐帧硬切/卡顿雷达。

宿主机用法：
  # 1) 查实演 .blend 曲线（禁止 CONSTANT 阶梯跳变位移/旋转、禁止灯光/天气 1 帧硬切）
  python3 tools/blender-capability/check_acting_motion.py episodes/SLUG --takes acting/v1/takes.json
  python3 tools/blender-capability/check_acting_motion.py episodes/SLUG --blend acting/v1/S2.blend

  # 2) 全片逐帧硬切与卡顿雷达（2 秒扫完 5000 帧，零抽帧盲区；可选自动导出异常点前后 5 帧连续条）
  python3 tools/blender-capability/check_acting_motion.py --scan-video camera/v1/preview.mp4 --strips-dir /tmp/radar_strips
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True

TRANSFORM_SUFFIXES = (
    "location",
    "rotation_euler",
    "rotation_quaternion",
    "rotation_axis_angle",
    "scale",
)
LIGHT_WEATHER_TOKENS = ("energy", "color", "strength", "mood", "weather", "exposure")
SKIP_OBJ_TOKENS = ("guide", "helper", "tag", "label", "marker", "cam_", "camera")


def _action_fcurves(anim_data):
    action = getattr(anim_data, "action", None)
    if not action:
        return []
    if hasattr(action, "fcurves"):
        return list(action.fcurves)
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    bag = action_get_channelbag_for_slot(action, anim_data.action_slot)
    return list(bag.fcurves) if bag else []


def _is_visible_at(obj, frame, hide_curve):
    if hide_curve is not None:
        return float(hide_curve.evaluate(frame)) < 0.5
    return not obj.hide_render


def inspect_blend_in_blender():
    import bpy

    violations = []
    light_snaps = []
    inspected_objects = 0

    # 1. Check continuous motion curves on animated objects & armatures (block stepped CONSTANT teleporting).
    for obj in bpy.data.objects:
        if obj.type not in {"MESH", "EMPTY", "ARMATURE", "CURVE"}:
            continue
        name_l = obj.name.lower()
        if any(tok in name_l for tok in SKIP_OBJ_TOKENS):
            continue
        ad = obj.animation_data
        if not ad or not ad.action:
            continue
        fcurves = _action_fcurves(ad)
        if not fcurves:
            continue
        inspected_objects += 1
        hide_curve = next((fc for fc in fcurves if fc.data_path == "hide_render" and not fc.mute), None)

        stepped_hits = []
        for fc in fcurves:
            if fc.mute:
                continue
            dp = fc.data_path
            if not any(dp == suf or dp.endswith("." + suf) for suf in TRANSFORM_SUFFIXES):
                continue
            pts = sorted(fc.keyframe_points, key=lambda kp: kp.co.x)
            if len(pts) < 3:
                continue
            jumps = []
            for a, b in zip(pts, pts[1:]):
                if a.interpolation != "CONSTANT":
                    continue
                df = b.co.x - a.co.x
                dy = abs(b.co.y - a.co.y)
                if 1.01 < df <= 120.0 and dy >= 1e-3:
                    mid_frame = (a.co.x + b.co.x) * 0.5
                    if _is_visible_at(obj, a.co.x, hide_curve) and _is_visible_at(obj, mid_frame, hide_curve):
                        jumps.append((round(a.co.x, 1), round(b.co.x, 1), round(dy, 4)))
            if len(jumps) >= 2:
                stepped_hits.append({
                    "data_path": dp,
                    "index": fc.array_index,
                    "jump_count": len(jumps),
                    "sample_range": [jumps[0][0], jumps[-1][1]],
                })

        if stepped_hits:
            first = stepped_hits[0]
            violations.append({
                "object": obj.name,
                "channels": len(stepped_hits),
                "sample": first,
                "message": (
                    f"{obj.name} 的 {first['data_path']} 在 f{first['sample_range'][0]}–f{first['sample_range'][1]} "
                    f"存在 {first['jump_count']} 处可见 CONSTANT 阶梯跳变（画面会一卡一卡瞬移），"
                    "连续位移/车轮转动/肢体动作必须改用 BEZIER 或 LINEAR 连续插值"
                ),
            })

    # 2. Check lighting / world / mood transitions (block abrupt 1-3 frame hard-cut lighting snaps).
    def check_light_fcurves(owner_name, fcurves, *, is_light_obj=False):
        for fc in fcurves:
            if fc.mute:
                continue
            dp = fc.data_path
            dp_l = dp.lower()
            if is_light_obj and dp == "hide_render":
                pts = sorted(fc.keyframe_points, key=lambda kp: kp.co.x)
                for a, b in zip(pts, pts[1:]):
                    if abs(b.co.y - a.co.y) >= 0.5 and 1.0 <= (b.co.x - a.co.x) <= 120.0:
                        light_snaps.append({
                            "owner": owner_name,
                            "data_path": dp,
                            "frames": [round(a.co.x, 1), round(b.co.x, 1)],
                            "message": (
                                f"灯光对象 {owner_name} 在 f{round(a.co.x,1)}–f{round(b.co.x,1)} 用 hide_render 硬切开关，"
                                "请改用 light.energy 在 12–30 帧内做 BEZIER 柔和渐亮/渐暗过渡"
                            ),
                        })
                        break
                continue
            if not any(tok in dp_l for tok in LIGHT_WEATHER_TOKENS):
                continue
            pts = sorted(fc.keyframe_points, key=lambda kp: kp.co.x)
            if len(pts) < 2:
                continue
            vals = [kp.co.y for kp in pts]
            span = max(vals) - min(vals)
            if span < 0.25:
                continue
            for a, b in zip(pts, pts[1:]):
                df = b.co.x - a.co.x
                dy = abs(b.co.y - a.co.y)
                # Flag abrupt lighting/mood cliff: >=55% of full range jumped via CONSTANT or within <=3 frames.
                if dy >= max(0.25, span * 0.55) and (a.interpolation == "CONSTANT" or df <= 3.0):
                    light_snaps.append({
                        "owner": owner_name,
                        "data_path": dp,
                        "frames": [round(a.co.x, 1), round(b.co.x, 1)],
                        "message": (
                            f"{owner_name} 的 {dp} 在 f{round(a.co.x,1)}–f{round(b.co.x,1)} 发生硬切跳变"
                            f"（{a.co.y:.2f} → {b.co.y:.2f}，插值 {a.interpolation}），"
                            "同场灯光与天气情绪切换须用 BEZIER 在 12–30 帧（0.4–1.0 秒）内柔和过渡"
                        ),
                    })
                    break

    for obj in bpy.data.objects:
        if obj.type == "LIGHT" and obj.animation_data:
            check_light_fcurves(obj.name, _action_fcurves(obj.animation_data), is_light_obj=True)
        elif obj.animation_data:
            # Check custom mood/weather controllers on empties/rigs
            mood_fcs = [fc for fc in _action_fcurves(obj.animation_data)
                        if any(t in fc.data_path.lower() for t in ("mood", "weather"))]
            if mood_fcs:
                check_light_fcurves(obj.name, mood_fcs)
    for light in bpy.data.lights:
        if light.animation_data:
            check_light_fcurves(light.name, _action_fcurves(light.animation_data))
    for world in bpy.data.worlds:
        if world.animation_data:
            check_light_fcurves(world.name, _action_fcurves(world.animation_data))
        if world.use_nodes and world.node_tree and world.node_tree.animation_data:
            check_light_fcurves(world.name, _action_fcurves(world.node_tree.animation_data))

    return {
        "inspected_animated_objects": inspected_objects,
        "violations": violations,
        "light_snaps": light_snaps,
    }


def inspect_blend_file(blend_path):
    blend_path = Path(blend_path)
    blender = shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
    if not Path(blender).is_file():
        raise ValueError("未找到可用的 Blender 执行程序，无法核验实演动作连续性")
    script = Path(__file__).resolve()
    cmd = [
        blender, "-b", "--factory-startup", "--disable-autoexec", str(blend_path),
        "--python-exit-code", "1", "-P", str(script), "--", "--inspect-blend",
    ]
    run = subprocess.run(cmd, capture_output=True, text=True)
    marker = "ACTING_MOTION_JSON:"
    payload = None
    for line in run.stdout.splitlines():
        if line.startswith(marker):
            payload = json.loads(line[len(marker):])
            break
    if payload is None:
        detail = (run.stderr or run.stdout).strip()[-1000:]
        raise ValueError(f"{blend_path.name} 动作连续性检测失败：{detail}")
    problems = []
    if payload["violations"]:
        msgs = "；".join(v["message"] for v in payload["violations"][:5])
        extra = f"（共 {len(payload['violations'])} 个对象异常）" if len(payload["violations"]) > 5 else ""
        problems.append(f"连续动作异常{extra}：{msgs}")
    if payload.get("light_snaps"):
        msgs = "；".join(v["message"] for v in payload["light_snaps"][:5])
        extra = f"（共 {len(payload['light_snaps'])} 处硬切）" if len(payload["light_snaps"]) > 5 else ""
        problems.append(f"灯光/天气硬切{extra}：{msgs}")
    if problems:
        raise ValueError(f"{blend_path.name} 未通过连续动作与柔和过渡机检：" + " | ".join(problems))
    return payload


def scan_video_continuity(video_path, *, cut_threshold=10.0, strips_dir=None):
    """Scan every frame of an MP4 for hard cuts / lighting flashes (zero sampling blind spots)."""
    video_path = Path(video_path).resolve()
    if not video_path.is_file():
        raise ValueError(f"视频文件不存在：{video_path}")
    probe = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=avg_frame_rate,nb_frames,duration", "-of", "json", str(video_path)],
        text=True,
    ))["streams"][0]
    num, den = (int(x) for x in probe["avg_frame_rate"].split("/"))
    fps = num / den

    run = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "info", "-i", str(video_path),
         "-vf", f"scdet=t={cut_threshold}", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    hard_cuts = []
    pattern = re.compile(r"lavfi\.scd\.score:\s*([0-9.]+),\s*lavfi\.scd\.time:\s*([0-9.]+)")
    for line in run.stderr.splitlines():
        m = pattern.search(line)
        if m:
            score = round(float(m.group(1)), 2)
            sec = round(float(m.group(2)), 3)
            frame = round(sec * fps)
            hard_cuts.append({"frame": frame, "seconds": sec, "score": score})

    strips = []
    if strips_dir and hard_cuts:
        out_dir = Path(strips_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for hit in hard_cuts[:20]:
            f = hit["frame"]
            lo = max(0, f - 2)
            hi = lo + 4
            strip = out_dir / f"cut_f{f:04d}_s{hit['score']:.1f}.jpg"
            subprocess.run(
                ["ffmpeg", "-y", "-nostdin", "-v", "error", "-i", str(video_path),
                 "-vf", f"select='between(n,{lo},{hi})',scale=270:-2,tile=5x1",
                 "-frames:v", "1", "-update", "1", str(strip)],
                check=True,
            )
            strips.append(str(strip))

    return {
        "video": str(video_path),
        "fps": fps,
        "cut_threshold": cut_threshold,
        "hard_cut_count": len(hard_cuts),
        "hard_cuts": hard_cuts,
        "strips": strips,
    }


def verify_takes_motion(episode, takes_path):
    episode = Path(episode).resolve()
    data = json.loads(Path(takes_path).read_bytes())
    files = data.get("files", [])
    blends = sorted({(episode / p).resolve() for p in files if isinstance(p, str) and p.lower().endswith(".blend")})
    if not blends:
        raise ValueError("实演清单中未包含可核验的 .blend 工程")
    results = {}
    for blend in blends:
        results[str(blend.relative_to(episode))] = inspect_blend_file(blend)
    return results


def main():
    if "--inspect-blend" in sys.argv:
        summary = inspect_blend_in_blender()
        print("ACTING_MOTION_JSON:" + json.dumps(summary, ensure_ascii=False))
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path, nargs="?")
    parser.add_argument("--takes", type=Path, help="实演清单 takes.json")
    parser.add_argument("--blend", type=Path, help="单独核验指定 .blend 工程")
    parser.add_argument("--scan-video", type=Path, help="对整条 MP4 跑全帧硬切与突变雷达")
    parser.add_argument("--cut-threshold", type=float, default=10.0)
    parser.add_argument("--strips-dir", type=Path, help="为雷达检出的突变帧自动导出前后 5 帧连续条")
    args = parser.parse_args()
    try:
        if args.scan_video:
            report = scan_video_continuity(
                args.scan_video, cut_threshold=args.cut_threshold, strips_dir=args.strips_dir
            )
        elif args.blend:
            report = inspect_blend_file(args.blend)
        elif args.takes:
            if not args.episode:
                parser.error("使用 --takes 时须指定集目录")
            report = verify_takes_motion(args.episode, args.takes)
        else:
            parser.error("请指定 --takes、--blend 或 --scan-video")
    except (ValueError, OSError, KeyError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"连续动作与过渡核验未通过：{exc}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
