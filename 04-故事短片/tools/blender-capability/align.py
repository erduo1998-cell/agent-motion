"""Align the frozen narration to its actual audio using local Whisper token times."""
import argparse
from difflib import SequenceMatcher
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import wave


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def body(path):
    text = path.read_text(encoding="utf-8-sig").strip()
    if path.suffix.lower() == ".md" and text.startswith("# "):
        text = text.partition("\n")[2].strip()
    if not text or re.search(r"(?m)^#{1,6}\s", text):
        raise ValueError("旁白须为可直接朗读的正文，Markdown 只可在首行放一个标题。")
    return text


def spoken(text):
    return "".join(c.lower() for c in unicodedata.normalize("NFKC", text) if c.isalnum() or c in "%+=<>$€£¥")


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def _split_long_window(wav_path, start_ms, end_ms, max_ms=26000):
    """Split a window longer than max_ms at the quietest 120ms valley near its middle."""
    if end_ms - start_ms <= max_ms:
        return [(start_ms, end_ms)]
    import array
    with wave.open(str(wav_path), "rb") as src:
        rate = src.getframerate()
        lo = start_ms + int((end_ms - start_ms) * 0.35)
        hi = start_ms + int((end_ms - start_ms) * 0.65)
        src.setpos(int(lo * rate / 1000))
        frames = src.readframes(int((hi - lo) * rate / 1000))
    samples = array.array("h", frames)
    win = max(1, int(rate * 0.12))
    step = max(1, int(rate * 0.02))
    best_ms, best_energy = (start_ms + end_ms) // 2, None
    for off in range(0, max(1, len(samples) - win), step):
        seg = samples[off:off + win]
        energy = sum(x * x for x in seg)
        if best_energy is None or energy < best_energy:
            best_energy = energy
            best_ms = lo + round((off + win / 2) * 1000 / rate)
    return _split_long_window(wav_path, start_ms, best_ms, max_ms) + _split_long_window(wav_path, best_ms, end_ms, max_ms)


def _audio_windows(audio, wav_path, fingerprint, duration_ms):
    manifest = audio.with_name("render.json")
    if not manifest.is_file():
        return [(0, duration_ms)]
    try:
        record = json.loads(manifest.read_bytes())
        track = next((t for t in record.get("tracks", {}).values() if t.get("audio_sha256") == fingerprint), None)
        timing = (track or {}).get("timing") or []
        if not timing:
            return [(0, duration_ms)]
        bounds = [0]
        for prev, nxt in zip(timing, timing[1:]):
            mid = round(((prev["speech_end"] + nxt["speech_start"]) / 2) * 1000)
            bounds.append(max(bounds[-1], min(duration_ms, mid)))
        bounds.append(duration_ms)
        windows = []
        for a, b in zip(bounds, bounds[1:]):
            if b > a:
                windows.extend(_split_long_window(wav_path, a, b))
        return windows or [(0, duration_ms)]
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        return [(0, duration_ms)]


def observed(audio, cache, model):
    fingerprint = sha(audio)
    if cache.exists():
        saved = json.loads(cache.read_bytes())
        if (saved.get("schema") != "whisper-cpp-audio-v1" or saved["audio_sha256"] != fingerprint
                or (model and saved["model_sha256"] != sha(model))):
            raise ValueError("转写缓存与本版音轨或模型不同，请给新缓存路径。")
        return saved
    if not model:
        raise ValueError("首次对齐请用 --model 指向本机 whisper.cpp 多语种权重。")
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
        tmp = Path(tmp)
        wav = tmp / "voice.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-i", str(audio),
                        "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)], check=True)
        with wave.open(str(wav)) as source:
            duration = round(source.getnframes() * 1000 / source.getframerate())
        windows = _audio_windows(audio, wav, fingerprint, duration)
        transcription = []
        for idx, (win_start, win_end) in enumerate(windows):
            chunk_wav = wav if len(windows) == 1 else tmp / f"chunk-{idx:03d}.wav"
            if len(windows) > 1:
                subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-i", str(wav),
                                "-ss", f"{win_start / 1000:.3f}", "-to", f"{win_end / 1000:.3f}",
                                "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(chunk_wav)], check=True)
            prefix = tmp / f"whisper-{idx:03d}"
            subprocess.run(["whisper-cli", "-ng", "-t", "4", "-l", "zh", "-ojf", "-m", str(model),
                            "-f", str(chunk_wav), "-of", str(prefix)], stdout=subprocess.DEVNULL, check=True)
            raw = json.loads(prefix.with_suffix(".json").read_bytes())
            for seg in raw["transcription"]:
                if win_start:
                    seg["offsets"] = {k: min(duration, seg["offsets"][k] + win_start) for k in ("from", "to")}
                    for tok in seg["tokens"]:
                        tok["offsets"] = {k: min(duration, tok["offsets"][k] + win_start) for k in ("from", "to")}
                transcription.append(seg)
        saved = {"schema": "whisper-cpp-audio-v1", "audio_sha256": fingerprint,
                 "model_sha256": sha(model), "duration_ms": duration, "segments": transcription}
        staged = tmp / "observations.json"
        staged.write_bytes(json_bytes(saved))
        # Keep a concurrent run's cache intact. Its binding is checked before use.
        try:
            os.link(staged, cache)
        except FileExistsError:
            return observed(audio, cache, model)
    return saved


def words_and_times(record):
    units, times = [], []
    for segment in record["segments"]:
        start = len(units)
        for token in segment["tokens"]:
            if token["text"].startswith("[_"):
                continue
            letters = spoken(token["text"])
            if not letters:
                continue
            a, b = (token["offsets"][key] for key in ("from", "to"))
            if not 0 <= a <= b <= record["duration_ms"]:
                raise ValueError(f"词时间越出实声音轨：{token['text']}, {a}, {b}")
            units.extend(letters)
            times.extend([(a, b)] * len(letters))
        if "".join(units[start:]) != spoken(segment["text"]):
            raise ValueError("转写词时间未覆盖整句，不能把缺失的词摊到相邻时间。")
    if not units:
        raise ValueError("音轨没有可定位的语音词。")
    return "".join(units), times


def mandarin_readings(chars):
    executable = shutil.which("uconv")
    if not executable and Path("/opt/homebrew/opt/icu4c/bin/uconv").is_file():
        executable = "/opt/homebrew/opt/icu4c/bin/uconv"
    if not executable or not chars:
        return {}
    ordered = sorted(chars)
    process = subprocess.run([executable, "-x", "Traditional-Simplified; Han-Latin; Latin-ASCII; Lower"],
                             input="\n".join(ordered), capture_output=True, text=True, check=True)
    return dict(zip(ordered, process.stdout.splitlines()))


def boundaries(text):
    # Keep punctuation and closing quotes attached to the clause they complete.
    cut = re.compile(r'(?:[。！？!?；;：:，,、]+[”’」』】）》）"]*|\n+)(?![\d])')
    start = 0
    for m in cut.finditer(text):
        if spoken(text[start:m.end()]):
            yield text[start:m.end()]
            start = m.end()
    if text[start:].strip():
        yield text[start:]


def align(text, record, corrections):
    raw, times = words_and_times(record)
    expected = spoken(text)
    positions = []
    differences = []
    matcher = SequenceMatcher(None, expected, raw, autojunk=False)
    operations = matcher.get_opcodes()
    chars = {c for op, a, b, i, j in operations if op == "replace" for c in expected[a:b] + raw[i:j]
             if "\u3400" <= c <= "\u9fff"}
    readings = mandarin_readings(chars)
    for op, a, b, i, j in operations:
        if op == "equal":
            positions.extend(times[i:j])
            continue
        old, heard = expected[a:b], raw[i:j]
        rationale = None
        if op == "replace" and len(old) == len(heard) and all(
            x == y or (x in readings and y in readings and readings[x] == readings[y]) for x, y in zip(old, heard)
        ):
            rationale = "同拼音字形，保留原稿；机器词窗，读音待真人听审"
        if op == "replace" and not rationale:
            for c in corrections:
                if (c["source_index"] == a and c["expected"] == old and c["observed"] == heard
                        and c["basis"].strip() and (len(old) == len(heard) <= 4 or c.get("numeric_reading") is True
                        and any(ch.isdigit() for ch in old + heard))):
                    rationale = c["basis"]
                    break
        if op == "delete" and old == "儿" and a > 0 and positions and not rationale:
            for c in corrections:
                if (c["source_index"] == a and c["expected"] == "儿" and c["observed"] == ""
                        and c.get("erhua") is True and c["basis"].strip()):
                    rationale = c["basis"]
                    break
        if not rationale:
            raise ValueError(f"实声与原稿存在未核对的缺漏、增读或不同词：字位 {a}，原稿 {old!r}，转写 {heard!r}。检查原轨；不得估算补词。")
        if op == "delete":
            span = positions[-1]
            positions.append(span)
        else:
            span = (times[i][0], times[j-1][1])
            positions.extend(times[i:j] if b - a == j - i else [span] * (b-a))
        differences.append(dict(source_index=a, expected=old, observed=heard, basis=rationale,
                                start_ms=span[0], end_ms=span[1]))
    rows, pos = [], 0
    for part in boundaries(text):
        count = len(spoken(part))
        if not count:
            if rows:
                rows[-1]["text"] += part.strip()
            continue
        spans = positions[pos:pos + count]
        a, b = spans[0][0], spans[-1][1]
        # A subword boundary or a point timestamp cannot separate two short clauses.
        if rows and (a < rows[-1]["end_ms"] or b <= a or rows[-1]["end_ms"] <= rows[-1]["start_ms"]):
            rows[-1]["text"] += " ".join(part.splitlines()).strip()
            rows[-1]["end_ms"] = max(rows[-1]["end_ms"], b)
        else:
            rows.append({"id":len(rows)+1, "start_ms":a, "end_ms":b, "text":" ".join(part.splitlines()).strip()})
        pos += count
    if not rows or pos != len(expected) or any(c["end_ms"] <= c["start_ms"] for c in rows):
        raise ValueError("原稿或实际语音时间未覆盖。")
    if "".join("".join(x["text"].split()) for x in rows) != "".join(text.split()):
        raise ValueError("字幕与原稿出现字符差异。")
    return rows, differences


def stamp(n):
    h, rest = divmod(n, 3600000)
    m, rest = divmod(rest, 60000)
    s, ms = divmod(rest, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--script", required=True, type=Path)
    p.add_argument("--audio", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--observations", required=True, type=Path, help="绑定到原音 SHA-256 的机器词时间缓存。")
    p.add_argument("--model", type=Path, help="首次生成缓存所用的 whisper.cpp 权重。")
    p.add_argument("--readings", type=Path, help="逐处核对的专名或数字读法依据。")
    p.add_argument("--min-seconds", type=float, help="仅在当集明确指定最低时长时传入。")
    args = p.parse_args()
    try:
        from stage_runtime import require_stage_job
        outputs = [args.out] if args.observations.exists() else [args.out, args.observations]
        require_stage_job("alignment", *outputs)
        if args.out.exists():
            raise ValueError("请为新版本选择尚不存在的输出目录。")
        source = body(args.script)
        record = observed(args.audio, args.observations, args.model)
        if args.min_seconds is not None and not (0 < args.min_seconds * 1000 <= record["duration_ms"]):
            raise ValueError(f"实声音轨 {record['duration_ms']/1000:.3f} 秒，未满足指定的最低时长。")
        corrections = json.loads(args.readings.read_bytes()) if args.readings else []
        rows, changes = align(source, record, corrections)
        srt = "\n\n".join(f"{c['id']}\n{stamp(c['start_ms'])} --> {stamp(c['end_ms'])}\n{c['text']}" for c in rows) + "\n"
        if sha(args.audio) != record["audio_sha256"] or body(args.script) != source:
            raise ValueError("对齐期间音轨或原稿已经变化，请按新版本重跑。")
        receipt = dict(method="whisper.cpp token offsets on decoded audio, original-script clause boundaries",
                       timing_granularity="cue onset/end at observed token boundaries, milliseconds; not exact phonemes",
                       script_sha256=sha(args.script), audio_sha256=record["audio_sha256"], srt_sha256=hashlib.sha256(srt.encode()).hexdigest(),
                       duration_ms=record["duration_ms"], observation_sha256=sha(args.observations),
                       model_sha256=record["model_sha256"], cues=rows, recognition_differences=changes, human_listening_review="pending")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
            stage = Path(tmp) / "ready"
            stage.mkdir()
            (stage/"narration.srt").write_bytes(srt.encode())
            (stage/"alignment.json").write_bytes(json_bytes(receipt))
            stage.rename(args.out)
        print(f"{len(rows)} 条字幕，实声 {record['duration_ms']/1000:.3f} 秒。{args.out}")
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        p.exit(1, f"无法冻结字幕：{exc}\n")


if __name__ == "__main__":
    main()
