"""Find cue-safe windows and cut original narration, preserving timing and PCM."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import wave
from pathlib import Path

TIME = r'\d{1,3}:\d{2}:\d{2}[,.]\d{3}'


def ms(text):
    hour, minute, second, frac = map(int, re.split('[:,.]', text))
    return ((hour * 60 + minute) * 60 + second) * 1000 + frac


def stamp(value):
    s, milli = divmod(value, 1000)
    minute, s = divmod(s, 60)
    hour, minute = divmod(minute, 60)
    return f'{hour:02}:{minute:02}:{s:02},{milli:03}'


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def read_srt(path):
    content = path.read_text(encoding='utf-8-sig').strip()
    rows = []
    for block in re.split(r'\n[ \t]*\n+', content):
        parts = block.splitlines()
        match = re.fullmatch(rf'({TIME})\s*-->\s*({TIME})(?:\s+.*)?', parts[1])
        if not match or len(parts) < 3:
            raise ValueError(f'Invalid SRT block: {parts[0]}')
        a,b = map(ms, match.groups())
        if a < 0 or b <= a or (rows and a < rows[-1][1]):
            raise ValueError(f'Unordered SRT at cue {parts[0]}')
        rows.append((parts[0], a, b, '\n'.join(parts[2:])))
    return rows


def suggestions(rows, total, length):
    gaps, end = [], 0
    for _, a, b, _ in rows:
        if a >= end:
            gaps.append((end,a))
        end = max(end,b)
    if end <= total:
        gaps.append((end,total))
    windows = {}
    for l1,r1 in gaps:
        for l2,r2 in gaps:
            lo,hi = max(l1,l2-length,0),min(r1,r2-length,total-length)
            if lo>hi:
                continue
            start=(lo+hi)//2
            inside=[c for c in rows if c[1]>=start and c[2]<=start+length]
            if not inside:
                continue
            key=(inside[0][0],inside[-1][0])
            windows[key]=dict(start_ms=start,end_ms=start+length,first=inside[0][3],last=inside[-1][3],edge_margin_ms=min(start-l1,r1-start,start+length-l2,r2-start-length))
    return sorted(windows.values(),key=lambda x:x['start_ms'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('audio',type=Path)
    p.add_argument('srt',type=Path)
    p.add_argument('--seconds',type=int,default=30,choices=range(1,61),metavar='1..60')
    p.add_argument('--start-ms',type=int)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    rows=read_srt(args.srt)
    with tempfile.TemporaryDirectory() as tmp:
        source=args.audio
        try:
            with wave.open(str(source)): pass
        except (wave.Error, EOFError):
            source=Path(tmp)/'decoded.wav'
            subprocess.run(['ffmpeg','-v','error','-i',str(args.audio),'-c:a','pcm_s24le',str(source)],check=True)
        with wave.open(str(source)) as audio:
            rate=audio.getframerate()
            length=args.seconds*1000
            total=round(audio.getnframes()*1000/rate)
            if args.start_ms is None:
                print(json.dumps(suggestions(rows,total,length),ensure_ascii=False,indent=2))
                return
            begin=args.start_ms
            finish=begin+length
            if args.out is None or begin<0 or round(begin*rate/1000)+args.seconds*rate>audio.getnframes():
                p.error('Provide --out and a window inside the source audio.')
            if any(a<t<b for _,a,b,_ in rows for t in (begin,finish)):
                p.error('A boundary splits a spoken cue. Run without --start-ms to list cue-safe windows.')
            cues=[c for c in rows if c[1]>=begin and c[2]<=finish]
            if not cues: p.error('No speech cues in this window.')
            dest=args.out
            dest.mkdir(parents=True,exist_ok=True)
            audio.setpos(round(begin*rate/1000))
            with wave.open(str(dest/'voice.wav'),'wb') as clip:
                clip.setparams(audio.getparams())
                clip.writeframes(audio.readframes(rate*args.seconds))
        (dest/'clip.srt').write_text('\n\n'.join(f'{i}\n{stamp(a-begin)} --> {stamp(b-begin)}\n{t}' for i,(_,a,b,t) in enumerate(cues,1))+'\n', encoding='utf-8')
        receipt=dict(source_audio=args.audio.name,audio_sha256=digest(args.audio),original_srt_sha256=digest(args.srt),start_ms=begin,end_ms=finish,cue_ids=[c[0] for c in cues],clip_audio_sha256=digest(dest/'voice.wav'),clip_srt_sha256=digest(dest/'clip.srt'))
        (dest/'source.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')


if __name__=='__main__':
    main()
