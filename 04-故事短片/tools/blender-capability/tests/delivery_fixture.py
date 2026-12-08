"""Small self-generated voice, sets and staged actions for the delivery integration test."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import wave

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from narration_clock import digest

TEMPLATES = TOOLS.parents[1] / 'templates'


def write_narration(episode):
    script = episode / "writing/v1/script.md"
    audio = episode / "sound/voice-v1/voice.wav"
    srt = episode / "sound/alignment-v1/narration.srt"
    for path in (script, audio, srt):
        path.parent.mkdir(parents=True)
    script.write_text("放下木闩。船在下游靠岸。", encoding="utf-8")
    srt.write_text("1\n00:00:00,050 --> 00:00:01,050\n放下木闩。\n\n"
                   "2\n00:00:01,850 --> 00:00:02,900\n船在下游靠岸。\n", encoding="utf-8")
    # A three-second sample clock with a cue-free interval across the handoff.
    with wave.open(str(audio), "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        out.writeframes(bytes(3 * 16000 * 2))
    alignment = {
        "duration_ms": 3000,
        "cues": [{"id": 1, "start_ms": 50, "end_ms": 1050, "text": "放下木闩。"},
                 {"id": 2, "start_ms": 1850, "end_ms": 2900, "text": "船在下游靠岸。"}],
    }
    for key, path in (("script", script), ("audio", audio), ("srt", srt)):
        alignment[key + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    srt.with_name("alignment.json").write_text(json.dumps(alignment), encoding="utf-8")
    return audio


def prepare_episode(episode):
    write_narration(episode)
    (episode / 'PRODUCTION.md').write_text(
        '人物画法：stickman\n选择依据：用剪影表示两位工人\n消息出处：临时测试委托\n'
        '视觉规范：逐场独立复核与落幅演出 v3\n运镜导演：测试摄影\n', encoding='utf-8')
    scope = (TEMPLATES / 'scene-scope.md').read_text(encoding='utf-8')
    scope = re.sub(r'^## 现场辨认\s*$.*?(?=^## |\Z)', '', scope, flags=re.M | re.S)
    scope = scope.replace('|  |  |  |  |  |', '| S1 | 1 落闩 | 闸口 | 挡块近景 | Lock |\n'
                         '| S2 | 2 靠岸 | 水边石阶 | 泊位到缆绳 | Pier |', 1)
    # Insert data under each table header of the published generic scene template.
    begin, events = scope.split('## 事件怎样经过这些场')
    design = begin.index('## 火柴人身份')
    begin = (begin[:design].rstrip() + '\n| S1 | 高槽和悬闸构成竖向的拦水截面 | 木闸：闩头对着导槽和底部挡块 | 顶上窄窗侧逆光勾闩边，槽壁留阴面 |\n'
             '| S2 | 水边石阶连到低矮泊位 | 无关键设备 | 船后天光勾亮岸桩，绳身在暗舷前显出 |\n\n' +
             begin[design:].rstrip() + '\n| 守闸人 | S1 | 闸口值守 | 硬沿帽压低，厚腰带托住钥匙 |\n'
             '| 船工 | S2 | 系泊 | 宽肩防水围裙 |\n\n')
    events = events.replace('|  |  |  |  |', '| 1 放下木闩 | S1 | 闩头扣紧 | |\n'
                           '| 2 船在下游靠岸 | S1 → S2 | 船头贴岸 | 闸板露出船舷，船工接缆 |', 1)
    (episode / 'SCOPE.md').write_text(begin + '## 事件怎样经过这些场' + events, encoding='utf-8')
    (episode / 'REFERENCE.md').write_text('测试闩头样件：夹层露出时才能认出齿口。\n', encoding='utf-8')
    plan = (TEMPLATES / 'shotlist.md').read_text(encoding='utf-8')
    for original, new in [('总工程与主相机负责人：待派工','总工程与主相机负责人：测试导演'),
                          ('＜本集前段作者＞','/root/gate'),('＜本集后段作者＞','/root/boat'),
                          ('＜本集接点作者＞','/root/join'),('K02 | 实演 | BoltTip | — | 物件空间',
                          'K02 | 材料演示 | BoltTip | 馆藏样件 @ REFERENCE.md#L1 | 物件空间')]:
        plan = plan.replace(original,new)
    (episode / 'shotlist.md').write_text(plan, encoding='utf-8')


def fill_scene_checks(record):
    """One reviewed frame for each required scene-level question."""
    first = record["observations"][0]
    first["id"] = "action-or-contact"
    group, frame = first["beat"], first["window"][0]
    record["watched_window"] = list(record["take"]["window"])
    record["scene_checks"] = {
        "space": dict(beat=group, frame=frame, seen="左侧窄门和后墙齐平，中央通道可供演员转身", status="通过"),
        "look": dict(beat=group, frame=frame, view="实演原灯光",
                     seen="侧窗光落在台面前沿，手部轮廓和后墙保持明暗差", status="通过"),
        "staging": dict(beat=group, frame=frame, observation=first["id"], status="通过"),
    }


def build_performances(episode, blender):
    src = episode / "performance.blend"
    builder = episode / "build.py"
    builder.write_text("""
import bpy, sys
s = bpy.context.scene
s.render.fps = 30
s.frame_end = 90
camera = s.camera
camera.name = "Fixed"
for set_name, names in (("Lock", ("GateFrame", "BoltTip", "ClearStop")), ("Pier", ("MooringCleat", "PierMarker"))):
    collection = bpy.data.collections.new(set_name)
    s.collection.children.link(collection)
    for name in names:
        bpy.ops.mesh.primitive_cube_add(size=.30 if name == "GateFrame" else .15)
        ob = bpy.context.object
        ob.name = name
        if name in ("ClearStop", "PierMarker"):
            ob.location.x = 1
        collection.objects.link(ob)
        ob.keyframe_insert(data_path="location", frame=1)
        ob.location.z += .3
        ob.keyframe_insert(data_path="location", frame=90)
camera2 = camera.copy()
s.collection.objects.link(camera2)
camera2.name = "Moving"
camera2.keyframe_insert(data_path="location", frame=1)
camera2.location.x += .5
camera2.keyframe_insert(data_path="location", frame=40)
screen_card = bpy.data.objects.new("ScreenCard", None)
s.collection.objects.link(screen_card)
screen_card.parent = camera2
alternate = camera.copy()
alternate.name = "SideFixed"
s.collection.objects.link(alternate)
other = s.copy()
other.name = "SideCheck"
other.camera = alternate
moving = s.copy()
moving.name = "MovingCheck"
moving.camera = camera2
switched = s.copy()
switched.name = "CutCheck"
switched.timeline_markers.new("start", frame=1).camera = camera
switched.timeline_markers.new("cut", frame=17).camera = alternate
for inspection_scene in (other, moving, switched):
    inspection_scene.use_fake_user = True
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
""")
    subprocess.run([blender, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(builder),
                    "--", str(src)], check=True, capture_output=True)
    record = episode / "PRODUCTION.md"
    record.write_text(record.read_text() + """
## 场内实演交摄影
| SET | 实演帧窗 | 演出版本 | 场内 .blend | 源起帧 | 固定观察相机 | 1× 静音预演 | 源与预演 SHA256 |
| --- | --- | --- | --- | --- | --- | --- | --- |
""")
    for scene, start, end in (("S1", 0, 42), ("S2", 42, 90)):
        clip = episode / f"{scene}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=64x64:rate=30",
                        "-frames:v", str(end-start), "-an", str(clip)], check=True)
        with record.open("a") as out:
            out.write(f"| {scene} | [{start},{end}) | v1 | {src.name} | {start+1} | Fixed | {clip.name} | "
                      f"{digest(src)} {digest(clip)} |\n")
    return src

def make_varied_image(path):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (96, 96), (48, 60, 74))
    draw = ImageDraw.Draw(img)
    for y in range(0, 96, 8):
        shade = 60 + (y * 120) // 96
        draw.rectangle((0, y, 96, y + 6), fill=(shade, shade - 10, shade - 25))
    draw.rectangle((16, 20, 76, 68), fill=(185, 130, 88))
    img.save(path)


def build_lookdev_blend(blender, target, texture):
    script = target.with_suffix(".build.py")
    script.write_text(f"""
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.view_settings.view_transform = 'AgX'
sun = bpy.data.lights.new('SunKey', type='SUN')
sun.energy = 3.0
scene.collection.objects.link(bpy.data.objects.new('SunKey', sun))
bpy.ops.mesh.primitive_cube_add(size=4.0)
hero = bpy.context.object
hero.name = 'HeroStructure'
mat = bpy.data.materials.new('HeroTimber')
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
surface = nodes.get('Principled BSDF')
img = bpy.data.images.load({str(texture)!r})
img.pack()
tex = nodes.new('ShaderNodeTexImage')
tex.image = img
bump = nodes.new('ShaderNodeBump')
links.new(tex.outputs['Color'], surface.inputs['Base Color'])
links.new(tex.outputs['Color'], surface.inputs['Roughness'])
links.new(tex.outputs['Color'], bump.inputs['Height'])
links.new(bump.outputs['Normal'], surface.inputs['Normal'])
hero.data.materials.append(mat)
bpy.ops.wm.save_as_mainfile(filepath={str(target)!r})
""", encoding="utf-8")
    subprocess.run([str(blender), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(script)],
                   check=True, capture_output=True, text=True)
