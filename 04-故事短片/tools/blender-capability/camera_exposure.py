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
PREVIEW_SOURCE_VERSION = 2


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


def preview_render_inputs(bpy, source_sha, scene, size, fps):
    """Return a comparable snapshot only for renders with identifiable inputs."""
    if (bpy.data.is_dirty or any(s.rigidbody_world for s in bpy.data.scenes)
            or any(image.source in {'SEQUENCE', 'TILED'} for image in bpy.data.images)
            or any(getattr(bpy.app.handlers, name) for name in
                   ('frame_change_pre', 'frame_change_post', 'depsgraph_update_pre', 'depsgraph_update_post',
                    'render_pre', 'render_post', 'render_write'))):
        return None
    for item in bpy.data.scenes:
        editor = item.sequence_editor
        if editor and len(getattr(editor, 'strips_all', getattr(editor, 'sequences_all', ()))):
            return None
    cache_modifiers = {'CLOTH', 'DYNAMIC_PAINT', 'FLUID', 'MESH_CACHE', 'MESH_SEQUENCE_CACHE',
                       'NODES', 'OCEAN', 'SOFT_BODY'}
    if any(obj.particle_systems or any(mod.type in cache_modifiers for mod in obj.modifiers)
           for obj in bpy.data.objects):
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


def verify_preview_frame_sources(record):
    """Check the span coverage and that any reused frames name this exact source."""
    if record.get('source_version') != PREVIEW_SOURCE_VERSION:
        raise ValueError('摄影预演缺逐段来源，请用现行预演入口重新生成')
    start, stop = record['blender_frames_inclusive']
    ranges = record.get('frame_sources', [])
    reused = record.get('reused_from')
    cursor = start
    for row in ranges:
        lo, hi = row['frames']
        if lo != cursor or not lo <= hi <= stop or row['source'] not in {'rendered', 'reused'}:
            raise ValueError('摄影预演来源须按序无缝覆盖全片帧窗')
        cursor = hi + 1
    if not ranges or cursor != stop + 1:
        raise ValueError('摄影预演来源未覆盖全片帧窗')
    if any(row['source'] == 'reused' for row in ranges):
        if (not isinstance(reused, dict) or not isinstance(record.get('render_inputs'), dict)
                or reused.get('blend_sha256') != record.get('blend_sha256')
                or record['render_inputs'].get('blend_sha256') != record.get('blend_sha256')
                or not all(len(reused.get(key, '')) == 64 for key in ('preview_sha256', 'receipt_sha256'))):
            raise ValueError('复用帧缺少同源工程、旧预演或其回执指纹')
    elif reused is not None:
        raise ValueError('整条重出的预演不得登记旧帧复用')


def _prior_preview(path, inputs):
    if inputs is None:
        return None, '当前工程含未能核定的外部依赖或时序状态'
    try:
        payload = Path(str(path) + '.source.json').read_bytes()
        prior = json.loads(payload)
        verify_preview_frame_sources(prior)
        if prior['render_inputs'] != inputs or prior['blend_sha256'] != inputs['blend_sha256']:
            return None, '旧预演与本轮工程或渲染输入不同，无法证明申请范围外的帧未变化'
        if prior['preview_sha256'] != file_sha(path):
            return None, '旧预演文件与来源回执不符'
        return {'preview_sha256': prior['preview_sha256'], 'blend_sha256': prior['blend_sha256'],
                'receipt_sha256': hashlib.sha256(payload).hexdigest()}, None
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None, '缺可核验的旧预演和逐段来源回执'


def render_camera_preview(scene, destination, *, reuse_preview=None, changed_ranges=None):
    """Make the full-speed camera rehearsal and identify its actual editable source.

    A requested repair window only permits splicing when the old receipt proves
    that the same saved scene and its render inputs produced the cached frames.
    """
    import bpy
    from stage_runtime import require_stage_job

    output = Path(destination).resolve()
    master = Path(bpy.data.filepath)
    require_stage_job('camera', output, master)
    if not master.is_file() or output.suffix.lower() != '.mp4' or not scene.camera:
        raise ValueError('预演须使用已保存的主摄影工程、实际相机和 MP4 输出')
    if bool(reuse_preview) != bool(changed_ranges):
        raise ValueError('--reuse-preview 与 --changed-ranges 须成对使用')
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
        reused, fallback = _prior_preview(reused_path, inputs)
        if fallback:
            print(f'预演全段重出：{fallback}', flush=True)
    rendered = requested if reused else [(start, stop)]
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        directory = Path(temp)
        if reused:
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(reused_path),
                            '-q:v', '2', '-start_number', str(start), str(directory / 'frame-%04d.jpg')], check=True)
            if (file_sha(reused_path) != reused['preview_sha256']
                    or len(list(directory.glob('frame-*.jpg'))) != total_frames):
                raise ValueError('复用期间旧预演发生变化或解码帧数不符')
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
                      final_size=final_size, render_inputs=inputs, frame_sources=_frame_sources(start, stop, rendered))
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
        options = parser.parse_args(args)
        render_camera_preview(bpy.context.scene, options.render_preview,
                              reuse_preview=options.reuse_preview, changed_ranges=options.changed_ranges)
    elif '--render-exposed' in args:
        render_exposed_animation(bpy.context.scene)
    else:
        configure_camera_exposure(bpy.context.scene)
