"""Insert a rendered picture at subtitle cue boundaries, keeping the host's sound."""
import argparse
import json
import os
import re
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

def inspect(path):
    cmd = ['ffprobe','-v','error','-select_streams','v:0','-count_frames',
           '-show_entries','stream=width,height,avg_frame_rate,r_frame_rate,nb_read_frames,sample_aspect_ratio',
           '-of','json',str(path)]
    data = json.loads(subprocess.check_output(cmd))['streams']
    if not data:
        raise ValueError('A video stream is required.')
    stream = data[0]
    fps = Fraction(stream['avg_frame_rate'])
    if fps <= 0 or fps != Fraction(stream['r_frame_rate']):
        raise ValueError('Export a constant frame rate master for this handoff.')
    if stream.get('sample_aspect_ratio','1:1') not in ('1:1','N/A'):
        raise ValueError('Export the handoff with square pixels.')
    return stream['width'], stream['height'], int(stream['nb_read_frames']), fps

TIMECODE = r'(\d{2,}):(\d\d):(\d\d)[,.](\d{3})'
def stamp(fields):
    hour, minute, second, ms = map(int, fields)
    if minute>59 or second>59:
        raise ValueError('Invalid subtitle timestamp.')
    return Fraction(((hour*60+minute)*60+second)*1000+ms,1000)

def read_window(path,first,last):
    cues = {}
    for block in re.split(r'\n\s*\n',path.read_text(encoding='utf-8-sig').strip()):
        lines=block.splitlines()
        if len(lines)<2 or not lines[0].strip().isdigit():
            raise ValueError('Expected numbered SRT cues.')
        number=int(lines[0].strip())
        match=re.fullmatch(TIMECODE+r'\s+-->\s+'+TIMECODE+r'(?:\s+.*)?',lines[1].strip())
        if number in cues or not match:
            raise ValueError('Duplicate cue number or malformed time range.')
        cues[number]=(stamp(match.groups()[:4]),stamp(match.groups()[4:]))
    if first not in cues or last not in cues or last<first:
        raise ValueError('Requested cues are not present in sequence.')
    return cues[first][0],cues[last][1]

def ceil(value):
    return -(-value.numerator//value.denominator)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('host','srt','insert','output'):
        p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--first',required=True,type=int)
    p.add_argument('--last',required=True,type=int)
    a=p.parse_args()
    if a.output.exists():
        raise ValueError('Choose a new output file.')
    width,height,n,fps=inspect(a.host)
    if width%2 or height%2:
        raise ValueError('Use an even-sized master for H.264.')
    _,_,patch_frames,patch_fps=inspect(a.insert)
    start,end=read_window(a.srt,a.first,a.last)
    lo,hi=ceil(start*fps),ceil(end*fps)
    if not 0<=lo<hi<=n or Fraction(patch_frames,patch_fps)<Fraction(hi-lo,fps):
        raise ValueError('Cue range exceeds the available host or insert.')
    # Both streams use the host time base so frame numbers retain their meaning.
    rate=f'{fps.numerator}/{fps.denominator}'
    common=f'fps={rate},settb={fps.denominator}/{fps.numerator}'
    graph=(f'[0:v:0]{common},setpts=N[base];'
           f'[1:v:0]{common},scale={width}:{height}:force_original_aspect_ratio=decrease,'
           f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,trim=end_frame={hi-lo},setpts=N+{lo}[patch];'
           f"[base][patch]overlay=eof_action=pass:repeatlast=0:enable='between(n,{lo},{hi-1})'[picture]")
    audio = subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0',
        '-show_entries','stream=codec_name','-of','default=nw=1:nk=1',str(a.host)],text=True).strip()
    audio_codec = 'copy' if audio == 'aac' else 'aac'
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        result=Path(tmp)/'composition.mp4'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(a.host),'-i',str(a.insert),
            '-filter_complex',graph,'-map','[picture]','-map','0:a:0?','-map_metadata','-1','-map_chapters','-1',
            '-c:v','libx264','-pix_fmt','yuv420p','-c:a',audio_codec,'-movflags','+faststart',str(result)],check=True)
        if inspect(result)[2]!=n:
            raise ValueError('Frame count changed during assembly.')
        os.link(result,a.output)
    print(f'{a.output} | [{lo}, {hi}) at {rate} fps | host sound retained')

if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
