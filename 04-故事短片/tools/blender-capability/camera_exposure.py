"""Enable the native Blender camera shutter before rendering the delivery scene.

Use configure_camera_exposure(scene) in the camera builder and
render_exposed_animation(scene) in its frame renderer. For a saved scene:
blender -b episode.blend -S SCENE -o /path/to/frame- -F JPEG -s 1 -e 90
  --python-exit-code 1 -P camera_exposure.py -- --render-exposed
"""

import hashlib
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

EEVEE_ENGINES = {"BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"}
PREVIEW_SOURCE_VERSION = 3


def exposure_problem(scene):
    render = scene.render
    if render.engine not in EEVEE_ENGINES | {"CYCLES"}:
        return f"{render.engine} 未验证原生相机快门，正式运动机位请用 EEVEE 或 Cycles"
    if not render.use_motion_blur:
        return "运动模糊已关闭"
    if render.motion_blur_shutter <= 0:
        return "快门长度为零"
    if render.engine in EEVEE_ENGINES:
        settings = scene.eevee
        if settings.motion_blur_max <= 0 and settings.motion_blur_steps <= 1:
            return "EEVEE 的运动矢量范围和时间累积均未生效"
    return None


def configure_camera_exposure(scene):
    """Keep a positive authored shutter; use half a frame for an unset shutter."""
    render = scene.render
    render.use_motion_blur = True
    if render.motion_blur_shutter <= 0:
        render.motion_blur_shutter = .5
    if render.engine in EEVEE_ENGINES:
        scene.eevee.motion_blur_steps = max(2, scene.eevee.motion_blur_steps)
    problem = exposure_problem(scene)
    if problem:
        raise ValueError(problem)


def file_sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as file:
        for block in iter(lambda: file.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def approved_render(packet, master, scene_name, camera_name):
    """Use the scene and source actually bound by the camera reviewer."""
    if packet is None:  # Isolated experiments outside a managed episode.
        return
    camera = packet['inputs']['camera']
    outputs = camera['outputs']
    if camera['state'] != 'passed' or 'caption_preview' not in outputs:
        raise ValueError('正式曝光前须取得同版含字幕摄影预演的通过回执')
    episode = Path(packet['episode'])
    if (Path(master).resolve() != (episode / outputs['blend']).resolve()
            or file_sha(master) != camera['files'][outputs['blend']]):
        raise ValueError('正式曝光须打开预演已签审的主机位工程原件')
    report_file = episode / outputs['oner']
    if file_sha(report_file) != camera['files'][outputs['oner']]:
        raise ValueError('正式曝光的摄影实测已换版')
    report = json.loads(report_file.read_bytes())
    if (report['scene'], report['camera']) != (scene_name, camera_name):
        raise ValueError('正式曝光的场景或相机与已审预演不一致')


def _parse_frame_ranges(spec, start, stop):
    ranges = []
    for part in str(spec).split(','):
        part = part.strip()
        if not part:
            continue
        if '-' in part:
            lo_s, hi_s = part.split('-', 1)
            lo, hi = int(lo_s.strip()), int(hi_s.strip())
        else:
            lo = hi = int(part)
        if lo > hi or lo < start or hi > stop:
            raise ValueError(f'局部补渲帧段 {part!r} 超出全片帧窗 [{start}, {stop}]')
        ranges.append((lo, hi))
    if not ranges:
        raise ValueError('使用 --reuse-preview 时须通过 --changed-ranges 指定至少一个补渲帧段')
    ranges.sort()
    merged = [ranges[0]]
    for lo, hi in ranges[1:]:
        if lo <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


def identifiable_scene(bpy):
    """State read outside the saved scene needs a fresh render."""
    if (bpy.data.is_dirty or any(s.rigidbody_world for s in bpy.data.scenes)
            or any(image.source in {'SEQUENCE', 'TILED'} for image in bpy.data.images)
            or any(getattr(bpy.app.handlers, name) for name in
                   ('frame_change_pre', 'frame_change_post', 'depsgraph_update_pre', 'depsgraph_update_post',
                    'render_pre', 'render_post', 'render_write'))):
        return False
    for item in bpy.data.scenes:
        editor = item.sequence_editor
        if editor and len(getattr(editor, 'strips_all', getattr(editor, 'sequences_all', ()))):
            return False
    cache_modifiers = {'CLOTH', 'DYNAMIC_PAINT', 'FLUID', 'MESH_CACHE', 'MESH_SEQUENCE_CACHE',
                       'NODES', 'OCEAN', 'SOFT_BODY'}
    if any(obj.particle_systems or any(mod.type in cache_modifiers for mod in obj.modifiers)
           for obj in bpy.data.objects):
        return False
    return True


def preview_render_inputs(bpy, source_sha, scene, size, fps):
    """Return a comparable snapshot only for renders with identifiable inputs."""
    if not identifiable_scene(bpy):
        return None
    dependencies = {}
    try:
        paths = {Path(name) for name in bpy.utils.blend_paths(absolute=True, packed=False)}
        color_path = bpy.utils.system_resource('DATAFILES', path='colormanagement')
        if not color_path:
            return None
        builtin = Path(color_path).resolve()
        config = builtin / 'config.ocio'
        if not config.is_file() or Path(os.environ.get('OCIO', config)).resolve() != config:
            return None
        paths.update(path for path in builtin.rglob('*') if path.is_file())
        for path in sorted(paths):
            if not path.is_file():
                return None
            dependencies[str(path)] = file_sha(path)
    except OSError:
        return None
    return {'blend_sha256': source_sha, 'dependencies': dependencies,
            'blender_build': bpy.app.build_hash.decode(), 'renderer_sha256': file_sha(__file__),
            'scene': scene.name, 'camera': scene.camera.name, 'engine': scene.render.engine,
            'repairer_sha256': file_sha(Path(__file__).with_name('camera_repair.py')),
            'preview_size': size, 'fps': fps, 'frames': [scene.frame_start, scene.frame_end]}


def _frame_sources(start, stop, rendered):
    sources = []
    cursor = start
    for lo, hi in rendered:
        if cursor < lo:
            sources.append({'frames': [cursor, lo - 1], 'source': 'reused'})
        sources.append({'frames': [lo, hi], 'source': 'rendered'})
        cursor = hi + 1
    if cursor <= stop:
        sources.append({'frames': [cursor, stop], 'source': 'reused'})
    return sources


def _digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def environment(inputs):
    from camera_repair import checksum
    return checksum({key: value for key, value in inputs.items() if key != 'blend_sha256'})


def verify_preview_frame_sources(record):
    """Accept historical V2 evidence only under its original same-source semantics."""
    from segment_render import segmented, validate_record
    if segmented(record):
        validate_record(record)
        if record['segment_profile'] != 'preview':
            raise ValueError('预演须使用预演规格的逐段回执')
        return
    version = record.get('source_version')
    if version not in (2, PREVIEW_SOURCE_VERSION):
        raise ValueError('摄影预演缺逐段来源，请用现行预演入口重新生成')
    start, stop = record['blender_frames_inclusive']
    rows = record.get('frame_sources', [])
    old = record.get('reused_from')
    cursor = start
    for row in rows:
        lo, hi = row['frames']
        if lo != cursor or not lo <= hi <= stop or row['source'] not in {'rendered', 'reused'}:
            raise ValueError('摄影预演来源须按序无缝覆盖全片帧窗')
        cursor = hi + 1
    if not rows or cursor != stop + 1:
        raise ValueError('摄影预演来源未覆盖全片帧窗')
    reused = [row for row in rows if row['source'] == 'reused']
    if not reused:
        if old is not None:
            raise ValueError('整条重出的预演不得登记旧帧复用')
        return
    inputs = record.get('render_inputs')
    if (not isinstance(old, dict) or not isinstance(inputs, dict)
            or inputs.get('blend_sha256') != record.get('blend_sha256')
            or not all(_digest(old.get(key)) for key in ('blend_sha256', 'preview_sha256', 'receipt_sha256'))):
        raise ValueError('复用帧缺少工程、旧预演或其回执指纹')
    same = old['blend_sha256'] == record['blend_sha256']
    if version == 2:
        if not same or any(k in old for k in ('repair', 'environment_sha256', 'base_file', 'preview_file')):
            raise ValueError('旧版回执仅能证明同一工程')
        return
    if (environment(inputs) != old.get('environment_sha256') or not old.get('preview_file')
            or any(not _digest(row.get('old_pixels_sha256')) or row['old_pixels_sha256'] != row.get('new_pixels_sha256')
                   for row in reused)):
        raise ValueError('复用帧缺少一致的渲染环境或新旧逐帧画面指纹')
    dirty = []
    if same:
        if old.get('repair') is not None:
            raise ValueError('同源复用不可另列换版修正')
    else:
        from camera_repair import verify
        if not old.get('base_file'):
            raise ValueError('缺返修基线工程')
        dirty = verify(old.get('repair'), old['blend_sha256'], record['blend_sha256'], [start, stop])
    requested = record.get('requested_ranges')
    if not isinstance(requested, list) or not requested:
        raise ValueError('缺摄影申请补渲帧窗')
    actual = _parse_frame_ranges(','.join(f'{lo}-{hi}' for lo, hi in requested + dirty), start, stop)
    if actual != [tuple(row['frames']) for row in rows if row['source'] == 'rendered']:
        raise ValueError('复用帧窗与申请范围、真实插值或快门影响不符')



def _prior_preview(path, inputs, repair=None):
    if inputs is None:
        return None, '当前工程含未能核定的外部依赖或时序状态'
    try:
        payload = Path(str(path) + '.source.json').read_bytes()
        prior = json.loads(payload)
        verify_preview_frame_sources(prior)
        if prior.get('source_version') != PREVIEW_SOURCE_VERSION:
            return None, '旧版逐段回执缺画面核对，本版先重出全片'
        if (not isinstance(prior['render_inputs'], dict)
                or prior['render_inputs'].get('blend_sha256') != prior['blend_sha256']
                or environment(prior['render_inputs']) != environment(inputs)
                or prior['blend_sha256'] != (repair['base_sha256'] if repair else inputs['blend_sha256'])):
            return None, '旧预演与本轮基线工程或渲染输入不符'
        if prior['preview_sha256'] != file_sha(path):
            return None, '旧预演文件与来源回执不符'
        return {'preview_sha256': prior['preview_sha256'], 'blend_sha256': prior['blend_sha256'],
                'environment_sha256': environment(inputs), 'receipt_sha256': hashlib.sha256(payload).hexdigest()}, None
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None, '缺可核验的旧预演和逐段来源回执'


def pixel_hashes(video):
    result = subprocess.check_output(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(video), '-map', '0:v:0',
                                      '-pix_fmt', 'yuv420p', '-f', 'framehash', '-hash', 'sha256', '-'], text=True)
    values = [line.rsplit(',', 1)[-1].strip() for line in result.splitlines() if line and not line.startswith('#')]
    if not values or not all(_digest(value) for value in values):
        raise ValueError('预演解码后缺逐帧指纹')
    return values


def compare_pixels(old_path, new_path, clock, rows, *, record=False):
    old, new = pixel_hashes(old_path), pixel_hashes(new_path)
    start, stop = clock
    if len(old) != stop - start + 1 or len(new) != len(old):
        raise ValueError('新旧预演解码帧数与全片不符')
    for row in rows:
        if row['source'] != 'reused':
            continue
        lo, hi = row['frames']
        for label, frames in [('old_pixels_sha256', old), ('new_pixels_sha256', new)]:
            digest = hashlib.sha256(''.join(frames[lo-start:hi-start+1]).encode()).hexdigest()
            if record:
                row[label] = digest
            elif row.get(label) != digest:
                raise ValueError('旧帧复用证据与实际交付影片不符')
        if row['old_pixels_sha256'] != row['new_pixels_sha256']:
            raise ValueError('复用段的实际新旧画面不同')


def verify_reuse_files(record, preview, episode):
    """Camera handoff reopens both actual clips, parent receipt and saved base within the episode."""
    verify_preview_frame_sources(record)
    old = record.get('reused_from')
    if not old or record['source_version'] == 2:
        return
    def asset(name):
        name = Path(name)
        path = (preview.parent / name).resolve()
        if name.is_absolute() or not path.is_relative_to(episode.resolve()) or not path.is_file():
            raise ValueError('摄影复用源文件缺失或超出本集')
        return path
    previous = asset(old['preview_file'])
    receipt = asset(old['preview_file'] + '.source.json')
    if (previous == preview.resolve() or file_sha(previous) != old['preview_sha256']
            or file_sha(receipt) != old['receipt_sha256']):
        raise ValueError('旧预演或来源回执已被替换')
    parent = json.loads(receipt.read_bytes())
    verify_preview_frame_sources(parent)
    if (parent.get('source_version') != PREVIEW_SOURCE_VERSION or parent['preview_sha256'] != old['preview_sha256']
            or parent['blend_sha256'] != old['blend_sha256'] or not isinstance(parent['render_inputs'], dict)
            or parent['render_inputs'].get('blend_sha256') != old['blend_sha256']
            or environment(parent['render_inputs']) != old['environment_sha256']
            or ('repair' in old and file_sha(asset(old['base_file'])) != old['blend_sha256'])):
        raise ValueError('旧工程、预演或渲染环境与复用依据不符')
    compare_pixels(previous, preview, record['blender_frames_inclusive'], record['frame_sources'])


def splice_preview(old, clip, directory, rows, start, size, fps):
    """Stream native decoded YUV to a lossless preview; reused pixels never pass through JPEG."""
    args = ['ffmpeg', '-nostdin', '-v', 'error']
    with subprocess.Popen([*args, '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{size[0]}x{size[1]}',
                           '-r', str(fps), '-i', '-', '-an', '-c:v', 'libx264', '-qp', '0', '-preset',
                           'veryfast', '-movie_timescale', str(fps * 1000), str(clip)], stdin=subprocess.PIPE) as enc:
        try:
            for row in rows:
                lo, hi = row['frames']
                if row['source'] == 'reused':
                    source = ['-i', str(old), '-vf', f'trim=start_frame={lo-start}:end_frame={hi-start+1}']
                else:
                    source = ['-framerate', str(fps), '-start_number', str(lo), '-i', str(directory / 'frame-%04d.jpg')]
                subprocess.run([*args, *source, '-map', '0:v:0', '-frames:v', str(hi-lo+1), '-fps_mode', 'passthrough',
                                '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'], stdout=enc.stdin, check=True)
        finally:
            enc.stdin.close()
        if enc.wait():
            raise ValueError('摄影预演无损拼接失败')


def render_camera_preview(scene, destination, *, reuse_preview=None, changed_ranges=None, repair_key=None, save_revision=None):
    """Make the full-speed camera rehearsal and identify its actual editable source.

    Reuse a verified parent or apply a bounded camera key change to its actual saved scene.
    Each reused output span matches the decoded pixels of the parent clip.
    """
    import bpy
    from stage_runtime import require_stage_job

    from segment_timeline import TAG
    if scene.get(TAG):
        from segment_render import render_timeline
        if changed_ranges or repair_key or save_revision:
            raise ValueError('分段主工程按场段依赖返修，请在场段源内修改后重出预演')
        return render_timeline(scene, destination, 'preview', reuse_preview)
    output = Path(destination).resolve()
    master = Path(bpy.data.filepath)
    require_stage_job('camera', output, master)
    if not master.is_file() or output.suffix.lower() != '.mp4' or not scene.camera:
        raise ValueError('预演须使用已保存的主摄影工程、实际相机和 MP4 输出')
    if bool(reuse_preview) != bool(changed_ranges):
        raise ValueError('--reuse-preview 与 --changed-ranges 须成对使用')
    if bool(repair_key) != bool(save_revision) or (repair_key and not reuse_preview):
        raise ValueError('--repair-key 与 --save-revision 须和旧预演及返修帧窗一起指定')
    base = master.resolve()
    repair = None
    if reuse_preview and Path(reuse_preview).resolve() == output:
        raise ValueError('新旧预演须分别保存，供独审核对')
    if repair_key:
        from camera_repair import apply_key
        scene, repair = apply_key(scene, repair_key, save_revision)
        master = Path(bpy.data.filepath)
    source_sha = file_sha(master)
    render = scene.render
    output.parent.mkdir(parents=True, exist_ok=True)
    if scene.frame_step != 1:
        raise ValueError('全片预演须逐帧输出')
    problem = exposure_problem(scene)
    if problem:
        raise ValueError(problem)
    start, stop = scene.frame_start, scene.frame_end
    total_frames = stop - start + 1
    fps = render.fps / render.fps_base
    if not fps.is_integer():
        raise ValueError('预演须沿用分镜中的整数帧率')
    # Lower sampling, disable heavy raytracing for fast motion/framing preview,
    # while retaining the final camera, lighting, textures, DOF and shutter.
    final_size = [size * render.resolution_percentage // 100 for size in (render.resolution_x, render.resolution_y)]
    preview_pct = max(1, render.resolution_percentage // 2)
    preview_size = [render.resolution_x * preview_pct // 100, render.resolution_y * preview_pct // 100]
    settings = [(render, 'resolution_percentage', preview_pct),
                (render.image_settings, 'file_format', 'JPEG'),
                (render, 'use_overwrite', True)]
    if render.engine == 'CYCLES':
        settings.append((scene.cycles, 'samples', min(scene.cycles.samples, 2)))
    else:
        if hasattr(scene.eevee, 'taa_render_samples'):
            settings.append((scene.eevee, 'taa_render_samples', min(scene.eevee.taa_render_samples, 4)))
        if hasattr(scene.eevee, 'use_raytracing'):
            settings.append((scene.eevee, 'use_raytracing', False))
    requested = _parse_frame_ranges(changed_ranges, start, stop) if changed_ranges else None
    inputs = preview_render_inputs(bpy, source_sha, scene, preview_size, int(fps))
    reused, fallback = None, None
    if requested and requested != [(start, stop)]:
        reused_path = Path(reuse_preview).resolve()
        reused, fallback = _prior_preview(reused_path, inputs, repair)
        if reused:
            reused['preview_file'] = os.path.relpath(reused_path, output.parent)
            if repair:
                reused['repair'] = repair
                reused['base_file'] = os.path.relpath(base, output.parent)
                # Include neighboring Bezier segments, automatic handles and both shutter edges.
                requested_spec = [*requested, *repair['affected']]
                actual = _parse_frame_ranges(','.join(f'{a}-{b}' for a, b in requested_spec), start, stop)
                if actual == [(start, stop)]:
                    reused, fallback = None, '变更或未能核定的时序状态涉及整条预演'
            else:
                actual = requested
        if fallback:
            print(f'预演全段重出：{fallback}', flush=True)
    rendered = actual if reused else [(start, stop)]
    rows = _frame_sources(start, stop, rendered)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        directory = Path(temp)
        settings.append((render, 'filepath', str(directory / 'frame-####.jpg')))
        saved = [(item, key, getattr(item, key)) for item, key, value in settings]
        saved_frame = (scene.frame_current, scene.frame_subframe)
        try:
            for item, key, value in settings:
                setattr(item, key, value)
            if not reused:
                if bpy.ops.render.render(animation=True, scene=scene.name) != {'FINISHED'}:
                    raise ValueError('主机位预演生成中断')
            else:
                for lo, hi in rendered:
                    for frame in range(lo, hi + 1):
                        scene.frame_set(frame)
                        render.filepath = str(directory / f'frame-{frame:04d}.jpg')
                        if bpy.ops.render.render(write_still=True, scene=scene.name) != {'FINISHED'}:
                            raise ValueError(f'主机位预演局部补渲中断（第 {frame} 帧）')
        finally:
            scene.frame_set(saved_frame[0], subframe=saved_frame[1])
            for item, key, value in reversed(saved):
                setattr(item, key, value)
        clip = directory / 'preview.mp4'
        if reused:
            splice_preview(reused_path, clip, directory, rows, start, preview_size, int(fps))
            compare_pixels(reused_path, clip, [start, stop], rows, record=True)
            if file_sha(reused_path) != reused['preview_sha256']:
                raise ValueError('复用期间旧预演已变化')
        else:
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-framerate', str(int(fps)),
                            '-start_number', str(start), '-i', str(directory / 'frame-%04d.jpg'),
                            '-frames:v', str(total_frames), '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-preset', 'veryfast', '-crf', '18',
                            '-movie_timescale', str(int(fps) * 1000), str(clip)], check=True)
        if file_sha(master) != source_sha:
            raise ValueError('预演期间摄影工程已变化')
        if inputs is not None and any(file_sha(path) != digest for path, digest in inputs['dependencies'].items()):
            raise ValueError('预演期间摄影工程的外部依赖已变化')
        record = dict(source_version=PREVIEW_SOURCE_VERSION, blend_sha256=source_sha, preview_sha256=file_sha(clip),
                      scene=scene.name, camera=scene.camera.name, blender_frames_inclusive=[start, stop],
                      final_size=final_size, render_inputs=inputs, frame_sources=rows)
        if requested:
            record['requested_ranges'] = [list(r) for r in requested]
        if reused:
            record['reused_from'] = reused
        if fallback:
            record['reuse_fallback'] = fallback
        verify_preview_frame_sources(record)
        proof = directory / 'source.json'
        proof.write_text(json.dumps(record, ensure_ascii=False) + '\n', encoding='utf-8')
        os.replace(clip, output)
        os.replace(proof, str(output) + '.source.json')


def render_exposed_animation(scene):
    """Render an image sequence and seal the frames for which Blender called render_write."""
    import bpy
    # Blender -P does not consistently place the script's directory on sys.path.
    tools = str(Path(__file__).resolve().parent)
    if tools not in sys.path:
        sys.path.insert(0, tools)
    from stage_runtime import require_stage_job

    from segment_timeline import TAG
    if scene.get(TAG):
        raise ValueError('分段主工程的正式曝光请用 --render-clean 输出完整底片')
    first_output = bpy.path.abspath(scene.render.frame_path(frame=scene.frame_start))
    packet = require_stage_job('assembly', first_output, bpy.data.filepath or None)
    camera_name = scene.camera.name if scene.camera else None
    approved_render(packet, bpy.data.filepath, scene.name, camera_name)

    configure_camera_exposure(scene)
    written = {}
    errors = []

    def on_write(current, *_):
        try:
            if current != scene:
                raise ValueError(f"渲染场景意外切换为 {current.name}")
            if packet and (not current.camera or current.camera.name != camera_name):
                raise ValueError("正式曝光时主相机发生切换")
            problem = exposure_problem(current)
            if problem:
                raise ValueError(problem)
            frame = current.frame_current
            path = Path(bpy.path.abspath(current.render.frame_path(frame=frame)))
            written[frame] = dict(name=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                  shutter=current.render.motion_blur_shutter)
        except (ValueError, OSError) as exc:
            errors.append(f"f{current.frame_current}: {exc}")

    # Never seal pre-existing cached files that Blender skipped rendering.
    old = scene.render.use_overwrite
    scene.render.use_overwrite = True
    bpy.app.handlers.render_write.append(on_write)
    try:
        finished = bpy.ops.render.render(animation=True, scene=scene.name)
    finally:
        bpy.app.handlers.render_write.remove(on_write)
        scene.render.use_overwrite = old
    if errors:
        raise ValueError("运动模糊凭据未生成：" + errors[0])
    expected = set(range(scene.frame_start, scene.frame_end + 1, scene.frame_step))
    if finished != {'FINISHED'} or written.keys() != expected:
        raise ValueError("运动模糊凭据未生成：本次实渲帧不完整")
    folder = Path(bpy.path.abspath(scene.render.frame_path(frame=scene.frame_start))).parent
    folder = folder / '.camera-exposure'
    folder.mkdir(exist_ok=True)
    manifest = folder / f"{scene.frame_start}-{scene.frame_end}.json"
    record = dict(version=1, engine=scene.render.engine, frames=written)
    if packet:
        approved = packet['inputs']['camera']
        record['blend_sha256'] = approved['files'][approved['outputs']['blend']]
        record['camera'] = scene.camera.name
        record['scene'] = scene.name
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=folder, delete=False) as out:
        json.dump(record, out)
    os.replace(out.name, manifest)


def verify_exposed_frames(directory, first, count, filename_pattern='frame-%04d.jpg', *, source=None):
    """Verify the exact input sequence before passing its pattern to the packager."""
    directory = Path(directory)
    if count < 1:
        raise ValueError("交付帧段须非空")
    valid = {}
    for path in (directory / '.camera-exposure').glob('*.json'):
        document = json.loads(path.read_text())
        if document.get('version') != 1 or document.get('engine') not in EEVEE_ENGINES | {'CYCLES'}:
            continue
        if source and any(document.get(k) != v for k, v in source.items()):
            continue
        for frame, item in document['frames'].items():
            n = int(frame)
            if first <= n < first + count and item['shutter'] > 0 and item['name'] == filename_pattern % n:
                valid.setdefault(n, set()).add(item['sha256'])
    for n in range(first, first + count):
        path = directory / (filename_pattern % n)
        if n not in valid or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() not in valid[n]:
            raise ValueError(f"f{n} 缺少与当前文件一致的运动模糊实渲凭据，请用正式渲染入口重出该段")


def package_exposed_video(directory, output, pattern):
    from stage_runtime import require_stage_job
    directory, output = Path(directory).resolve(), Path(output).resolve()
    packet = require_stage_job('assembly', directory, output)
    if not packet or output.suffix.lower() != '.mp4' or Path(pattern).name != pattern:
        raise ValueError('正式底片打包须使用合装工作单、帧目录、文件名格式和 MP4 输出')
    camera = packet['inputs']['camera']
    outputs = camera['outputs']
    episode = Path(packet['episode'])
    from segment_render import segmented
    if 'caption_preview' in outputs and segmented(json.loads((episode / (outputs['preview'] + '.source.json')).read_bytes())):
        raise ValueError('分段主工程须通过 --render-clean 打包本版正式帧')
    if 'caption_preview' not in outputs:
        raise ValueError('先取本版已审的全片摄影预演')
    report = json.loads((episode / outputs['oner']).read_bytes())
    fps = json.loads((episode / outputs['burn']).read_bytes())['fps']
    first, end = report['blender_frames_inclusive']
    count = end-first+1
    source = dict(blend_sha256=camera['files'][outputs['blend']], scene=report['scene'], camera=report['camera'])
    verify_exposed_frames(directory, first, count, pattern, source=source)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        clip = Path(temp) / 'picture.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-framerate', str(fps), '-start_number', str(first),
                        '-i', str(directory / pattern), '-frames:v', str(count), '-an', '-c:v', 'libx264',
                        '-crf', '16', '-pix_fmt', 'yuv420p',
                        '-movie_timescale', str(Fraction(fps).numerator * 1000), '-movflags', '+faststart', str(clip)], check=True)
        verify_exposed_frames(directory, first, count, pattern, source=source)
        proof = Path(temp) / 'source.json'
        proof.write_text(json.dumps(dict(source, clean_sha256=file_sha(clip), camera_receipt=camera['receipt'],
                                         blender_frames_inclusive=[first, end])) + '\n')
        os.replace(clip, output)
        os.replace(proof, str(output) + '.source.json')


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if sys.argv[1:2] == ['--pack-exposed']:
        parser = argparse.ArgumentParser()
        parser.add_argument('--pack-exposed', required=True, type=Path)
        parser.add_argument('--output', required=True, type=Path)
        parser.add_argument('--pattern', default='frame-%04d.jpg')
        options = parser.parse_args()
        try:
            package_exposed_video(options.pack_exposed, options.output, options.pattern)
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
            parser.exit(1, f'正式底片打包失败：{exc}\n')
        sys.exit(0)
    import bpy
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if args[:1] == ['--render-preview']:
        parser = argparse.ArgumentParser()
        parser.add_argument('--render-preview', required=True)
        parser.add_argument('--reuse-preview')
        parser.add_argument('--changed-ranges')
        parser.add_argument('--repair-key', metavar='CHANNEL,AXIS,FRAME,VALUE')
        parser.add_argument('--save-revision', type=Path)
        options = parser.parse_args(args)
        render_camera_preview(bpy.context.scene, options.render_preview,
                              reuse_preview=options.reuse_preview, changed_ranges=options.changed_ranges,
                              repair_key=options.repair_key, save_revision=options.save_revision)
    elif args[:1] == ['--render-clean']:
        from segment_timeline import TAG
        from segment_render import render_timeline
        parser = argparse.ArgumentParser()
        parser.add_argument('--render-clean', required=True)
        parser.add_argument('--reuse-clean')
        options = parser.parse_args(args)
        if not bpy.context.scene.get(TAG):
            parser.error('旧单体工程请沿用 --render-exposed 与 --pack-exposed')
        render_timeline(bpy.context.scene, options.render_clean, 'formal', options.reuse_clean)
    elif '--render-exposed' in args:
        render_exposed_animation(bpy.context.scene)
    else:
        configure_camera_exposure(bpy.context.scene)
