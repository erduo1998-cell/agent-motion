"""机械核验材质与氛围（look-dev）工程的真实贴图、表面起伏、物理布光与试拍曝光。

宿主机用法：
  python3 tools/blender-capability/check_lookdev.py episodes/SLUG --inventory path/to/inventory.json
单工程调试：
  blender -b --factory-startup --disable-autoexec path/to/set.blend \\
    --python-exit-code 1 -P tools/blender-capability/check_lookdev.py -- --inspect-blend
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True

VALID_ENGINES = {"BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"}
VALID_VIEW_TRANSFORMS = {"AgX", "Filmic", "Filmic Log"}
TEXTURE_NODE_TYPES = {
    "TEX_IMAGE", "TEX_NOISE", "TEX_VORONOI", "TEX_MUSGRAVE",
    "TEX_WAVE", "TEX_BRICK", "TEX_GRADIENT", "TEX_MAGIC", "TEX_CHECKER",
}
RELIEF_NODE_TYPES = {"BUMP", "NORMAL_MAP", "DISPLACEMENT", "VECTOR_DISPLACEMENT"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
SKIP_OBJ_TOKENS = ("proxy", "stickman", "guide", "helper", "tag", "label", "marker")
SKIP_MAT_TOKENS = ("stk-", "proxy", "guide", "helper")


def _walk_upstream(node, visited=None):
    if visited is None:
        visited = set()
    if node in visited:
        return visited
    visited.add(node)
    for inp in getattr(node, "inputs", ()):
        if inp.is_linked:
            for link in inp.links:
                _walk_upstream(link.from_node, visited)
    return visited


def _is_helper_or_emissive(mat):
    if any(tok in mat.name.lower() for tok in SKIP_MAT_TOKENS):
        return True
    if not mat.use_nodes or not mat.node_tree:
        return False
    nodes = mat.node_tree.nodes
    out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out is None:
        out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None or not out.inputs["Surface"].is_linked:
        return True
    surf = out.inputs["Surface"].links[0].from_node
    if surf.type in {"EMISSION", "BSDF_TRANSPARENT", "HOLDOUT", "BACKGROUND"}:
        return True
    if surf.type == "BSDF_PRINCIPLED":
        alpha = surf.inputs.get("Alpha")
        if alpha and not alpha.is_linked and float(alpha.default_value) < 0.45:
            return True
        emit_str = surf.inputs.get("Emission Strength")
        if emit_str and not emit_str.is_linked and float(emit_str.default_value) >= 0.8:
            return True
    return False


def _material_features(mat):
    """Return (has_texture, has_image_texture, has_relief_or_roughness, missing_images)."""
    if not mat.use_nodes or not mat.node_tree:
        return False, False, False, []
    nodes = mat.node_tree.nodes
    out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out is None:
        out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None:
        return False, False, False, []
    active_nodes = _walk_upstream(out)
    missing = []
    has_texture = False
    has_image = False
    has_relief = False
    for node in active_nodes:
        if node.type in TEXTURE_NODE_TYPES:
            has_texture = True
            if node.type == "TEX_IMAGE":
                img = getattr(node, "image", None)
                if img is None:
                    missing.append(f"{mat.name}: 空图像节点")
                elif img.packed_file is None:
                    import bpy
                    resolved = Path(bpy.path.abspath(img.filepath)) if img.filepath else None
                    if not resolved or not resolved.is_file():
                        missing.append(f"{mat.name}: 贴图 {img.name} 缺失或未打包")
                    elif img.size[0] == 0 or img.size[1] == 0:
                        missing.append(f"{mat.name}: 贴图 {img.name} 尺寸为零")
                    else:
                        has_image = True
                else:
                    has_image = True
        if node.type in RELIEF_NODE_TYPES:
            has_relief = True
        if node.type == "BSDF_PRINCIPLED":
            rough = node.inputs.get("Roughness")
            normal = node.inputs.get("Normal")
            if rough and rough.is_linked:
                has_relief = True
            if normal and normal.is_linked:
                has_relief = True
    if out.inputs.get("Displacement") and out.inputs["Displacement"].is_linked:
        has_relief = True
    return has_texture, has_image, has_relief, missing


def inspect_blend_in_blender():
    import bpy

    scene = bpy.context.scene
    errors = []
    engine = scene.render.engine
    if engine not in VALID_ENGINES:
        errors.append(
            f"渲染引擎为 {engine}，材质定调须使用真实受光引擎（BLENDER_EEVEE 或 CYCLES），禁止 Workbench"
        )
    view_transform = scene.view_settings.view_transform
    if view_transform not in VALID_VIEW_TRANSFORMS:
        errors.append(
            f"色彩管理为 {view_transform}，须使用 AgX 或 Filmic，避免纯色发灰塑料感"
        )

    lights = [
        o for o in scene.objects
        if o.type == "LIGHT" and not o.hide_render and getattr(o.data, "energy", 0.0) > 0.0
    ]
    world_lit = False
    if scene.world and scene.world.use_nodes and scene.world.node_tree:
        for node in scene.world.node_tree.nodes:
            if node.type == "BACKGROUND":
                strength = node.inputs.get("Strength")
                if strength and (strength.is_linked or float(strength.default_value) > 0.15):
                    world_lit = True
                    break
    if not lights and not world_lit:
        errors.append("场景缺少有效渲染光源或环境天光，请配置有出处的方向主光与环境光")

    # Surface-area weighted inspection across visible non-helper opaque meshes.
    mat_areas = {}
    unassigned_area = 0.0
    for obj in scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        if any(tok in obj.name.lower() for tok in SKIP_OBJ_TOKENS):
            continue
        if len(obj.data.polygons) == 0:
            continue
        sx, sy, sz = (abs(v) for v in obj.matrix_world.to_scale())
        scale_area = max(1e-6, (sx * sy + sy * sz + sx * sz) / 3.0)
        mats = [m for m in obj.data.materials if m is not None]
        if not mats:
            unassigned_area += sum(p.area for p in obj.data.polygons) * scale_area
            continue
        for poly in obj.data.polygons:
            mat = mats[poly.material_index] if poly.material_index < len(mats) else mats[0]
            if _is_helper_or_emissive(mat):
                continue
            mat_areas[mat] = mat_areas.get(mat, 0.0) + poly.area * scale_area

    area_total = 0.0
    textured_area = 0.0
    image_area = 0.0
    relief_area = 0.0
    flat_materials = []
    missing_images = []
    inspected_mats = 0

    for mat, area in mat_areas.items():
        inspected_mats += 1
        area_total += area
        has_tex, has_img, has_rel, missing = _material_features(mat)
        missing_images.extend(missing)
        if has_tex:
            textured_area += area
        else:
            flat_materials.append((area, mat.name))
        if has_img:
            image_area += area
        if has_rel:
            relief_area += area

    if missing_images:
        sample = "；".join(missing_images[:5])
        errors.append(f"存在缺失或未打包的材质贴图（请执行 pack_all 后重存）：{sample}")

    if area_total <= 0:
        if unassigned_area > 0:
            errors.append("场景中可见网格未绑定任何材质，请为建筑、地面、远景和道具配置真实材质")
        else:
            errors.append("场景中未检出可渲染实体网格")
    else:
        tex_ratio = textured_area / area_total
        img_ratio = image_area / area_total
        rel_ratio = relief_area / area_total
        flat_materials.sort(reverse=True)
        top_flat = ", ".join(name for _, name in flat_materials[:5])
        if tex_ratio < 0.60:
            errors.append(
                f"带真实纹理的表面积占比仅 {tex_ratio:.0%}（须 ≥ 60%），"
                f"禁止纯色塑料块或无纹理灰色背景山体；请重点重做：{top_flat or '主体与背景材质'}"
            )
        if img_ratio < 0.20:
            errors.append(
                f"使用真实打包图片贴图的表面积占比仅 {img_ratio:.0%}（须 ≥ 20%），"
                "禁止全靠纯程序单调着色充数，请为主体建筑、地面或远景接入真实贴图并打包"
            )
        if rel_ratio < 0.50:
            errors.append(
                f"带粗糙度变化或凹凸/法线细节的表面积占比仅 {rel_ratio:.0%}（须 ≥ 50%），"
                "请补充法线/凹凸贴图与粗糙度变化"
            )

    return {
        "engine": engine,
        "view_transform": view_transform,
        "active_lights": len(lights),
        "world_lit": world_lit,
        "inspected_opaque_materials": inspected_mats,
        "textured_area_ratio": round(textured_area / area_total, 4) if area_total > 0 else 0.0,
        "image_area_ratio": round(image_area / area_total, 4) if area_total > 0 else 0.0,
        "relief_area_ratio": round(relief_area / area_total, 4) if area_total > 0 else 0.0,
        "errors": errors,
    }


def check_image_exposure(path):
    """Reject corrupt, single-color flat, pitch-black dead, or blown-out renders."""
    from PIL import Image, ImageStat

    with Image.open(path) as img:
        img.verify()
    with Image.open(path) as img:
        rgb = img.convert("RGB")
        w, h = rgb.size
        if w < 32 or h < 32:
            raise ValueError(f"{path.name} 分辨率过小（{w}×{h}），无法用于材质与氛围核验")
        gray = rgb.convert("L")
        stat = ImageStat.Stat(gray)
        mean = stat.mean[0] / 255.0
        stddev = stat.stddev[0] / 255.0
        hist = gray.histogram()
        total = max(1, w * h)
        near_black = sum(hist[:4]) / total
        if stddev < 0.005:
            raise ValueError(f"{path.name} 为纯色无层次画面（标准差 {stddev:.4f}），请交真实受光渲染图")
        if mean < 0.015 or near_black > 0.92:
            raise ValueError(
                f"{path.name} 画面死黑（均亮 {mean:.3f}，纯黑占比 {near_black:.0%}），请补足主光与环境层次"
            )
        if mean > 0.96:
            raise ValueError(f"{path.name} 画面严重过曝泛白（均亮 {mean:.3f}），请回检曝光与光强")
    return {"width": w, "height": h, "mean_luma": round(mean, 4), "stddev": round(stddev, 4)}


def inspect_blend_file(blend_path):
    blend_path = Path(blend_path)
    blender = shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
    if not Path(blender).is_file():
        raise ValueError("未找到可用的 Blender 执行程序，无法核验材质工程")
    script = Path(__file__).resolve()
    cmd = [
        blender, "-b", "--factory-startup", "--disable-autoexec", str(blend_path),
        "--python-exit-code", "1", "-P", str(script), "--", "--inspect-blend",
    ]
    run = subprocess.run(cmd, capture_output=True, text=True)
    marker = "LOOKDEV_JSON:"
    payload = None
    for line in run.stdout.splitlines():
        if line.startswith(marker):
            payload = json.loads(line[len(marker):])
            break
    if payload is None:
        detail = (run.stderr or run.stdout).strip()[-1000:]
        raise ValueError(f"{blend_path.name} 材质工程检测失败：{detail}")
    if payload["errors"]:
        raise ValueError(f"{blend_path.name} 未通过材质与光影机检：" + "；".join(payload["errors"]))
    return payload


def verify_lookdev_inventory(episode, inventory_path, *, expected_sets=None):
    """Validate look-dev inventory structure, images, weather mood plan, and .blend files."""
    episode = Path(episode).resolve()
    data = json.loads(Path(inventory_path).read_bytes())
    if not isinstance(data, dict):
        raise ValueError("材质清单须交 JSON 对象")

    benchmark = data.get("benchmark_ref")
    if not isinstance(benchmark, str) or not benchmark.strip():
        raise ValueError("材质清单须填写 benchmark_ref（指向项目标杆 assets/benchmarks/lookdev-standard-v1/README.md）")
    repo_root = Path(__file__).resolve().parents[2]
    bench_path = (repo_root / benchmark).resolve()
    if not bench_path.is_file():
        raise ValueError(f"材质清单引用的视觉标杆不存在：{benchmark}")

    moods = data.get("weather_moods")
    if not isinstance(moods, list) or not moods:
        raise ValueError("材质清单须填写 weather_moods（逐段情绪对应的天气云层、主光与雾气氛围方案）")
    mood_sets = set()
    for row in moods:
        if not isinstance(row, dict):
            raise ValueError("weather_moods 每项须为对象")
        for key in ("set", "mood", "weather", "lighting"):
            val = row.get(key)
            if not isinstance(val, str) or not val.strip() or val.strip() in {"待定", "待填", "无", "-", "—"}:
                raise ValueError(f"weather_moods 缺少有效的 {key} 描述（天气与光影须随段落情绪明确设定）")
        mood_sets.add(row["set"].strip())

    items = data.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("材质清单须列非空 items 数组")

    results = {}
    seen_ids = set()
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
            raise ValueError("每份材质交件须有唯一的 SET 名")
        set_id = item["id"].strip()
        if set_id in seen_ids:
            raise ValueError(f"材质清单中 SET 重复：{set_id}")
        seen_ids.add(set_id)

        source_rel = item.get("source")
        if not isinstance(source_rel, str) or not source_rel.lower().endswith(".blend"):
            raise ValueError(f"{set_id} 材质定调须交正式 .blend 工程（含打包贴图与受光设置）")
        source = (episode / source_rel).resolve()
        if not source.is_relative_to(episode) or not source.is_file():
            raise ValueError(f"{set_id} 材质工程缺失或越界：{source_rel}")

        image_stats = {}
        for role, label in (("preview", "建立景"), ("closeup", "材质特写"), ("atmosphere", "天空/远景/氛围")):
            rel = item.get(role)
            if not isinstance(rel, str) or Path(rel).suffix.lower() not in IMAGE_EXTS:
                raise ValueError(f"{set_id} 须附 {role}（{label}渲染图，PNG/JPEG/WebP）")
            img_path = (episode / rel).resolve()
            if not img_path.is_relative_to(episode) or not img_path.is_file():
                raise ValueError(f"{set_id} 的 {label} 图缺失或越界：{rel}")
            image_stats[role] = check_image_exposure(img_path)

        blend_summary = inspect_blend_file(source)
        results[set_id] = {"blend": blend_summary, "images": image_stats}

    if expected_sets is not None:
        expected = set(expected_sets)
        if seen_ids != expected:
            raise ValueError(f"材质清单未与当版 SCOPE 一一对应，预期 {sorted(expected)}，收到 {sorted(seen_ids)}")
        if not expected <= mood_sets:
            missing_moods = sorted(expected - mood_sets)
            raise ValueError(f"weather_moods 缺少以下场的情绪天气与光影方案：{missing_moods}")
    return results


def main():
    if "--inspect-blend" in sys.argv:
        summary = inspect_blend_in_blender()
        print("LOOKDEV_JSON:" + json.dumps(summary, ensure_ascii=False))
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from scene_plan import check_plan
    _, sets = check_plan(args.episode)
    try:
        report = verify_lookdev_inventory(
            args.episode, args.inventory, expected_sets=[name for name, _ in sets]
        )
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(1, f"材质与氛围机检未通过：{exc}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
