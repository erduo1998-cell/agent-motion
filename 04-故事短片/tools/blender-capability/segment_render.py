"""Render isolated native shot sources. Reuse needs both input identity and signed raw pixels."""
import errno
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from camera_exposure import exposure_problem, file_sha
from segment_timeline import clock, join_sources, library_path, timeline


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def read_packet(path):
    return json.loads(path.read_bytes())


def approved_cache(root, packet, profile, explicit):
    from stage_runtime import STATE_DIR
    candidates = []
    if packet:
        stage, role = ('camera', 'preview') if profile == 'preview' else ('assembly', 'clean')
        for row in read_packet(root / STATE_DIR / 'ledger.json')['stages'].get(stage, []):
            if row['state'] in ('passed', 'failed') and role in row.get('outputs', {}):
                name = row['outputs'][role] + '.source.json'
                candidates.append((root / name, row['files'].get(name)))
    elif explicit:
        candidates.append((Path(str(explicit) + '.source.json'), None))
    trusted = {}
    for path, signed in candidates:
        if not path.is_file():
            continue
        data = path.read_bytes()
        if packet and hashlib.sha256(data).hexdigest() != signed:
            continue
        proof = json.loads(data)
        if proof.get('segment_profile') == profile:
            for shot in proof['segments']:
                if shot['reusable']:
                    trusted[shot['key']] = [shot['cache'], shot['pixels']]
    return trusted


def checked_cache(root, directory, expected, lo, hi, profile):
    try:
        cache = (root / directory).resolve(strict=True)
        if not cache.is_relative_to(root / '.render-cache' / profile):
            return False
        hashes = read_packet(cache / 'frames.json')
        if set(hashes) != {str(f) for f in range(lo, hi+1)} or digest(hashes) != expected:
            return False
        return all(file_sha(cache / f'{int(f):08d}.png') == value for f, value in hashes.items())
    except (OSError, ValueError, TypeError):
        return False


def sources(bpy, root, source):
    from camera_exposure import identifiable_scene
    scene = bpy.context.scene
    # Blender resolves the file graph of this shot in a fresh process, including nested libraries.
    builtins = Path(bpy.utils.system_resource('DATAFILES')).resolve(strict=True)
    runtime_files = {}
    deps = {source, *(library_path(lib) for lib in bpy.data.libraries)}
    for name in bpy.utils.blend_paths(absolute=True, packed=False):
        path = Path(name).resolve()
        if not path.is_file():
            raise ValueError(f'场段需要封存或修复外部引用：{name}')
        if path.is_relative_to(builtins):
            runtime_files[path.relative_to(builtins).as_posix()] = file_sha(path)
        else:
            deps.add(path)
    if any(not path.is_file() or not path.is_relative_to(root) for path in deps):
        raise ValueError('场段外部依赖须收进本集或打包，才能随摄影工程签审')
    files = {p.relative_to(root).as_posix(): file_sha(p) for p in deps}
    normalized = {os.path.relpath(p, source.parent): files[p.relative_to(root).as_posix()] for p in deps}
    # Unknown or stateful data may still be rendered from scratch. External sequences
    # and caches need an explicit frozen representation before they can be signed.
    if (any(i.source in {'SEQUENCE', 'TILED', 'MOVIE'} and not i.packed_file for i in bpy.data.images)
            or bpy.data.volumes or bpy.data.cache_files or bpy.data.movieclips or bpy.data.sounds
            or any(s.sequence_editor and s.sequence_editor.strips for s in bpy.data.scenes)):
        raise ValueError('场段含未封存的外部序列、缓存或嵌套剪辑，请先烘焙并打包')
    reusable = identifiable_scene(bpy) and not scene.render.use_stamp
    # External cache writers and file-output compositor nodes have side effects.
    for group in [*bpy.data.node_groups, *(s.node_tree for s in bpy.data.scenes if getattr(s, 'node_tree', None))]:
        if any(n.type in {'OUTPUT_FILE', 'SCRIPT'} for n in group.nodes):
            raise ValueError('场段须将外部脚本与合成文件输出冻结为普通资产')
    point_caches = [s.rigidbody_world.point_cache for s in bpy.data.scenes if s.rigidbody_world]
    for obj in bpy.data.objects:
        point_caches.extend(system.point_cache for system in obj.particle_systems)
        for mod in obj.modifiers:
            cache = getattr(mod, 'point_cache', None)
            if cache:
                point_caches.append(cache)
            if mod.type == 'NODES' and any(
                getattr(bake, 'bake_target', 'INHERIT') != 'PACKED' and
                (getattr(bake, 'bake_target', 'INHERIT') != 'INHERIT' or getattr(mod, 'bake_target', None) != 'PACKED')
                for bake in getattr(mod, 'bakes', ())
            ):
                raise ValueError('几何节点模拟须用内嵌烘焙，才能冻结场段输入')
            if mod.type == 'FLUID':
                raise ValueError('外部模拟缓存须烘焙进场段再签审')
    if any(cache.use_external or cache.use_disk_cache for cache in point_caches):
        raise ValueError('刚体、粒子或修改器使用了未封存的磁盘缓存')
    config = Path(bpy.utils.system_resource('DATAFILES', path='colormanagement')).resolve(strict=True)
    if Path(os.environ.get('OCIO', config / 'config.ocio')).resolve() != config / 'config.ocio':
        raise ValueError('分段渲染须使用随 Blender 封存的色彩配置')
    environment = dict(bundled_assets=runtime_files, build=bpy.app.build_hash.decode(), version=bpy.app.version_string,
                       host=platform.node(), platform=platform.platform(), machine=platform.machine(),
                       color={str(p.relative_to(config)): file_sha(p) for p in config.rglob('*') if p.is_file()},
                       renderer=[file_sha(HERE / p) for p in ('camera_exposure.py','segment_render.py','segment_timeline.py')])
    return files, digest(normalized), digest(environment), reusable


def render_shot(options):
    import bpy
    root = Path(options['root'])
    source = Path(bpy.data.filepath).resolve(strict=True)
    scene = bpy.context.scene
    profile = options['profile']
    lo, hi = options['frames']
    if (scene.name != options['scene'] or (lo, hi) != (scene.frame_start, scene.frame_end)
            or list(clock(scene)) != options['clock'] or scene.frame_step != 1 or exposure_problem(scene)):
        raise ValueError('场段时钟、相机曝光或输入场景与主时间线不符')
    from stage_runtime import require_stage_job
    require_stage_job('camera' if profile == 'preview' else 'assembly', source, root / '.render-cache' / profile)
    files, content, environment, reusable = sources(bpy, root, source)
    if any(path not in files for path in options['neighbors']):
        raise ValueError('跨场接点须实际链接两端的场段源，再生成预演')
    key = digest([profile, content, environment, scene.name, lo, hi])
    result = dict(scene=scene.name, frames=[lo,hi], files=files, content=content, environment=environment,
                  key=key, reusable=reusable, source='rendered', blend=source.relative_to(root).as_posix())
    prior = options['trusted'].get(key) if reusable else None
    if prior and checked_cache(root, *prior, lo, hi, profile):
        result.update(cache=prior[0], pixels=prior[1], source='reused')
    else:
        base = root / '.render-cache' / profile
        base.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix='frames-', dir=base))
        try:
            r = scene.render
            if profile == 'preview':
                r.resolution_percentage = max(1, r.resolution_percentage // 2)
                if r.engine == 'CYCLES':
                    scene.cycles.samples = min(scene.cycles.samples, 2)
                else:
                    if hasattr(scene.eevee, 'taa_render_samples'):
                        scene.eevee.taa_render_samples = min(scene.eevee.taa_render_samples, 4)
                    if hasattr(scene.eevee, 'use_raytracing'):
                        scene.eevee.use_raytracing = False
            r.image_settings.file_format = 'PNG'
            r.image_settings.color_mode = 'RGB'
            r.filepath = str(directory / '########.png')
            r.use_file_extension = True
            written = {}
            def on_write(s, *_):
                if s == scene and not exposure_problem(s):
                    frame = s.frame_current
                    written[str(frame)] = file_sha(directory / f'{frame:08d}.png')
            bpy.app.handlers.render_write.append(on_write)
            try:
                if bpy.ops.render.render(animation=True, scene=scene.name) != {'FINISHED'}:
                    raise ValueError('场段渲染中断')
            finally:
                bpy.app.handlers.render_write.remove(on_write)
            if set(written) != {str(f) for f in range(lo,hi+1)}:
                raise ValueError('场段缺逐帧曝光凭据')
            (directory / 'frames.json').write_text(json.dumps(written))
            result.update(cache=directory.relative_to(root).as_posix(), pixels=digest(written))
        except BaseException:
            shutil.rmtree(directory)
            raise
    if any(file_sha(root / path) != value for path, value in files.items()):
        raise ValueError('场段渲染期间输入已变化')
    return result


def segmented(record):
    """Public v3 was a monolithic camera proof; legacy segmented v3 has a separate shape."""
    return record.get('source_version') == 4 or (
        record.get('source_version') == 3 and ('segment_profile' in record or 'segments' in record))


def validate_record(record):
    profile = record['segment_profile']
    lo, hi = record['blender_frames_inclusive']
    cursor = lo
    spans = []
    for shot in record['segments']:
        first, last = shot['frames']
        relative_inputs = {os.path.relpath(name, Path(shot['blend']).parent): sha
                           for name, sha in shot['files'].items()}
        if (shot['content'] != digest(relative_inputs) or first != cursor or not first <= last <= hi or shot['source'] not in ('rendered','reused')
                or shot['blend'] not in shot['files'] or (shot['source'] == 'reused' and not shot['reusable'])
                or any(len(v) != 64 for v in (*shot['files'].values(),shot['pixels'],shot['environment'],shot['content']))
                or shot['key'] != digest([profile,shot['content'],shot['environment'],shot['scene'],first,last])):
            raise ValueError('场段输入、来源或连续帧窗不完整')
        spans.append(dict(frames=[first,last], source=shot['source']))
        cursor = last + 1
    if cursor != hi+1 or record['frame_sources'] != spans or profile not in ('preview','formal'):
        raise ValueError('场段未无缝覆盖完整交件')


def render_timeline(scene, destination, profile, explicit=None):
    import bpy
    from stage_runtime import managed_episode, require_stage_job
    from camera_exposure import approved_render
    master = Path(bpy.data.filepath).resolve(strict=True)
    output = Path(destination).resolve()
    packet = require_stage_job('camera' if profile == 'preview' else 'assembly', master, output)
    root = managed_episode(master) or Path(os.path.commonpath([master.parent, output.parent]))
    if packet and (managed_episode(output) != root or output.is_relative_to(root / '.stage-handoff')):
        raise ValueError('输出须位于本集制作目录')
    if output.suffix.lower() != '.mp4' or bpy.data.is_dirty:
        raise ValueError('分段渲染须从已保存的主工程输出 MP4')
    master_sha = file_sha(master)
    if profile == 'formal':
        approved_render(packet, master, scene.name, scene.camera.name)
    shots = timeline(scene)
    # The child loads fresh bytes. Fingerprint inputs before any child opens a shot,
    # then match its independently resolved graph before accepting a frame.
    paths = {master, *(library_path(lib) for lib in bpy.data.libraries)}
    paths.update(Path(p).resolve(strict=True) for p in bpy.utils.blend_paths(absolute=True, packed=False)
                 if Path(p).resolve().is_relative_to(root))
    baseline = {p: file_sha(p) for p in paths}
    joins = join_sources(scene, shots)
    trusted = approved_cache(root, packet, profile, explicit)
    output.parent.mkdir(parents=True, exist_ok=True)
    full_clock = list(clock(scene))
    fps = full_clock[0] / full_clock[1]
    if not fps.is_integer():
        raise ValueError('分段渲染须沿用整数帧率')
    records = []
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        tmp = Path(tmp)
        job, report = tmp / 'job.json', tmp / 'result.json'
        for index, shot in enumerate(shots):
            source = library_path(shot.library)
            if not source.is_relative_to(root):
                raise ValueError('场段源须在本集目录内')
            options = dict(root=str(root), profile=profile, scene=shot.name, clock=full_clock,
                           frames=[shot.frame_start,shot.frame_end], trusted=trusted,
                           neighbors=[str(p.relative_to(root)) for p in joins.get(index, [])])
            job.write_text(json.dumps(options))
            subprocess.run([bpy.app.binary_path, '-b', '--factory-startup','--disable-autoexec',str(source),
                            '-S',shot.name,'--python-exit-code','1','-P',__file__,'--',str(job),str(report)],check=True)
            result = read_packet(report)
            records.append(result)
            directory = root / result['cache']
            if not checked_cache(root,result['cache'],result['pixels'],*result['frames'],profile):
                raise ValueError('拼接前原始帧校验失败')
            for f in range(shot.frame_start,shot.frame_end+1):
                name = f'{f:08d}.png'
                try:
                    os.link(directory / name, tmp / name)
                except OSError as exc:
                    if exc.errno != errno.EXDEV:
                        raise
                    shutil.copyfile(directory / name, tmp / name)
        first, last = scene.frame_start, scene.frame_end
        clip = tmp / 'cut.mp4'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-framerate',str(int(fps)),'-start_number',str(first),
                        '-i',str(tmp / '%08d.png'),'-frames:v',str(last-first+1),'-an','-c:v','libx264','-crf',
                        '18' if profile == 'preview' else '16','-pix_fmt','yuv420p','-movie_timescale',
                        str(int(fps)*1000),str(clip)],check=True)
        record = dict(source_version=4,segment_profile=profile,segments=records,blend_sha256=master_sha,
                      scene=scene.name,camera=scene.camera.name,blender_frames_inclusive=[first,last],
                      final_size=[v * full_clock[4] // 100 for v in full_clock[2:4]],
                      frame_sources=[dict(frames=s['frames'],source=s['source']) for s in records])
        record['preview_sha256' if profile == 'preview' else 'clean_sha256'] = file_sha(clip)
        if packet and profile == 'formal':
            approved = packet['inputs']['camera']
            record['camera_receipt'] = approved['receipt']
            compare_sources(read_packet(root / (approved['outputs']['preview'] + '.source.json')), record)
        validate_record(record)
        if file_sha(master) != master_sha:
            raise ValueError('主时间线在渲染期间发生变化')
        for shot in records:
            if any(baseline.get((root / p).resolve()) != v for p, v in shot['files'].items()):
                raise ValueError('场段依赖在打开前后不一致')
            hashes = read_packet(root / shot['cache'] / 'frames.json')
            if (digest(hashes) != shot['pixels']
                    or any(file_sha(tmp / f'{int(f):08d}.png') != v for f,v in hashes.items())
                    or any(file_sha(root / p) != v for p,v in shot['files'].items())):
                raise ValueError('编码期间场段输入或原始帧已改变')
        report.write_text(json.dumps(record,ensure_ascii=False)+'\n')
        os.replace(clip,output)
        os.replace(report,str(output)+'.source.json')


def compare_sources(preview, formal):
    if not segmented(preview) and not segmented(formal):
        return
    if not segmented(preview) or not segmented(formal):
        raise ValueError('预演与正式底片使用了不同的场段来源格式')
    validate_record(preview)
    validate_record(formal)
    keys = ('blend','scene','frames','files','content','environment')
    if (preview['segment_profile'] != 'preview' or formal['segment_profile'] != 'formal'
            or [[s[k] for k in keys] for s in preview['segments']] != [[s[k] for k in keys] for s in formal['segments']]):
        raise ValueError('正式底片场段与已审预演的来源或顺序不符')


if __name__ == '__main__':
    job, report = map(Path,sys.argv[sys.argv.index('--')+1:])
    report.write_text(json.dumps(render_shot(read_packet(job)), ensure_ascii=False))
