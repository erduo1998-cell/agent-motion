"""Exercise the public handoff on a synthetic two-set episode. No live review is altered."""
import json
import os
import uuid
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

from delivery_fixture import build_lookdev_blend, build_performances, fill_scene_checks, make_varied_image, prepare_episode
import tempfile

from test_stage_handoff import fixture_environment

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from check_action_review import prepare, snapshot, verify
from check_camera_handoff import check_scene_reviews, read_packages
from check_shotlist import check
from narration_clock import digest


class DeliveryTests(unittest.TestCase):
    def test_camera_director_matches_each_hosts_assignment(self):
        from stage_contracts import validate_assignment
        with tempfile.TemporaryDirectory() as tmp:
            episode = Path(tmp)
            production = episode / "PRODUCTION.md"
            director_uuid = str(uuid.uuid4())
            for director, actor in [("/workbuddy/camera", "/workbuddy/camera"),
                                    ("/claude/photographer", "/claude/photographer"),
                                    (director_uuid.upper(), director_uuid),
                                    ("测试摄影", "/demo/camera")]:
                with self.subTest(director=director):
                    production.write_text(f"运镜导演：{director}\n运镜导演 Agent：{actor}\n", encoding="utf-8")
                    validate_assignment(episode, "camera", actor)
                    with self.assertRaisesRegex(ValueError, "与 PRODUCTION 的运镜导演不一致"):
                        validate_assignment(episode, "camera", "/another/session")
                    if director.startswith("/") or director == director_uuid.upper():
                        production.write_text(f"运镜导演：{director}\n运镜导演 Agent：/another/session\n", encoding="utf-8")
                        with self.assertRaisesRegex(ValueError, "与 PRODUCTION 的运镜导演不一致"):
                            validate_assignment(episode, "camera", "/another/session")

    def test_release_and_receiver_recheck(self):
        self.exercise_release(False)

    def test_segmented_camera_to_reviewed_delivery(self):
        self.exercise_release(True)

    def test_camera_returns_approved_acting(self):
        self.exercise_release(True, return_to_acting=True)

    def exercise_release(self, segmented, return_to_acting=False):
        blender = os.environ.get('AGENT_MOTION_BLENDER') or shutil.which('blender')
        if not blender or not Path(blender).is_file():
            self.skipTest('Blender 未安装')
        from PIL import Image
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        episode = Path(tmp.name)
        prepare_episode(episode)
        with (episode / 'SCOPE.md').open('a') as out:
            out.write("""
## 现场辨认
| 辨认号 | SET | SRT 编号 | 观众要辨清什么 | 可能误认成什么 | 画面辨据与参考 |
| --- | --- | --- | --- | --- | --- |
| R1 | S1 | 1 | 人在哪操作 | 离体手在展台 | 手臂和闸槽同框 |
| R2 | S2 | 2 | 船停在哪里 | 船身在模型架上 | 石阶水线紧靠船舷 |
""")
        tool = Path(__file__).resolve().parents[1] / 'deliver_reviewed_cut.py'
        gate = tool.with_name('stage_handoff.py')
        def host_id(name):
            return str(uuid.uuid5(uuid.NAMESPACE_URL, 'fixture-host/' + name))
        def command(*args):
            env = fixture_environment()
            if len(args) > 5 and args[1] == gate and '--actor' in args:
                verb = args[3]
                actor = args[args.index('--actor') + 1]
                role = 'fixture-director' if verb in ('start', 'review') else actor
                env['CODEX_THREAD_ID'] = host_id(role)
            return subprocess.run(list(map(str, args)), env=env, capture_output=True, text=True)
        def checked(*args):
            result = command(*args)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            return result.stdout
        def stage(verb, name, *args):
            return json.loads(checked(sys.executable, gate, episode, verb, name, *args))
        def run_job(work, *args):
            return checked(sys.executable, gate, episode, 'run', work['stage'], '--actor', work['worker'],
                           '--attempt', work['attempt'], '--', *args)
        def start(name):
            return stage('start', name, '--actor', '/root/' + name.replace('-', '_') + '_worker')
        def submit(work, outputs):
            name = work['stage']
            files = []
            for role, path in outputs.items():
                files.extend(['--output', f'{role}={path}'])
            stage('submit', name, '--actor', work['worker'], '--attempt', work['attempt'], *files)
            reviewer = '/root/' + name.replace('-', '_') + '_review'
            return stage('review', name, '--actor', reviewer, '--attempt', work['attempt'])
        def approve(review):
            name = review['stage']
            findings = [dict(file=file, at='临时夹具第一个样例', observed='与预设的测试输入一致')
                        for file in review['outputs'].values()]
            if 'inventory' in review['outputs']:
                items = json.loads((episode / review['outputs']['inventory']).read_bytes())['items']
                keys = ('source', 'preview', 'closeup', 'atmosphere') if name == 'look-dev' else ('source', 'preview')
                for item in items:
                    for key in keys:
                        findings.append(dict(file=item[key], at=item['id'], observed='夹具源或视图覆盖此项'))
            data = {key: review[key] for key in ('stage', 'attempt', 'reviewer', 'submission_sha256')}
            data.update(decision='pass', observations=findings, worker_host=review['worker_host'],
                        reviewer_host=host_id(review['reviewer']))
            if name == 'look-dev':
                data['lookdev_audit'] = {
                    'benchmark_comparison': '与项目视觉标杆同屏对照，表面贴图与阴影层次达标',
                    'materials_and_textures': '实景打包贴图与凹凸粗糙度真实清晰，无塑料块',
                    'weather_and_lighting': '段落情绪天气云层与主光方向一致',
                    'background_and_atmosphere': '远景层次、薄雾氛围与标牌时代风格一致',
                }
            if name == 'voice':
                data['human_source'] = dict(speaker='集成测试音轨夹具', provenance='临时测试生成的三秒 PCM', recording=audio)
            report = f"review-{name}.json"
            if name == 'camera':
                (episode / report).write_text(json.dumps(data))
                missing = command(sys.executable, gate, episode, 'decide', name, '--actor', review['reviewer'],
                                  '--attempt', review['attempt'], '--report', report, '--result', 'pass')
                self.assertIn('原速连续', missing.stderr)
                data['preview_review'] = dict(viewed_frames=[0,90], route='第10帧主机位从闸槽往石阶移',
                                              action_visibility='第23帧方块向上移',
                                              motion_and_transitions='第10至33帧硬切雷达零突变，方块与灯光均为平滑渐变无卡顿',
                                              caption_and_labels='第33帧字幕下方有空隙')
            if name == 'assembly':
                (episode / report).write_text(json.dumps(data))
                missing = command(sys.executable, gate, episode, 'decide', name, '--actor', review['reviewer'],
                                  '--attempt', review['attempt'], '--report', report, '--result', 'pass')
                self.assertIn('原速连续', missing.stderr)
                data['final_review'] = dict(viewed_frames=[0,90], picture_match='第10帧机位对应闸槽',
                                            exposure='第23帧方块边缘清晰', captions='第33帧落幅文字位于下方')
            (episode / report).write_text(json.dumps(data))
            return stage('decide', name, '--actor', review['reviewer'], '--attempt', review['attempt'],
                         '--report', report, '--result', 'pass')
        def seal_stage(name, outputs):
            return approve(submit(start(name), outputs))
        def write_json(file, content):
            (episode / file).write_text(json.dumps(content, ensure_ascii=False))
        def check_space_error(expected):
            result = command(sys.executable, tool.with_name('check_camera_handoff.py'), episode, '--scene-review')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(expected, result.stderr)
        def blocked_camera():
            result = command(sys.executable, gate, episode, 'start', 'camera', '--actor', '/root/camera_worker')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('acting', result.stderr)

        production = episode / 'PRODUCTION.md'
        production.write_text(production.read_text().replace('逐场独立复核与落幅演出 v3','现场关系与辨认 v4')
                              .replace('测试摄影', '/root/camera_worker'))
        (episode / 'writing/v1/brief.md').write_text('<!-- story-brief-v2 -->\n以闩头和船靠岸讲解闸口的工作。')
        (episode / 'writing/v1/evidence.md').write_text('临时夹具的写稿资料。')
        seal_stage('brief', dict(brief='writing/v1/brief.md', evidence='writing/v1/evidence.md'))
        writing = 'writing/v1/'
        for name in ('sources', 'handoff'):
            (episode / writing / (name + '.md')).write_text(f'{episode.name} / v1\n本轮静态集成测试的原样回传。')
        script_approved = seal_stage('script', {k: writing + k + '.md' for k in ('script','sources','handoff')})
        blocked_voice = command(sys.executable, gate, episode, 'start', 'voice', '--actor', '/root/voice_worker')
        self.assertNotEqual(blocked_voice.returncode, 0)
        self.assertIn('旁白原稿创作者确认', blocked_voice.stderr)
        production.write_text(
            production.read_text()
            + f"\n### 旁白原稿创作者确认\n\n创作者已审阅并确认本版旁白（轮次 {script_approved['attempt']} / 回执 {script_approved['receipt']}），准予启动配音。\n"
        )
        audio = 'sound/voice-v1/voice.wav'
        srt = 'sound/alignment-v1/narration.srt'
        clock = 'sound/alignment-v1/alignment.json'
        seal_stage('voice', dict(audio=audio))
        seal_stage('alignment', dict(srt=srt, alignment=clock))
        seal_stage('scope', dict(scope='SCOPE.md'))
        seal_stage('direction', dict(shotlist='shotlist.md'))
        # The direction card cites one local reference line. Changing its contents
        # closes the art branch until an actual approved source is available again.
        reference = episode / 'REFERENCE.md'
        original_source = reference.read_text()
        reference.write_text(original_source + '\n与所引行无关的补注。\n')
        stage('check', 'direction')
        reference.write_text('替换了原来的馆藏样件依据。')
        stale_art = command(sys.executable, gate, episode, 'start', 'set-art', '--actor', '/root/set_art_worker')
        self.assertNotEqual(stale_art.returncode, 0)
        reference.write_text(original_source)
        for dept, names in [('set-art', ['S1','S2']), ('character-assets', ['守闸人','船工'])]:
            work = start(dept)
            inventory = []
            for name in names:
                source, preview = f'{name}.py', f'{name}.png'
                (episode / source).write_text('import bpy\nbpy.ops.mesh.primitive_cube_add(size=.3)\n')
                Image.new('RGB', (48, 32), 'navy').save(episode / preview)
                inventory.append(dict(id=name, source=source, preview=preview))
            manifest = dept + '.json'
            write_json(manifest, dict(items=inventory, style='stickman'))
            approve(submit(work, dict(inventory=manifest)))
        ld_work = start('look-dev')
        ld_tex = episode / 'ld-tex.png'
        make_varied_image(ld_tex)
        ld_blend = episode / 'lookdev.blend'
        build_lookdev_blend(blender, ld_blend, ld_tex)
        ld_items, ld_moods = [], []
        for name in ('S1', 'S2'):
            for kind in ('preview', 'closeup', 'atmosphere'):
                make_varied_image(episode / f'ld-{name}-{kind}.png')
            ld_items.append(dict(id=name, source='lookdev.blend', preview=f'ld-{name}-preview.png',
                                 closeup=f'ld-{name}-closeup.png', atmosphere=f'ld-{name}-atmosphere.png'))
            ld_moods.append(dict(set=name, mood='叙事建立', weather='晴空薄云', lighting='暖阳侧光与远景薄雾'))
        write_json('look-dev.json', dict(
            benchmark_ref='assets/benchmarks/lookdev-standard-v1/README.md',
            weather_moods=ld_moods, items=ld_items))
        ld_approved = approve(submit(ld_work, dict(inventory='look-dev.json')))
        production.write_text(
            production.read_text()
            + f"\n### 材质与氛围定调核阅\n\n已亲审材质轮次 {ld_approved['attempt']}（回执 {ld_approved['receipt']}），材质贴图、情绪天气与远景薄雾达到标杆，准予实演。\n"
        )
        stills_dir = episode / 'review/stills'
        stills_dir.mkdir(parents=True, exist_ok=True)
        for idx, name in enumerate(('S1', 'S2'), 1):
            make_varied_image(stills_dir / f'{idx:02d}_{name}_lookdev.png')
        blocked_acting = command(sys.executable, gate, episode, 'start', 'acting', '--actor', '/root/acting_worker')
        self.assertNotEqual(blocked_acting.returncode, 0)
        self.assertIn('场景与材质定帧创作者确认', blocked_acting.stderr)
        production.write_text(
            production.read_text()
            + f"\n### 场景与材质定帧创作者确认\n\n创作者已核验 review/stills/ 定帧（轮次 {ld_approved['attempt']} / 回执 {ld_approved['receipt']}），同意进入实演与运镜。\n"
        )
        work = start('acting')
        build_performances(episode, blender)
        write_json('takes.json', dict(files=['performance.blend', 'S1.mp4','S2.mp4']))
        acting = submit(work, dict(takes='takes.json'))
        blocked_camera()
        check_space_error('缺当前工程与预演的独立复核')
        _, beats, joins = check(episode, require_framing=True)
        _, packages = read_packages(episode, beats, 30)
        check_scene_reviews(episode, packages, beats, joins, prepare=True)
        for path in (episode / 'review/scene-contacts').glob('*.json'):
            data = json.loads(path.read_bytes())
            data.update(asset_authors=['现场美术'], reviewer='/root/acting_review')
            for obs in data['observations']:
                group = obs['beat']
                data['contact_plan'][group] = []
                interval = data['take']['beat_windows'][group]
                if obs['point']:
                    interval = data['take']['material_points'][obs['point']]['window']
                obs.update(window=interval, relation='闩头与底座边缘', seen='立方块的底边压住挡块', status='通过')
            fill_scene_checks(data)
            # Exercise the machine-checkable evidence contract with a small test image.
            from PIL import ImageDraw
            image = episode / (data['take']['scene'] + '-side.png')
            evidence = Image.new('RGB', (64, 48), 'white')
            ImageDraw.Draw(evidence).rectangle((5, 12, 37, 29), fill='navy')
            evidence.save(image)
            space = data['scene_checks']['space']
            space.update(context='纯物件或示意', view='侧视全景', image=image.name, sha256=digest(image),
                         clear_pairs=[], measure=dict(objects=['MooringCleat','PierMarker'], method='原点间距',
                                                      value=1, unit='BU'))
            if data['take']['scene'] == 'S1':
                space.update(context='人物操作台面或设备', body='操作者在工作面左侧，双脚着地',
                             clear_pairs=[['BoltTip', 'ClearStop']],
                             measure=dict(objects=['BoltTip', 'ClearStop'], method='X净距', value=.85, unit='m'))
                active = path
            path.write_text(json.dumps(data))
        complete = active.read_bytes()
        old_record = json.loads(complete)
        old_record['scene_checks']['space'] = {key: old_record['scene_checks']['space'][key]
                                              for key in ('beat', 'frame', 'seen', 'status')}
        old_path = active.with_name(active.name.replace('scene-v4.json', 'scene-v3.json'))
        old_path.write_text(json.dumps(old_record))
        old_bytes = old_path.read_bytes()
        active.unlink()
        check_scene_reviews(episode, packages, beats, joins, prepare=True)
        migrated = json.loads(active.read_bytes())
        self.assertEqual(migrated['observations'], old_record['observations'])
        self.assertEqual(migrated['scene_checks']['space']['status'], '待复核')
        self.assertEqual(migrated['scene_checks']['look'], old_record['scene_checks']['look'])
        self.assertEqual(old_path.read_bytes(), old_bytes)
        def replace_space(**fields):
            data = json.loads(complete)
            data['scene_checks']['space'].update(fields)
            active.write_text(json.dumps(data))
        for fields, error in [
            (dict(view='主相机特写'), '主镜头外全景'),
            (dict(clear_pairs=[]), '台面或设备实体'),
            (dict(context='人物迈步或移位', second_frame=None), '另一帧'),
            (dict(body=''), '全身'),
            (dict(sha256='0'*64), 'sha256'),
            (dict(measure=dict(objects=['BoltTip','ClearStop'], method='X净距',value=2.6,unit='m')), '工程实测'),
        ]:
            replace_space(**fields)
            with self.subTest(fields=fields):
                check_space_error(error)
        replace_space(clear_pairs=[['BoltTip', 'GateFrame']])
        check_space_error('发现几何穿入')
        self.assertFalse((episode / 'delivery').exists())
        active.write_bytes(complete)

        approve(acting)
        camera = start('camera')
        # Keep the synthetic rehearsal cheap while exercising the actual Blender source.
        photo = episode / 'photo.blend'
        capture = episode / 'make-camera.py'
        capture.write_text("import bpy, sys\ns=bpy.context.scene\ns.camera=s.objects['Moving']\n"
                           "s.camera.data.dof.use_dof=True\ns.camera.data.dof.aperture_fstop=2.4\n"
                           "s.render.engine='CYCLES'\ns.render.use_motion_blur=True\n"
                           "s.render.resolution_x=216\ns.render.resolution_y=384\ns.cycles.samples=1\n"
                           "s.cycles.use_denoising=False\n"
                           "bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])\n")
        run_job(camera, blender, '-b', '--factory-startup', '--disable-autoexec', episode / 'performance.blend',
                '--python-exit-code','1','-P',capture,'--',photo)
        if segmented:
            photo.rename(episode / 'common-rig.blend')
            make_shots = episode / 'make-shots.py'
            make_shots.write_text('''
import bpy
from pathlib import Path
folder = Path.cwd()
for name, start, stop in [('one',1,42),('two',43,90)]:
    bpy.ops.wm.open_mainfile(filepath=str(folder / 'performance.blend'))
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.render.use_motion_blur = True
    scene.render.resolution_x, scene.render.resolution_y = 216, 384
    with bpy.data.libraries.load(str(folder / 'common-rig.blend'),link=True) as (_, dst):
        dst.objects = ['Moving']
    scene.collection.objects.link(dst.objects[0])
    scene.camera = dst.objects[0]
    scene.name = name
    scene.frame_start, scene.frame_end = start, stop
    bpy.data.libraries.write(str(folder / (name+'.blend')), {scene}, path_remap='RELATIVE_ALL')
''')
            run_job(camera, blender,'-b','--factory-startup','--python-exit-code','1','-P',make_shots)
            write_json('segments.json',[dict(blend=n+'.blend',scene=n) for n in ('one','two')])
            run_job(camera,blender,'-b','--factory-startup','--python-exit-code','1','-P',
                    tool.with_name('segment_timeline.py'),'--',episode/'segments.json',photo)
        checked(blender, '-b', '--factory-startup', '--disable-autoexec', photo, '--python-exit-code','1',
                '-P', tool.with_name('check_oner.py'),'--','--scene','XVIDEO_MAIN' if segmented else 'Scene','--camera','Moving',
                '--scope',episode/'SCOPE.md','--out',episode/'oner.json')
        video = episode / 'candidate.mp4'
        write_json('beats.json', dict(srt_sha256=digest(episode / srt),
                   beats=[dict(cue=1,zh='放下木闩。',en='Lower the gate'),
                          dict(cue=2,zh='船在下游靠岸。',en='The boat docks')]))
        shader = tool.with_name('camera_exposure.py')
        render = [blender, '-b', photo, '-o', str(episode / 'frame-'), '-F', 'JPEG', '-s', '1', '-e', '1',
                  '--python-exit-code', '1', '-P', shader, '--', '--render-exposed']
        if segmented:
            render = [blender, '-b', photo, '--python-exit-code','1','-P',shader,'--','--render-clean',episode/'clean.mp4']
        def try_render(assignment, args):
            return command(sys.executable, gate, episode, 'run', assignment['stage'], '--actor', assignment['worker'],
                           '--attempt', assignment['attempt'], '--', *args)
        early = try_render(camera, render)
        self.assertIn('assembly', early.stdout + early.stderr)
        self.assertFalse((episode / 'frame-0001.jpg').exists())
        run_job(camera, blender, '-b', photo, '--python-exit-code','1','-P',shader,'--',
                '--render-preview',episode/'preview.mp4')
        run_job(camera, sys.executable, tool.with_name('bilingual_captions.py'), '--camera-preview',
                '--srt',episode/srt,'--alignment',episode/clock,'--beats',episode/'beats.json',
                '--srt-out',episode/'preview.srt','--video',episode/'preview.mp4',
                '--output',episode/'phone.mp4','--receipt',episode/'preview-burn.json')
        camera_review = submit(camera, dict(blend=photo.name, oner='oner.json', preview='preview.mp4',
                                            caption_preview='phone.mp4', captions='preview.srt', burn='preview-burn.json'))
        if return_to_acting:
            failed = {k: camera_review[k] for k in ('stage', 'attempt', 'reviewer', 'submission_sha256', 'worker_host')}
            failed.update(reviewer_host=host_id(camera_review['reviewer']), decision='fail',
                          observations=[dict(file='preview.mp4', at='S2 第 55 帧', observed='手没有落到闸槽',
                                             return_to='acting', sets=['S2'], frames=[54,56])])
            report = episode / 'return-acting.json'
            report.write_text(json.dumps(failed))
            stage('decide', 'camera', '--actor', camera_review['reviewer'], '--attempt', camera['attempt'],
                  '--result', 'fail', '--report', report.name)
            def rework(name, old, actor):
                return command(sys.executable, gate, episode, 'start', name, '--actor', actor,
                               '--replace', '--attempt', old, '--resume-repair', camera['attempt'])
            self.assertNotEqual(rework('acting', acting['attempt'], camera['worker']).returncode, 0)
            scope = stage('status', 'scope')
            wrong = rework('scope', scope['attempt'], scope['worker'])
            self.assertNotEqual(wrong.returncode, 0)
            report.write_bytes(report.read_bytes() + b' ')
            self.assertNotEqual(rework('acting', acting['attempt'], acting['worker']).returncode, 0)
            report.write_text(json.dumps(failed))
            preview = episode / 'preview.mp4'
            original_preview = preview.read_bytes()
            preview.write_bytes(original_preview + b'replacement')
            self.assertNotEqual(rework('acting', acting['attempt'], acting['worker']).returncode, 0)
            preview.write_bytes(original_preview)
            repaired = rework('acting', acting['attempt'], acting['worker'])
            self.assertEqual(repaired.returncode, 0, repaired.stderr)
            work = json.loads(repaired.stdout)
            self.assertEqual(work['repair']['locations'][0]['excerpt'], '手没有落到闸槽')
            self.assertEqual(work['repair']['stage'], 'camera')
            self.assertNotEqual(work['attempt'], acting['attempt'])
            run_job(work, sys.executable, '-c', 'pass')
            self.assertNotEqual(rework('acting', work['attempt'], acting['worker']).returncode, 0)
            self.assertNotEqual(command(sys.executable, gate, episode, 'check','acting').returncode, 0)
            return
        not_approved = command(sys.executable, gate, episode, 'start','assembly','--actor','/root/assembly_worker')
        self.assertIn('尚未独立审查通过', not_approved.stderr)
        versions, tasks = snapshot(episode, episode/'preview.mp4')
        folder = episode / 'review/action-checks'
        record = prepare(folder, [], versions, tasks)
        table = record.read_text()
        for (label, beat), task in tasks.items():
            lo, hi = task['lo'], task['hi'] - 1
            process, result, onset = '闩头接触凹槽', '闩头压住底座', str(lo)
            if task.get('recognition'):
                result = '物件位于闸槽／两侧闸板包住闩头'
            if task.get('mode') in {'实演', '材料演示'}:
                onset, process = f'{lo}→{(lo + hi) // 2}', '闩头离槽→压入槽口'
                result = '闩头样件／齿口夹住导槽'
            table = table.replace(f'| {label} | {beat} |  | 待复看 |  |  |  |  |  |',
                                  f'| {label} | {beat} | /root/camera_review | 成立 | {onset} | {process} | {hi} | {result} | — |')

        for coverage, error in [('', '原速连续观看'), ('| /root/camera_review | [0,90) | 抽帧 |', '抽帧'),
                                ('| /root/camera_review | [1,90) | 1×连续静音 |', '缺原速连续观看'),
                                ('| /root/gate | [0,90) | 1×连续静音 |', '未制作')]:
            record.write_text(table.replace('## 逐动作观察', coverage + '\n\n## 逐动作观察'))
            with self.assertRaisesRegex(ValueError, error):
                verify(record, [record], versions, tasks)
            self.assertFalse(record.with_suffix('.json').exists())
        runs = '| /root/camera_review | [0,42) | 1×连续静音 |\n| 观察者乙 | [42,90) | 1×连续静音 |'
        record.write_text(table.replace('## 逐动作观察', runs + '\n\n## 逐动作观察'))
        verify(record, [record], versions, tasks)
        approve(camera_review)
        assembly = start('assembly')
        wrong_source = render.copy()
        wrong_source[2] = episode / 'performance.blend'
        wrong = try_render(assembly, wrong_source)
        self.assertNotEqual(wrong.returncode, 0)
        if not segmented:
            self.assertIn('主机位工程原件', wrong.stdout + wrong.stderr)
        source_proof = episode / 'preview.mp4.source.json'
        saved = source_proof.read_bytes()
        source_proof.write_bytes(saved + b'\n')
        self.assertNotEqual(try_render(assembly, render).returncode, 0)
        source_proof.write_bytes(saved)
        if segmented:
            run_job(assembly, *render)
            from segment_render import compare_sources
            compare_sources(json.loads(saved),json.loads((episode/'clean.mp4.source.json').read_bytes()))
        else:
            render[render.index('-e')+1] = '90'
            run_job(assembly, *render)
            self.assertTrue((episode / 'frame-0001.jpg').is_file())
            run_job(assembly, sys.executable, shader, '--pack-exposed', episode, '--output', episode/'clean.mp4')
        run_job(assembly, sys.executable, tool.with_name('bilingual_captions.py'), '--srt',episode/srt,'--alignment',
                episode/clock,'--beats',episode/'beats.json','--srt-out',episode/'display.srt','--video',
                episode/'clean.mp4','--output',video,'--audio',episode/audio,'--receipt',episode/'burn.json')
        assembly_review = submit(assembly, dict(blend='photo.blend',clean='clean.mp4',video=video.name,
                                               captions='display.srt',burn='burn.json'))
        def handoff(candidate, expected_error=None):
            result = command(sys.executable, tool, episode, '--video', candidate)
            if expected_error is None:
                self.assertEqual(result.returncode, 0, result.stderr)
                return Path(result.stdout.strip())
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(expected_error, result.stderr)
            self.assertEqual(result.stdout, '')

        handoff(video, 'assembly 尚未独立审查通过')
        self.assertFalse((episode / 'delivery').exists())

        signed = approve(assembly_review)
        published = handoff(video)
        self.assertEqual(digest(published), digest(video))
        self.assertEqual(json.loads(published.with_name('receipt.json').read_bytes())['preview_sha256'], versions['video'])
        self.assertEqual(json.loads(published.with_name('receipt.json').read_bytes())['final_review'], 'review-assembly.json')
        self.assertEqual(json.loads(published.with_name('receipt.json').read_bytes())['stage_receipt'], signed['receipt'])
        self.assertEqual(json.loads(published.with_name('receipt.json').read_bytes())['observations'], len(tasks))
        self.assertEqual(handoff(published), published)
        scene_record = active
        original = scene_record.read_bytes()
        incomplete = json.loads(original)
        incomplete['asset_authors'] = []
        scene_record.write_text(json.dumps(incomplete))
        handoff(published, '与本轮交件时的内容不同')
        scene_record.write_bytes(original)
        changed = episode / 'candidate2.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-c', 'copy', '-metadata',
                        'title=changed', str(changed)], check=True)
        handoff(changed, '影片不同')
        # A previous release path cannot close an assignment while the current review is open.
        followup = prepare(folder, [record], versions, tasks)
        handoff(published, '尚无封存')
        lines = followup.read_text().splitlines()
        for index, line in enumerate(lines):
            if line.startswith('| A01 | B01 |'):
                lines[index] = line.replace('| 成立 |', '| 看不清 |').replace('| — |', '| 取景 |')
        followup.write_text('\n'.join(lines))
        with self.assertRaisesRegex(ValueError, '看不清 → 取景'):
            verify(followup, [record, followup], versions, tasks)
        handoff(published, '审查依据已经变化')

        # Replacing only the photographer leaves the approved performances usable.
        production.write_text(production.read_text().replace('/root/camera_worker', '/root/camera_new_worker'))
        stage('check', 'acting')
        next_cam = stage('start', 'camera', '--actor', '/root/camera_new_worker', '--replace',
                         '--attempt', camera['attempt'])
        self.assertEqual(next_cam['inputs']['acting']['attempt'], acting['attempt'])
        self.assertEqual(stage('status', 'assembly')['state'], 'stale')
