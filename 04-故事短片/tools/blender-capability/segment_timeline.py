"""Native Blender edit list. Each scene strip is an independently saved shot of one camera rig."""
from pathlib import Path
import json
import sys

TAG = 'xvideo_segment_timeline_v1'


def library_path(lib):
    import bpy
    # Blender rebases even indirect Library.filepath to the open main file.
    return Path(bpy.path.abspath(lib.filepath)).resolve(strict=True)


def rig(camera):
    original = camera.override_library.reference if camera and camera.override_library else camera
    if not original or not original.library or original.type != 'CAMERA':
        raise ValueError('场段须链接同一主相机，段内动画可用该相机的本地库覆盖')
    return library_path(original.library), original.name


def clock(scene):
    r = scene.render
    return (r.fps, r.fps_base, r.resolution_x, r.resolution_y, r.resolution_percentage,
            r.pixel_aspect_x, r.pixel_aspect_y)


def timeline(scene):
    """Return actual linked Blender scenes, never caller-supplied dependency declarations."""
    if not scene.get(TAG):
        return []
    editor = scene.sequence_editor
    if (not editor or scene.animation_data or scene.frame_step != 1 or not scene.render.use_sequencer
            or scene.use_nodes and getattr(scene, 'node_tree', None) or getattr(scene, 'compositing_node_group', None)):
        raise ValueError('分段主工程须为无合成特效、无时间重映射的原速场景轨')
    strips = sorted(editor.strips, key=lambda s: s.frame_final_start)
    cursor = scene.frame_start
    result = []
    for strip in strips:
        if strip.type != 'SCENE' or not strip.scene or not strip.scene.library:
            raise ValueError('主时间线只允许引用独立 .blend 的场景轨')
        shot = strip.scene
        if (strip.channel != 1 or strip.mute or editor.channels[strip.channel].mute
                or strip.scene_input != 'CAMERA' or strip.scene_camera or len(strip.modifiers)
                or strip.frame_final_start != cursor or strip.frame_start != cursor
                or strip.frame_final_start != shot.frame_start or strip.frame_final_end != shot.frame_end + 1
                or strip.frame_offset_start or strip.frame_offset_end or strip.animation_offset_start
                or strip.animation_offset_end or strip.use_reverse_frames or strip.use_flip_x or strip.use_flip_y
                or strip.use_proxy or strip.use_deinterlace or strip.strobe not in (0, 1)
                or [layer for layer in shot.view_layers if layer.use] != [strip.view_layer]
                or strip.use_annotations or strip.blend_type not in ('REPLACE', 'ALPHA_OVER')
                or strip.blend_alpha != 1 or strip.color_multiply != 1 or strip.color_saturation != 1
                or strip.transform.scale_x != 1 or strip.transform.scale_y != 1 or strip.transform.rotation
                or strip.transform.offset_x or strip.transform.offset_y or len(strip.retiming_keys)
                or any(getattr(strip.crop, field) for field in ('min_x','max_x','min_y','max_y'))
                or shot.frame_step != 1 or shot.get(TAG) or clock(shot) != clock(scene)):
            raise ValueError(f'{strip.name} 帧窗、帧率、分辨率或原速直拼设置不一致')
        if rig(shot.camera) != rig(scene.camera) or any(m.camera and m.camera != shot.camera for m in shot.timeline_markers):
            raise ValueError(f'{strip.name} 未沿用同一台主相机')
        result.append(shot)
        cursor = shot.frame_end + 1
    if len({library_path(shot.library) for shot in result}) != len(result):
        raise ValueError('每个可独立复用的场段须使用独立的 .blend 源文件')
    if not result or cursor != scene.frame_end + 1:
        raise ValueError('场段须无缝覆盖完整主时间线')
    return result


def mounted_collections(root):
    pending = [root]
    seen = set()
    while pending:
        collection = pending.pop()
        if collection in seen:
            continue
        seen.add(collection)
        yield collection
        pending.extend(collection.children)
        pending.extend(o.instance_collection for o in collection.objects
                       if o.instance_type == 'COLLECTION' and o.instance_collection)


def interface_source(scene, name):
    matches = [c for c in mounted_collections(scene.collection) if c.name == name]
    if len(matches) != 1 or not matches[0].library:
        raise ValueError(f'{scene.name} 须挂载唯一的接点集合 {name}')
    collection = matches[0]
    objects = {o for c in mounted_collections(collection) for o in c.objects}
    if not objects or any(o.type in {'CAMERA', 'LIGHT', 'LIGHT_PROBE', 'SPEAKER'} for o in objects):
        raise ValueError(f'接点集合 {name} 只交几何、材质、动作和控制器，请将机位与灯光留在场段')
    return library_path(collection.library)


def validate_interfaces(scene, interfaces):
    for item in interfaces:
        if interface_source(scene, item['collection']) != Path(item['library']):
            raise ValueError(f"{scene.name} 接点集合 {item['collection']} 与相邻场段的来源不同")


def join_sources(scene, shots):
    strips = sorted(scene.sequence_editor.strips, key=lambda strip: strip.frame_final_start)
    result = {}
    for index, strip in enumerate(strips):
        if not strip.get('xvideo_join'):
            continue
        if not 0 < index < len(shots) - 1:
            raise ValueError('跨场接点须有前后两个相邻场段')
        adjacent = [shots[index-1], shots[index+1]]
        if 'xvideo_join_interfaces' in strip:
            names = json.loads(strip['xvideo_join_interfaces'])
            interfaces = [dict(collection=name, library=str(interface_source(shot, name)))
                          for shot, name in zip(adjacent, names, strict=True)]
            validate_interfaces(shots[index], interfaces)
            result[index] = dict(interfaces=interfaces)
        else:
            # Existing signed masters link the two complete endpoint libraries.
            result[index] = dict(neighbors=[str(library_path(s.library)) for s in adjacent])
    return result


def build(plan_path, output):
    """Create an editable master from a JSON list of {blend, scene}, in frame order."""
    import bpy
    from stage_runtime import require_stage_job
    require_stage_job('camera', output)
    plan = json.loads(plan_path.read_bytes())
    if not isinstance(plan, list) or not plan:
        raise ValueError('须给出按时间排序的场段数组')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    master = bpy.context.scene
    master.name = 'XVIDEO_MAIN'
    editor = master.sequence_editor_create()
    for n, item in enumerate(plan):
        path = (plan_path.parent / item['blend']).resolve(strict=True)
        if path == output.resolve():
            raise ValueError('主工程不可覆盖场段源')
        with bpy.data.libraries.load(str(path), link=True, relative=True) as (src, dst):
            if item['scene'] not in src.scenes:
                raise ValueError(f'{path.name} 缺场景 {item["scene"]}')
            dst.scenes = [item['scene']]
        shot = dst.scenes[0]
        if n == 0:
            master.frame_start = shot.frame_start
            # The master points at the same immutable base rig across library overrides.
            cam = shot.camera
            rig(cam)
            base = cam.override_library.reference if cam.override_library else cam
            master.collection.objects.link(base)
            master.camera = base
            for key in ('fps','fps_base','resolution_x','resolution_y','resolution_percentage','pixel_aspect_x','pixel_aspect_y'):
                setattr(master.render, key, getattr(shot.render, key))
        strip = editor.strips.new_scene(f'{n+1:03d}_{shot.name}', shot, 1, shot.frame_start)
        strip.use_annotations = False
        if 'join' in item:
            join = item['join']
            if isinstance(join, dict) and set(join) == {'left', 'right'} and all(
                    isinstance(name, str) and name.strip() for name in join.values()):
                strip['xvideo_join_interfaces'] = json.dumps([join['left'], join['right']])
                strip['xvideo_join'] = True
            elif type(join) is bool:
                strip['xvideo_join'] = join
            else:
                raise ValueError('join 须指定 left 和 right 两端的集合名')
        master.frame_end = shot.frame_end
    master[TAG] = True
    join_sources(master, timeline(master))
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), relative_remap=True)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    plan, output = sys.argv[sys.argv.index('--')+1:]
    build(Path(plan).resolve(), Path(output).resolve())
