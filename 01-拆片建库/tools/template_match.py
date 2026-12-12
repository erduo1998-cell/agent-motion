"""Validate pairing records and choose a visual route without executing a project."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import unicodedata

VOCAB = json.loads((Path(__file__).resolve().parents[1] / "match-tasks.json").read_text(encoding="utf-8"))
TIMECODE = r"(\d{2,}):(\d\d):(\d\d)[,.](\d{3})"
TIMING = re.compile(TIMECODE + r"\s+-->\s+" + TIMECODE + r"(?:\s+.*)?")
TOKEN = re.compile(r"[a-z][a-z0-9_-]*\Z")
REASONS = {
    "task_mismatch": "表达任务不同",
    "relation_mismatch": "信息关系不同",
    "object_count_mismatch": "对象数量不合",
    "value_count_mismatch": "数值数量不合",
    "unit_mismatch": "单位要求不合",
    "aspect_mismatch": "画幅不合",
    "duration_mismatch": "时长超出范围",
    "tone_mismatch": "语气不合",
    "capability_mismatch": "缺少本句需要的画面能力",
    "fixed_content_mismatch": "本句与模板的固定内容不合",
    "missing_slot_value": "本句缺少必要的槽位内容",
    "text_too_long": "实际画面文案超过槽位限制",
    "runtime_unavailable": "当前未启用模板的运行环境",
    "missing_match": "旧版缺少话画搭配分析",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def mapping(value, label):
    require(isinstance(value, dict), f"{label} must be an object")
    return value


def string(value, label):
    require(isinstance(value, str) and bool(value.strip()), f"{label} must be nonempty text")
    return value


def integer(value, label, minimum=0):
    require(type(value) is int and value >= minimum, f"{label} must be an integer >= {minimum}")
    return value


def choice(value, allowed, label):
    require(isinstance(value, str) and value in allowed, f"{label} must be one of {', '.join(allowed)}")
    return value


def choices(values, allowed, label, allow_empty=False):
    require(isinstance(values, list) and (allow_empty or values), f"{label} must be a list of choices")
    for value in values:
        choice(value, allowed, label)
    require(len(values) == len(set(values)), f"{label} contains duplicate values")
    return values


def range_check(value, label, minimum=0):
    require(isinstance(value, list) and len(value) == 2, f"{label} needs [min, max]")
    lo, hi = (integer(endpoint, label, minimum) for endpoint in value)
    require(lo <= hi, f"{label} minimum exceeds maximum")
    return value


def aspect(value):
    value = string(value, "aspect")
    require(re.fullmatch(r"[1-9]\d{0,4}:[1-9]\d{0,4}", value), "aspect must be WIDTH:HEIGHT")
    ratio = Fraction(*map(int, value.split(":")))
    return f"{ratio.numerator}:{ratio.denominator}"


def text_length(value):
    return len(unicodedata.normalize("NFC", value))


def values_check(values):
    require(isinstance(values, list), "values must be a list")
    for value in values:
        value = mapping(value, "value")
        string(value.get("text"), "value.text")
        require(isinstance(value.get("unit"), str), "value.unit must be a string (empty for no unit)")
    return values


def validate_record(record, slots):
    record = mapping(record, "match")
    require(type(record.get("schema_version")) is int and record["schema_version"] == 1, "unsupported match.schema_version")
    evidence = mapping(record.get("evidence"), "match.evidence")
    choice(evidence.get("kind"), ("authored_demo", "author_final", "reference"), "evidence.kind")
    visibility = choice(evidence.get("visibility"), ("public", "private"), "evidence.visibility")
    require(visibility == "private" or evidence["kind"] != "reference", "reference evidence belongs in a private library")
    for name in ("reference", "source_version", "spoken_text"):
        string(evidence.get(name), f"evidence.{name}")
    lo = integer(evidence.get("start_ms"), "evidence.start_ms")
    hi = integer(evidence.get("end_ms"), "evidence.end_ms", 1)
    require(lo < hi, "evidence end must follow its start")
    ids = evidence.get("cue_ids")
    require(isinstance(ids, list) and all(type(i) is int and i > 0 for i in ids), "cue_ids must be a list of positive integers")
    require(len(ids) == len(set(ids)), "evidence.cue_ids contains duplicates")
    structure = mapping(evidence.get("observed_structure"), "observed_structure")
    integer(structure.get("object_count"), "object_count")
    choice(structure.get("relation"), VOCAB["relations"], "observed_structure.relation")
    values_check(structure.get("values"))
    profiles = record.get("profiles")
    require(isinstance(profiles, list) and profiles, "match.profiles needs at least one pairing")
    seen = set()
    for profile in profiles:
        profile = mapping(profile, "profile")
        name = string(profile.get("id"), "profile.id")
        require(TOKEN.fullmatch(name) and name not in seen, "profile IDs must be unique lowercase tokens")
        seen.add(name)
        choice(profile.get("task"), VOCAB["tasks"], "profile.task")
        choice(profile.get("runtime", "portable"), VOCAB["runtimes"], "profile.runtime")
        for field in ("method", "why"):
            string(profile.get(field), field)
        avoid = profile.get("avoid_when")
        require(isinstance(avoid, list) and avoid, "avoid_when needs at least one limit")
        for limit in avoid:
            string(limit, "avoid_when")
        events = profile.get("events")
        require(isinstance(events, list) and events, "events needs at least one speech/visual pair")
        for event in events:
            event = mapping(event, "event")
            phrase = string(event.get("cue_phrase"), "cue_phrase")
            require(phrase in evidence["spoken_text"], "cue_phrase must appear verbatim in spoken_text")
            string(event.get("event"), "event")
            precision = choice(event.get("evidence_precision"), ("cue_window", "audio", "word_alignment"), "evidence_precision")
            if precision == "cue_window":
                require("offset_ms" not in event, "cue_window does not support an exact word offset")
            else:
                offset = integer(event.get("offset_ms"), "event.offset_ms")
                require(offset < hi - lo, "event offset falls outside the evidence window")
        conditions = mapping(profile.get("conditions"), "conditions")
        for field in ("objects", "value_count"):
            range_check(conditions.get(field), field)
        start, end = range_check(conditions.get("duration_ms"), "duration_ms", 1)
        preferred = integer(conditions.get("preferred_duration_ms"), "preferred_duration_ms", 1)
        require(start <= preferred <= end, "preferred duration must be in range")
        choice(conditions.get("relation"), VOCAB["relations"], "conditions.relation")
        choice(conditions.get("unit"), ("none", "required", "either"), "conditions.unit")
        choices(conditions.get("tones"), VOCAB["tones"], "conditions.tones")
        aspects = conditions.get("aspects")
        require(isinstance(aspects, list) and aspects, "conditions.aspects needs at least one ratio")
        require(all(aspect(value) == value for value in aspects) and len(aspects) == len(set(aspects)),
                "conditions.aspects must be distinct reduced ratios")
        choices(profile.get("capabilities"), VOCAB["capabilities"], "capabilities", allow_empty=True)
        bindings = mapping(profile.get("slot_mapping"), "slot_mapping")
        require(bindings and set(bindings) <= set(slots) and "duration" not in bindings,
                "slot_mapping must refer to declared content slots")
        fixed = mapping(conditions.get("fixed_content", {}), "fixed_content")
        for role, value in fixed.items():
            require(TOKEN.fullmatch(role) and role not in bindings.values(), "invalid fixed content role")
            string(value, "fixed_content value")
        bounds = mapping(conditions.get("slot_max_chars"), "slot_max_chars")
        require(set(bounds) == set(bindings), "slot_max_chars must cover all mapped text slots")
        for slot, role in bindings.items():
            require(TOKEN.fullmatch(string(role, "slot_mapping role")), f"invalid role for {slot}")
            integer(bounds[slot], f"slot_max_chars.{slot}", 1)
    return record


def validate_query(query):
    query = mapping(query, "query")
    string(query.get("text"), "query.text")
    choice(query.get("task"), VOCAB["tasks"], "query.task")
    choice(query.get("relation"), VOCAB["relations"], "query.relation")
    integer(query.get("object_count"), "query.object_count")
    values_check(query.get("values"))
    integer(query.get("duration_ms"), "query.duration_ms", 1)
    choice(query.get("tone"), VOCAB["tones"], "query.tone")
    choices(query.get("requires", []), VOCAB["capabilities"], "query.requires", allow_empty=True)
    for value in mapping(query.get("content"), "query.content").values():
        string(value, "query.content value")
    if "scene" in query:
        scene = mapping(query["scene"], "query.scene")
        for field in ("subject", "action", "result"):
            string(scene.get(field), f"scene.{field}")
    if "maker_reason" in query:
        string(query["maker_reason"], "query.maker_reason")
    return {**query, "aspect": aspect(query.get("aspect"))}


def within(value, interval):
    return interval[0] <= value <= interval[1]


def assess(query, profile, runtimes):
    limits = profile["conditions"]
    content = query["content"]
    units = [bool(item["unit"].strip()) for item in query["values"]]
    problems = {
        "task_mismatch": query["task"] != profile["task"],
        "relation_mismatch": query["relation"] != limits["relation"],
        "object_count_mismatch": not within(query["object_count"], limits["objects"]),
        "value_count_mismatch": not within(len(units), limits["value_count"]),
        "unit_mismatch": (limits["unit"] == "none" and any(units)) or
                         (limits["unit"] == "required" and (not units or not all(units))),
        "aspect_mismatch": query["aspect"] not in limits["aspects"],
        "duration_mismatch": not within(query["duration_ms"], limits["duration_ms"]),
        "tone_mismatch": query["tone"] not in limits["tones"],
        "capability_mismatch": not set(query.get("requires", [])) <= set(profile["capabilities"]),
        "fixed_content_mismatch": any(content.get(role) != value for role, value in limits.get("fixed_content", {}).items()),
        "runtime_unavailable": profile.get("runtime", "portable") not in runtimes,
    }
    bindings = profile["slot_mapping"]
    slots = {slot: content[role] for slot, role in bindings.items() if role in content}
    problems["missing_slot_value"] = set(slots) != set(bindings)
    problems["text_too_long"] = any(text_length(text) > limits["slot_max_chars"][slot] for slot, text in slots.items())
    return [code for code, applies in problems.items() if applies], slots


def select(query, entries, runtimes):
    query = validate_query(query)
    options, rejected = [], []
    for data, origin in entries:
        identity = {"id": data["id"], "version": data["version"], "origin": origin}
        if "match" not in data:
            rejected.append({**identity, "codes": ["missing_match"], "reasons": [REASONS["missing_match"]]})
            continue
        for profile in data["match"]["profiles"]:
            item = {**identity, "profile": profile["id"], "runtime": profile.get("runtime", "portable")}
            codes, slots = assess(query, profile, runtimes)
            if codes:
                rejected.append({**item, "codes": codes, "reasons": [REASONS[code] for code in codes]})
                continue
            limits = profile["conditions"]
            if "duration" in data["slots"]:
                slots["duration"] = query["duration_ms"] / 1000
            reasons = [
                f"{VOCAB['tasks'][query['task']][0]} · {query['object_count']} 个对象 · {limits['relation']}",
                f"{query['aspect']} · {query['duration_ms']} ms 在模板范围内",
                profile["why"],
            ]
            rank = (abs(query["duration_ms"] - limits["preferred_duration_ms"]),
                    limits["duration_ms"][1] - limits["duration_ms"][0],
                    len(limits["aspects"]), len(limits["tones"]), data["id"], profile["id"])
            version = tuple(map(int, data["version"].split(".")))
            options.append((version, rank, {**item, "reasons": reasons, "slots": slots}))
    newest = {}
    for version, _, item in options:
        newest[item["id"]] = max(version, newest.get(item["id"], version))
    ranked = sorted((row for row in options if row[0] == newest[row[2]["id"]]), key=lambda row: row[1])
    return {"matches": [item for _, _, item in ranked], "rejected": rejected}


def parse_srt(raw):
    result = {}
    for block in re.split(r"\n[ \t]*\n", raw.decode("utf-8-sig").replace("\r\n", "\n").strip()):
        lines = block.splitlines()
        require(len(lines) >= 3 and lines[0].strip().isdigit(), "expected numbered SRT cues with text")
        timing = TIMING.fullmatch(lines[1].strip())
        number = int(lines[0])
        require(number > 0 and number not in result and timing, "duplicate or malformed SRT cue")
        def stamp(parts):
            hours, mins, secs, ms = map(int, parts)
            require(mins < 60 and secs < 60, "malformed SRT times")
            return ((hours * 60 + mins) * 60 + secs) * 1000 + ms
        start, end = stamp(timing.groups()[:4]), stamp(timing.groups()[4:])
        require(start < end, "SRT cue ends before it begins")
        if result:
            require(start >= next(reversed(result.values()))["start_ms"], "SRT cues must be in playback order")
        result[number] = {"cue_ids": [number], "start_ms": start, "end_ms": end,
                          "text": string(" ".join(lines[2:]).strip(), "SRT text")}
    return result


def infer(query):
    """Only classify explicit phrases. The editing Agent handles open-ended speech."""
    text = query["text"]
    marks = "「『“"
    ends = "」』”"
    emphasis = re.fullmatch(rf"(?:请)?记住\s*[{marks}]([^{ends}]+)[{ends}][。！!]?", text)
    compare = re.fullmatch(r"同一(条|段|个)(.+?)[，,]\s*(.+?)更(慢|快)[，,]\s*(.+?)更(慢|快)[。！!]?", text)
    number = re.fullmatch(r"(?:计时结果|用时|总时长)(?:是|为|[：:])\s*(\d+(?:\.\d+)?)\s*(毫秒|秒|分钟|小时)[。！!]?", text)
    scene = re.fullmatch(r"举个例子[，：:]\s*(.+?)被(.+?)(吹起|推开|托起)[，,]\s*(?:最后)?(.+?)[。！!]?", text)
    reference = re.search(r"(?:出处|来源).*(?:页码|第\s*\d+\s*页)", text)
    result = {**query, "tone": "neutral", "values": [], "requires": ["editable_text"]}
    if reference:
        return {**result, "task": "citation", "relation": "attribution", "object_count": 1,
                "content": {}, "requires": ["editable_text", "literal_source"],
                "maker_reason": "逐字排可编辑的来源和页码，使观众能核对出处。"}
    if emphasis:
        return {**result, "task": "emphasis", "relation": "single", "object_count": 1,
                "content": {"focus_text": emphasis[1]}}
    if compare and compare[4] != compare[6]:
        return {**result, "task": "comparison", "relation": "same_axis", "object_count": 2,
                "content": {"left_text": compare[3] + "更" + compare[4],
                            "right_text": compare[5] + "更" + compare[6], "dimension": "速度对比"}}
    if number:
        return {**result, "task": "quantity", "relation": "single", "object_count": 1,
                "values": [{"text": number[1], "unit": number[2]}],
                "content": {"metric": "计时结果", "value": number[1], "unit": number[2]},
                "requires": ["editable_text", "literal_number"]}
    if scene:
        return {**result, "task": "example", "relation": "instance_of", "object_count": 1,
                "content": {}, "requires": [],
                "scene": {"subject": scene[1], "action": "被" + scene[2] + scene[3], "result": scene[4]}}
    return None


def srt_queries(path, ratio, selected=None, annotations=None):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    cues = parse_srt(raw)
    spans = [{"cue_ids": [i]} for i in (selected or cues)]
    if annotations is not None:
        payload = mapping(annotations, "annotations")
        require(payload.get("srt_sha256") == digest, "annotations and SRT fingerprint differ")
        spans = payload.get("segments")
        require(isinstance(spans, list) and spans, "annotations.segments needs at least one span")
    positions = {cue: index for index, cue in enumerate(cues)}
    last = -1
    queries = []
    for span in spans:
        ids = mapping(span, "segment").get("cue_ids")
        require(isinstance(ids, list) and ids and all(type(i) is int and i in cues for i in ids),
                "segment references unknown SRT cue IDs")
        indices = [positions[i] for i in ids]
        require(indices[0] > last and indices == list(range(indices[0], indices[-1] + 1)),
                "cue groups must be disjoint, consecutive within a group, and in playback order")
        last = indices[-1]
        start, end = cues[ids[0]]["start_ms"], max(cues[i]["end_ms"] for i in ids)
        base = {"cue_ids": ids, "start_ms": start, "end_ms": end, "aspect": aspect(ratio),
                "duration_ms": end - start, "text": " ".join(cues[i]["text"] for i in ids)}
        queries.append((base, {**span, **base} if annotations is not None else infer(base)))
    return digest, queries


def route(base, query, result, *, use_templates, plan_inserts, pinned=False):
    """Separate a search result from the choices allowed for this segment."""
    candidates = result.get("matches", [])
    if pinned and not candidates:
        return {**base, "route": "review", "status": "needs_context" if query is None else "unavailable",
                "reason": "请核对指定版本与本段条件，保留原选择，等待处理。",
                "rejected": result.get("rejected", [])}

    if query is None:
        return {**base, "route": "make", "status": "needs_context",
                "reason": "请结合上下文判断本段的表达任务和画面条件。"}
    if use_templates and candidates:
        return {**base, "task": query["task"], "route": "template", "template": candidates[0],
                "alternatives": candidates[1:], "rejected": result["rejected"]}
    common = {**base, "task": query["task"], "rejected": result["rejected"]}
    if not use_templates:
        common["matches"] = candidates
    reasons = dict.fromkeys(reason for candidate in result["rejected"] for reason in candidate["reasons"])
    lack = "库中无适用版本" + ("（" + "、".join(reasons) + "）" if reasons else "")
    prefix = lack + "。" if use_templates else ""
    scene = query.get("scene") if plan_inserts else None
    if scene and not query.get("requires") and query["task"] not in {"citation", "quantity"} and 4000 <= base["duration_ms"] <= 15000:
        return {**common, "route": "generate", "reason": prefix + "用连贯动作呈现对象、变化及结果。",
                "handoff": {"workflow": "ai-shots", "status": "planning_only",
                            **{key: scene[key] for key in ("subject", "action", "result")}}}
    reason = query.get("maker_reason") or "按原句的表达任务在本期设计画面，保留准确内容和原声时点。"
    if scene and not 4000 <= base["duration_ms"] <= 15000:
        reason = "本段不在 H3 的 4–15 秒范围内。先在本期处理，或重新规划可连贯演出的时窗。"
    return {**common, "route": "make", "reason": prefix + reason}
