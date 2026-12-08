"""Read the photographed face sheet in the evaluated Blender scene."""
import math

from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from check_shotlist import frames, rows


FACE_TABLE = ["构图点", "角色与职能", "实际脸面网格", "正面三顶点", "在镜帧窗"]
# Project defaults for a cutout face that must remain legible. Angles are in degrees.
MAX_FACE_ANGLE = 35
MAX_DOWN_ANGLE = 20
MAX_UP_ANGLE = 25


def bind_cutout_yaw(art_pivot, camera, front_axis="TRACK_NEGATIVE_Y"):
    """Turn perspective artwork around its vertical pivot without moving the acting root."""
    if camera.type != "CAMERA" or camera.data.type != "PERSP":
        raise ValueError("此随位转面用于透视主相机；正交摄影应依平行视线定向")
    if front_axis not in {"TRACK_X", "TRACK_Y", "TRACK_NEGATIVE_X", "TRACK_NEGATIVE_Y"}:
        raise ValueError("请选择该直立牌面在局部 XY 平面内实际朝前的轴")
    name = "纸片朝向 · 主相机"
    constraint = art_pivot.constraints.get(name)
    if constraint is None:
        constraint = art_pivot.constraints.new('LOCKED_TRACK')
        constraint.name = name
    if constraint.type != 'LOCKED_TRACK':
        raise ValueError(f"{art_pivot.name} 已有同名的其他约束")
    constraint.target = camera
    constraint.track_axis = front_axis
    constraint.lock_axis = 'LOCK_Z'
    return constraint


def face_windows(record, beats):
    points = {p["point"]: p for beat in beats for p in beat["framing"]}
    expected = {key for key, p in points.items() if p["surface"] == "纸片人脸"}
    coverage = {key: [] for key in expected}
    windows = []
    for key, role, mesh, vertices, interval in rows(record, "纸片人物主视角", FACE_TABLE, optional=True):
        if key not in points or role not in {"主读", "同框"}:
            raise ValueError(f"{key} 的人物主视角须填写已有构图点及主读/同框")
        first, stop = frames(interval)
        if stop > beats[-1]["end"]:
            raise ValueError(f"{key} 的在镜帧窗超过全片")
        ids = vertices.split()
        if len(ids) != 3 or not all(v.isascii() and v.isdecimal() for v in ids) or len(set(map(int, ids))) != 3:
            raise ValueError(f"{key} 须填写实际脸面上三个不同的非负顶点编号")
        if not mesh:
            raise ValueError(f"{key} 缺少实际脸面网格")
        if role == "主读":
            if key not in expected:
                raise ValueError(f"{key} 主读表面应先在分镜标为纸片人脸")
            coverage[key].append((first, stop))
        windows.append((first, stop, key, mesh, tuple(map(int, ids))))
    # Support swaps of the front/three-quarter artwork within one clear interval.
    for key, ranges in coverage.items():
        cursor = points[key]["start"]
        for lo, hi in sorted(ranges):
            if lo <= cursor:
                cursor = max(cursor, hi)
        if cursor < points[key]["end"]:
            raise ValueError(f"{key} 缺少主读纸片人脸的连续在镜范围，从全局 f{cursor} 查起")
    return windows


def measure_face(scene, camera, face, ids):
    if face.hide_render or face.type != 'MESH':
        raise ValueError(f"{face.name} 需要可渲染的真实脸面网格")
    vertices = face.data.vertices
    if max(ids) >= len(vertices):
        raise ValueError(f"{face.name} 的正面顶点在求值后的脸面网格中不存在")
    a, b, c = (face.matrix_world @ vertices[i].co for i in ids)
    normal = (b - a).cross(c - a)
    if normal.length_squared < 1e-18:
        raise ValueError(f"{face.name} 的三个脸面顶点共线或重合")
    center = (a + b + c) / 3
    if camera.data.type == 'ORTHO':
        sight = camera.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    elif camera.data.type == 'PERSP':
        sight = camera.matrix_world.translation - center
    else:
        raise ValueError("纸片主视角检查支持透视或正交摄影机")
    if sight.length_squared < 1e-18:
        raise ValueError(f"主相机位于 {face.name} 表面")
    sight.normalize()
    angle = math.degrees(normal.angle(sight))
    elevation = math.degrees(math.asin(max(-1.0, min(1.0, sight.z))))
    projection = world_to_camera_view(scene, camera, center)
    if not all(math.isfinite(v) for v in (angle, elevation, *projection)):
        raise ValueError(f"{face.name} 的脸面或投影无有效坐标")
    return angle, elevation, projection


def check_face_frame(scene, camera, obj, ids, point, frame, stats):
    angle, elevation, screen = measure_face(scene, camera, obj, ids)
    key = f"{point} / {obj.name}"
    if angle > MAX_FACE_ANGLE or not -MAX_UP_ANGLE <= elevation <= MAX_DOWN_ANGLE:
        raise ValueError(f"{key} 全局 f{frame}：脸面偏角 {angle:.1f}°、机位仰俯高差 {elevation:+.1f}°，"
                         "调机位或已绘转面，复看该帧与前后原速画面")
    if not (0 <= screen.x <= 1 and 0 <= screen.y <= 1 and camera.data.clip_start <= screen.z <= camera.data.clip_end):
        raise ValueError(f"{key} 全局 f{frame} 的脸部参照点不在主相机画幅或裁剪范围内")
    previous = stats.get(key)
    if previous is None or angle > previous["face_angle_deg"]:
        stats[key] = {"global_frame": frame, "face_angle_deg": angle, "camera_elevation_deg": elevation}
