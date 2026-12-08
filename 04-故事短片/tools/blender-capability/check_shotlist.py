"""派工前核对现有 shotlist 的实声时钟、逐拍安排和相邻接点。只读。"""
import argparse
from itertools import groupby
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
from scene_plan import check_plan, production_field, recognition_plan, specified, table_rows, visual_spec_version

from narration_clock import check_narration

BEATS = ["拍号", "SET", "SRT", "原句锚点", "全局帧", "作者", "起始状态", "作用与变化", "可见结果", "取景"]
JOINS = ["前拍", "后拍", "接点负责人", "两端帧窗", "前拍收尾", "交接过程", "后拍接手"]
REQUIREMENTS = ["SRT", "原句片段", "要求号", "画面必须交代什么"]
ACTIONS = ["要求号", "拍号", "动作帧窗", "起始状态", "观众看见的过程", "可见结果"]
FRAMING = ["构图点", "拍号", "对应要求", "目标锚点", "事件帧", "清晰帧窗", "景别、画面位置与需看清的关系"]
PERFORMANCE = ["构图点", "落幅用途", "场内控制或前序构图点", "核心材料及出处", "主读表面"]


def rows(path, section, columns, *, optional=False):
    return table_rows(path, section, columns[0], columns[-1], len(columns),
                      headers=columns, allow_empty=optional)


def frames(value):
    match = re.fullmatch(r"\[\s*(\d+)\s*[,，]\s*(\d+)\s*\)", value)
    if not match or int(match[1]) >= int(match[2]):
        raise ValueError(f"帧窗须用全片零起帧 [起,止)，收到 {value!r}")
    return int(match[1]), int(match[2])


def cue_span(value):
    match = re.fullmatch(r"([1-9]\d*)(?:\s*[-–—]\s*([1-9]\d*))?", value)
    if not match:
        raise ValueError(f"SRT 编号应如 4 或 4–6，收到 {value!r}")
    return int(match[1]), int(match[2] or match[1])


# A full task path is namespaced by its host. Display names cannot contain slashes.
TASK_PATH = re.compile(r"/[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)+")


def owner(value):
    name = " ".join(value.split())
    if name in {"/root", "/agy"} or TASK_PATH.fullmatch(name):
        return name
    placeholders = {"导演", "动画作者", "接点负责人", "动画甲", "动画乙", "待定", "待填", "待派", "待派工", "tbd"}
    # A display name can contain spaces (or a middle dot); slashes belong to
    # canonical agent paths only, never to a pair of display names.
    if (name.casefold() in placeholders or not re.fullmatch(r"@?\w[\w .@'’·-]*", name)
            or re.search(r"\s(?:and|or|和|与|及)\s", name, flags=re.IGNORECASE)):
        raise ValueError(f"每个岗位或接点须填一位已指定作者的姓名或实际 Agent 标识，收到 {value!r}")
    return name


def source_text(text):
    # The analyst may omit phrase-boundary punctuation when splitting a cue.
    # Keep numbers, units and decimal points inside source phrases intact.
    return re.sub(r"[\s，。！？、；：]+|(?<!\d)[.,!?;:]|[.,!?;:](?!\d)", "", text)


def scope_requirements(scope, cues):
    """Check the scope's ordered source clauses before the storyboard is commissioned."""
    source = {cue["id"]: cue for cue in cues}
    quotes = {number: [] for number in source}
    requirements = {}
    for number, quote, key, expectation in rows(scope, "逐句可见要求", REQUIREMENTS):
        if not number.isascii() or not number.isdecimal() or int(number) not in source:
            raise ValueError(f"SCOPE 的逐句可见要求引用了不存在的字幕 {number!r}")
        number = int(number)
        if not source_text(quote) or not expectation:
            raise ValueError(f"SRT {number} 须填原句片段及观众要看清的内容")
        quotes[number].append(source_text(quote))
        if key == "沿用":
            continue
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", key) or key in requirements:
            raise ValueError(f"SRT {number} 要求号须以字母起首且全篇唯一，静态或承接可填「沿用」，收到 {key!r}")
        requirements[key] = dict(id=key, cue=number, quote=quote, expectation=expectation)
    for number, cue in source.items():
        if "".join(quotes[number]) != source_text(cue["text"]):
            raise ValueError(f"SRT {number} 逐句可见要求有缺词、错序或重复；核原句「{cue['text']}」")
    return source, requirements


def bind_actions(scope, shotlist, cues, beats, fps):
    """Bind independently inventoried source clauses to shootable action windows."""
    source, requirements = scope_requirements(scope, cues)

    planned = {key: [] for key in requirements}
    beat_index = {beat["group"]: index for index, beat in enumerate(beats)}
    for beat in beats:
        beat["actions"] = []
    for key, label, window, before, process, result in rows(shotlist, "关键动作落拍", ACTIONS, optional=True):
        if key not in requirements or label not in beat_index:
            raise ValueError(f"动作 {key!r} / 拍号 {label!r} 须来自 SCOPE 要求和实际逐拍分镜")
        if not all((before, process, result)) or process in (before, result):
            raise ValueError(f"{key} {label} 缺少从前态到结果之间能看见的过程")
        idx = beat_index[label]
        beat = beats[idx]
        start, end = frames(window)
        if not beat["start"] <= start < end <= beat["end"]:
            raise ValueError(f"{key} 的动作帧窗 {window} 超出 {label}")
        if planned[key] and idx != planned[key][-1][0] + 1:
            raise ValueError(f"{key} 每拍只填一次；跨拍沿连续拍号分别填各自的过程和帧窗")
        action = dict(**requirements[key], start=start, end=end, before=before, process=process, result=result)
        planned[key].append((idx, action))
        beat["actions"].append(action)
    for key, requirement in requirements.items():
        number = requirement["cue"]
        if not planned[key]:
            raise ValueError(f"分镜漏排 {key} · SRT {number}「{requirement['quote']}」；回分镜安排过程和责任拍")
        cue = source[number]
        if not any(action["start"] * 1000 < cue["end_ms"] * fps and
                   action["end"] * 1000 > cue["start_ms"] * fps for _, action in planned[key]):
            raise ValueError(f"{key} 的实际动作帧窗没有与 SRT {number} 的口播相交")


def bind_framing(path, beats, *, visual=False):
    by_id = {beat["group"]: beat for beat in beats}
    expected = {(beat["group"], action["id"]): action for beat in beats for action in beat["actions"]}
    covered = set()
    point_ids = set()
    for beat in beats:
        beat["framing"] = []
    columns = list(FRAMING)
    if visual >= 2:
        columns.extend(["落幅主读点与机位", "贴物标注"])
    if visual:
        columns.append("为什么移看或留看")
    for point, label, references, target, instant, window, view, *details in rows(path, "构图点", columns):
        if not all((point, target, view)) or point in point_ids or label not in by_id:
            raise ValueError(f"构图点 {point!r} 须唯一并交代所在拍、目标锚点、景别和画内关系")
        if visual and (not specified(details[-1]) or details[-1] in {"推近", "横移", "稳住", "保持运动", "为了运动", view}):
            raise ValueError(f"{point} 缺观看动机：移动带出什么关系，或稳住时要让观众读清什么")
        if not instant.isascii() or not instant.isdecimal():
            raise ValueError(f"{point} 的事件帧应为全片零起帧号")
        frame = int(instant)
        start, end = frames(window)
        beat = by_id[label]
        if not beat["start"] <= start <= frame < end <= beat["end"]:
            raise ValueError(f"{point} 的清晰帧窗应在 {label} 内并包含事件帧")
        if references != "建立/承接":
            for ref in re.split(r"\s*[,，、]\s*", references):
                action = expected.get((label, ref))
                if not action or not action["start"] <= frame < action["end"]:
                    raise ValueError(f"{point} 在 {label} 的事件帧没有对上动作 {ref!r}")
                covered.add((label, ref))
        framing = dict(point=point, target=target, frame=frame, start=start, end=end,
                       references=references, view=view)
        if visual:
            framing["motivation"] = details[-1]
        if visual >= 2:
            landing, labels, _ = details
            parts = re.split(r"[／/]", landing, maxsplit=1)
            if len(parts) != 2 or not all(map(specified, parts)):
                raise ValueError(f"{point} 落幅须写主读点的画内位置／机位和留白依据")
            if labels != "无需标注":
                for entry in re.split(r"[；;→]", labels):
                    pair = entry.split("@")
                    if len(pair) != 2 or not all(map(specified, pair)):
                        raise ValueError(f"{point} 贴物标注须写短名@对应实体，分合后继续写结果与锚点；无需标注时明示")
            framing["labels"] = labels != "无需标注"
            framing.update(landing=landing, label_text=labels)
        beat["framing"].append(framing)
        point_ids.add(point)
    for beat in beats:
        if not beat["framing"]:
            raise ValueError(f"{beat['group']} 没有交代要拍哪里，缺少构图点")
    missing = expected.keys() - covered
    if missing:
        raise ValueError("以下动作缺构图点与清晰帧窗：" + "、".join(f"{b}/{a}" for b, a in sorted(missing)))


def material_source(episode, value, *, local_refs=None):
    material, separator, source = (s.strip() for s in value.partition(" @ "))
    if not separator or not specified(material) or not specified(source):
        raise ValueError("核心材料须写「材料名称 @ 来源链接或本集文件定位」")
    url = urlsplit(source)
    if url.scheme in {"https", "http"} and url.hostname:
        return material
    filename, _, where = source.partition("#")
    path = (episode / filename).resolve()
    if Path(filename).is_absolute() or not path.is_relative_to(episode.resolve()) or not path.is_file():
        raise ValueError(f"材料「{material}」的本集来源不存在：{source}")
    if not where and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".pdf"}:
        if local_refs is not None:
            local_refs[source] = None
        return material
    line = re.fullmatch(r"L([1-9]\d*)(?:-L?([1-9]\d*))?", where)
    if line:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        first, last = int(line[1]), int(line[2] or line[1])
        if first <= last <= len(lines) and any(s.strip() for s in lines[first-1:last]):
            if local_refs is not None:
                local_refs[source] = "\n".join(lines[first-1:last])
            return material
    raise ValueError(f"材料「{material}」须定位到来源条目的实际行，例如 REFERENCE.md#L12")


def bind_performance(path, beats, cues, fps):
    points = {p["point"]: (p, b) for b in beats for p in b["framing"]}
    for key, mode, control, evidence, surface in rows(path, "落幅内的演出", PERFORMANCE):
        if key not in points or "mode" in points[key][0]:
            raise ValueError(f"落幅演出的构图点 {key!r} 不存在或重复")
        point, beat = points[key]
        establishing = point["references"] == "建立/承接"
        if mode not in {"实演", "材料演示", "结果留读", "建立承接"}:
            raise ValueError(f"{key} 须决定落幅内演什么或留看什么")
        if surface not in {"纸片人脸", "立体人物", "物件空间", "有意背影"}:
            raise ValueError(f"{key} 须指明主读表面")
        material = "" if evidence == "—" else material_source(path.parent, evidence)
        if material and mode not in {"材料演示", "结果留读"}:
            raise ValueError(f"{key} 旁白所指的核心材料须安排材料演示，演完可留读结果")
        if mode in {"实演", "材料演示"}:
            if establishing or not specified(control):
                raise ValueError(f"{key} 实演须对应 SCOPE 动作要求和实际的场内控制实体")
            refs = re.split(r"\s*[,，、]\s*", point["references"])
            actions = [a for a in beat["actions"] if a["id"] in refs]
            if any(not all(map(specified, (a["before"], a["process"], a["result"])))
                   or len({a["before"], a["process"], a["result"]}) != 3 for a in actions):
                raise ValueError(f"{key} 实演要写能观察的前态、场内变化和独立结果")
            if point["end"] - point["start"] < 2:
                raise ValueError(f"{key} 实演窗口至少要能呈现变化前后")
            if mode == "材料演示":
                if not material:
                    raise ValueError(f"{key} 的材料演示缺核心材料及出处")
                if not any(point["start"] * 1000 < cues[a["cue"]-1]["end_ms"] * fps and
                           point["end"] * 1000 > cues[a["cue"]-1]["start_ms"] * fps for a in actions):
                    raise ValueError(f"{key} 核心材料的展示窗与所讲 SRT 不相交")
        elif mode == "建立承接" and (not establishing or control != "—"):
            raise ValueError(f"{key} 建立承接须对应分镜中的建立/承接；有独立动作须安排实演")
        point.update(mode=mode, control=control, material=material, evidence=evidence, surface=surface)
    for key, (point, _) in points.items():
        if "mode" not in point:
            raise ValueError(f"{key} 缺落幅内的演出安排")
        if point["mode"] == "结果留读":
            previous = points.get(point["control"])
            if not previous or previous[0].get("mode") not in {"实演", "材料演示"} or previous[0]["end"] > point["start"]:
                raise ValueError(f"{key} 结果留读须引用此前已演完的构图点")
            shown = previous[0]
            if point["material"] and point["material"] != shown["material"]:
                raise ValueError(f"{key} 新材料须先演示，再留读")
            if point["references"] != "建立/承接" and not set(re.split(r"\s*[,，、]\s*", point["references"])) <= set(re.split(r"\s*[,，、]\s*", shown["references"])):
                raise ValueError(f"{key} 结果留读引用了前点尚未演出的要求")


def bind_recognition(items, beats, cues, fps):
    """An establishing view can precede the spoken claim, but belongs to this visit."""
    windows = {cue["id"]: (cue["start_ms"] * fps // 1000, (cue["end_ms"] * fps + 999) // 1000)
               for cue in cues}
    matched = set()
    for scene, run in groupby(beats, key=lambda b: b["scene"]):
        visit = list(run)
        start, stop = visit[0]["start"], visit[-1]["end"]
        assigned = False
        for key, item in items.items():
            if item["scene"] != scene or item["cue"] not in windows:
                continue
            cue_start, cue_end = windows[item["cue"]]
            lo, hi = max(cue_start, start), min(cue_end, stop)
            if lo >= hi:
                continue
            eligible = [b for b in visit if b["start"] < hi]
            eligible[-1].setdefault("recognition", []).append(dict(
                id=key, question=item["question"], cue=item["cue"], start=start, result_start=lo,
                end=hi, groups=[b["group"] for b in eligible]))
            matched.add(key)
            assigned = True
        if not assigned:
            raise ValueError(f"{scene} 本次入场 [{start},{stop}) 缺现场辨认，请锚到本次实际口播")
    unmatched = items.keys() - matched
    if unmatched:
        raise ValueError("现场辨认的 SET 与指定 SRT 实声时窗未相交：" + "、".join(sorted(unmatched)))


def check(episode, *, require_framing=False):
    _, sets = check_plan(episode)
    visual = visual_spec_version(episode)
    scope = episode / "SCOPE.md"
    events = table_rows(scope, "事件怎样经过这些场", "SRT 编号及原句", "换场机关与落地后的第一件事", 4)
    scope_route = [place.strip() for _, route, _, _ in events for place in re.split(r"→|->", route)]
    path = episode / "shotlist.md"
    record = path.read_text(encoding="utf-8-sig")

    def field(key):
        return production_field(record, key, filename=path.name)

    lead = owner(field("总工程与主相机负责人"))
    fps = int(field("帧率"))
    if fps <= 0:
        raise ValueError("帧率必须为正整数")
    narration = {key: field(label) for key, label in (
        ("script", "冻结旁白"), ("audio", "实际整轨"), ("srt", "完整 SRT"), ("alignment", "对齐记录"))}

    beats = []
    groups = []
    quotes = []
    scene_ids = dict(sets)
    seen = set()
    cursor = 0
    for beat, scene, span, quote, window, author, before, change, after, view in rows(path, "逐拍分镜", BEATS):
        if not beat or beat in seen or scene not in scene_ids:
            raise ValueError(f"拍号 {beat!r} 须唯一并属于 SCOPE 中的 SET，收到 {scene!r}")
        seen.add(beat)
        lo, hi = cue_span(span)
        start, end = frames(window)
        if start != cursor:
            raise ValueError(f"{beat} 的起帧应为 {cursor}，收到 {start}")
        if not all((quote, before, change, after, view)) or before == change == after:
            raise ValueError(f"{beat} 缺少原句、可区分的前态/变化/结果或取景")
        beats.append(dict(group=beat, start=start, end=end, scene=scene, author=owner(author),
                          srt_range=[lo, hi], quote=quote, before=before, change=change, result=after,
                          view=view))
        groups.append(dict(id=beat, srt_range=[lo, hi]))
        quotes.append(quote)
        cursor = end
    if [k for k, _ in groupby(scope_route)] != [k for k, _ in groupby(b["scene"] for b in beats)]:
        raise ValueError("逐拍分镜经过的 SET 及回访次序与 SCOPE 未对上")
    # The same verifier used by the storyboard checks source hashes, decoded
    # duration, cue text/times, and ordered full SRT coverage against frame spans.
    check_narration(dict(narration=narration, fps=fps, frames=cursor, groups=groups, shots=beats), episode)
    cues = json.loads((episode / narration["alignment"]).read_text(encoding="utf-8"))["cues"]
    for beat, group, quote in zip(beats, groups, quotes):
        lo, hi = group["srt_range"]
        beat["cues"] = [{key: cue[key] for key in ("id", "start_ms", "end_ms", "text")}
                        for cue in cues[lo-1:hi]]
        words = "".join(c["text"] for c in beat["cues"])
        if "".join(quote.split()) not in "".join(words.split()):
            raise ValueError(f"{group['id']} 的口播锚点须来自所引 SRT 原句")
    bind_actions(scope, path, cues, beats, fps)
    if require_framing or visual:
        bind_framing(path, beats, visual=visual)
    if visual >= 3:
        bind_performance(path, beats, cues, fps)
    if visual >= 4:
        bind_recognition(recognition_plan(scope, set(scene_ids)), beats, cues, fps)

    adjacent = {(a["group"], b["group"]): (a, b) for a, b in zip(beats, beats[1:])}
    required = {key for key, (a, b) in adjacent.items()
                if a["scene"] != b["scene"] or a["author"] != b["author"]}
    joins = {}
    columns = [*JOINS, "另一种走法", "为什么选当前走法"] if visual else JOINS
    for old, new, author, window, before, mechanism, after, *choice in rows(path, "相邻接点", columns, optional=True):
        key = (old, new)
        if key not in adjacent or key in joins:
            raise ValueError(f"接点 {old} → {new} 须对应唯一的一对相邻拍")
        if visual and adjacent[key][0]["scene"] != adjacent[key][1]["scene"]:
            alternative, reason = choice
            if (not all(map(specified, choice)) or source_text(alternative) == source_text(mechanism)
                    or reason in (mechanism, alternative)):
                raise ValueError(f"跨场 {old} → {new} 须比较另一种实际走法，并给出选用当前接景的理由")
        seam = adjacent[key][1]["start"]
        start, end = frames(window)
        if not 0 <= start < seam < end <= cursor or not all((before, mechanism, after)):
            raise ValueError(f"接点 {old} → {new} 须覆盖交界帧 {seam} 的两侧动作及交接过程")
        joins[key] = (owner(author), window)
    missing = required - joins.keys()
    if missing:
        raise ValueError("跨场或换作者缺少两端共同负责人及交接行：" + "、".join(f"{a} → {b}" for a, b in sorted(missing)))
    return lead, beats, joins


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path, help="新集目录，含 SCOPE.md、shotlist.md、PRODUCTION.md")
    parser.add_argument("--framing", action="store_true", help="新集派工时核对每拍目标、构图和关键动作的清晰帧窗")
    args = parser.parse_args()
    try:
        director, beats, joins = check(args.episode, require_framing=args.framing)
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.exit(1, f"派工检查未通过：{error}\n")
    actions = {action["id"] for beat in beats for action in beat["actions"]}
    print(f"逐拍计划与实际旁白时钟对应，{len(actions)} 项独立可见要求已落拍。正式总工程和主相机由 {director} 统一写入。")
    if args.framing:
        print(f"{sum(len(b['framing']) for b in beats)} 个构图点已对到拍号与全局帧。")
    for (author, scene), run in groupby(beats, lambda beat: (beat["author"], beat["scene"])):
        segment = list(run)
        print(f"{author} · {scene} · {segment[0]['group']} 至 {segment[-1]['group']} "
              f"[{segment[0]['start']},{segment[-1]['end']})")
    for (old, new), (author, window) in joins.items():
        print(f"{old} → {new} · {author} 负责两端及中间交接 · {window}")
