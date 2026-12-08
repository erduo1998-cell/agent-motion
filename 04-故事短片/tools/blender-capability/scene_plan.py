"""开拍前核对本集画法记录和独立布景表。"""
import argparse
from pathlib import Path
import re

VISUAL_SPEC = "场景辨识与动机运镜 v1"
LANDING_SPEC = "落幅构图与贴物标注 v2"
PERFORMANCE_SPEC = "逐场独立复核与落幅演出 v3"
RECOGNITION_SPEC = "现场关系与辨认 v4"
LOOK = ["SET", "首读地标与空间用途", "关键设备与辨识结构", "主光来处、明暗与受光面"]
ROLES = ["角色", "出现 SET", "角色身份", "可见轮廓标志"]
RECOGNITION = ["辨认号", "SET", "SRT 编号", "观众要辨清什么", "可能误认成什么", "画面辨据与参考"]


def visual_spec_version(episode):
    """Recognize the declared production version and the actual shotlist in use."""
    production = (episode / "PRODUCTION.md").read_text(encoding="utf-8-sig")
    version = 0
    if re.search(r"^视觉规范[：:]", production, re.M):
        spec = production_field(production, "视觉规范")
        specs = [VISUAL_SPEC, LANDING_SPEC, PERFORMANCE_SPEC, RECOGNITION_SPEC]
        if spec not in specs:
            raise ValueError(f"请核对本集视觉规范版本，当前支持 {'、'.join(specs)}")
        version = specs.index(spec) + 1
    plan = episode / "shotlist.md"
    content = plan.read_text(encoding="utf-8-sig") if plan.exists() else ""
    scope_path = episode / "SCOPE.md"
    scope = scope_path.read_text(encoding="utf-8-sig") if scope_path.exists() else ""
    if version == 4 or re.search(r"^## 现场辨认\s*$", scope, re.M):
        return 4
    if version == 3 or re.search(r"^## 落幅内的演出\s*$", content, re.M):
        return 3
    if version == 2 or "| 落幅主读点与机位 |" in content:
        return 2
    return int(bool(version or "| 为什么移看或留看 |" in content or "## 布景辨识与光影" in scope))


def specified(value):
    return value.strip().casefold() not in {
        "", "-", "—", "无", "不适用", "待填", "待定", "待补", "略", "同上", "tbd", "n/a"
    }


def table_rows(path, section, first_column, last_column, width, *, headers=None, allow_empty=False):
    rows = []
    in_section = False
    header_seen = False
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if line.startswith("#"):
            if in_section and re.match(r"^#{1,2}\s", line):
                break
            in_section = in_section or line == f"## {section}"
            continue
        if not in_section or not line.startswith("|"):
            continue
        cells = [s.strip().strip("`").replace(r"\|", "|")
                 for s in re.split(r"(?<!\\)\|", line[1:].removesuffix("|"))]
        if not header_seen:
            if (len(cells) != width or cells[0] != first_column or cells[-1] != last_column
                    or headers is not None and cells != headers):
                raise ValueError(f"{path}:{number} 请沿用场景规划模板的「{section}」表头")
            header_seen = True
            continue
        if not any(cells) or all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        if len(cells) != width:
            raise ValueError(f"{path}:{number} 「{section}」表格行须有 {width} 列")
        rows.append(cells)
    if not rows and not allow_empty:
        raise ValueError(f"{path} 的「{section}」中没有已填写的内容")
    return rows


def scope_sets(path):
    table = table_rows(path, "独立布景", "SET", "Blender 集合", 5)
    if any(not all(row) for row in table):
        raise ValueError("每套布景须填写 SET、事件、地点、表演区和集合")
    rows = [(row[0], row[-1]) for row in table]
    identifiers, collections = zip(*rows)
    if len(set(identifiers)) != len(rows) or len(set(collections)) != len(rows):
        raise ValueError(f"{path} 有重复的 SET 编号或 Blender 集合")
    return rows


def production_field(record, label, *, filename="PRODUCTION.md", optional=False):
    matches = re.findall(rf"^{label}[：:][ \t]*(.*)$", record, flags=re.MULTILINE)
    if optional and not matches:
        return ""
    if len(matches) != 1 or (not optional and not matches[0].strip()):
        raise ValueError(f"{filename} 须有一项已填写的「{label}」")
    return matches[0].strip()


def check_look(scope, known, style, changes):
    look = {}
    for scene, landmark, equipment, light in table_rows(scope, "布景辨识与光影", LOOK[0], LOOK[-1], 4, headers=LOOK):
        if scene not in known or scene in look or not all(map(specified, (landmark, equipment, light))):
            raise ValueError(f"{scene} 须逐场写独有的首读地标、关键设备结构（无则写「无关键设备」）与实际受光")
        if equipment != "无关键设备":
            for item in re.split(r"[；;]", equipment):
                parts = re.split(r"[：:]", item, maxsplit=1)
                if len(parts) != 2 or not all(map(specified, parts)) or parts[0].strip() == parts[1].strip():
                    raise ValueError(f"{scene} 须写「设备名：可辨部件或工作关系」，请核对 {item!r}")
        look[scene] = landmark
    if look.keys() != known:
        raise ValueError("缺布景辨识与光影：" + "、".join(sorted(known - look.keys())))
    for old, new in changes:
        if look[old] == look[new]:
            raise ValueError(f"{old} → {new} 首读地标相同，须指出观众如何认出新地点或观察尺度")
    if style != "stickman":
        return
    names, markers = set(), {}
    for name, scenes, role, marker in table_rows(scope, "火柴人身份", ROLES[0], ROLES[-1], 4, headers=ROLES):
        places = set(re.split(r"\s*[,，、]\s*", scenes))
        if name in names or not all(map(specified, (name, role, marker))) or not places <= known:
            raise ValueError(f"火柴人 {name!r} 须有唯一署名、在场 SET、具体身份与可见轮廓标志")
        if marker in markers and markers[marker] != role:
            raise ValueError(f"{name} 与另一身份用了相同轮廓标志，请区分在画面里看见的帽、衣或携带物")
        names.add(name)
        markers[marker] = role


def recognition_plan(scope, known):
    items = {}
    for key, scene, cue, question, alternative, evidence in table_rows(
            scope, "现场辨认", RECOGNITION[0], RECOGNITION[-1], len(RECOGNITION), headers=RECOGNITION):
        if not specified(key) or key in items or scene not in known or not cue.isdecimal() or int(cue) < 1:
            raise ValueError(f"现场辨认 {key!r} 须有唯一辨认号、在册 SET 和一条 SRT 编号")
        descriptions = (question, alternative, evidence)
        if not all(map(specified, descriptions)) or len(set(descriptions)) != len(descriptions):
            raise ValueError(f"{key} 须给观众要辨清的关系、可能的误认、能区分两者的画面辨据与参考")
        items[key] = dict(scene=scene, cue=int(cue), question=question)
    missing = known - {item["scene"] for item in items.values()}
    if missing:
        raise ValueError("以下布景缺现场辨认：" + "、".join(sorted(missing)))
    return items


def check_plan(episode):
    production = (episode / "PRODUCTION.md").read_text(encoding="utf-8-sig")
    style = production_field(production, "人物画法")
    if style not in {"stickman", "cutout", "纯物件"}:
        raise ValueError("缺本集画法选择。向创作者询问火柴人或拼贴；全片纯物件须有当集明确指示。")
    production_field(production, "选择依据")
    production_field(production, "消息出处")
    scope = episode / "SCOPE.md"
    sets = scope_sets(scope)
    known = {name for name, _ in sets}
    events = table_rows(scope, "事件怎样经过这些场", "SRT 编号及原句", "换场机关与落地后的第一件事", 4)
    seen = set()
    previous = None
    changes = []
    for cue, route, change, handoff in events:
        places = [name.strip() for name in re.split(r"→|->", route)]
        if not cue or not change or len(places) > 2 or not known.issuperset(places):
            raise ValueError(f"事件「{cue}」须填写原句、可见变化和布景表中的 SET 编号")
        if previous is not None and places[0] != previous:
            raise ValueError(f"事件「{cue}」须说明怎样从 {previous} 到 {places[0]}")
        if places[0] != places[-1] and not handoff:
            raise ValueError(f"跨场「{route}」缺少换场机关和新场首动作")
        if places[0] != places[-1]:
            changes.append((places[0], places[-1]))
        previous = places[-1]
        seen.update(places)
    if known != seen:
        raise ValueError("以下布景还未对应到事件：" + "、".join(sorted(known - seen)))
    visual = visual_spec_version(episode)
    if visual:
        check_look(scope, known, style, changes)
    if visual >= 4:
        recognition_plan(scope, known)
    return style, sets


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path, help="本集目录")
    args = parser.parse_args()
    try:
        style, sets = check_plan(args.episode)
    except (OSError, ValueError) as error:
        parser.exit(1, f"开拍前检查未通过：{error}\n")
    print(f"已记录人物画法 {style}，已规划 {len(sets)} 套独立布景。")
    for name, collection in sets:
        print(f"  {name} → {collection}")
