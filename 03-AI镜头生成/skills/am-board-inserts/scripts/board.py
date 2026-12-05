"""Freeze and review image boards for a local episode. Python 3.9+."""
import argparse
import base64
import hashlib
import html
import json
import os
import tempfile
from pathlib import Path, PurePosixPath
from io import BytesIO
from PIL import Image

def read_json(file):
    return json.loads(file.read_text(encoding="utf-8"))

def local(root, name):
    rel = PurePosixPath(name)
    if not rel.parts or rel.is_absolute() or ".." in rel.parts or "\\" in name or rel.as_posix() != name:
        raise ValueError("Expected an episode-relative file: " + name)
    path = root
    for part in rel.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("Remove symbolic links from the handoff: " + name)
    return path

def fingerprint(root, name):
    payload = local(root, name).read_bytes()
    return {"file": name, "sha256": hashlib.sha256(payload).hexdigest()}

def image_ref(root, name):
    data = local(root, name).read_bytes()
    try:
        with Image.open(BytesIO(data)) as image:
            if image.format not in ("PNG","JPEG"):
                raise ValueError("Use a PNG or JPEG: " + name)
            image.verify()
        with Image.open(BytesIO(data)) as image:
            image.load()
    except (OSError, SyntaxError) as exc:
        raise ValueError("Undecodable board image: " + name) from exc
    return {"file": name, "sha256": hashlib.sha256(data).hexdigest()}

def freeze_unit(root, plan, spec):
    boards = spec["board_files"]
    panels = spec["panels"]
    if not 1 <= len(boards) <= 4 or len(set(boards)) != len(boards):
        raise ValueError("Each shot needs one to four distinct board images.")
    duration = plan["end_ms"] - plan["start_ms"]
    slots = set()
    previous = -1
    for panel in panels:
        board, slot, when = panel["board"], panel["slot"], panel["offset_ms"]
        if (type(board) is not int or not 1 <= board <= len(boards) or type(slot) is not int or not 1 <= slot <= 4
                or (board,slot) in slots or type(when) is not int or not previous < when < duration
                or not panel["action"].strip()):
            raise ValueError("Panels need distinct slots, ordered in-range times and visible actions.")
        previous = when
        slots.add((board,slot))
    if {board for board,_ in slots} != set(range(1,len(boards)+1)):
        raise ValueError("Every board needs at least one active panel.")
    board_refs = [image_ref(root,b) for b in boards]
    anchors = []
    seen = {ref["sha256"] for ref in board_refs}
    if len(seen) != len(boards):
        raise ValueError("Separate boards must contain different images.")
    for anchor in spec["anchors"]:
        index = anchor["panel"]
        if type(index) is not int or not 1 <= index <= len(panels):
            raise ValueError("Anchor must refer to a numbered active panel.")
        ref = image_ref(root, anchor["file"])
        when = panels[index-1]["offset_ms"]
        if (ref["file"] in boards or ref["sha256"] in seen or
                (anchors and when <= anchors[-1]["offset_ms"])):
            raise ValueError("Use distinct clean anchors in timeline order.")
        seen.add(ref["sha256"])
        anchors.append(dict(ref, offset_ms=when))
    if not 3 <= len(anchors) <= 5 or spec["sound"] != "sfx_only":
        raise ValueError("This adapter needs 3–5 anchors and sfx_only sound.")
    if not spec["prompt"].strip() or len(spec["prompt"])>1600:
        raise ValueError("Use a non-empty action script up to 1600 characters.")
    return {**{k:plan[k] for k in ("id","start_ms","end_ms","cue_ids")},
            "board_files":board_refs,
            "panels":panels, "anchors":anchors, "prompt":spec["prompt"], "sound":spec["sound"]}

def compile_board(root):
    plan=read_json(root/"plan.json")
    spec=read_json(root/"board-spec.json")
    if plan["version"] != 1 or spec["version"] != 1:
        raise ValueError("Unsupported plan or board version.")
    if fingerprint(root,plan["source"]["file"])["sha256"] != plan["source"]["sha256"]:
        raise ValueError("The subtitle file changed since planning.")
    draft={u["id"]:u for u in spec["units"]}
    ids=[p["id"] for p in plan["units"]]
    if not ids or len(ids)!=len(set(ids)) or set(draft)!=set(ids) or len(draft)!=len(spec["units"]):
        raise ValueError("The full board must cover each planned shot exactly once.")
    return {"version":1, "plan":fingerprint(root,"plan.json"), "spec":fingerprint(root,"board-spec.json"),
            "units":[freeze_unit(root,p,draft[p["id"]]) for p in plan["units"]]}

def review_page(root, manifest):
    parts=['<!doctype html><html lang="zh"><meta charset="utf-8"><title>逐镜故事板</title>',
           '<style>body{font:17px/1.6 system-ui;max-width:880px;margin:2rem auto;padding:0 1em}img{width:100%}pre{white-space:pre-wrap}</style><h1>逐镜故事板</h1>']
    plan=read_json(root/"plan.json")
    srt=local(root,plan["source"]["file"]).read_text(encoding="utf-8-sig").strip()
    import re
    cues={}
    for block in re.split(r"\n\s*\n", srt):
        lines=block.splitlines()
        if lines and lines[0].strip().isdigit(): cues[int(lines[0])]=" ".join(lines[2:])
    for u in manifest["units"]:
        parts.append(f'<h2>{html.escape(u["id"])}</h2><p>{u["start_ms"]}–{u["end_ms"]} ms</p>')
        quote=" ".join(cues[n] for n in u["cue_ids"])
        parts.append('<blockquote>'+html.escape(quote)+'</blockquote>')
        for index, board in enumerate(u["board_files"],1):
            data=local(root,board["file"]).read_bytes()
            media="image/png" if data.startswith(b"\x89PNG") else "image/jpeg"
            encoded=base64.b64encode(data).decode("ascii")
            parts.append(f'<img alt="第 {index} 张四格故事板" src="data:{media};base64,{encoded}"><ul>')
            for panel in u["panels"]:
                if panel["board"]==index:
                    parts.append(f'<li>格 {panel["slot"]} · {panel["offset_ms"]/1000:g} 秒 · {html.escape(panel["action"])}</li>')
            parts.append('</ul>')
        parts.append('<p>'+html.escape(u["prompt"])+'</p>')
    return ''.join(parts)+'</html>'

def save_new(dest, content):
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        stage=Path(tmp.name)
    try:
        stage.write_text(content,encoding="utf-8")
        os.link(stage,dest)
    finally:
        stage.unlink(missing_ok=True)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["freeze","verify","review"])
    cli.add_argument("episode",type=Path)
    cli.add_argument("--output", type=Path, help="New self-contained review HTML file")
    args=cli.parse_args()
    root=args.episode.resolve()
    value=compile_board(root)
    dest=root/"storyboard.json"
    if args.action=="freeze":
        save_new(dest,json.dumps(value,ensure_ascii=False,indent=2)+"\n")
    elif args.action=="review":
        if not args.output:
            cli.error("review requires --output")
        save_new(args.output,review_page(root,value))
    elif read_json(dest)!=value:
        raise ValueError("The frozen board differs. Review changed inputs and freeze a new version.")
    print(f"{args.action}: {len(value['units'])} shot(s)")
if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
        raise SystemExit(str(exc))
