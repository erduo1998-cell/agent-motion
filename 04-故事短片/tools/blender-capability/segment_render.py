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
from segment_timeline import clock, join_sources, library_path, timeline, validate_interfaces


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


def memory_cache_dirs(bpy, source):
    # Blender includes the conventional blendcache directory in blend_paths
    # even for an emitter using only a memory point cache.
    owners = [(s, s.rigidbody_world.point_cache) for s in bpy.data.scenes if s.rigidbody_world]
    for obj in bpy.data.objects:
        for system in obj.particle_systems:
            owners.append((obj, system.point_cache))
            if system.use_hair_dynamics and system.cloth:
                owners.append((obj, system.cloth.point_cache))
        owners.extend((obj, m.point_cache) for m in obj.modifiers if getattr(m, 'point_cache', None))
    dirs = set()
    for owner, cache in owners:
        if cache.use_external or cache.use_disk_cache:
            raise ValueError(f'{owner.name} 使用未封存的磁盘点缓存')
        blend = library_path(owner.library) if owner.library else source
        dirs.add(blend.parent / ('blendcache_' + blend.stem))
    return dirs


def input_paths(bpy, root, source):
    builtins = Path(bpy.utils.system_resource('DATAFILES')).resolve(strict=True)
    bundled = {}
    memory_dirs = memory_cache_dirs(bpy, source)
    deps = {source, *(library_path(lib) for lib in bpy.data.libraries)}
    # Blender resolves each path against the .blend that owns its data block.
    for name in bpy.utils.blend_paths(absolute=True, packed=False):
        if not name:
            continue  # A procedural volume has no source filepath.
        path = Path(name).resolve()
        if name.endswith(os.sep) and path in memory_dirs:
            continue
        if not path.is_file():
            raise ValueError(f'场段需要封存或修复外部引用：{name}')
        if path.is_relative_to(builtins):
            bundled[path.relative_to(builtins).as_posix()] = file_sha(path)
        else:
            deps.add(path)
    if any(not path.is_file() or not path.is_relative_to(root) for path in deps):
        raise ValueError('场段外部依赖须收进本集或打包，才能随摄影工程签审')
    return {p.relative_to(root).as_posix(): file_sha(p) for p in deps}, bundled


def verify_node_bakes(bpy):
    # Probe in the discovery copy only, before reopening the saved shot.
    # With an empty disk source Blender's pack operator succeeds only for an
    # already packed bake. It neither unpacks the payload nor writes the blend.
    probed = False
    with tempfile.TemporaryDirectory() as empty:
        for obj in bpy.data.objects:
            for mod in obj.modifiers:
                if mod.type != 'NODES':
                    continue
                for bake in mod.bakes:
                    target = mod.bake_target if bake.bake_target == 'INHERIT' else bake.bake_target
                    if target != 'PACKED':
                        raise ValueError(f'{obj.name}/{mod.name} 几何节点须使用内嵌烘焙')
                    probed = True
                    bake.directory = empty
                    bake.use_custom_path = True
                    try:
                        packed = bpy.ops.object.geometry_node_bake_pack_single(
                            session_uid=obj.session_uid, modifier_name=mod.name, bake_id=bake.bake_id)
                    except RuntimeError:
                        packed = set()
                    if packed != {'FINISHED'}:
                        raise ValueError(f'{obj.name}/{mod.name} 缺已保存的内嵌烘焙 {bake.bake_id}')
    return probed


def sources(bpy, root, source, inputs):
    scene = bpy.context.scene
    files, runtime_files = inputs
    normalized = {os.path.relpath(root / p, source.parent): value for p, value in files.items()}
    # Unknown or stateful data may still be rendered from scratch. External sequences
    # and caches need an explicit frozen representation before they can be signed.
    if (any(i.source in {'SEQUENCE', 'TILED', 'MOVIE'} and not i.packed_file for i in bpy.data.images)
            or any(v.filepath or v.is_sequence for v in bpy.data.volumes)
            or bpy.data.cache_files or bpy.data.movieclips or bpy.data.sounds
            or any(s.sequence_editor and s.sequence_editor.strips for s in bpy.data.scenes)):
        raise ValueError('场段含未封存的外部序列、缓存或嵌套剪辑，请先烘焙并打包')
    reasons = []
    if bpy.data.is_dirty:
        reasons.append('工程存在未保存改动')
    if scene.render.use_stamp:
        reasons.append('画面启用了动态渲染印记')
    if any(getattr(bpy.app.handlers, h) for h in ('frame_change_pre', 'frame_change_post', 'depsgraph_update_pre',
                                                  'depsgraph_update_post', 'render_pre', 'render_post', 'render_write')):
        reasons.append('存在运行时渲染回调')
    if any(s.rigidbody_world for s in bpy.data.scenes):
        reasons.append('刚体世界须重新求值')
    if any(i.source in {'TILED', 'SEQUENCE'} for i in bpy.data.images):
        reasons.append('多幅图像须重新求值')
    # External cache writers and file-output compositor nodes have side effects.
    for group in [*bpy.data.node_groups, *(s.node_tree for s in bpy.data.scenes if getattr(s, 'node_tree', None))]:
        if any(n.type in {'OUTPUT_FILE', 'SCRIPT'} or n.bl_idname.startswith('GeometryNodeImport') for n in group.nodes):
            raise ValueError('场段须将外部脚本、节点文件导入与合成文件输出冻结为普通资产')
    for obj in bpy.data.objects:
        for system in obj.particle_systems:
            cache = system.point_cache
            static = (system.settings.type == 'HAIR' and not system.use_hair_dynamics or
                      system.settings.type == 'EMITTER' and system.settings.physics_type == 'NO')
            if not static and not (cache.is_baked and not cache.is_outdated and not cache.is_frame_skip):
                reasons.append(f'{obj.name}/{system.name} 粒子动力学缺有效内嵌烘焙')
        for mod in obj.modifiers:
            if mod.type in {'CLOTH', 'DYNAMIC_PAINT', 'MESH_CACHE', 'MESH_SEQUENCE_CACHE', 'OCEAN', 'SOFT_BODY'}:
                reasons.append(f'{obj.name}/{mod.name} 的 {mod.type} 须重新求值')
            if mod.type == 'FLUID':
                raise ValueError('外部模拟缓存须烘焙进场段再签审')
    config = Path(bpy.utils.system_resource('DATAFILES', path='colormanagement')).resolve(strict=True)
    if Path(os.environ.get('OCIO', config / 'config.ocio')).resolve() != config / 'config.ocio':
        raise ValueError('分段渲染须使用随 Blender 封存的色彩配置')
    environment = dict(bundled_assets=runtime_files, build=bpy.app.build_hash.decode(), version=bpy.app.version_string,
                       host=platform.node(), platform=platform.platform(), machine=platform.machine(),
                       color={str(p.relative_to(config)): file_sha(p) for p in config.rglob('*') if p.is_file()},
                       renderer=[file_sha(HERE / p) for p in ('camera_exposure.py','segment_render.py','segment_timeline.py')])
    return files, digest(normalized), digest(environment), reasons


def render_shot(options):
    import bpy
    root = Path(options['root'])
    source = Path(bpy.data.filepath).resolve(strict=True)
    # Discover the complete dependency set from this standalone shot, not from
    # the subset of its IDs pulled into the editor master. Reopen after hashing
    # so the renderer consumes the exact bytes that were fingerprinted.
    baseline = input_paths(bpy, root, source)
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    if verify_node_bakes(bpy):
        bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    scene = bpy.data.scenes[options['scene']]
    bpy.context.window.scene = scene
    profile = options['profile']
    lo, hi = options['frames']
    if (scene.name != options['scene'] or (lo, hi) != (scene.frame_start, scene.frame_end)
            or list(clock(scene)) != options['clock'] or scene.frame_step != 1 or exposure_problem(scene)):
        raise ValueError('场段时钟、相机曝光或输入场景与主时间线不符')
    from stage_runtime import require_stage_job
    require_stage_job('camera' if profile == 'preview' else 'assembly', source, root / '.render-cache' / profile)
    inputs = input_paths(bpy, root, source)
    if inputs != baseline:
        raise ValueError('场段依赖在打开前后不一致')
    files, content, environment, reasons = sources(bpy, root, source, inputs)
    validate_interfaces(scene, options.get('interfaces', []))
    if any(Path(path).relative_to(root).as_posix() not in files for path in options.get('neighbors', [])):
        raise ValueError('跨场接点须实际链接两端的场段源，再生成预演')
    key = digest([profile, content, environment, scene.name, lo, hi])
    result = dict(scene=scene.name, frames=[lo,hi], files=files, content=content, environment=environment,
                  key=key, reusable=not reasons, reuse_blockers=reasons, source='rendered', blend=source.relative_to(root).as_posix())
    prior = options['trusted'].get(key) if not reasons else None
    if reasons:
        print(f"{scene.name} 本次重渲（缓存不可复用）：{'；'.join(reasons)}", flush=True)
    if prior and checked_cache(root, *prior, lo, hi, profile):
        result.update(cache=prior[0], pixels=prior[1], source='reused')
    else:
        if prior:
            print(f'{scene.name} 原始帧缓存校验失败，重新渲染', flush=True)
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
    # Independently opened shots may own extra IDs that the VSE doesn't load.
    # Pin the union, verifying shared files agree wherever they are encountered.
    master_paths = {library_path(lib) for lib in bpy.data.libraries}
    for name in bpy.utils.blend_paths(absolute=True, packed=False):
        if not name:
            continue  # A procedural volume has no source filepath.
        path = Path(name).resolve()
        if path.is_relative_to(root) and path.is_file():
            master_paths.add(path)
    sealed = {p: file_sha(p) for p in master_paths}
    sealed[master] = master_sha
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
                           **joins.get(index, {}))
            job.write_text(json.dumps(options))
            subprocess.run([bpy.app.binary_path, '-b', '--factory-startup','--disable-autoexec',str(source),
                            '-S',shot.name,'--python-exit-code','1','-P',__file__,'--',str(job),str(report)],check=True)
            result = read_packet(report)
            for name, sha in result['files'].items():
                if sealed.setdefault(root / name, sha) != sha:
                    raise ValueError(f'主时间线或其他场段绑定了不同版本：{name}')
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
        if any(file_sha(path) != sha for path, sha in sealed.items()):
            raise ValueError('主时间线或场段依赖在编码期间发生变化')
        for shot in records:
            hashes = read_packet(root / shot['cache'] / 'frames.json')
            if (digest(hashes) != shot['pixels']
                    or any(file_sha(tmp / f'{int(f):08d}.png') != v for f,v in hashes.items())):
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
