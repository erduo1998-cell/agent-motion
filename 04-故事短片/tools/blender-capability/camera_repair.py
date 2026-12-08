"""A bounded camera correction, applied to the exact saved parent of a preview."""
import hashlib
import json
import math
from pathlib import Path

METHOD = 'camera-key-v1'
CHANNELS = {'location': 3, 'rotation_euler': 3, 'rotation_quaternion': 4}


def checksum(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def influence(before, after, clock, shutter):
    """Changing key/handle i can influence both adjacent segments, including subframes."""
    if len(before) != len(after) or len(before) < 3:
        raise ValueError('返修需要可核的原有关键帧')
    start, end = clock
    guard = 1 + math.ceil(shutter)  # Both sides, regardless of shutter alignment or velocity sampling.
    spans = []
    for i, (old, new) in enumerate(zip(before, after)):
        if old[0] != new[0]:
            raise ValueError('返修不可改变关键帧时钟')
        if old == new:
            continue
        lo = start if i == 0 else max(start, math.floor(before[i - 1][0]) - guard)
        hi = end if i + 1 == len(before) else min(end, math.ceil(before[i + 1][0]) + guard)
        if lo <= hi:
            if spans and lo <= spans[-1][1] + 1:
                spans[-1][1] = max(spans[-1][1], hi)
            else:
                spans.append([lo, hi])
    return spans


def snapshot(curve):
    return [[p.co.x, p.co.y, *p.handle_left, *p.handle_right] for p in curve.keyframe_points]


def apply_key(scene, specification, target):
    """Run on a freshly opened base. Save a new .blend, with only this camera key edited."""
    import bpy
    from camera_exposure import file_sha
    from stage_runtime import require_stage_job

    base = Path(bpy.data.filepath).absolute()
    target = Path(target).absolute()
    require_stage_job('camera', base, target)
    if target.resolve() == base.resolve() or target.exists() or target.suffix.lower() != '.blend':
        raise ValueError('为返修指定尚未存在的新 .blend，保留已审原件')
    if not base.is_file() or bpy.data.is_dirty:
        raise ValueError('返修须从已保存的旧预演原件开始')
    # Reopen even if Blender's dirty flag is clear: background Python RNA writes can bypass it.
    scene_name = scene.name
    bpy.ops.wm.open_mainfile(filepath=str(base), load_ui=False, use_scripts=False)
    scene = bpy.data.scenes[scene_name]
    camera = scene.camera
    anim = camera.animation_data if camera else None
    action = anim.action if anim else None
    if not action:
        raise ValueError('原机位缺直接挂载的摄影关键帧')
    try:
        channel, axis, frame, value = specification.split(',')
        axis, frame, value = int(axis), int(frame), float(value)
    except ValueError as exc:
        raise ValueError('关键帧按 location,0,帧号,新值 填写') from exc
    if channel not in CHANNELS or axis not in range(CHANNELS[channel]) or not math.isfinite(value):
        raise ValueError('只可调整现有机位的位置或旋转分量，数值须有限')
    if not scene.frame_start <= frame <= scene.frame_end:
        raise ValueError('待修关键帧超出全片')
    # Temporal remapping or reuse of this Action by another owner could move the change elsewhere.
    supported = (not action.library and not camera.library and action.users == 1
                 and scene.render.frame_map_old == scene.render.frame_map_new
                 and not any(getattr(block, 'animation_data', None) and
                             (block.animation_data.drivers or block.animation_data.nla_tracks)
                             for block in bpy.data.user_map())
                 and not any(c.type in {'ACTION', 'TRANSFORM_CACHE'} for obj in bpy.data.objects
                             for c in obj.constraints)
                 and not any(s.animation_data or (s.render.use_compositing and
                             (getattr(s, 'compositing_node_group', None) or getattr(s, 'node_tree', None)))
                             for s in bpy.data.scenes))
    if hasattr(action, 'fcurves'):
        curves = action.fcurves
    else:
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        bag = action_get_channelbag_for_slot(action, anim.action_slot)
        if not bag:
            raise ValueError('原机位缺可编辑的动作通道')
        curves = bag.fcurves
        supported = supported and len(action.layers) == 1 and len(action.layers[0].strips) == 1
    curve = curves.find(channel, index=axis)
    if curve is None:
        raise ValueError('指定的机位分量没有现成的关键帧')
    keys = curve.keyframe_points
    point = next((key for key in keys if key.co.x == frame), None)
    if point is None or point.co.y == value or len(keys) < 3:
        raise ValueError('请选择至少三个现有关键帧之一并提供不同的新值')
    supported = (supported and not curve.modifiers and not curve.sampled_points
                 and curve.extrapolation == 'CONSTANT'
                 and all(key.interpolation in {'LINEAR', 'CONSTANT', 'BEZIER'} for key in keys))
    old_sha = file_sha(base)
    before = snapshot(curve)
    point.co_ui.y = value
    curve.update()
    after = snapshot(curve)
    if before == after:
        raise ValueError('关键帧未产生可记录的变化')
    clock = [scene.frame_start, scene.frame_end]
    shutter = scene.render.motion_blur_shutter
    affected = influence(before, after, clock, shutter) if supported else [clock]
    target.parent.mkdir(parents=True, exist_ok=True)
    if bpy.ops.wm.save_as_mainfile(filepath=str(target), relative_remap=True) != {'FINISHED'} or file_sha(base) != old_sha:
        raise ValueError('摄影返修保存失败或其间原工程被替换')
    proof = dict(method=METHOD, base_sha256=old_sha, result_sha256=file_sha(target), channel=channel,
                 component=axis, frame=frame, shutter=shutter, before=before, after=after, affected=affected)
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)
    return bpy.data.scenes[scene_name], proof


def verify(proof, source, result, clock):
    try:
        if (proof['method'] != METHOD or proof['base_sha256'] != source or proof['result_sha256'] != result
                or source == result or proof['channel'] not in CHANNELS
                or proof['component'] not in range(CHANNELS[proof['channel']])
                or not math.isfinite(proof['shutter']) or proof['shutter'] <= 0):
            raise ValueError
        before, after = proof['before'], proof['after']
        if (len(before) != len(after) or len(before) < 3
                or any(len(k) != 6 or not all(math.isfinite(x) for x in k) for k in before + after)
                or any(a[0] >= b[0] for a, b in zip(before, before[1:]))
                or [a[0] for a, b in zip(before, after) if a[1] != b[1]] != [proof['frame']]
                or proof['affected'] != influence(before, after, clock, proof['shutter'])):
            raise ValueError
    except (ValueError, TypeError, KeyError, IndexError, OverflowError) as exc:
        raise ValueError('摄影局部返修的新旧工程、关键帧或影响窗缺有效证明') from exc
    return proof['affected']
