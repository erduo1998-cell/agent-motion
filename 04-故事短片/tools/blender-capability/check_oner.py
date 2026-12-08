"""Read a Blender scene at its delivery frames. Run in Blender background mode."""
import argparse
import json
import os
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

# Blender's -P does not put the script directory on the import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_plan import production_field, scope_sets, visual_spec_version
from camera_exposure import exposure_problem


def can_render(block):
    if not block.hide_render:
        return True
    # A SET may be hidden at the current frame and revealed on another cue.
    anim = getattr(block, "animation_data", None)
    if not anim:
        return False
    if any(fc.data_path == "hide_render" and not fc.mute for fc in anim.drivers):
        return True
    owners = [anim]
    for track in anim.nla_tracks:
        if not track.mute:
            owners.extend(strip for strip in track.strips if not strip.mute)
    for owner in owners:
        action = getattr(owner, "action", None)
        if not action:
            continue
        if hasattr(action, "fcurves"):
            curves = action.fcurves
        else:
            from bpy_extras.anim_utils import action_get_channelbag_for_slot
            bag = action_get_channelbag_for_slot(action, owner.action_slot)
            curves = bag.fcurves if bag else ()
        if any(fc.data_path == "hide_render" and not fc.mute for fc in curves):
            return True
    return False


def rendered_shape(obj):
    if obj.type == "MESH":
        return bool(obj.data.polygons or obj.modifiers)
    if obj.type in {"CURVE", "SURFACE"}:
        return bool(obj.data.splines or obj.modifiers)
    if obj.type == "FONT":
        return bool(obj.data.body.strip())
    if obj.type == "META":
        return bool(obj.data.elements)
    if obj.type == "POINTCLOUD":
        return bool(obj.data.points or obj.modifiers)
    if obj.type == "CURVES":
        return bool(obj.data.curves or obj.modifiers)
    if obj.type == "VOLUME":
        return bool(obj.data.filepath or obj.modifiers)
    if obj.type == "GREASEPENCIL":
        return bool(obj.data.layers or obj.modifiers)
    return False


def instance_source(obj):
    if obj.instance_type == "COLLECTION" and can_render(obj):
        return obj.instance_collection
    return None


def stage_collections(scene):
    result = {}
    visited = set()
    stack = [scene.collection]
    while stack:
        collection = stack.pop()
        if collection in visited or not can_render(collection):
            continue
        visited.add(collection)
        result.setdefault(collection.name, []).append(collection)
        stack.extend(collection.children)
        stack.extend(source for obj in collection.objects if (source := instance_source(obj)))
    return result


def set_signature(collection):
    # Traverse instances too. Relative placements distinguish two arrangements of
    # shared props, but moving a whole copy of one room does not make a new set.
    placements = []

    def visit(current, world):
        if not can_render(current):
            return
        for obj in current.objects:
            if not can_render(obj):
                continue
            matrix = world @ obj.matrix_world
            if rendered_shape(obj):
                placements.append((obj.as_pointer(), matrix))
            source = instance_source(obj)
            if source:
                visit(source, matrix @ Matrix.Translation(-source.instance_offset))
        for child in current.children:
            visit(child, world)

    visit(collection, Matrix.Identity(4))
    if not placements:
        return frozenset()
    # Choose a stable source object as origin. Its repeated instances translate
    # together; distinct source IDs preserve normal sharing between sets.
    def placement_order(item):
        ident, matrix = item
        return (ident, *matrix.translation)
    origin = min(placements, key=placement_order)[1].inverted_safe()
    return frozenset((ident, tuple(round(v, 5) for row in (origin @ matrix) for v in row))
                     for ident, matrix in placements)


def check_scope(scene, path, shots=()):
    collections = {}
    for current in shots or [scene]:
        for name, matches in stage_collections(current).items():
            collections.setdefault(name, set()).update(matches)
    sets = {}
    contents = {}
    for set_id, name in scope_sets(path):
        matches = collections.get(name, [])
        if not matches or (not shots and len(matches) != 1):
            raise ValueError(f"{set_id}: 拍摄场景中须有唯一可用于渲染的集合 {name!r}，找到 {len(matches)} 个")
        signatures = [set_signature(group) for group in matches]
        signature = frozenset().union(*signatures)
        if not all(signatures):
            raise ValueError(f"{set_id}: 集合 {name!r} 没有可渲染实体")
        if signature in contents:
            raise ValueError(f"{set_id}: 集合 {name!r} 与 {contents[signature]} 引用了整套相同的布景")
        sets[set_id] = name
        contents[signature] = set_id
    return sets


def inspect(scene, expected, *, historical=False, face_windows=(), require_dof=False, shots=()):
    camera = scene.camera
    if not camera or camera.name != expected:
        raise ValueError(f"场景主相机应为 {expected}，实际为 {camera.name if camera else None}")
    start, end = scene.frame_start, scene.frame_end
    previous_markers = [m for m in scene.timeline_markers if m.camera and m.frame <= start]
    active = max(previous_markers, key=lambda m: m.frame).camera if previous_markers else camera
    if active != camera:
        raise ValueError(f"首帧绑定了另一台相机 {active.name}")
    for marker in scene.timeline_markers:
        if start <= marker.frame <= end and marker.camera and marker.camera != camera:
            raise ValueError(f"第 {marker.frame} 帧切换到 {marker.camera.name}")

    # Positions are in Blender units. Compare orientations modulo quaternion sign.
    depsgraph = bpy.context.evaluated_depsgraph_get()
    previous = None
    static_runs = []
    still_start = None
    largest_step = (0.0, start)
    last_frame = scene.frame_current
    last_subframe = scene.frame_subframe
    first_exposure_issue = None
    moving_steps = 0
    min_shutter = None
    max_shutter = None
    min_lens = None
    max_lens = None
    dof_frames = 0
    min_fstop = None
    max_fstop = None
    persp_frames = 0
    faces, face_stats = [], {}
    if face_windows:
        from cutout_facing import check_face_frame
        if any(not 0 <= first < stop <= end-start+1 for first, stop, *_ in face_windows):
            raise ValueError("脸面观察窗越出全片范围")
    shot_starts = {s.frame_start: s for s in shots}
    current = scene
    original_scene = bpy.context.window.scene
    saved_shots = [(s, s.frame_current, s.frame_subframe) for s in shots]
    try:
        for frame in range(start, end + 1):
            if frame == start or frame in shot_starts:
                current = shot_starts.get(frame, scene)
                bpy.context.window.scene = current
                depsgraph = bpy.context.evaluated_depsgraph_get()
                faces = []
                for first, stop, point, mesh, ids in face_windows:
                    if stop <= current.frame_start-start or first > current.frame_end-start:
                        continue
                    obj = current.objects.get(mesh)
                    if obj is None or obj.type != 'MESH' or stop > end-start+1:
                        raise ValueError(f"{point} 的脸面网格 {mesh} 或在镜范围与实际拍摄工程不符")
                    faces.append((first, stop, point, obj, ids))
            current.frame_set(frame)
            evaluated = current.camera.evaluated_get(depsgraph)
            for first, stop, point, obj, ids in faces:
                if first <= frame-start < stop:
                    check_face_frame(current, evaluated, obj.evaluated_get(depsgraph), ids, point, frame-start, face_stats)
            matrix = evaluated.matrix_world
            position = matrix.translation.copy()
            rotation = matrix.to_quaternion().normalized()
            lens = evaluated.data
            if lens.type == 'PERSP':
                persp_frames += 1
                focal = round(float(lens.lens), 3)
                min_lens = focal if min_lens is None else min(min_lens, focal)
                max_lens = focal if max_lens is None else max(max_lens, focal)
                if getattr(lens, 'dof', None) and lens.dof.use_dof:
                    dof_frames += 1
                    fstop = round(float(lens.dof.aperture_fstop), 3)
                    min_fstop = fstop if min_fstop is None else min(min_fstop, fstop)
                    max_fstop = fstop if max_fstop is None else max(max_fstop, fstop)
            projection = (lens.ortho_scale if lens.type == 'ORTHO' else lens.lens, lens.shift_x, lens.shift_y)
            exposure = (exposure_problem(current), current.render.motion_blur_shutter)
            if previous:
                old_position, old_rotation, old_projection, old_exposure = previous
                distance = (position - old_position).length
                rotation.make_compatible(old_rotation)
                difference = sum((a - b) ** 2 for a, b in zip(rotation, old_rotation))
                if distance > largest_step[0]:
                    largest_step = (distance, frame)
                reframe = any(abs(a - b) > 1e-7 for a, b in zip(projection, old_projection))
                if distance <= 1e-7 and difference <= 1e-14 and not reframe:
                    if still_start is None:
                        still_start = frame - 1
                else:
                    moving_steps += 1
                    for f, (problem, shutter) in ((frame - 1, old_exposure), (frame, exposure)):
                        if problem and first_exposure_issue is None:
                            first_exposure_issue = f"主相机运动帧 {f}：{problem}"
                            if not historical:
                                raise ValueError(first_exposure_issue)
                        min_shutter = shutter if min_shutter is None else min(min_shutter, shutter)
                        max_shutter = shutter if max_shutter is None else max(max_shutter, shutter)
                    if still_start is not None:
                        static_runs.append([still_start, frame - 1])
                        still_start = None
            previous = position, rotation, projection, exposure
        if still_start is not None:
            static_runs.append([still_start, end])
    finally:
        for shot, f, sub in saved_shots:
            shot.frame_set(f, subframe=sub)
        bpy.context.window.scene = original_scene
        scene.frame_set(last_frame, subframe=last_subframe)
    if require_dof and not historical and persp_frames > 0 and dof_frames == 0:
        raise ValueError("主相机全程未启用真实景深（DOF），请按分镜景别配置焦段、对焦目标与光圈层次")
    engines = {s.render.engine for s in shots or [scene]}
    return {"scene": scene.name, "camera": expected, "blender_frames_inclusive": [start, end],
            "cutout_face_worst_frames": face_stats,
            "static_ranges_inclusive": static_runs, "largest_position_step": largest_step[0],
            "largest_step_ending_frame": largest_step[1],
            "optics": {"lens_mm_range": [min_lens, max_lens], "dof_enabled_frames": dof_frames,
                       "fstop_range": [min_fstop, max_fstop]},
            "motion_blur": {"mode": "historical" if historical else "production", "engine": next(iter(engines)) if len(engines) == 1 else "per-segment",
                            "moving_frame_pairs": moving_steps, "shutter_range_frames": [min_shutter, max_shutter],
                            "first_issue": first_exposure_issue},
            "review": "按原速看移动带出的信息、稳定区间的观看任务及换景连续性。无信息空摇和无任务空等均退回。"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--camera", required=True)
    parser.add_argument("--scope", type=Path, help="从 SCOPE.md 核对拍摄场景内实际使用的独立布景集合")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--historical", action="store_true", help="只读诊断旧片；记录当时缺少的运动模糊")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    scene = bpy.data.scenes.get(args.scene)
    if scene is None:
        raise ValueError(f"找不到场景 {args.scene}")
    bpy.context.window.scene = scene
    scope = args.scope
    if scope is None and bpy.data.filepath and not args.historical:
        episode = next((d for d in Path(bpy.data.filepath).resolve().parents
                        if (d / "SCOPE.md").is_file() and (d / "PRODUCTION.md").is_file()), None)
        if episode and visual_spec_version(episode) >= 3:
            scope = episode / "SCOPE.md"
    from segment_timeline import timeline, library_path
    shots = timeline(scene)
    sets = check_scope(scene, scope, shots) if scope else None
    windows = []
    if scope and not args.historical and (scope.parent / "PRODUCTION.md").is_file() and visual_spec_version(scope.parent) >= 3:
        from check_shotlist import check as check_shotlist
        from cutout_facing import face_windows
        _, beats, _ = check_shotlist(scope.parent, require_framing=True)
        fps = int(production_field((scope.parent / "shotlist.md").read_text(encoding="utf-8-sig"), "帧率"))
        if (scene.frame_end - scene.frame_start + 1 != beats[-1]["end"]
                or abs(scene.render.fps / scene.render.fps_base - fps) > 1e-6):
            raise ValueError("主摄影帧率或全片时间轴与当版分镜不符")
        windows = face_windows(scope.parent / "PRODUCTION.md", beats)
    report = inspect(scene, args.camera, historical=args.historical, face_windows=windows,
                     require_dof=bool(scope and not args.historical), shots=shots)
    if shots:
        report["segments"] = [[os.path.relpath(library_path(s.library), Path(bpy.data.filepath).resolve().parent),
                               s.name,[s.frame_start,s.frame_end]] for s in shots]
    if sets is not None:
        report["scope_sets"] = sets
    result = json.dumps(report, indent=2, ensure_ascii=False)
    print(result)
    if args.out:
        args.out.write_text(result + "\n")


if __name__ == "__main__":
    main()
