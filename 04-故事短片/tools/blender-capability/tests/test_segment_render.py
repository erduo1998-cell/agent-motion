"""Real Blender scene libraries, isolated camera/clean encodes and repair regressions."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from segment_render import approved_cache, compare_sources
from camera_exposure import file_sha


class Segments(unittest.TestCase):
    def test_managed_cache_requires_unchanged_reviewed_source_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proof = root / 'preview.mp4.source.json'
            proof.write_text(json.dumps(dict(segment_profile='preview',segments=[
                dict(key='key',pixels='pixels',cache='frames',reusable=True)])))
            stage = root / '.stage-handoff'
            stage.mkdir()
            row = dict(state='passed',outputs={'preview':'preview.mp4'},files={proof.name:file_sha(proof)})
            (stage/'ledger.json').write_text(json.dumps({'stages':{'camera':[row]}}))
            self.assertEqual(approved_cache(root,True,'preview',None),{'key':['frames','pixels']})
            proof.write_text(proof.read_text().replace('pixels"', 'forged"'))
            self.assertEqual(approved_cache(root,True,'preview',root/'preview.mp4'),{})
            self.assertEqual(approved_cache(root,True,'formal',None),{})

    def test_native_sources_and_signed_pixels(self):
        blender = os.environ.get('AGENT_MOTION_BLENDER') or shutil.which('blender')
        if not blender or not Path(blender).is_file():
            self.skipTest('Blender not installed')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def run(*args):
                proc = subprocess.run([blender, '-b','--factory-startup','--disable-autoexec', *map(str,args)],
                                      cwd=root, capture_output=True, text=True, timeout=100)
                self.assertEqual(proc.returncode, 0, proc.stdout[-3800:] + proc.stderr[-1800:])
            def script(name, body):
                file = root / name
                file.write_text(body)
                run('--python-exit-code','1','-P',file)
            script('create.py', '''
import bpy
from pathlib import Path
p=Path.cwd()
bpy.context.scene.camera.name='CAM_MAIN'
bpy.context.scene.world.name='SKY'
bpy.ops.wm.save_as_mainfile(filepath=str(p/'rig.blend'))
for n in (1,2,3):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.name=f'S{n}'
    with bpy.data.libraries.load(str(p/'rig.blend'), link=True) as (_,dst):
        dst.objects=['CAM_MAIN']
        dst.worlds=['SKY']
    s.collection.objects.link(dst.objects[0])
    s.camera=dst.objects[0]
    s.world=dst.worlds[0]
    s.render.engine='CYCLES'
    s.cycles.samples=1
    s.cycles.use_denoising=False
    s.render.use_motion_blur=True
    s.render.resolution_x,s.render.resolution_y=36,64
    s.frame_start=2*n-1
    s.frame_end=2*n
    bpy.ops.mesh.primitive_cube_add(size=n)
    bpy.ops.wm.save_as_mainfile(filepath=str(p/f'S{n}.blend'))
''')
            plan = root / 'plan.json'
            plan.write_text(json.dumps([dict(blend=f'S{n}.blend',scene=f'S{n}') for n in (1,2,3)]))
            master = root / 'master.blend'
            run('--python-exit-code','1','-P',TOOLS/'segment_timeline.py','--',plan,master)
            run(master,'--python-exit-code','1','-P',TOOLS/'check_oner.py','--','--scene','XVIDEO_MAIN',
                '--camera','CAM_MAIN','--out',root/'oner.json')
            self.assertEqual(len(json.loads((root/'oner.json').read_bytes())['segments']),3)
            def render(name, formal=False, prior=None):
                target = root / (name+'.mp4')
                cmd = ['--render-clean' if formal else '--render-preview',target]
                if prior:
                    cmd.extend(['--reuse-clean' if formal else '--reuse-preview',root/(prior+'.mp4')])
                run(master,'--python-exit-code','1','-P',TOOLS/'camera_exposure.py','--',*cmd)
                return json.loads(Path(str(target)+'.source.json').read_bytes())
            def modes(doc):
                return [s['source'] for s in doc['segments']]
            a=render('preview1')
            first_formal=render('formal1',True)
            compare_sources(a,first_formal)
            script('repair.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'S2.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
bpy.data.objects['Cube'].scale.x=3
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            b=render('preview2',prior='preview1')
            self.assertEqual(modes(b),['reused','rendered','reused'])
            final=render('formal2',True,'formal1')
            compare_sources(b,final)
            self.assertEqual(modes(final),modes(b))
            def raw(frame_id, shot):
                path = root / shot['cache'] / f'{frame_id:08d}.png'
                return subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-f','rawvideo','-pix_fmt','rgb24','-'])
            self.assertNotEqual(raw(3,first_formal['segments'][1]),raw(3,final['segments'][1]))
            with self.assertRaises(ValueError):
                compare_sources(a,final)
            full=render('clean-full',True)
            self.assertEqual(modes(full),['rendered']*3)
            def pixels(name):
                return subprocess.check_output(['ffmpeg','-v','error','-i',str(root/(name+'.mp4')),
                                                '-f','rawvideo','-pix_fmt','rgb24','-'])
            self.assertEqual(pixels('formal2'),pixels('clean-full'))
            for repaired, ground_truth in zip(final['segments'],full['segments']):
                for frame in range(repaired['frames'][0],repaired['frames'][1]+1):
                    self.assertEqual(raw(frame,repaired),raw(frame,ground_truth))
            (root / b['segments'][0]['cache'] / '00000001.png').write_bytes(b'tampered')
            c=render('damaged',prior='preview2')
            self.assertEqual(modes(c),['rendered','reused','reused'])
            script('global_change.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'rig.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
bg=bpy.data.worlds['SKY'].node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.8,.1,.1,1)
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            self.assertEqual(modes(render('global',prior='damaged')),['rendered']*3)
            edit = json.loads(plan.read_bytes())
            edit[1]['join'] = True
            plan.write_text(json.dumps(edit))
            run('--python-exit-code','1','-P',TOOLS/'segment_timeline.py','--',plan,master)
            bad_join = subprocess.run([blender,'-b','--factory-startup',str(master),'--python-exit-code','1',
                                       '-P',str(TOOLS/'camera_exposure.py'),'--','--render-preview',
                                       str(root/'bad-join.mp4')], capture_output=True,text=True)
            self.assertNotEqual(bad_join.returncode,0)
            self.assertIn('实际链接两端',bad_join.stderr+bad_join.stdout)
            script('link-join.py', """
import bpy
from pathlib import Path
p=Path.cwd()
bpy.ops.wm.open_mainfile(filepath=str(p/'S2.blend'))
for endpoint in ['S1','S3']:
    with bpy.data.libraries.load(str(p/(endpoint+'.blend')),link=True) as (_, dst):
        dst.objects=['Cube']
    bpy.context.scene.collection.objects.link(dst.objects[0])
bpy.ops.wm.save_as_mainfile(filepath=str(p/'S2.blend'))
""")
            join = render('joined',prior='global')
            self.assertEqual(modes(join),['reused','rendered','reused'])
            script('endpoint.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'S1.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
bpy.data.objects['Cube'].scale.y=2
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            self.assertEqual(modes(render('changed-edge',prior='joined')),['rendered','rendered','reused'])
