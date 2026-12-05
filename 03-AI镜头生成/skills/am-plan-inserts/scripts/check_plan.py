"""Check that an insert design still matches its SRT and timeline."""
import argparse
import hashlib
import json
import re
from pathlib import Path

STAMP = r"(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})"
RANGE = re.compile(STAMP + r"\s*-->\s*" + STAMP + r"(?:\s+.*)?")
ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")

def number(value, label):
    if type(value) is not int or value < 0:
        raise ValueError(f"Expected nonnegative integer: {label}")
    return value

def timestamp(parts):
    hours, minutes, seconds, ms = map(int, parts)
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + ms

def read_cues(raw):
    cues = {}
    value = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").strip()
    for block in re.split(r"\n[ \t]*\n", value):
        lines = block.splitlines()
        match = RANGE.fullmatch(lines[1].strip()) if len(lines) >= 3 else None
        if not match or not lines[0].strip().isdigit() or not any(line.strip() for line in lines[2:]):
            raise ValueError("Malformed SRT cue")
        cue_id = int(lines[0].strip())
        start, end = timestamp(match.groups()[:4]), timestamp(match.groups()[4:])
        if cue_id in cues or end <= start:
            raise ValueError(f"Duplicate cue or invalid window: {cue_id}")
        cues[cue_id] = (start, end)
    return cues

def picked(ids, cues):
    if not isinstance(ids, list) or not ids:
        raise ValueError("cue_ids must be a nonempty list")
    if any(type(i) is not int or i not in cues for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("Invalid or repeated source cue")
    return set(ids)

def text_field(obj, key):
    val = obj[key]
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"Missing text in {key}")
    return val

def check(plan, srt, profile):
    if plan["version"] != 1:
        raise ValueError("Unsupported plan version")
    src = plan["source"]
    if hashlib.sha256(srt).hexdigest() != src["sha256"]:
        raise ValueError("Subtitle bytes differ from the planned source")
    cues = read_cues(srt)
    duration = number(src["duration_ms"], "source.duration_ms")
    if duration < max(end for _, end in cues.values()):
        raise ValueError("A source cue extends past the programme")
    lock = plan["visual_lock"]
    for key in ("aspect", "look", "cast", "continuity", "reference", "match"):
        text_field(lock,key)

    units = {}
    windows = []
    for unit in plan["units"]:
        name = text_field(unit,"id")
        if not ID.fullmatch(name) or name in units:
            raise ValueError("Invalid or repeated shot ID")
        start, end = (number(unit[k], k) for k in ("start_ms", "end_ms"))
        if end <= start or end > duration:
            raise ValueError(f"{name}: invalid programme window")
        length = end - start
        if profile == "h3" and not 4000 <= length <= 15000:
            raise ValueError(f"{name}: H3 requires 4–15 seconds per unit")
        ids = picked(unit["cue_ids"], cues)
        if any(cues[i][1] <= start or cues[i][0] >= end for i in ids):
            raise ValueError(f"{name}: source cue misses the unit window")
        for key in ("scene","camera","visual_job"):
            text_field(unit,key)
        if unit["text_strategy"] not in ("none","keyword","concept_ui","exact_ai_text"):
            raise ValueError(f"{name}: unknown text strategy")
        if unit["text_strategy"] in ("keyword","exact_ai_text"):
            text_field(unit,"required_text")
        last_offset = -1
        if not unit["beats"]:
            raise ValueError(f"{name}: missing visible action")
        for beat in unit["beats"]:
            t = number(beat["offset_ms"], "beat.offset_ms")
            if not last_offset < t < length:
                raise ValueError(f"{name}: beat outside its window or out of order")
            last_offset = t
            text_field(beat,"action")
        units[name] = ids
        windows.append((start,end))
    covered = {}
    for decision in plan['coverage']:
        ids = picked(decision['cue_ids'],cues)
        route = decision['route']
        text_field(decision,"reason")
        if route == 'generate':
            name = decision['unit']
            if name not in units:
                raise ValueError('Unknown generated unit in coverage')
            covered.setdefault(name,set()).update(ids)
        elif route not in ('presenter','source'):
            raise ValueError('Unknown coverage route')
    if covered != units:
        raise ValueError('Generated cue choices differ between coverage and units')
    # A cue may be divided between units or more than one treatment.
    total = 0
    right = 0
    for start,end in sorted(windows):
        total += max(0, end - max(start, right))
        right = max(right,end)
    return len(units), total

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path)
    parser.add_argument("--srt",required=True,type=Path)
    parser.add_argument("--profile",choices=("h3","generic"),default="h3")
    opt = parser.parse_args()
    raw = opt.plan.read_bytes()
    count, duration = check(json.loads(raw),opt.srt.read_bytes(),opt.profile)
    print(json.dumps(dict(plan_sha256=hashlib.sha256(raw).hexdigest(),units=count,covered_ms=duration)))

if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, TypeError,ValueError) as error:
        raise SystemExit(str(error))
