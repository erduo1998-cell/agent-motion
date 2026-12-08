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
                self.assertEqual(proc.returncode, 0, proc.stdout[-3800:] + proc.stderr)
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
# A material library owns the relative external texture. The two interface
# libraries own geometry, while the lighting and camera stay in their shots.
materials=p/'materials'
interfaces=p/'interfaces'
materials.mkdir()
interfaces.mkdir()
bpy.ops.wm.read_factory_settings(use_empty=True)
tex=bpy.data.images.new('Paper',width=4,height=4)
tex.filepath_raw=str(materials/'grain.png')
tex.file_format='PNG'
tex.save()
tex=bpy.data.images.load(str(materials/'grain.png'))
tex.filepath='//grain.png'
mat=bpy.data.materials.new('Edge paper')
mat.use_nodes=True
mat.use_fake_user=True
node=mat.node_tree.nodes.new('ShaderNodeTexImage')
node.image=tex
mat.node_tree.links.new(node.outputs['Color'],mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
bpy.ops.wm.save_as_mainfile(filepath=str(materials/'paper.blend'))
for n in (1,3):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c=bpy.data.collections.new(f'Edge{n}')
    bpy.context.scene.collection.children.link(c)
    bpy.ops.mesh.primitive_ico_sphere_add(radius=.6)
    obj=bpy.context.object
    obj.name=f'Fold{n}'
    bpy.context.scene.collection.objects.unlink(obj)
    c.objects.link(obj)
    if n==1:
        with bpy.data.libraries.load(str(materials/'paper.blend'),link=True,relative=True) as (_,dst):
            dst.materials=['Edge paper']
        obj.data.materials.append(dst.materials[0])
    bpy.ops.wm.save_as_mainfile(filepath=str(interfaces/f'edge{n}.blend'))
for n in (1,2,3):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.name=f'S{n}'
    # Establish the base before authoring relative links and an empty VDB path.
    bpy.ops.wm.save_as_mainfile(filepath=str(p/f'S{n}.blend'))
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
    obj=bpy.context.object
    if n in (1,3):
        with bpy.data.libraries.load(str(interfaces/f'edge{n}.blend'),link=True,relative=True) as (_,dst):
            dst.collections=[f'Edge{n}']
        s.collection.children.link(dst.collections[0])
        lamp=bpy.data.objects.new(f'ShotOnly{n}',bpy.data.lights.new('Key','AREA'))
        s.collection.objects.link(lamp)
    if n==1:
        # This saved source-only ID is not pulled into the VSE master's linked scene.
        extra=bpy.data.images.new('EditableSwatch',width=4,height=4)
        extra.filepath_raw=str(p/'swatch.png')
        extra.save()
        extra=bpy.data.images.load(str(p/'swatch.png'))
        extra.use_fake_user=True
        mod=obj.modifiers.new('Fold surface','NODES')
        tree=bpy.data.node_groups.new('Fold detail','GeometryNodeTree')
        mod.node_group=tree
        for io in ['INPUT','OUTPUT']:
            tree.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
        src=tree.nodes.new('NodeGroupInput')
        dst=tree.nodes.new('NodeGroupOutput')
        bevel=tree.nodes.new('GeometryNodeSubdivideMesh')
        bake=tree.nodes.new('GeometryNodeBake')
        tree.links.new(src.outputs[0],bevel.inputs['Mesh'])
        tree.links.new(bevel.outputs['Mesh'],bake.inputs[0])
        tree.links.new(bake.outputs[0],dst.inputs[0])
        mod.bake_target='PACKED'
        bpy.context.view_layer.update()
        assert bpy.ops.object.geometry_node_bake_single(session_uid=obj.session_uid,modifier_name=mod.name,
                                                       bake_id=mod.bakes[0].bake_id)=={'FINISHED'}
    if n==3:
        bpy.ops.object.particle_system_add()
        settings=obj.particle_systems[0].settings
        settings.type='HAIR'
        settings.count=8
        settings.hair_length=.4
        obj.particle_systems[0].seed=31
        # Procedural fog has a local volume data block but no external VDB.
        fog=bpy.data.objects.new('Haze',bpy.data.volumes.new('Fog volume'))
        s.collection.objects.link(fog)
        fog_mod=fog.modifiers.new('Haze density','NODES')
        fog_tree=bpy.data.node_groups.new('Distant haze','GeometryNodeTree')
        fog_mod.node_group=fog_tree
        fog_tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
        fog_output=fog_tree.nodes.new('NodeGroupOutput')
        volume=fog_tree.nodes.new('GeometryNodeVolumeCube')
        for axis in ('X','Y','Z'):
            volume.inputs[f'Resolution {axis}'].default_value=8
        volume.inputs['Density'].default_value=.05
        fog_tree.links.new(volume.outputs[0],fog_output.inputs[0])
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
            self.assertTrue(all(shot['reusable'] for shot in a['segments']), a['segments'])
            self.assertIn('swatch.png',a['segments'][0]['files'])
            self.assertIn('materials/grain.png',a['segments'][0]['files'])
            self.assertIn('materials/paper.blend',a['segments'][0]['files'])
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
            shutil.copyfile(root/'S2.blend',root/'plain-S2.blend')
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


            shutil.copyfile(root/'plain-S2.blend',root/'S2.blend')
            script('mount-interfaces.py', """
import bpy
from pathlib import Path
p=Path.cwd()
bpy.ops.wm.open_mainfile(filepath=str(p/'S2.blend'))
for n in (1,3):
    with bpy.data.libraries.load(str(p/'interfaces'/f'edge{n}.blend'),link=True,relative=True) as (_,dst):
        dst.collections=[f'Edge{n}']
    bpy.context.scene.collection.children.link(dst.collections[0])
assert not any(o.type=='LIGHT' for o in bpy.context.scene.objects)
bpy.ops.wm.save_as_mainfile(filepath=str(p/'S2.blend'))
""")
            edit[1]['join'] = dict(left='Edge1',right='Edge3')
            plan.write_text(json.dumps(edit))
            run('--python-exit-code','1','-P',TOOLS/'segment_timeline.py','--',plan,master)
            mounted = render('interfaces',prior='changed-edge')
            join_files = mounted['segments'][1]['files']
            self.assertIn('materials/grain.png',join_files)
            self.assertNotIn('S1.blend',join_files)
            self.assertNotIn('S3.blend',join_files)
            # Shot-owned light and fog must not invalidate the bridging collection.
            script('lighting.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'S1.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
bpy.data.objects['ShotOnly1'].data.energy += 25
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            self.assertEqual(modes(render('lit',prior='interfaces')),['rendered','reused','reused'])
            script('fog.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'S3.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
density = bpy.data.node_groups['Distant haze'].nodes.get('Volume Cube').inputs['Density']
density.default_value = .12
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            self.assertEqual(modes(render('mist',prior='lit')),['reused','reused','rendered'])
            from PIL import Image
            Image.new('RGB',(4,4),'yellow').save(root/'materials/grain.png')
            revised = render('texture-repair',prior='mist')
            self.assertEqual(modes(revised),['rendered','rendered','reused'])
            script('moving-particles.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'S3.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
system=bpy.data.objects['Cube'].particle_systems[0]
system.settings.type='EMITTER'
system.settings.physics_type='NEWTON'
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            live = render('live-particles',prior='texture-repair')
            fresh = render('live-again',prior='live-particles')
            self.assertEqual(modes(fresh),['reused','reused','rendered'])
            self.assertTrue(any('粒子动力学' in reason for reason in live['segments'][2]['reuse_blockers']))

            script('bake-particles.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'S3.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
system=bpy.data.objects['Cube'].particle_systems[0]
system.settings.count=8
system.settings.frame_end=2
bpy.ops.ptcache.bake_all(bake=True)
assert system.point_cache.is_baked and not system.point_cache.use_disk_cache
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            baked=render('baked-particles',prior='live-again')
            self.assertTrue(baked['segments'][2]['reusable'], baked['segments'][2]['reuse_blockers'])
            self.assertEqual(modes(render('baked-again',prior='baked-particles')),['reused']*3)

            def reject(*args, message):
                proc = subprocess.run([blender,'-b','--factory-startup','--disable-autoexec',*map(str,args)],
                                      cwd=root,capture_output=True,text=True,timeout=100)
                self.assertNotEqual(proc.returncode,0)
                self.assertIn(message,proc.stderr+proc.stdout)
            script('missing-bake.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'S1.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
obj=bpy.data.objects['Cube']
mod=obj.modifiers['Fold surface']
bpy.ops.object.geometry_node_bake_delete_single(session_uid=obj.session_uid,modifier_name=mod.name,
                                                bake_id=mod.bakes[0].bake_id)
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            reject(master,'--python-exit-code','1','-P',TOOLS/'camera_exposure.py','--','--render-preview',
                   root/'missing-bake.mp4',message='缺已保存的内嵌烘焙')
            script('bad-interface.py', """
import bpy
from pathlib import Path
p=Path.cwd()/'interfaces/edge1.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
nested=bpy.data.collections.new('FoldDetails')
bpy.data.collections['Edge1'].children.link(nested)
nested.objects.link(bpy.data.objects.new('Duplicate key',bpy.data.lights.new('Key','AREA')))
bpy.ops.wm.save_as_mainfile(filepath=str(p))
""")
            reject('--python-exit-code','1','-P',TOOLS/'segment_timeline.py','--',plan,master,
                   message='请将机位与灯光留在场段')
