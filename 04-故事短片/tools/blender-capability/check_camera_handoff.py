"""运镜开工前核对全场实演、固定观察相机、分镜目标与独立的场内复核。"""
import argparse
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_action_review import create_once, require_independent
from check_shotlist import check as check_shotlist, frames, owner, rows
from narration_clock import digest
from scene_plan import LOOK, production_field, scope_sets, specified, table_rows, visual_spec_version

TAKES = ["SET", "实演帧窗", "演出版本", "场内 .blend", "源起帧", "固定观察相机", "1× 静音预演", "源与预演 SHA256"]
SCENE_CHECKS = {"space": "空间、尺度与通路", "look": "灯光、材质与手机可读性", "staging": "主读目标、轮廓与演出节拍"}


def visible_detail(value):
    if not isinstance(value, str):
        return False
    text = value.strip().rstrip("。.!！").strip().casefold()
    return specified(text) and text not in {
        "通过", "已通过", "合格", "正常", "没有问题", "没问题", "无问题", "无穿模",
        "符合要求", "符合预期", "全部正常", "没有异常", "可读", "清楚", "清晰", "清晰可读", "ok", "pass"
    }


def preview_clock(path, count, fps):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,time_base,duration_ts",
         "-of", "json", str(path)], check=True, capture_output=True, text=True)
    streams = json.loads(probe.stdout)["streams"]
    tracks = [s for s in streams if s["codec_type"] == "video"]
    if len(tracks) != 1 or any(s["codec_type"] == "audio" for s in streams):
        raise ValueError(f"{path} 须交一条无声的固定观察视频")
    # Decode the display timestamps rather than trusting the declared average rate.
    frame_probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames", "-show_entries",
         "frame=best_effort_timestamp", "-of", "json", str(path)], check=True, capture_output=True, text=True)
    pictures = json.loads(frame_probe.stdout)["frames"]
    tick = Fraction(tracks[0]["time_base"])
    if len(pictures) != count or any(
        abs(int(p["best_effort_timestamp"]) * tick - Fraction(i, fps)) > tick / 2
        for i, p in enumerate(pictures)
    ):
        raise ValueError(f"{path} 应为从零起步的 {count} 帧、{fps} fps 原速实演")
    if "duration_ts" in tracks[0] and abs(int(tracks[0]["duration_ts"]) * tick - Fraction(count, fps)) > tick:
        raise ValueError(f"{path} 末帧实际时长与实演帧窗不符")


def read_packages(episode, beats, fps):
    record = episode / "PRODUCTION.md"
    cinematographer = owner(production_field(record.read_text(encoding="utf-8-sig"), "运镜导演"))
    collections = dict(scope_sets(episode / "SCOPE.md"))
    coverage = {b["group"]: [] for b in beats}
    packages = defaultdict(list)
    source_hashes = {}
    for scene, window, version, blend, first, observer, clip, fingerprints in rows(record, "场内实演交摄影", TAKES):
        start, end = frames(window)
        if scene not in collections or end > beats[-1]["end"] or not first.lstrip("-").isdecimal():
            raise ValueError(f"{scene} 的 SET、实演帧窗或 Blender 源起帧无效")
        if not all((version, blend, observer, clip)) or version in ("待填", "待定"):
            raise ValueError(f"{scene} 须交实际演出版本、动作工程、固定观察相机和预演")
        assigned = [b for b in beats if b["scene"] == scene and start <= b["start"] and b["end"] <= end]
        if not assigned:
            raise ValueError(f"{scene} {window} 未覆盖本场的任何完整拍")
        for beat in assigned:
            coverage[beat["group"]].append(version)
        source, video = (episode / blend).resolve(), (episode / clip).resolve()
        if source.suffix.lower() != ".blend" or not source.is_file() or not video.is_file():
            raise ValueError(f"{scene} {window} 没有可打开的场内 .blend 或固定观察预演")
        if source not in source_hashes:
            source_hashes[source] = digest(source)
        hashes = [source_hashes[source], digest(video)]
        if fingerprints.lower().split() != hashes:
            raise ValueError(f"{scene} {version} 的动作工程或预演指纹与交接版本不符")
        preview_clock(video, end - start, fps)
        targets = {p["target"] for b in assigned for p in b["framing"]}
        for beat in assigned:
            for point in beat["framing"]:
                if point.get("mode") in {"实演", "材料演示"}:
                    control = point["control"]
                    # A control cell can explain what happens around its target anchor.
                    if not control.startswith(point["target"] + "、"):
                        targets.add(control)
        packages[str(source)].append(dict(scene=scene, collection=collections[scene], observer=observer,
                                         targets=sorted(targets), first=int(first), count=end-start, fps=fps,
                                         version=version, window=[start, end], blend=blend, preview=clip,
                                         source_sha256=hashes[0], preview_sha256=hashes[1],
                                         beats=[b["group"] for b in assigned]))
    for beat in beats:
        if len(coverage[beat["group"]]) != 1:
            raise ValueError(f"{beat['scene']}/{beat['group']} 须有一份覆盖全拍的实演包，收到 {coverage[beat['group']]}")
    return cinematographer, packages


def check_scene_reviews(episode, packages, beats, joins, *, prepare=False):
    folder = episode / "review" / "scene-contacts"
    spatial = visual_spec_version(episode) >= 4
    if prepare:
        folder.mkdir(parents=True, exist_ok=True)
    by_group = {b["group"]: b for b in beats}
    scope = episode / "SCOPE.md"
    designs = {key: {"layout": layout} for key, *layout in table_rows(scope, "独立布景", "SET", "Blender 集合", 5)}
    for scene, *design in rows(scope, "布景辨识与光影", LOOK, optional=True):
        designs[scene]["look"] = design
    seams = [(author, *frames(window)) for author, window in joins.values()]
    for takes in packages.values():
        for take in takes:
            lo, hi = take["window"]
            assigned = [by_group[group] for group in take["beats"]]
            creators = {b["author"] for b in assigned}
            creators.update(author for author, start, end in seams if lo < end and start < hi)
            # A return to the same set or a changed source/preview gets its own record.
            # The actor, applicable seams and the local beat clock belong to the reviewed take.
            bound = {k: take[k] for k in ("scene", "version", "window", "blend", "preview", "first",
                                          "observer", "fps", "source_sha256", "preview_sha256")}
            windows = {b["group"]: [b["start"], b["end"]] for b in assigned}
            materials = {p["point"]: dict(beat=b["group"], window=[p["start"], p["end"]],
                                          material=p["material"], control=p["control"])
                         for b in assigned for p in b["framing"] if p.get("mode") == "材料演示"}
            bound.update(beat_windows=windows, performance_authors=sorted(creators), material_points=materials)
            legacy_key = sha256(json.dumps(bound, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
            stem = f"{lo}-{hi}-{legacy_key}"
            # The contact-only form predates the design/text binding. It can seed the
            # first review of the same media; a later change of direction needs fresh eyes.
            criteria = {"set": designs[take["scene"]], "beats": assigned}
            basis = sha256(json.dumps(criteria, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            revision = f"{stem}-{basis[:16]}"
            path = folder / f"{revision}-scene-v{4 if spatial else 3}.json"
            bound["criteria_sha256"] = basis
            if prepare:
                if not path.exists():
                    previous = folder / f"{revision}-scene-v2.json"
                    if spatial and (older := folder / f"{revision}-scene-v3.json").is_file():
                        previous = older
                    if not previous.is_file() and not any(folder.glob(f"{stem}-*-scene-v[234].json")):
                        previous = folder / f"{stem}.json"
                    prepare_scene_record(path, previous, bound, spatial=spatial)
                continue
            if not path.is_file():
                raise ValueError(f"{take['scene']} [{lo},{hi}) 缺当前工程与预演的独立复核：{path}；"
                                 "运行 --prepare-scene-review，交未制作本段的审片者填写")
            record = json.loads(path.read_bytes())
            if not isinstance(record, dict) or record.get("take") != bound:
                raise ValueError(f"{path} 的本场设计、分镜、工程、预演指纹、观察机位或所审帧窗已换版")
            verify_scene_observations(episode, path, record, windows, creators, materials)
            take["review_path"] = str(path.relative_to(episode))
            if spatial:
                space = record["scene_checks"]["space"]
                verify_space_view(episode, path, space, hi)
                take["space_review"] = space


def prepare_scene_record(path, previous, bound, *, spatial=False):
    has_scene_checks = False
    if previous.is_file():
        record = json.loads(previous.read_bytes())
        has_scene_checks = previous.name.endswith(("-scene-v2.json", "-scene-v3.json"))
        expected = bound if has_scene_checks else {k: v for k, v in bound.items() if k != "criteria_sha256"}
        if not isinstance(record, dict) or record.get("take") != expected:
            raise ValueError(f"{previous} 不能沿用，旧记录与该版实演不符")
        record["take"] = bound
    else:
        findings = []
        for group in bound["beat_windows"]:
            points = [p for p, item in bound["material_points"].items() if item["beat"] == group] or [""]
            for point in points:
                findings.append(dict(beat=group, point=point, contact="", window=[],
                                     relation="", seen="", status="待复核"))
        record = dict(take=bound, asset_authors=[], contact_plan=dict.fromkeys(bound["beat_windows"]),
                      reviewer="", observations=findings)
    if not has_scene_checks:
        record["watched_window"] = []
        record["scene_checks"] = {}
    record.setdefault("watched_window", [])
    checks = record.setdefault("scene_checks", {})
    if not isinstance(checks, dict):
        raise ValueError(f"{previous} 的 scene_checks 格式不正确")
    for key in SCENE_CHECKS:
        checks.setdefault(key, dict(beat="", frame=None, seen="", status="待复核"))
    if spatial:
        checks["space"].update(status="待复核", context="", body="", second_frame=None, view="",
                               image="", sha256="", clear_pairs=[],
                               measure={"objects": [], "method": "", "value": None, "unit": ""})
    look = checks["look"]
    if not isinstance(look, dict):
        raise ValueError(f"{previous} 的 look 记录格式不正确")
    if not look.get("view"):
        look["view"] = ""
        if look.get("status") == "通过":
            look["status"] = "待复核"
    try:
        create_once(path, json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    except FileExistsError:
        pass  # A concurrent prepare already published the complete record.


def contact_windows(path, inventory, windows):
    if not isinstance(inventory, dict) or inventory.keys() != windows.keys():
        raise ValueError(f"{path} 每拍须由制作方列出已知接触点和风险窗，无特殊接触的拍填 []")
    contacts = {}
    for group, entries in inventory.items():
        if not isinstance(entries, list):
            raise ValueError(f"{path}/{group} 尚未清点接触关系，无特殊接触时填 []")
        for item in entries:
            if not isinstance(item, dict) or not isinstance(item.get("contact"), str) or not specified(item["contact"]):
                raise ValueError(f"{path}/{group} 接触点须注明实际相邻的部位或物件")
            key = group, item["contact"]
            interval = item.get("window")
            if (key in contacts or not isinstance(interval, list) or len(interval) != 2
                    or not all(type(f) is int for f in interval)
                    or not windows[group][0] <= interval[0] < interval[1] <= windows[group][1]):
                raise ValueError(f"{path}/{key} 接触点重复或风险帧窗超出本拍")
            contacts[key] = interval
    return contacts


def verify_scene_observations(episode, path, record, windows, creators, materials):
    asset_authors = record.get("asset_authors")
    if not isinstance(asset_authors, list) or not asset_authors or not all(isinstance(a, str) for a in asset_authors):
        raise ValueError(f"{path} 须登记本场实际布景及适用的人物资产作者")
    reviewer = record.get("reviewer")
    if not isinstance(reviewer, str) or not specified(reviewer):
        raise ValueError(f"{path} 缺具名独立审片者")
    require_independent(reviewer, creators | {owner(a) for a in asset_authors})
    contacts = contact_windows(path, record.get("contact_plan"), windows)
    findings = record.get("observations")
    if not isinstance(findings, list):
        raise ValueError(f"{path} 缺逐拍观察")
    covered, seen_materials, checked_contacts = set(), set(), set()
    by_id = {}
    for finding in findings:
        if not isinstance(finding, dict) or not isinstance(finding.get("beat"), str) or finding["beat"] not in windows:
            raise ValueError(f"{path} 观察须引用本次实演的拍号")
        group = finding["beat"]
        label = f"{path.name}/{group}"
        interval = finding.get("window")
        if (not isinstance(interval, list) or len(interval) != 2 or not all(type(f) is int for f in interval)
                or not windows[group][0] <= interval[0] < interval[1] <= windows[group][1]):
            raise ValueError(f"{label} 检查帧窗须位于本拍 {windows[group]} 内")
        point = finding.get("point", "")
        if point:
            detail = materials.get(point) if isinstance(point, str) else None
            if (not detail or detail["beat"] != group or
                    not detail["window"][0] <= interval[0] < interval[1] <= detail["window"][1]):
                raise ValueError(f"{label} 材料观察 {point!r} 须落在本拍对应的材料演示窗内")
            seen_materials.add(point)
        contact = finding.get("contact", "")
        if contact:
            key = group, contact
            risk = contacts.get(key) if isinstance(contact, str) else None
            if not risk or not interval[0] <= risk[0] < risk[1] <= interval[1]:
                raise ValueError(f"{label} 观察须覆盖登记接触点 {contact!r} 的完整风险帧窗")
            checked_contacts.add(key)
        if finding.get("status") != "通过":
            raise ValueError(f"{label} {interval} 场内检查仍为 {finding.get('status')!r}，修后需独立复看")
        relation, seen = finding.get("relation"), finding.get("seen")
        if not all(map(visible_detail, (relation, seen))) or relation.strip() == seen.strip():
            raise ValueError(f"{label} 须记录所查部位与物件的关系，以及在片内看见的实际接触、遮挡或空间变化")
        if "id" in finding:
            ref = finding["id"]
            if not isinstance(ref, str) or not specified(ref) or ref in by_id:
                raise ValueError(f"{label} 逐拍观察的 id 须为唯一的非空标识")
            by_id[ref] = finding
        covered.add(group)
    if missing := windows.keys() - covered:
        raise ValueError(f"{path} 缺场内观察的拍：{', '.join(sorted(missing))}")
    if missing := materials.keys() - seen_materials:
        raise ValueError(f"{path} 缺固定机位的材料演示观察：{', '.join(sorted(missing))}")
    if missing := contacts.keys() - checked_contacts:
        raise ValueError(f"{path} 漏查接触：{', '.join('/'.join(key) for key in sorted(missing))}")
    verify_scene_checks(episode, path, record, windows, by_id)


def verify_scene_checks(episode, path, record, windows, by_id):
    watched = record.get("watched_window")
    if (not isinstance(watched, list) or not all(type(f) is int for f in watched)
            or watched != record["take"]["window"]):
        raise ValueError(f"{path} 独立审者须连看本版整段 1× 静音实演并登记完整 watched_window")
    checks = record.get("scene_checks")
    if not isinstance(checks, dict) or checks.keys() != SCENE_CHECKS.keys():
        raise ValueError(f"{path} 场级复核须逐项登记 {'、'.join(SCENE_CHECKS)}")
    for key, subject in SCENE_CHECKS.items():
        item = checks[key]
        label = f"{path.name}/{key}（{subject}）"
        if not isinstance(item, dict) or item.get("status") != "通过":
            raise ValueError(f"{label} 未通过，退修或待查的场须独立复看")
        group, frame = item.get("beat"), item.get("frame")
        if (not isinstance(group, str) or group not in windows or type(frame) is not int
                or not windows[group][0] <= frame < windows[group][1]):
            raise ValueError(f"{label} 须指向本场实际拍号及拍内全局帧")
        ref = item.get("observation")
        if ref is None:
            if not visible_detail(item.get("seen")):
                raise ValueError(f"{label} 须填写此帧看见的事实，或引用同帧逐拍观察的 id")
        else:
            finding = by_id.get(ref) if isinstance(ref, str) else None
            if (not finding or finding["beat"] != group
                    or not finding["window"][0] <= frame < finding["window"][1]):
                raise ValueError(f"{label} 引用的 observation 须属于同拍且覆盖此帧")
    verify_lighting_view(episode, path, checks["look"])


def verify_lighting_view(episode, path, look):
    if look.get("view") == "实演原灯光":
        return
    if look.get("view") != "同帧受光补图":
        raise ValueError(f"{path}/look.view 须选实演原灯光或同帧受光补图")
    verify_review_image(episode, path, look, "look")


def verify_space_view(episode, path, space, hi):
    context = space.get("context")
    if context not in ("人物操作台面或设备", "人物迈步或移位", "其他人物现场", "纯物件或示意"):
        raise ValueError(f"{path}/space.context 须据本段口播和实际场地选择现场类型")
    if space.get("view") not in ("侧视全景", "俯视全景", "斜俯全景"):
        raise ValueError(f"{path}/space.view 须有能看清占地和站位的主镜头外全景")
    if context != "纯物件或示意" and not visible_detail(space.get("body")):
        raise ValueError(f"{path}/space.body 须记这个人全身怎样站、坐或移动，手脚属于谁")
    second = space.get("second_frame")
    if second is not None or context == "人物迈步或移位":
        if type(second) is not int or not space["frame"] < second < hi:
            raise ValueError(f"{path}/space.second_frame 须为同次入场内动作变化后的另一帧")
    pairs = space.get("clear_pairs")
    if not isinstance(pairs, list) or (context == "人物操作台面或设备" and not pairs):
        raise ValueError(f"{path}/space.clear_pairs 须列人物不应穿入的台面或设备实体")
    for pair in pairs:
        if (not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(n, str) and specified(n) for n in pair)
                or pair[0] == pair[1]):
            raise ValueError(f"{path}/space.clear_pairs 每对填写两个不同的本场网格名，第二个为闭合实体")
    measure = space.get("measure")
    if not isinstance(measure, dict):
        raise ValueError(f"{path}/space.measure 须填现场实测")
    names, value = measure.get("objects"), measure.get("value")
    if (not isinstance(names, list) or len(names) != 2 or not all(isinstance(n, str) and specified(n) for n in names)
            or names[0] == names[1] or measure.get("method") not in ("原点间距", "X净距", "Y净距", "Z净距")
            or measure.get("unit") not in ("m", "BU") or type(value) not in (int, float)
            or not math.isfinite(value) or value < 0):
        raise ValueError(f"{path}/space.measure 须给两件不同的本场对象、测法、数值与单位")
    verify_review_image(episode, path, space, "space")


def verify_review_image(episode, path, item, field):
    image_path = item.get("image")
    if (not isinstance(image_path, str) or not specified(image_path) or Path(image_path).is_absolute()
            or Path(image_path).suffix.lower() not in {".png", ".jpg", ".jpeg"}):
        raise ValueError(f"{path}/{field}.image 须填集内相对 PNG/JPEG 补图路径")
    source = (episode / image_path).resolve()
    if not source.is_relative_to(episode.resolve()) or not source.is_file():
        raise ValueError(f"{path}/{field}.image 在本集内找不到对应的补图")
    data = source.read_bytes()
    if sha256(data).hexdigest() != item.get("sha256"):
        raise ValueError(f"{source} 与 {field} 复核所记的 sha256 不符")

    # Decode the same bytes we hashed. The reviewer checks scene identity, frame
    # and lighting; codec metadata cannot establish the provenance of a render.
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("核验补图需要在已装 Pillow 的项目 Python 中运行") from exc
    try:
        with Image.open(BytesIO(data), formats=("PNG", "JPEG")) as image:
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError(f"{source} 需要单帧受光补图")
            image.verify()
        with Image.open(BytesIO(data)) as image:
            pixels = image.convert("RGBA")
            background = Image.new("RGB", pixels.size, (128, 128, 128))
            background.paste(pixels, mask=pixels.getchannel("A"))
            if min(pixels.size) < 2 or all(low == high for low, high in background.getextrema()):
                raise ValueError(f"{source} 是空白、纯色或透明占位图，需提交同帧实际画面")
    except (OSError, SyntaxError) as exc:
        raise ValueError(f"{source} 无法解码为单张 PNG/JPEG 补图") from exc


def inspect_space(scene, collection, take, deps):
    from inspect_contact import inspect

    space = take.get("space_review")
    if space is None:
        return
    scene.frame_set(take["first"] + space["frame"] - take["window"][0])
    measure = space["measure"]
    objects = [collection.all_objects.get(n) for n in measure["objects"]]
    if any(o is None or o.type not in {"MESH", "CURVE", "SURFACE", "EMPTY", "ARMATURE", "FONT"} for o in objects):
        raise ValueError(f"{take['scene']} 空间量测须用本套布景的物件或定位点")
    first, second = [o.evaluated_get(deps) for o in objects]
    if measure["method"] == "原点间距":
        actual = (first.matrix_world.translation - second.matrix_world.translation).length
    else:
        axis = "XYZ".index(measure["method"][0])
        spans = []
        for obj in (first, second):
            if obj.type != "MESH":
                raise ValueError(f"{obj.name} 轴向净距要选实际网格")
            mesh = obj.to_mesh()
            try:
                coords = [(obj.matrix_world @ v.co)[axis] for v in mesh.vertices]
                spans.append((min(coords), max(coords)))
            finally:
                obj.to_mesh_clear()
        actual = max(0., spans[1][0] - spans[0][1], spans[0][0] - spans[1][1])
    if measure["unit"] == "m":
        actual *= scene.unit_settings.scale_length
    if not math.isclose(actual, measure["value"], abs_tol=.005001):
        raise ValueError(f"{take['scene']} f{space['frame']} 工程实测 {actual:.4f} {measure['unit']}，"
                         f"与空间记录 {measure['value']} 不符")
    for probe, target in space.get("clear_pairs", []):
        objects = [collection.all_objects.get(name) for name in (probe, target)]
        if any(o is None or o.type != "MESH" for o in objects):
            raise ValueError(f"{take['scene']} 空间复核找不到本场的网格 {probe!r} 或 {target!r}")
        for frame in (space["frame"], space.get("second_frame")):
            if frame is None:
                continue
            scene.frame_set(take["first"] + frame - take["window"][0])
            if any(o.evaluated_get(deps).hide_render for o in objects):
                raise ValueError(f"{take['scene']} f{frame} 须选本帧实际出镜或在画外实演的可渲染网格")
            result = inspect(*objects, deps)
            if not result["target_closed"] or result["interior_samples"]:
                issue = "第二个网格未闭合" if not result["target_closed"] else "发现几何穿入"
                raise ValueError(f"{take['scene']} f{frame} {probe} / {target}：{issue}，须复核真实站位")


def inspect_in_blender(packages):
    import bpy
    from check_oner import set_signature, stage_collections

    for source, takes in packages.items():
        bpy.ops.wm.open_mainfile(filepath=source, use_scripts=False)
        default_scene = bpy.context.scene
        for take in takes:
            label = take["scene"]
            scene_name, explicit, observer_name = take["observer"].rpartition("::")
            scene = bpy.data.scenes.get(scene_name) if explicit else default_scene
            if scene is None:
                raise ValueError(f"{label} 找不到用于预演渲染的 Blender 场景 {scene_name!r}")
            bpy.context.window.scene = scene
            deps = bpy.context.evaluated_depsgraph_get()
            collections = stage_collections(scene).get(take["collection"], [])
            if len(collections) != 1 or not set_signature(collections[0]):
                raise ValueError(f"{label} 找不到可渲染的布景集合 {take['collection']}")
            inspect_space(scene, collections[0], take, deps)
            observer = scene.objects.get(observer_name)
            if observer is None or observer.type != "CAMERA":
                raise ValueError(f"{label} 缺少固定观察相机 {take['observer']}")
            targets = [scene.objects.get(name) for name in take["targets"]]
            for name, target in zip(take["targets"], targets):
                if target is None or target.type == "CAMERA":
                    raise ValueError(f"{label} 缺少真实的场内跟拍目标 {name}")
                # A camera child would drag the performance around when a new camera path is tried.
                node = target
                while node is not None:
                    if node.type == "CAMERA":
                        raise ValueError(f"{label} 目标 {name} 挂在相机上，须绑定场内物件或世界位置")
                    node = node.parent
            first, stop = take["first"], take["first"] + take["count"]
            if first < scene.frame_start or stop-1 > scene.frame_end:
                raise ValueError(f"{label} 的 Blender 时间轴没有覆盖源窗口 [{first},{stop})")
            if not math.isclose(scene.render.fps / scene.render.fps_base, take["fps"], abs_tol=1e-6):
                raise ValueError(f"{label} 工程帧率与分镜不符")
            markers = [m for m in scene.timeline_markers if m.camera]
            if any(m.camera != observer and first <= m.frame < stop for m in markers):
                raise ValueError(f"{label} 的实演窗内存在切到其他机位的相机标记")
            initial = None
            for f in range(first, stop):
                scene.frame_set(f)
                if scene.camera != observer:
                    raise ValueError(f"{label} 源 f{f} 的实际渲染相机与所填固定观察相机 {observer.name} 不同")
                cam = observer.evaluated_get(deps)
                optics = cam.data
                pose = tuple(v for row in cam.matrix_world for v in row) + (
                    optics.lens, optics.ortho_scale, optics.shift_x, optics.shift_y, optics.sensor_width, optics.sensor_height)
                state = (optics.type, optics.sensor_fit, tuple(round(v, 5) for v in pose))
                if initial is None:
                    initial = state
                if state != initial:
                    raise ValueError(f"{label} 的固定观察相机在源 f{f} 已移动或变焦")
                for target in targets:
                    if not all(math.isfinite(x) for x in target.evaluated_get(deps).matrix_world.translation):
                        raise ValueError(f"{label} 目标 {target.name} 在源 f{f} 无可用世界坐标")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--blender", help="指定 Blender 可执行文件，默认按本机安装位置查找")
    parser.add_argument("--scene-review", action="store_true", help="旧版按现行逐场独立复核标准只读检查；v3 默认启用")
    parser.add_argument("--prepare-scene-review", action="store_true",
                        help="在 review/scene-contacts/ 准备当前版复核表，同版旧接触观察可沿用，新增项交独立审者补看")
    args = parser.parse_args()
    try:
        _, beats, joins = check_shotlist(args.episode, require_framing=True)
        plan = (args.episode / "shotlist.md").read_text(encoding="utf-8-sig")
        fps = int(production_field(plan, "帧率", filename="shotlist.md"))
        cinematographer, packages = read_packages(args.episode, beats, fps)
        if args.prepare_scene_review or args.scene_review or visual_spec_version(args.episode) >= 3:
            check_scene_reviews(args.episode, packages, beats, joins, prepare=args.prepare_scene_review)
        if args.prepare_scene_review:
            print(f"逐场独立复核表：{args.episode / 'review/scene-contacts'}。填写后运行摄影接手检查。")
            return
        blender = args.blender or shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
        with TemporaryDirectory() as work:
            packet = Path(work) / "packages.json"
            packet.write_text(json.dumps(packages, ensure_ascii=False), encoding="utf-8")
            subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
                            "-P", str(Path(__file__).resolve()), "--", "--inspect-takes", str(packet)], check=True)
        print(f"已核全场实演包、固定视角及分镜目标。导演凭实演独审回执向 {cinematographer} 派发摄影工作单。")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"摄影交接未通过：{exc}\n")


if __name__ == "__main__":
    if "--inspect-takes" in sys.argv and "--" in sys.argv and sys.argv[sys.argv.index("--")+1:-1] == ["--inspect-takes"]:
        inspect_in_blender(json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8")))
    else:
        main()
