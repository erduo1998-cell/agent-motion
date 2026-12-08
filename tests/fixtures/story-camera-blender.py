"""Native integration fixture. Writes only to the temporary directory passed by the test."""
import bpy
from pathlib import Path
import sys

out = Path(sys.argv[-1])
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, 16
scene.render.resolution_x, scene.render.resolution_y = 96, 128
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.render.engine = 'CYCLES'
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = .35
camera = scene.camera
# Leave the cube and light in view. A genuine edit moves it across the preview.
for frame in (1, 5, 7, 8, 9, 11, 16):
    camera.keyframe_insert('location', index=0, frame=frame)
anim = camera.animation_data
if hasattr(anim.action, 'fcurves'):
    curves = anim.action.fcurves
else:
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    curves = action_get_channelbag_for_slot(anim.action, anim.action_slot).fcurves
for p in curves[0].keyframe_points:
    p.interpolation = 'LINEAR'
    p.handle_left_type = p.handle_right_type = 'FREE'
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'base.blend'))
scene.world.color = (0.8, 0.2, 0.1)
bpy.data.objects['Cube'].hide_render = True
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'dirty.blend'))
