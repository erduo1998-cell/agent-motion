"""Local, read-only flash triage. Decoded frame numbers are zero based, end exclusive."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np

CELLS = 32 * 18
MAX_SPAN = 4
AREA = .10                   # Fraction of tiles, not a pixel-accurate mask
STEP = 24                    # 8-bit RGB channel difference


def decode(path):
    """One decode. Preserve every displayed frame and its original presentation time."""
    path = Path(path).resolve(strict=True)
    probe = subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=nb_frames', '-of', 'json', str(path)])
    streams = json.loads(probe)['streams']
    if not streams:
        raise ValueError('没有视频轨')
    wanted = streams[0].get('nb_frames')
    with tempfile.TemporaryDirectory() as tmp:
        filt = ('scale=32:18:flags=area,format=rgb24,metadata=mode=add:key=scan:value=1,'
                'metadata=mode=print:key=scan:file=times.txt')
        buf = subprocess.check_output([
            'ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(path),
            '-map', '0:v:0', '-an', '-vf', filt, '-fps_mode', 'passthrough',
            '-f', 'rawvideo', '-'], cwd=tmp)
        stamps = (Path(tmp) / 'times.txt').read_text()
    frames = np.frombuffer(buf, np.uint8).reshape(-1, CELLS, 3)
    times = np.array([float(x) for x in re.findall(r'pts_time:(\S+)', stamps)])
    if (len(times) != len(frames) or len(times) < 3 or not np.isfinite(times).all()
            or np.any(np.diff(times) <= 0)
            or (wanted not in (None, 'N/A') and int(wanted) != len(times))):
        raise ValueError('时码、解码帧数或片长异常，未完成检查')
    return frames, times - times[0]


def plans(data, name, count):
    """An explicit expected colour for an exact interval, never a transition-wide mute."""
    if data is None:
        return {}
    if (not isinstance(data, dict) or data.get('video') != name or data.get('frames') != count
            or not isinstance(data.get('events'), list)):
        raise ValueError('闪光计划必须来自同名、同帧数的当前版本')
    result = {}
    for row in data['events']:
        if not isinstance(row, dict):
            raise ValueError('闪光记录须为对象')
        i, j = row.get('start'), row.get('end')
        rgb, why = row.get('rgb'), row.get('reason')
        if not (type(i) is type(j) is int and 0 <= i < j <= count and j-i <= MAX_SPAN
                and isinstance(rgb, list) and len(rgb) == 3
                and all(type(n) is int and 0 <= n <= 255 for n in rgb)
                and isinstance(why, str) and why.strip() and (i,j) not in result):
            raise ValueError('计划需准确的短区间、峰值目标 RGB 和设计用途，不接受整段豁免')
        result[i,j] = row
    return result


def distance(a, b):
    return np.abs(a-b).max(axis=-1)


def candidate(x, i, j):
    # Before/after must agree spatially, even if individual channels or regions differ.
    a, b = x[i-1], x[j]
    drift = distance(a,b)
    if drift.mean() > 13 or (drift >= STEP).mean() > .15:
        return
    middle = x[i:j]
    # Only changes OUTSIDE the endpoint envelope can be an excursion. This
    # naturally discards monotone easing, even with an extremely abrupt first step.
    over = np.maximum(middle-np.maximum(a,b), np.minimum(a,b)-middle).max(axis=-1)
    peak = int(over.clip(0,None).mean(axis=1).argmax())
    mask = (over[peak] >= STEP) & (over[peak] > 2*drift + 6)
    if mask.mean() < AREA:
        return
    amps = over[:,mask].clip(0,None).mean(axis=1)
    power = amps[peak]
    # Stable shoulders, continuous excursion, and one sudden edge. Permit
    # a glitch that decays over a few frames instead of snapping back at once.
    if (min(amps) < max(5, .095*power) or max(amps[0],amps[-1]) < .73*power
            or (np.diff(amps[:peak+1]) < -.18*power).any()
            or (np.diff(amps[peak:]) > .18*power).any()):
        return
    for outside, ref in ((i-2,a),(j+1,b)):
        if 0 <= outside < len(x) and distance(x[outside],ref)[mask].mean() > .27*power:
            return
    # A bright/dark/colour jump may leave the global average luma unchanged.
    rgb = middle[peak,mask]
    delta = rgb - (a[mask]+b[mask])*.5
    direction = delta.mean(axis=0)
    if np.ptp(direction) > max(20, .60 * power):
        y = direction @ np.array([.2126,.7152,.0722])
        label = '变色' + ('变暗' if y < -18 else '变亮' if y > 18 else '')
    elif abs(direction.mean()) < .35*power:
        label = '局部画面突变'
    else:
        label = '变亮' if direction.mean() > 0 else '变暗'
    score = mask.mean() * (power - drift[mask].mean())
    return score, dict(start=i, end=j, peak=i+peak, kind=label,
                       area_pct=round(float(mask.mean()*100),1),
                       peak_rgb=np.median(rgb,axis=0).round().astype(int).tolist(),
                       jump=round(float(power),1),
                       return_diff=round(float(drift[mask].mean()),1)), mask


def matches(x, row, mask, cue):
    # A planned white flash can still contain a stray red frame. Check the
    # intermediate colours as well as the peak, never just the time interval.
    i, j = row['start'], row['end']
    target = np.asarray(cue['rgb'])
    if (distance(x[row['peak'],mask], target) > 32).mean() > .10:
        return False
    base = .5*(x[i-1] + x[j])
    ray = target - base
    length2 = (ray*ray).sum(axis=1).clip(1,None)
    for frame in x[i:j]:
        t = (((frame-base)*ray).sum(axis=1)/length2).clip(0,1)
        if (distance(frame, base+t[:,None]*ray) > 32).mean() >= .08:
            return False
    return True


def inspect(frames, times, expected=None):
    expected = expected or {}
    x = frames.astype(np.int16, copy=False)
    # Vectorised screening. Only test windows whose entry or exit is abrupt.
    edges = []
    for offset in range(0, len(x)-1, 1024):
        chunk = x[offset:offset+1025]
        steps = distance(chunk[1:],chunk[:-1])
        edges.extend((np.flatnonzero((steps >= 17).mean(axis=1) >= AREA) + offset + 1).tolist())
    windows = set()
    for edge in edges:
        for length in range(1, MAX_SPAN+1):
            for i in (edge, edge-length):
                if 1 <= i and i+length < len(x):
                    windows.add((i,i+length))
    hits = []
    for i,j in sorted(windows):
        item = candidate(x,i,j)
        if item:
            hits.append(item)
    # Use the strongest window once per pulse, preserve adjacent distinct events.
    accepted = []
    covered = set()
    for _, row, mask in sorted(hits, key=lambda v: -v[0]):
        i,j = row['start'], row['end']
        if not covered.isdisjoint(range(i,j)):
            continue
        covered.update(range(i,j))
        row.update(seconds=round(float(times[i]),6), end_seconds=round(float(times[j]),6),
                   status='待核对')
        cue = expected.get((i,j))
        if cue and matches(x,row,mask,cue):
            row.update(status='符合计划', reason=cue['reason'])
        accepted.append(row)
    return sorted(accepted, key=lambda v: v['start'])


def scan(path, plan=None):
    frames, times = decode(path)
    name = Path(path).name
    events = inspect(frames, times, plans(plan,name,len(times)))
    return dict(video=name, frames=len(frames), review=sum(e['status']=='待核对' for e in events),
                events=events, scope='检查前后相似的 1–4 帧短跳。仅提供线索，未判定故障。')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path)
    p.add_argument('--plan',type=Path,help='可选的有意闪光记录')
    args = p.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding='utf-8')) if args.plan else None
        print(json.dumps(scan(args.video,plan),ensure_ascii=False,indent=2))
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        p.error(str(exc))
