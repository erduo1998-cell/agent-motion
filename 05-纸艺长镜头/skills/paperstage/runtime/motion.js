export function ease(start, end, time) {
  if (end <= start) throw new Error('ease: end must follow start');
  const u = Math.max(0, Math.min(1, (time - start) / (end - start)));
  return u * u * u * (u * (u * 6 - 15) + 10);
}

// Piecewise cubic Hermite interpolation. Limit per-coordinate slopes at turns,
// so the path passes through authored keys without overshooting an obstacle.
export function track(keys) {
  const scalar = typeof keys[0]?.[1] === 'number';
  const times = keys.map(k => k[0]);
  const points = keys.map(k => scalar ? [k[1]] : k[1]);
  if (!keys.length || keys.some((k, i) => !Number.isFinite(k[0]) ||
      (i && k[0] <= times[i - 1]) || !Array.isArray(points[i]) ||
      points[i].length !== points[0].length || !points[i].every(Number.isFinite))) {
    throw new Error('track expects an increasing list of [seconds, number or xyz array]');
  }
  const slope = (i, c) => (points[i + 1][c] - points[i][c]) / (times[i + 1] - times[i]);
  const deriv = points.map((p, i) => p.map((_, c) => {
    if (!i || i === points.length - 1) return 0;
    const a = slope(i - 1, c), b = slope(i, c);
    if (a * b <= 0) return 0;
    const prev = times[i] - times[i - 1], next = times[i + 1] - times[i];
    return 3 * (prev + next) / ((prev + 2 * next) / a + (next + 2 * prev) / b);
  }));
  const output = p => scalar ? p[0] : p.slice();
  return t => {
    if (t <= times[0]) return output(points[0]);
    let j = 1;
    while (j < times.length && t > times[j]) j++;
    if (j >= times.length) return output(points.at(-1));
    const i = j - 1, dt = times[j] - times[i], x = (t - times[i]) / dt;
    const a = x*x*(3-2*x), b = x*(1-x)*(1-x), c = x*x*(x-1);
    const p = points[i].map((v, k) => v + a*(points[j][k]-v) + dt*(b*deriv[i][k] + c*deriv[j][k]));
    return output(p);
  };
}
