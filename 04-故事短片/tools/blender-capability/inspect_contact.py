"""在 Blender 中只读抽查两个具名网格，按全局帧报告表面相交与疑似穿入位置。"""
import argparse
from collections import Counter
import json
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def geometry(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        vertices = [evaluated.matrix_world @ v.co for v in mesh.vertices]
        triangles = [tuple(t.vertices) for t in mesh.loop_triangles]
        edges = [tuple(e.vertices) for e in mesh.edges]
        if not triangles:
            raise ValueError(f"{obj.name} 在所查帧没有可测的三角面")
        tree = BVHTree.FromPolygons(vertices, triangles, all_triangles=True)
        return tree, vertices, edges, triangles
    finally:
        evaluated.to_mesh_clear()


def closed_surface(triangles):
    uses = Counter(tuple(sorted((a, b))) for tri in triangles for a, b in zip(tri, tri[1:] + tri[:1]))
    return all(count == 2 for count in uses.values())


def samples(vertices, edges):
    yield from vertices
    for a, b in edges:
        for i in range(1, 16):
            yield vertices[a].lerp(vertices[b], i/16)


RAYS = [Vector(d).normalized() for d in ((.9993,.0117,.0362), (.031,.985,.142), (.121,.037,.991))]


def inside(point, tree, epsilon):
    # Use independent oblique rays so an edge or vertex grazing one ray does
    # not decide containment. The offset prevents counting one face twice.
    votes = 0
    for direction in RAYS:
        origin, crossings = point, 0
        while True:
            hit, _, _, _ = tree.ray_cast(origin, direction)
            if hit is None:
                break
            crossings += 1
            origin = hit + direction * (4 * epsilon)
        votes += crossings % 2
    return votes >= 2


def inspect(probe, target, depsgraph):
    probe_tree, vertices, edges, _ = geometry(probe, depsgraph)
    solid, shell, _, faces = geometry(target, depsgraph)
    hits = solid.overlap(probe_tree)
    report = dict(intersecting_triangle_pairs=len(hits), target_closed=closed_surface(faces))
    if not report["target_closed"]:
        return report  # Open paper layers have no well-defined interior.
    low, high = [Vector([f(c[k] for c in shell) for k in range(3)]) for f in (min, max)]
    scale = max((high-low).length, *(abs(x) for bound in (low, high) for x in bound))
    epsilon = max(1e-8, scale*1e-7)
    count, depth, deepest = 0, 0., None
    for point in samples(vertices, edges):
        if not all(low[k] <= point[k] <= high[k] for k in range(3)):
            continue
        distance = solid.find_nearest(point)[3]
        if distance is not None and distance > epsilon and inside(point, solid, epsilon):
            count += 1
            if distance > depth:
                depth, deepest = distance, list(point)
    report.update(interior_samples=count, max_sample_depth=depth, deepest_sample_world=deepest)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True, help="实际 Blender 场景名")
    parser.add_argument("--probe", required=True, help="待查人物或道具的网格对象名")
    parser.add_argument("--target", required=True, help="相邻实体的网格对象名，内部采样限闭合网格")
    parser.add_argument("--frames", type=int, nargs="+", required=True, help="全片零起帧，可填多帧")
    parser.add_argument("--frame-offset", type=int, default=1, help="Blender 源帧减全局帧，默认为 1")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    scene = bpy.data.scenes.get(args.scene)
    if scene is None:
        parser.error(f"找不到场景 {args.scene}")
    bpy.context.window.scene = scene
    probe, target = (scene.objects.get(name) for name in (args.probe, args.target))
    if probe == target or not all(obj is not None and obj.type == "MESH" for obj in (probe, target)):
        parser.error("--probe 与 --target 须是该场景两个不同的实际网格对象")
    for frame in args.frames:
        source = frame + args.frame_offset
        if frame < 0 or not scene.frame_start <= source <= scene.frame_end:
            parser.error(f"全局帧 {frame} 对应源帧 {source}，超出有效范围")
        scene.frame_set(source)
        result = inspect(probe, target, bpy.context.evaluated_depsgraph_get())
        print(json.dumps(dict(scene=scene.name, global_frame=frame, blender_frame=source,
                              probe=probe.name, target=target.name, **result), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
