"""Render a fixed-speaker, emotion-directed story voiceover with MiniMax Speech (speech-2.8-hd)."""

import argparse
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

from align import body as narration_body


MODEL = "speech-2.8-hd"
RATE = 24000
DEFAULT_SPEAKER = "male-qn-jingying"
DEFAULT_LANGUAGE = "Chinese"
DEFAULT_REFERENCE = "窗边的记录本已经翻开了。我们从头看一遍，事情是怎样一步一步发生的。"
DEFAULT_DIRECTION = "用自然、清楚、有故事感的普通话讲述。"
DEFAULT_HOST = "https://api.minimaxi.com"
VALID_EMOTIONS = ("happy", "sad", "angry", "fearful", "disgusted", "surprised", "calm")

CURATED_VOICES = [
    ("male-qn-jingying", "精英青年男声（默认，稳重清晰，适合科普与历史解说）"),
    ("male-qn-chengshu", "成熟男声（低沉厚重，适合纪录片与历史故事）"),
    ("male-qn-qingse", "青涩青年男声（轻快自然，适合日常科普）"),
    ("male-qn-badao", "磁性霸道男声（强节奏感）"),
    ("Chinese (Mandarin)_News_Anchor", "标准普通话新闻播音男声"),
    ("Chinese (Mandarin)_Gentleman", "温和儒雅男声"),
    ("Chinese (Mandarin)_Humorous_Elder", "搞笑大爷（带北方口音的爽朗幽默大爷声，适合轻方言故事解说）"),
    ("female-yujie", "沉稳知性女声"),
    ("female-shaonv", "清新自然女声"),
]


def load_minimax_config():
    key = os.environ.get("MINIMAX_API_KEY", "")
    if not key:
        raise ValueError("合成前请在本机配置 MINIMAX_API_KEY。")
    host = os.environ.get("MINIMAX_API_HOST", DEFAULT_HOST).rstrip("/")
    return key, host


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def story_passages(text):
    """Group complete sentences into natural story passages."""
    chunks, current = [], ""
    for sentence in re.findall(r"[^。！？!?\n]+[。！？!?]*|[。！？!?]+", text):
        sentence = sentence.strip()
        if not sentence:
            continue
        if current and len(current) + len(sentence) > 140:
            chunks.append({"text": current})
            current = ""
        current += sentence
    if current:
        chunks.append({"text": current})
    return chunks


def read_plan(path, script, locked_profile=None):
    import numpy as np

    plan = read_json(path) if path else {}
    previous = locked_profile or {}
    speaker = plan.get("speaker", previous.get("speaker", DEFAULT_SPEAKER)).strip()
    language = plan.get("language", previous.get("language", DEFAULT_LANGUAGE)).strip()
    model = plan.get("model", previous.get("model", MODEL)).strip()
    speed = float(plan.get("speed", previous.get("speed", 1.0)))
    if not 0.5 <= speed <= 2.0:
        raise ValueError("speed must be between 0.5 and 2.0.")
    reference = plan.get("reference", {})
    if set(reference) - {"text", "instruct", "emotion"}:
        raise ValueError("reference accepts text, instruct and optional emotion.")
    reference_text = reference.get("text", previous.get("text", DEFAULT_REFERENCE)).strip()
    reference_direction = reference.get("instruct", previous.get("instruct", DEFAULT_DIRECTION)).strip()
    reference_emotion = reference.get("emotion", previous.get("emotion"))
    if reference_emotion is not None and reference_emotion not in VALID_EMOTIONS:
        raise ValueError(f"Unsupported emotion {reference_emotion!r}; choose from {VALID_EMOTIONS}.")
    if not speaker or not language or not reference_text:
        raise ValueError("Supply a speaker, language and complete reference transcript.")

    text = narration_body(script) if script else ""
    variants = plan.get("variants")
    if variants is None:
        variants = {"voice": story_passages(text)} if script else {}
    if script and not variants:
        raise ValueError("The story must have at least one variant.")
    labels = [label.lower() for label in variants]
    if len(set(labels)) != len(labels) or {"comparison", "reference"}.intersection(labels):
        raise ValueError("Use distinct variant names other than comparison and reference.")
    for label, takes in variants.items():
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}", label):
            raise ValueError(f"Invalid variant name: {label!r}")
        if not takes or any(not take["text"].strip() for take in takes):
            raise ValueError(f"{label}: each passage must have text.")
        if script and "".join(text.split()) != "".join("".join(t["text"].split()) for t in takes):
            raise ValueError(f"{label}: passages do not match the complete script.")
        for take in takes:
            pause = take.get("pause_after_seconds", 0)
            if not np.isfinite(pause) or pause < 0:
                raise ValueError("Use nonnegative pauses.")
            take["pause_after_seconds"] = float(pause)
            emo = take.get("emotion")
            if emo is not None and emo not in VALID_EMOTIONS:
                raise ValueError(f"{label}: invalid emotion {emo!r}; choose from {VALID_EMOTIONS}.")
            seg_speed = take.get("speed")
            if seg_speed is not None:
                seg_speed = float(seg_speed)
                if not 0.5 <= seg_speed <= 2.0:
                    raise ValueError(f"{label}: segment speed must be between 0.5 and 2.0.")
                take["speed"] = seg_speed

    profile = dict(
        provider="minimax", model=model, speaker=speaker, language=language,
        speed=speed, text=reference_text, instruct=reference_direction,
    )
    if reference_emotion is not None:
        profile["emotion"] = reference_emotion
    return profile, variants


def synthesize_minimax_wav(text, *, model, voice_id, speed=1.0, emotion=None):
    import numpy as np
    from scipy.io import wavfile

    api_key, host = load_minimax_config()
    url = f"{host}/v1/t2a_v2"
    voice_setting = {
        "voice_id": voice_id,
        "speed": float(speed),
        "vol": 1.0,
        "pitch": 0,
    }
    if emotion:
        voice_setting["emotion"] = emotion
    payload = {
        "model": model,
        "text": text,
        "stream": False,
        "voice_setting": voice_setting,
        "audio_setting": {
            "sample_rate": RATE,
            "format": "wav",
            "channel": 1,
        },
        "output_format": "hex",
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise ValueError(f"MiniMax 语音接口请求失败（HTTP {exc.code}）：{detail}") from None
    except urllib.error.URLError as exc:
        raise ValueError(f"无法连接 MiniMax 语音接口（{host}）：{exc.reason}") from None

    base = data.get("base_resp", {})
    if base.get("status_code") != 0:
        raise ValueError(f"MiniMax 语音合成报错（{base.get('status_code')}）：{base.get('status_msg')}")
    hex_audio = data.get("data", {}).get("audio")
    if not hex_audio:
        raise ValueError("MiniMax 语音接口未返回音频字节")
    raw_wav = bytes.fromhex(hex_audio)
    rate, samples = wavfile.read(io.BytesIO(raw_wav))
    if rate != RATE:
        raise ValueError(f"MiniMax 返回采样率 {rate} Hz，与约定 {RATE} Hz 不符")
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    if np.issubdtype(samples.dtype, np.integer):
        peak = float(np.iinfo(samples.dtype).max)
        audio = (samples.astype(np.float32) / peak).clip(-1.0, 1.0)
    else:
        audio = samples.astype(np.float32)
    if not len(audio) or not np.isfinite(audio).all() or np.max(np.abs(audio)) < 1e-5:
        raise ValueError("MiniMax 返回空音频或静音段")
    extra = data.get("extra_info", {})
    return audio, int(extra.get("usage_characters", len(text)))


def locked_reference(directory, profile, reuse_from):
    from scipy.io import wavfile

    audio_path = directory / "reference.wav"
    lock_path = reuse_from / "voice-lock.json" if reuse_from else None
    if lock_path and lock_path.is_file():
        lock = read_json(lock_path)
        if lock["profile"] != profile:
            raise ValueError("Reference settings changed. Keep the same plan for revisions, or start a new voice version.")
        shutil.copyfile(reuse_from / "reference.wav", audio_path)
        if digest(audio_path) != lock["sha256"]:
            raise ValueError("Reference WAV differs from its recorded SHA-256.")
    else:
        if reuse_from:
            raise ValueError("This prior directory has no locked reference. Render a new voice version first.")
        audio, usage = synthesize_minimax_wav(
            profile["text"],
            model=profile["model"],
            voice_id=profile["speaker"],
            speed=profile["speed"],
            emotion=profile.get("emotion"),
        )
        wavfile.write(audio_path, RATE, audio)
        lock = dict(
            profile=profile,
            sha256=digest(audio_path),
            seconds=round(len(audio) / RATE, 3),
            usage_characters=usage,
        )
    write_json(directory / "voice-lock.json", lock)
    return lock


def ffmpeg(*args):
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", *map(str, args)],
        capture_output=True, text=True, check=True,
    )


def cut_for_join(samples, first, last):
    import numpy as np

    frame = RATE // 100
    blocks = np.pad(samples, (0, -len(samples) % frame)).reshape(-1, frame)
    rms = np.sqrt(np.mean(blocks**2, axis=1))
    audible = np.flatnonzero(rms > 10 ** (-53 / 20))
    if not len(audible):
        raise ValueError("Generated segment contains no audible signal.")
    head = min(int(audible[0] * frame), RATE // 2)
    tail = min(max(0, len(samples) - int((audible[-1] + 1) * frame)), int(RATE * 0.9))
    start = max(0, head - int(RATE * (0.16 if first else 0.09)))
    end = len(samples) - max(0, tail - int(RATE * (0.27 if last else 0.13)))
    clip = samples[start:end].copy()
    fade = min(int(RATE * 0.007), len(clip) // 2)
    if fade:
        clip[:fade] *= np.linspace(0, 1, fade)
        clip[-fade:] *= np.linspace(1, 0, fade)
    return clip, head - start, tail - len(samples) + end


def get_segment(path, take, identity, reused):
    import numpy as np
    from scipy.io import wavfile

    seg_speed = take.get("speed", identity["speed"])
    seg_emotion = take.get("emotion")
    key = dict(identity, text=take["text"], speed=seg_speed, emotion=seg_emotion)
    cache_key = json.dumps(key, sort_keys=True)
    if cache_key in reused:
        source, usage_chars, checksum = reused[cache_key]
        shutil.copyfile(source, path)
        if digest(path) != checksum:
            raise ValueError(f"Cached audio differs from its record: {source}")
    else:
        audio, usage_chars = synthesize_minimax_wav(
            take["text"],
            model=identity["model"],
            voice_id=identity["speaker"],
            speed=seg_speed,
            emotion=seg_emotion,
        )
        wavfile.write(path, RATE, audio)
    rate, audio = wavfile.read(path)
    if rate != RATE or audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError(f"Invalid segment audio: {path}")
    return audio, dict(
        key=key, file=path.name, usage_characters=usage_chars,
        sha256=digest(path), reused=cache_key in reused,
    )


def assemble(clips, takes):
    import numpy as np

    def seconds(samples):
        return round(samples / RATE, 3)

    pieces = []
    timing = []
    offset = 0
    for index, (clip, head, tail) in enumerate(clips):
        gap = 0
        if index + 1 < len(clips):
            wanted = round(takes[index]["pause_after_seconds"] * RATE)
            gap = max(0, wanted - tail - clips[index + 1][1])
        pieces.extend([clip, np.zeros(gap, dtype=np.float32)])
        timing.append(dict(
            speech_start=seconds(offset + head), speech_end=seconds(offset + len(clip) - tail),
            added_silence=seconds(gap),
        ))
        offset += len(clip) + gap
    return np.concatenate(pieces), timing


def encode_mp3(wav, mp3, gain=0.0):
    ffmpeg("-v", "error", "-i", wav, "-af", f"volume={gain:.6f}dB",
           "-c:a", "libmp3lame", "-b:a", "128k", mp3)
    ffmpeg("-v", "error", "-xerror", "-i", mp3, "-f", "null", "-")


def render(directory, profile, variants, lock, reuse_from, script_hash):
    import numpy as np
    from scipy.io import wavfile

    identity = dict(
        provider="minimax",
        model=profile["model"],
        speaker=profile["speaker"],
        language=profile["language"],
        speed=profile["speed"],
        reference_sha256=lock["sha256"],
        reference_text=profile["text"],
    )
    reused = {}
    if reuse_from and (reuse_from / "render.json").is_file():
        for track in read_json(reuse_from / "render.json")["tracks"].values():
            for entry in track["segments"]:
                source = reuse_from / "segments" / Path(entry["file"]).name
                if source.is_file() and "sha256" in entry:
                    usage = entry.get("usage_characters", entry.get("tokens", 0))
                    reused[json.dumps(entry["key"], sort_keys=True)] = (source, usage, entry["sha256"])

    parts = directory / "segments"
    parts.mkdir()
    tracks = {}
    for label, takes in variants.items():
        clips, entries = [], []
        for index, take in enumerate(takes):
            path = parts / f"{label}-{index + 1:03}.wav"
            audio, entry = get_segment(path, take, identity, reused)
            clips.append(cut_for_join(audio, first=index == 0, last=index == len(takes) - 1))
            entries.append(entry)
            emo_tag = f" [{take['emotion']}]" if take.get("emotion") else ""
            print(f"{label}/{index + 1}{emo_tag}: {len(audio) / RATE:.2f}s", flush=True)
        audio, timing = assemble(clips, takes)
        wav = directory / f"{label}.wav"
        wavfile.write(wav, RATE, audio)
        measure = ffmpeg("-i", wav, "-af", "loudnorm=print_format=json", "-f", "null", "-")
        stats = json.loads(re.findall(r"\{[^{}]+\}", measure.stderr)[-1])
        tracks[label] = dict(
            seconds=round(len(audio) / RATE, 3), audio_sha256=digest(wav), segments=entries, timing=timing,
            lufs=float(stats["input_i"]), true_peak=float(stats["input_tp"]),
        )

    target = min(-19.0, *(track["lufs"] - track["true_peak"] - 2.0 for track in tracks.values()))
    for label, track in tracks.items():
        track["preview_gain_db"] = target - track["lufs"]
        encode_mp3(directory / f"{label}.wav", directory / f"{label}.mp3", track["preview_gain_db"])

    report = dict(
        **identity, variants=variants, tracks=tracks, script_sha256=script_hash,
        human_listening_review="pending",
    )
    if len(tracks) == 2:
        comparison = []
        for label, track in tracks.items():
            _, audio = wavfile.read(directory / f"{label}.wav")
            comparison.append((audio * 10 ** (track["preview_gain_db"] / 20)).astype(np.float32))
        gap = np.zeros(RATE * 2, dtype=np.float32)
        wav = directory / "comparison.wav"
        wavfile.write(wav, RATE, np.concatenate([comparison[0], gap, comparison[1]]))
        encode_mp3(wav, directory / "comparison.mp3")
        wav.unlink()
        report["comparison_second_start"] = round(len(comparison[0]) / RATE + 2, 3)
    write_json(directory / "render.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list-voices", action="store_true")
    parser.add_argument("--reference-only", action="store_true", help="Generate only the locked narrator reference sample.")
    parser.add_argument("--script", "--file", type=Path, help="同项目写成的 script.md（首行标题不朗读）或冻结的纯文本正文。")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--out", type=Path, help="新输出目录；默认 sound/outputs/日期时间。")
    parser.add_argument("--reuse-from", type=Path, help="A previous output with the same locked speaker.")
    args = parser.parse_args()
    if args.list_voices:
        for vid, desc in CURATED_VOICES:
            print(f"{vid}\t{desc}")
        print("\n支持分段 emotion：", ", ".join(VALID_EMOTIONS))
        return
    if not (args.script or args.reference_only):
        parser.error("Provide --script/--file, or use --reference-only.")
    if args.out is None:
        outputs = Path.cwd() / "sound" / "outputs"
        args.out = outputs / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    if args.out.exists():
        parser.error(f"Choose a new output directory: {args.out}")
    try:
        from stage_runtime import require_stage_job
        require_stage_job("voice", args.out)
        load_minimax_config()
        previous = None
        if args.reuse_from:
            lock_path = args.reuse_from / "voice-lock.json"
            if not lock_path.is_file() or not (args.reuse_from / "reference.wav").is_file():
                parser.error("Previous output must contain a voice-lock.json and reference.wav.")
            previous = read_json(lock_path)["profile"]
        script_hash = digest(args.script) if args.script else None
        profile, variants = read_plan(args.plan, args.script, previous)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".minimax-", dir=args.out.parent) as temp:
            staged = Path(temp) / "result"
            staged.mkdir()
            lock = locked_reference(staged, profile, args.reuse_from)
            if not args.reference_only:
                render(staged, profile, variants, lock, args.reuse_from, script_hash)
                if digest(args.script) != script_hash:
                    raise ValueError("合成期间原稿已发生变化，请使用新版本。")
            staged.rename(args.out)
    except (FileNotFoundError, ValueError) as error:
        parser.exit(1, f"Voice generation stopped: {error}\n")
    print(args.out.resolve())


if __name__ == "__main__":
    main()
