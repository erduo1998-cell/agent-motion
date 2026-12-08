"""Stage-specific inputs and real evidence for the X video production dispatcher."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import UUID

from check_camera_handoff import TAKES, check_scene_reviews, preview_clock, read_packages, visible_detail
from check_shotlist import PERFORMANCE, check as check_shotlist, material_source, rows, scope_requirements
from narration_clock import check_narration, digest
from scene_plan import ROLES, check_plan, production_field, specified, table_rows, visual_spec_version


@dataclass(frozen=True)
class Stage:
    dependencies: tuple
    worker_skill: str
    review_skill: str
    outputs: dict


DIRECTOR = "am-direct-story"
VOICE = "am-time-voice"
DIRECTION = "am-plan-story"
REVIEW = "am-review-story"
STAGES = {
    "brief": Stage((), "am-write-narration", "am-write-narration", {"brief": "本集简报", "evidence": "同版事实与出处"}),
    "script": Stage(("brief",), "am-write-narration", "am-write-narration",
                    {"script": "本版冻结正文", "sources": "事实来源", "handoff": "写稿交件"}),
    "voice": Stage(("script",), VOICE, VOICE, {"audio": "真人原声或固定参考合成整轨"}),
    "alignment": Stage(("voice",), VOICE, VOICE,
                       {"srt": "完整实声 SRT", "alignment": "原稿、整轨、字幕的对齐记录"}),
    "scope": Stage(("alignment",), DIRECTION, DIRECTION, {"scope": "SCOPE.md 独立场地与口播事件"}),
    "direction": Stage(("scope",), DIRECTION, DIRECTION, {"shotlist": "shotlist.md 逐拍分镜、表演及接点"}),
    "set-art": Stage(("direction",), "am-build-sets", "am-build-sets", {"inventory": "逐 SET 可编辑布景与空间试用清单"}),
    "look-dev": Stage(("set-art",), "am-style-sets", "am-style-sets",
                      {"inventory": "逐 SET 材质、光影、情绪天气与背景定调清单"}),
    "character-assets": Stage(("direction",), "am-build-cast", "am-build-cast",
                              {"inventory": "所选画法、角色源与试用画面清单"}),
    "acting": Stage(("look-dev", "character-assets"), "am-stage-action", REVIEW, {"takes": "场内实演源与固定观察位预演清单"}),
    "camera": Stage(("acting",), "am-shoot-story", "am-shoot-story",
                    {"blend": "独立摄影工程", "preview": "同机位全片原速静音预演", "oner": "主相机实测报告",
                     "caption_preview": "正式双语叠字的全片静音预演", "captions": "预演双语 SRT", "burn": "预演烧录回执"}),
    "assembly": Stage(("camera",), DIRECTOR, REVIEW,
                      {"blend": "发布主工程", "clean": "摄影预演独审通过后曝光的正式干净底片",
                       "video": "完整烧字有声候选 MP4", "captions": "双语 SRT", "burn": "字幕烧录回执"}),
}
RELEASE_STAGE = "assembly"
RELEASE_ROLE = "video"
TOOLS = Path(__file__).resolve().parent


def local(episode, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError(f"交件须用集内相对路径：{name!r}")
    path = (episode / name).resolve()
    if not path.is_relative_to(episode.resolve()) or not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"集内交件缺失、为空或越界：{name}")
    return path


def read_json(path):
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} 须交 JSON 对象")
    return data


def frozen_script(episode, paths, approved):
    """Bind all five records to one episode revision written inside this project."""
    names = ("script", "sources", "handoff")
    brief = local(episode, approved["brief"])
    evidence = local(episode, approved["evidence"])
    revision = brief.parent.name
    brief_dir = episode / "writing" / revision
    if brief != brief_dir / "brief.md" or evidence != brief_dir / "evidence.md":
        raise ValueError("简报与事实依据须同在 writing/版号，并与旁白同版")
    for key in names:
        if paths[key] != brief_dir / (key + ".md"):
            raise ValueError(f"{key} 须取自当集已审简报所在的 writing/{revision}/")
        if not paths[key].read_text("utf-8-sig").strip():
            raise ValueError(f"{key}.md 缺少实际内容")
    return [str(p.relative_to(episode)) for p in (brief, evidence, *(paths[k] for k in names))]


def voice_materials(episode, audio):
    manifest = audio.with_name("render.json")
    if not manifest.exists():
        if any(audio.with_name(n).exists() for n in ("voice-lock.json", "reference.wav", "segments")):
            raise ValueError("合成整轨缺少本版 render.json，不能按真人原声接手")
        # Human recordings can be brought in directly. Their identity and
        # permission are verified by the stage reviewer against the handoff.
        return []
    record = read_json(manifest)
    lock = audio.with_name("voice-lock.json")
    reference = audio.with_name("reference.wav")
    locked = read_json(lock)
    expected = digest(reference)
    if expected != locked.get("sha256") or expected != record.get("reference_sha256"):
        raise ValueError("合成参考声与声纹锁或生成记录不一致")
    audio_hash = digest(audio)
    track = next((t for t in record["tracks"].values() if t.get("audio_sha256") == audio_hash), None)
    if not track or not track.get("segments"):
        raise ValueError("生成记录没有本版整轨及相应的分段")
    for segment in track["segments"]:
        if (segment["key"]["reference_sha256"] != expected
                or segment["key"]["reference_text"] != locked["profile"]["text"]):
            raise ValueError("合成各段须沿用本集同一参考声及参考文本")
    return [str(p.relative_to(episode)) for p in (manifest, lock, reference)]


def inventory_paths(episode, stage, path):
    data = read_json(path)
    style, sets = check_plan(episode)
    entries = data.get("items")
    if not isinstance(entries, list):
        raise ValueError("资产清单须列 items 数组")
    if stage == "character-assets":
        if data.get("style") != style:
            raise ValueError("人物清单与创作者本集画法选择不同")
        if style == "纯物件" and not entries:
            return []
        if style == "纯物件" or not entries:
            raise ValueError("对照已定画法提交所有角色；明确授权的纯物件集交空清单")
    names, files = set(), set()
    for item in entries:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not specified(item["id"]) or item["id"] in names:
            raise ValueError("每份资产须有唯一的 SET 或角色名")
        names.add(item["id"])
        source, preview = local(episode, item.get("source")), local(episode, item.get("preview"))
        formats = {".blend"} if stage == "look-dev" else (
            {".blend", ".py"} if stage == "set-art" else {".blend", ".py", ".psd", ".ora", ".kra", ".svg"}
        )
        if source.suffix.lower() not in formats or preview.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov"}:
            raise ValueError(f"{item['id']} 须附可编辑源和实际试用画面")
        if preview.suffix.lower() in {".mp4", ".mov"}:
            from bilingual_captions import probe
            probe(preview)
        else:
            from PIL import Image
            with Image.open(preview) as image:
                image.verify()
        required_images = []
        if stage == "look-dev":
            from PIL import Image
            for role, label in (("closeup", "材质特写"), ("atmosphere", "天空/远景/氛围")):
                img_file = local(episode, item.get(role))
                if img_file.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                    raise ValueError(f"{item['id']} 须附 {role}（{label}渲染图）")
                with Image.open(img_file) as image:
                    image.verify()
                required_images.append(img_file)
        extra = item.get("files", [])
        if not isinstance(extra, list):
            raise ValueError(f"{item['id']} 的 files 须列集内关联文件")
        files.update([source, preview, *required_images, *(local(episode, p) for p in extra)])
    expected = None
    if stage in ("set-art", "look-dev"):
        expected = {name for name, _ in sets}
    elif style == "stickman":
        expected = {r[0] for r in table_rows(episode / "SCOPE.md", "火柴人身份", ROLES[0], ROLES[-1], 4, headers=ROLES)}
    if expected is not None and names != expected:
        raise ValueError(f"资产清单未与当版 SCOPE 一一对应，预期 {sorted(expected)}，收到 {sorted(names)}")
    return sorted(str(p.relative_to(episode)) for p in files)


def takes_paths(episode, path):
    files = read_json(path).get("files")
    if not isinstance(files, list):
        raise ValueError("实演清单须列 files 数组")
    supplied = {local(episode, p) for p in files}
    table = rows(episode / "PRODUCTION.md", "场内实演交摄影", TAKES)
    expected = {local(episode, row[i]) for row in table for i in (3, 6)}
    if not expected or supplied != expected:
        raise ValueError("实演清单须精确对应本版场内实演交摄影的全部工程和固定观察预演")
    return sorted(str(p.relative_to(episode)) for p in supplied)


def plan_clock(episode):
    _, beats, joins = check_shotlist(episode, require_framing=True)
    fps = int(production_field((episode / "shotlist.md").read_text("utf-8-sig"), "帧率"))
    return fps, beats, joins


def direction_sources(episode):
    refs = {}
    for _, _, _, evidence, _ in rows(episode / "shotlist.md", "落幅内的演出", PERFORMANCE):
        if evidence != "—":
            material_source(episode, evidence, local_refs=refs)
    return refs


def evidence_paths(episode, stage, outputs, parents=None):
    paths = {k: local(episode, p) for k, p in outputs.items()}
    if stage == "script":
        return frozen_script(episode, paths, (parents or {})["brief"])
    if stage == "voice":
        return voice_materials(episode, paths["audio"])
    if stage == "direction":
        return [name for name, excerpt in direction_sources(episode).items() if excerpt is None]
    if stage in ("set-art", "look-dev", "character-assets"):
        return inventory_paths(episode, stage, paths["inventory"])
    if stage == "acting":
        return takes_paths(episode, paths["takes"])
    if stage == "camera" and "caption_preview" in outputs:
        receipt = outputs["preview"] + ".source.json"
        record = read_json(local(episode, receipt))
        from segment_render import segmented, validate_record
        if segmented(record):
            validate_record(record)
            inputs = {}
            for shot in record["segments"]:
                for name, expected in shot["files"].items():
                    if name not in inputs:
                        inputs[name] = digest(local(episode, name))
                    if inputs[name] != expected:
                        raise ValueError(f"场段输入与摄影回执不符：{name}")
            return [receipt, *inputs]
        return [receipt]
    if stage == "assembly" and "clean" in outputs:
        return [outputs["clean"] + ".source.json"]
    return []


def run_check(command):
    run = subprocess.run(command, capture_output=True, text=True)
    if run.returncode:
        raise ValueError(f"实物核验未通过：{(run.stderr or run.stdout).strip()[-1500:]}")


def verify_camera(episode, paths, parents):
    from bilingual_captions import STYLE_ID, probe
    from camera_exposure import verify_reuse_files
    if paths["blend"].suffix.lower() != ".blend":
        raise ValueError("摄影作者须交独立 .blend")
    fps, beats, _ = plan_clock(episode)
    count = beats[-1]["end"]
    preview_clock(paths["preview"], count, fps)
    preview_clock(paths["caption_preview"], count, fps)
    report = read_json(paths["oner"])
    verify_photography(episode, paths["blend"], report)
    source = read_json(Path(str(paths["preview"]) + ".source.json"))
    if (source.get("blend_sha256") != digest(paths["blend"])
            or source.get("preview_sha256") != digest(paths["preview"])
            or any(source.get(key) != report[key] for key in ("scene", "camera", "blender_frames_inclusive"))):
        raise ValueError("干净预演与所交工程、主相机、正式帧窗不符")
    verify_reuse_files(source, paths["preview"], episode)
    from segment_render import segmented
    if segmented(source) or "segments" in report:
        actual = [[str(local(episode, s['blend']).relative_to(episode)), s['scene'], s['frames']]
                  for s in source.get('segments', [])]
        timeline = [[str((paths['blend'].parent / p).resolve().relative_to(episode)), name, window]
                    for p, name, window in report.get('segments', [])]
        if not actual or actual != timeline:
            raise ValueError("预演与主工程实际链接的分场轨道不符")
    receipt = read_json(paths["burn"])
    inputs = {"clean_video": paths["preview"], "captioned_video": paths["caption_preview"],
              "display_srt": paths["captions"], **{k: local(episode, p) for k, p in parents["alignment"].items()}}
    media = probe(paths["caption_preview"])
    width, height = media[:2]
    if (any(receipt["sha256"].get(k) != digest(p) for k, p in inputs.items())
            or receipt.get("style_id") != STYLE_ID or receipt.get("source_frame_window") != [0, count]
            or not receipt.get("total_beats") or receipt.get("rendered_beats") != receipt["total_beats"]
            or probe(paths["preview"]) != media or width * 16 != height * 9
            or [width, height] != [receipt.get("width"), receipt.get("height")]):
        raise ValueError("摄影须核同版的完整竖屏预演、双语字幕和冻结旁白时钟")


def verify_photography(episode, blend, report):
    blender = shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
    with TemporaryDirectory() as temp:
        actual = Path(temp) / "oner.json"
        run_check([blender, "-b", "--factory-startup", "--disable-autoexec", str(blend),
                   "--python-exit-code", "1", "-P", str(TOOLS / "check_oner.py"), "--",
                   "--scene", report["scene"], "--camera", report["camera"],
                   "--scope", str(episode / "SCOPE.md"), "--out", str(actual)])
        reproduced = read_json(actual)
        if reproduced != report:
            different = sorted(k for k in reproduced.keys() | report.keys() if reproduced.get(k) != report.get(k))
            raise ValueError("摄影报告与独立打开工程的实测不符：" + "、".join(different))


def verify_alignment(episode, paths, parents):
    from bilingual_captions import verify_clock
    from align import body, spoken
    script = local(episode, parents["script"]["script"])
    audio = local(episode, parents["voice"]["audio"])
    record = read_json(paths["alignment"])
    verify_clock(paths["srt"], record)
    if spoken(body(script)) != spoken("".join(cue["text"] for cue in record["cues"])):
        raise ValueError("实声字幕未覆盖冻结旁白全文")
    # Reuse the production sample-clock checker with a single whole-recording group.
    fps = 30
    count = round(record["duration_ms"] * fps / 1000)
    media = {"script": str(script), "audio": str(audio), "srt": str(paths["srt"]), "alignment": str(paths["alignment"])}
    group = {"id": "整轨", "srt_range": [1, len(record["cues"])]}
    check_narration(dict(narration=media, fps=fps, frames=count, groups=[group],
                         shots=[dict(group="整轨", start=0, end=count)]), episode)


def verify_assembly(episode, paths, parents):
    from bilingual_captions import STYLE_ID, audio_codec, compile_beats, probe, srt_text
    if paths["video"].suffix.lower() != ".mp4" or paths["blend"].suffix.lower() != ".blend":
        raise ValueError("合装须交当集实际 .blend 与 MP4")
    receipt = read_json(paths["burn"])
    inputs = {"clean_video": paths["clean"],
              "captioned_video": paths["video"], "audio": local(episode, parents["voice"]["audio"]),
              **{k: local(episode, p) for k, p in parents["alignment"].items()}}
    if any(receipt["sha256"].get(k) != digest(p) for k, p in inputs.items()):
        raise ValueError("烧录回执与已审摄影底片、原始整轨、SRT、对齐记录或候选 MP4 不一致")
    camera = {k: local(episode, v) for k, v in parents["camera"].items()}
    if digest(paths["captions"]) != digest(camera["captions"]):
        raise ValueError("正式双语字幕与已审预演的文字或时间窗不一致，请回摄影复审")
    if digest(paths["blend"]) != digest(camera["blend"]):
        verify_photography(episode, paths["blend"], read_json(camera["oner"]))
    media = probe(paths["video"])
    width, height, fps, duration = media
    _, _, preview_fps, preview_duration = probe(camera["preview"])
    preflight = read_json(Path(str(camera["preview"]) + ".source.json"))
    master = read_json(Path(str(paths["clean"]) + ".source.json"))
    from segment_render import compare_sources, segmented
    compare_sources(preflight, master)
    if segmented(preflight) and digest(paths["blend"]) != preflight["blend_sha256"]:
        raise ValueError("分段交付的主工程须与已签审摄影工程逐字节一致")
    if (master["clean_sha256"] != digest(paths["clean"])
            or any(master[k] != preflight[k] for k in ("blend_sha256", "scene", "camera", "blender_frames_inclusive"))):
        raise ValueError("正式底片来源与已审摄影工程、主相机或完整帧窗不符")
    if (probe(paths["clean"]) != media or [width, height] != preflight["final_size"]
            or fps != preview_fps or round(fps * duration) != round(preview_fps * preview_duration)):
        raise ValueError("正式干净底片与合装须符合已审主工程的正式尺寸和整片时钟")
    if (receipt.get("style_id") != STYLE_ID or receipt.get("source_frame_window") != [0, round(fps * duration)]
            or (width, height) != (receipt.get("width"), receipt.get("height"))
            or receipt.get("rendered_beats") != receipt.get("total_beats")):
        raise ValueError("所交不是同版完整的固定版式字幕成片")
    audio_codec(paths["video"])
    fingerprints = receipt["sha256"]
    if "display_srt" in fingerprints:
        if digest(paths["captions"]) != fingerprints["display_srt"]:
            raise ValueError("所交双语 SRT 与实烧字幕的文字或时窗不符")
    else:
        # Older exporter receipts identify the original captions inputs. Rebuild
        # the same text from those inputs; never attest a sidecar by cue count.
        wanted = {"beats": fingerprints["beats"]}
        if fingerprints.get("observations"):
            wanted["observations"] = fingerprints["observations"]
        found = {}
        for candidate in episode.rglob("*.json"):
            if candidate.is_symlink() or not candidate.is_file():
                continue
            fingerprint = digest(candidate)
            found.update({k: candidate for k, v in wanted.items() if v == fingerprint})
            if len(found) == len(wanted):
                break
        if len(found) != len(wanted):
            raise ValueError("旧烧录回执缺少可还原同版双语 SRT 的原分拍或原声词时点")
        cues = compile_beats(inputs["srt"], inputs["alignment"], found["beats"], found.get("observations"))
        if srt_text(cues).encode("utf-8") != paths["captions"].read_bytes():
            raise ValueError("所交双语 SRT 与原烧录时使用的分拍、译文或实声时窗不符")


def validate_submission(episode, stage, outputs, parents):
    if set(outputs) != set(STAGES[stage].outputs):
        raise ValueError(f"{stage} 应交 {', '.join(STAGES[stage].outputs)}")
    paths = {k: local(episode, p) for k, p in outputs.items()}
    if stage == "brief":
        folder = paths["brief"].parent
        if (folder.parent != episode / "writing" or paths["brief"] != folder / "brief.md"
                or paths["evidence"] != folder / "evidence.md"):
            raise ValueError("请将当集简报与依据保存为 writing/版号/brief.md 和同目录的 evidence.md")
        brief = paths["brief"].read_text("utf-8-sig").strip()
        if not brief.startswith("<!-- story-brief-v2 -->") or not brief.removeprefix("<!-- story-brief-v2 -->").strip():
            raise ValueError("请用当版简报模板填写本集内容")
        if not paths["evidence"].read_text("utf-8-sig").strip():
            raise ValueError("缺本次写稿依据")
    elif stage == "script":
        from align import body
        body(paths["script"])
        frozen_script(episode, paths, parents["brief"])
    elif stage == "voice":
        audio = paths["audio"]
        run_check(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(audio),
                   "-map", "0:a:0", "-f", "null", "-"])
        materials = voice_materials(episode, audio)
        if materials and read_json(audio.with_name("render.json"))["script_sha256"] != digest(local(episode, parents["script"]["script"])):
            raise ValueError("此次合成没有使用已审核的冻结旁白")
    elif stage == "alignment":
        verify_alignment(episode, paths, parents)
    elif stage == "scope":
        if paths["scope"] != episode / "SCOPE.md" or visual_spec_version(episode) < 4:
            raise ValueError("请提交当集现行现场辨认规范的 SCOPE.md")
        check_plan(episode)
        cues = read_json(local(episode, parents["alignment"]["alignment"]))["cues"]
        scope_requirements(paths["scope"], cues)
    elif stage == "direction":
        if paths["shotlist"] != episode / "shotlist.md":
            raise ValueError("请提交当集 shotlist.md")
        validate_current(episode, stage, outputs, parents)
        check_shotlist(episode, require_framing=True)
    elif stage in ("set-art", "character-assets"):
        inventory_paths(episode, stage, paths["inventory"])
    elif stage == "look-dev":
        from check_lookdev import verify_lookdev_inventory
        inventory_paths(episode, stage, paths["inventory"])
        _, sets = check_plan(episode)
        verify_lookdev_inventory(episode, paths["inventory"], expected_sets=[name for name, _ in sets])
    elif stage == "acting":
        from check_acting_motion import verify_takes_motion
        takes_paths(episode, paths["takes"])
        fps, beats, _ = plan_clock(episode)
        read_packages(episode, beats, fps)
        verify_takes_motion(episode, paths["takes"])
    elif stage == "camera":
        verify_camera(episode, paths, parents)
    elif stage == "assembly":
        verify_assembly(episode, paths, parents)


def checked_takes(episode):
    fps, beats, joins = plan_clock(episode)
    _, packages = read_packages(episode, beats, fps)
    check_scene_reviews(episode, packages, beats, joins)
    return packages


def review_evidence_paths(episode, stage, outputs, report):
    if stage == "voice" and not local(episode, outputs["audio"]).with_name("render.json").is_file():
        return [human_recording(episode, outputs, report)]
    if stage == "acting":
        evidence = set()
        for takes in checked_takes(episode).values():
            for take in takes:
                name = take["review_path"]
                evidence.add(name)
                checks = read_json(local(episode, name))["scene_checks"]
                for key in ("space", "look"):
                    if checks[key].get("image"):
                        evidence.add(checks[key]["image"])
        return sorted(evidence)
    if ((stage == "camera" and "caption_preview" in outputs)
            or (stage == "assembly" and "clean" not in outputs)):
        from check_action_review import review_files
        files = review_files(episode / "review/action-checks")
        if not files or not files[-1].with_suffix(".json").is_file():
            raise ValueError("缺最新一轮全片独立复看的逐项观察及封存")
        return [str(p.relative_to(episode)) for review in files
                for p in (review, review.with_suffix(".json")) if p.is_file()]
    return []


def human_recording(episode, outputs, report):
    source = read_json(local(episode, report)).get("human_source", {})
    if not isinstance(source, dict) or not all(
        isinstance(source.get(field), str) and specified(source[field]) for field in ("speaker", "provenance")
    ):
        raise ValueError("真人原声的独审报告须在 human_source 填写 speaker、provenance 及 recording")
    original = local(episode, source.get("recording"))
    if digest(original) != digest(local(episode, outputs["audio"])):
        raise ValueError("真人整轨须与本集实际授权的原始录音相符")
    return str(original.relative_to(episode))


def verify_asset_reviews(episode, outputs, report, *, stage="set-art"):
    entries = read_json(local(episode, outputs["inventory"]))["items"]
    audit = read_json(local(episode, report))
    observations = audit["observations"]
    required_keys = ("source", "preview", "closeup", "atmosphere") if stage == "look-dev" else ("source", "preview")
    for item in entries:
        key = item["id"]
        location = re.compile(r"(?<![A-Za-z0-9])" + re.escape(key) + r"(?![A-Za-z0-9])")
        files = {o["file"] for o in observations if location.search(o["at"])}
        expected = {item[k] for k in required_keys}
        if not expected <= files:
            if stage == "look-dev":
                raise ValueError(f"{key} 缺独立材质审者对工程、建立景、材质特写与氛围图的逐项观察，每份按 SET 名定位")
            raise ValueError(f"{key} 缺独立审者对可编辑源与实际试用画面的观察，每份按资产名定位")
    if stage == "look-dev":
        lookdev_audit = audit.get("lookdev_audit")
        if not isinstance(lookdev_audit, dict):
            raise ValueError("材质独审报告须填写 lookdev_audit（含标杆对照、材质纹理、情绪天气光影与远景氛围四项实测结论）")
        for field, label in (
            ("benchmark_comparison", "视觉标杆同屏对照"),
            ("materials_and_textures", "近景材质纹理与凹凸粗糙度"),
            ("weather_and_lighting", "段落情绪天气云层与主辅光影"),
            ("background_and_atmosphere", "远景层次、雾气粒子氛围与标牌时代风格"),
        ):
            seen = lookdev_audit.get(field)
            if not visible_detail(seen) or re.search(r"待复核|待返工|未通过|待审|看不清|未确认", seen):
                raise ValueError(f"lookdev_audit.{field}（{label}）须填写实际目视所见，有缺口请退回材质作者返工")


def full_speed_observations(audit, key, fields, count):
    review = audit.get(key, {})
    if not isinstance(review, dict) or review.get("viewed_frames") != [0, count]:
        raise ValueError("须记录手机画幅 1× 原速连续看完全片的 [0,总帧数] 帧窗")
    for field in fields:
        seen = review.get(field)
        if (not visible_detail(seen) or re.search(r"待复核|待返工|未通过|待审|看不清|未确认", seen)
                or not any(0 <= int(n) < count for n in re.findall(r"\d+", seen))):
            raise ValueError(f"{key}.{field} 须写已复核的实际帧号和所见，有缺口请退件")


def validate_review(episode, stage, outputs, report):
    if stage == "voice" and not local(episode, outputs["audio"]).with_name("render.json").is_file():
        human_recording(episode, outputs, report)
    elif stage in ("set-art", "look-dev", "character-assets"):
        verify_asset_reviews(episode, outputs, report, stage=stage)
    elif stage == "acting":
        audit = read_json(local(episode, report))
        for takes in checked_takes(episode).values():
            for take in takes:
                record = read_json(local(episode, take["review_path"]))
                if record["reviewer"] == audit["reviewer"]:
                    continue
                if not any(item["file"] == take["preview"] and take["scene"] in item["at"]
                           for item in audit["observations"]):
                    raise ValueError(f"{take['scene']} 逐场表由另一位审者填写，本轮审者须在该段预演留下带 SET 的观察")
        # A review may fill the per-scene reports only after submission. Check
        # the files and reproduce measurements in the submitted Blender scenes.
        run_check([sys.executable, str(TOOLS / "check_camera_handoff.py"), str(episode), "--scene-review"])
    elif stage == "camera":
        from check_action_review import require_independent
        audit = read_json(local(episode, report))
        if "caption_preview" in outputs:
            _, beats, _ = plan_clock(episode)
            full_speed_observations(
                audit, "preview_review",
                ("route", "action_visibility", "motion_and_transitions", "caption_and_labels"),
                beats[-1]["end"],
            )
        director, actor = camera_assignment(episode)
        crew = {director, actor}
        for takes in checked_takes(episode).values():
            for take in takes:
                record = read_json(local(episode, take["review_path"]))
                crew.update(record["asset_authors"])
                crew.update(record["take"]["performance_authors"])
        require_independent(audit["reviewer"], crew)
    elif stage == "assembly" and "clean" in outputs:
        audit = read_json(local(episode, report))
        _, beats, _ = plan_clock(episode)
        full_speed_observations(audit, "final_review", ("picture_match", "exposure", "captions"), beats[-1]["end"])
    if ((stage == "camera" and "caption_preview" in outputs)
            or (stage == "assembly" and "clean" not in outputs)):
        from check_action_review import review_files, snapshot, verify
        files = review_files(episode / "review/action-checks")
        if not files:
            raise ValueError("全片尚无按同版实片逐项记录的独立审核")
        candidate = outputs["preview"] if stage == "camera" else outputs["video"]
        versions, tasks = snapshot(episode, local(episode, candidate))
        verify(files[-1], files, versions, tasks, require_sealed=True)


def camera_assignment(episode):
    log = (episode / "PRODUCTION.md").read_text("utf-8-sig")
    director = production_field(log, "运镜导演")
    actor = production_field(log, "运镜导演 Agent") if re.search(r"^运镜导演 Agent[：:]", log, re.M) else director
    return director, actor


def user_script_confirmation(episode, script_record):
    """Require the creator's explicit script approval in PRODUCTION.md before voice synthesis starts."""
    prod = episode / "PRODUCTION.md"
    if not prod.is_file():
        raise ValueError(
            "配音开工前，须先将已审旁白原稿发创作者确认，并在 PRODUCTION.md 填写「### 旁白原稿创作者确认」"
        )
    log = prod.read_text("utf-8-sig")
    match = re.search(r"(?ms)^###\s*旁白原稿创作者确认\s*\n(.*?)(?=^#{2,3}\s|\Z)", log)
    if not match:
        raise ValueError(
            "配音开工前，须先将已审旁白原稿发创作者确认，并在 PRODUCTION.md 填写「### 旁白原稿创作者确认」"
        )
    body = match.group(1).strip()
    attempt = script_record["attempt"]
    receipt = script_record["receipt"]
    if attempt not in body and receipt not in body:
        raise ValueError(
            f"PRODUCTION.md 的「### 旁白原稿创作者确认」未绑定本版旁白通过轮次（须写明轮次 {attempt} 或回执 {receipt}）"
        )
    if not visible_detail(body) or re.search(r"待复核|待返工|未通过|待审|待填|未确认|待创作者确认", body):
        raise ValueError("「### 旁白原稿创作者确认」须写明创作者已确认定稿的原话或明确依据，不得含待定词")


def director_lookdev_signoff(episode, lookdev_record):
    """Require the Director's visual sign-off on look-dev in PRODUCTION.md before acting starts."""
    prod = episode / "PRODUCTION.md"
    if not prod.is_file():
        raise ValueError(
            "放行镜内实演前，总导演须亲眼打开看本集材质特写与氛围图，并在 PRODUCTION.md 填写「### 材质与氛围定调核阅」"
        )
    log = prod.read_text("utf-8-sig")
    match = re.search(r"(?ms)^###\s*材质与氛围定调核阅\s*\n(.*?)(?=^#{2,3}\s|\Z)", log)
    if not match:
        raise ValueError(
            "放行镜内实演前，总导演须亲眼打开看本集材质特写与氛围图，并在 PRODUCTION.md 填写「### 材质与氛围定调核阅」"
        )
    body = match.group(1).strip()
    attempt = lookdev_record["attempt"]
    receipt = lookdev_record["receipt"]
    if attempt not in body and receipt not in body:
        raise ValueError(
            f"PRODUCTION.md 的「### 材质与氛围定调核阅」未绑定本版材质通过轮次（须写明轮次 {attempt} 或回执 {receipt}）"
        )
    if not visible_detail(body) or re.search(r"待复核|待返工|未通过|待审|待填|未确认|退回返工", body):
        raise ValueError("「### 材质与氛围定调核阅」须写清总导演亲看材质、光影、天气与远景氛围后的明确放行结论")


def user_lookdev_stills_confirmation(episode, lookdev_record):
    """Require review/stills/ curated stills + the creator's confirmation in PRODUCTION.md before acting."""
    stills_dir = episode / "review/stills"
    images = (
        sorted(p for p in stills_dir.iterdir()
               if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and p.stat().st_size > 0)
        if stills_dir.is_dir() else []
    )
    _, sets = check_plan(episode)
    if len(images) < len(sets):
        raise ValueError(
            f"启动镜内实演与运镜前，须先将每场 1–2 张定帧图放入 review/stills/（当前 {len(images)} 张，至少须覆盖全部 {len(sets)} 个场）并发创作者点击审看"
        )
    prod = episode / "PRODUCTION.md"
    if not prod.is_file():
        raise ValueError(
            "启动镜内实演与运镜前，须先将 review/stills/ 定帧文件夹发创作者审看，并在 PRODUCTION.md 填写「### 场景与材质定帧创作者确认」"
        )
    log = prod.read_text("utf-8-sig")
    match = re.search(r"(?ms)^###\s*场景与材质定帧创作者确认\s*\n(.*?)(?=^#{2,3}\s|\Z)", log)
    if not match:
        raise ValueError(
            "启动镜内实演与运镜前，须先将 review/stills/ 定帧文件夹发创作者审看，并在 PRODUCTION.md 填写「### 场景与材质定帧创作者确认」"
        )
    body = match.group(1).strip()
    attempt = lookdev_record["attempt"]
    receipt = lookdev_record["receipt"]
    if attempt not in body and receipt not in body:
        raise ValueError(
            f"PRODUCTION.md 的「### 场景与材质定帧创作者确认」未绑定本版材质通过轮次（须写明轮次 {attempt} 或回执 {receipt}）"
        )
    if not visible_detail(body) or re.search(r"待复核|待返工|未通过|待审|待填|未确认|待创作者确认", body):
        raise ValueError("「### 场景与材质定帧创作者确认」须写明创作者已确认定帧（或明确免停授权）的原话与依据，不得含待定词")


def validate_assignment(episode, stage, worker, approved=None):
    if stage == "voice" and approved and "script" in approved:
        user_script_confirmation(episode, approved["script"])
    if stage == "acting" and approved and "look-dev" in approved:
        director_lookdev_signoff(episode, approved["look-dev"])
        user_lookdev_stills_confirmation(episode, approved["look-dev"])
    if stage == "camera":
        director, actor = camera_assignment(episode)
        try:
            director_id = str(UUID(director))
        except ValueError:
            director_id = director if director.startswith("/") else None
        try:
            actor = str(UUID(actor))
        except ValueError:
            pass
        if actor != worker or (director_id is not None and director_id != actor):
            raise ValueError("摄影执行者与 PRODUCTION 的运镜导演不一致，保留中文署名时须填「运镜导演 Agent」实际标识")


def visual_choices(episode, stage):
    if stage in {"scope", "direction", "acting"}:
        fields = ("展示方式",)
    elif stage in {"set-art", "camera", "assembly"}:
        fields = ("展示方式", "场景材质")
    else:
        return {}
    record = episode / "PRODUCTION.md"
    if not record.is_file():
        return {}
    content = record.read_text("utf-8-sig")
    return {field: value for field in fields
            if (value := production_field(content, field, optional=True))}


def current_inputs(episode, stage, outputs):
    """Freeze only this department's decisions from the growing production log."""
    production = episode / "PRODUCTION.md"
    if stage == "scope":
        content = production.read_text("utf-8-sig")
        context = {key: production_field(content, key) for key in ("视觉规范", "人物画法", "选择依据", "消息出处")}
        return {**context, **visual_choices(episode, stage)}
    if stage == "set-art":
        return visual_choices(episode, stage)
    if stage == "direction":
        return {"cited_lines": {name: sha256(excerpt.encode()).hexdigest()
                                for name, excerpt in direction_sources(episode).items() if excerpt is not None}}
    if stage == "acting":
        return {"takes": [list(row) for row in rows(production, "场内实演交摄影", TAKES)]}
    if stage == "camera":
        # The other columns are numeric/ordered values consumed by Blender's
        # cutout_facing module. Its bpy imports are unavailable in host Python.
        return {"director": list(camera_assignment(episode)),
                "faces": table_rows(production, "纸片人物主视角", "构图点", "在镜帧窗", 5, allow_empty=True)}
    return {}


def validate_current(episode, stage, outputs, parents):
    # Scope & shotlist bytes are frozen upstream; identical aliases may have
    # been cited in the latter (e.g. the episode's root copy of the episode script).
    if stage == "direction":
        plan = local(episode, outputs["shotlist"]).read_text("utf-8-sig")
        for label, owner, key in (("冻结旁白", "script", "script"), ("实际整轨", "voice", "audio"),
                                  ("完整 SRT", "alignment", "srt"), ("对齐记录", "alignment", "alignment")):
            cited = local(episode, production_field(plan, label))
            original = local(episode, parents[owner][key])
            if cited != original and digest(cited) != digest(original):
                raise ValueError(f"分镜的{label}与上游已审版本不同")
