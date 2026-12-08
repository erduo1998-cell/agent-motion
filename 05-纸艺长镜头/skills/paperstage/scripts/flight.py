"""Inspect horizontal camera travel over director-selected fly-through windows."""
import argparse
import json
import math
from pathlib import Path


def measure(frames, fps, start, end):
    rows = [f for f in frames if start <= f['time'] < end]
    if len(rows) < 2:
        raise ValueError('A window needs at least two sampled frames')
    distance = aligned = forward = side = 0.0
    for a, b in zip(rows, rows[1:]):
        x, _, z = a['position']
        dx, dz = b['position'][0] - x, b['position'][2] - z
        step = math.hypot(dx, dz)
        vx, vz = a['target'][0] - x, a['target'][2] - z
        norm = math.hypot(vx, vz)
        # A straight-down opening has no ground-plane heading.
        if step < 1e-8 or norm < 1e-6:
            continue
        cosine = max(-1.0, min(1.0, (dx*vx + dz*vz) / (step*norm)))
        distance += step
        forward += step * cosine
        side += step * math.sqrt(max(0.0, 1 - cosine*cosine))
        if cosine >= math.cos(math.pi / 4):
            aligned += step
    return dict(start=start, end=end, sampled_seconds=round((len(rows)-1)/fps, 3),
                horizontal_path=round(distance, 3), signed_forward=round(forward, 3),
                lateral=round(side, 3),
                forward_cone_share=round(aligned/distance, 3) if distance else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('camera', type=Path)
    parser.add_argument('windows', nargs='+', help='Flight intervals in seconds, e.g. 2-4.5 9-12')
    args = parser.parse_args()
    data = json.loads(args.camera.read_text(encoding='utf-8'))
    reports = []
    for window in args.windows:
        try:
            start, end = map(float, window.split('-'))
            if not 0 <= start < end <= data['duration'] + .001:
                raise ValueError('Window outside the film')
            reports.append(measure(data['frames'], data['fps'], start, end))
        except ValueError as exc:
            parser.error(f'{window}: {exc}')
    print(json.dumps(reports, indent=2))


if __name__ == '__main__':
    main()
