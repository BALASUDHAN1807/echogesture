/* Draws a sign as echoes of the hands along the path that they took. */
import { N_HAND, N_POSE, normalize, resample } from "./features.js";

export const COLORS = [[25, 181, 176], [255, 201, 60]]; // left hand, right hand
const GROUND = [9, 18, 41];
const HANDS = [N_POSE, N_POSE + N_HAND];
const ECHOES = 5;
const BONES = [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [5, 9, 10, 11, 12], [9, 13, 14, 15, 16], [13, 17, 18, 19, 20], [0, 17]];

/** The color at a given strength over the dark ground. Solid colors, so that crossing lines do not make spots. */
const faded = (color, strength) => `rgb(${color.map((v, i) => Math.round(GROUND[i] + (v - GROUND[i]) * strength)).join(" ")})`;

/** Each point as the mean of its neighbours, so that the tracker's small shakes disappear. */
const smooth = (points) => points.map((p, i) => {
  if (!p) return null;
  const near = points.slice(Math.max(i - 2, 0), i + 3).filter(Boolean);
  return [0, 1].map((axis) => Math.round(near.reduce((sum, q) => sum + q[axis], 0) / near.length));
});

/**
 * A sign as small whole numbers, ready to keep: for the left and the right hand, the path of the index finger
 * in 32 steps and the whole hand at 5 moments. Steps without that hand are null.
 */
export function traceOf(frames) {
  const steps = resample(normalize(frames));
  return HANDS.map((hand) => {
    const at = (f, point) => (f[(hand + point) * 3 + 2] ? [Math.round(f[(hand + point) * 3] * 100), Math.round(f[(hand + point) * 3 + 1] * 100)] : null);
    const seen = steps.flatMap((f, i) => (at(f, 0) ? [i] : []));
    const moments = seen.length ? Array.from({ length: ECHOES }, (_, i) => seen[Math.round(((i + 0.5) * (seen.length - 1)) / ECHOES)]) : [];
    return { path: smooth(steps.map((f) => at(f, 8))), echoes: [...new Set(moments)].map((step) => ({ step, points: Array.from({ length: N_HAND }, (_, p) => at(steps[step], p)) })) };
  });
}

/** Sets the canvas to its real size and clears it. */
function prepare(canvas) {
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  const [w, h] = [canvas.clientWidth, canvas.clientHeight];
  [canvas.width, canvas.height] = [Math.round(w * ratio), Math.round(h * ratio)];
  const c = canvas.getContext("2d");
  c.scale(ratio, ratio);
  c.lineCap = c.lineJoin = "round";
  return [c, w, h];
}

function stroke(c, points, color, width) {
  c.strokeStyle = color;
  c.lineWidth = width;
  c.beginPath();
  points.forEach((p, i) => (i ? c.lineTo(...p) : c.moveTo(...p)));
  c.stroke();
}

/** ``upTo`` from 0 to 1 draws only the first part, for drawing it bit by bit. */
export function drawTrace(canvas, trace, upTo = 1) {
  const [c, w, h] = prepare(canvas);
  const all = trace.flatMap(({ path, echoes }) => [...path, ...echoes.flatMap((e) => e.points)]).filter(Boolean);
  if (!all.length) return;
  const [xs, ys] = [all.map((p) => p[0]), all.map((p) => p[1])];
  const [left, right, top, bottom] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const pad = Math.min(w, h) * 0.12;
  const scale = Math.min((w - 2 * pad) / Math.max(right - left, 60), (h - 2 * pad) / Math.max(bottom - top, 60));
  // Mirrored, the way people see themselves
  const place = ([x, y]) => [w / 2 - (x - (left + right) / 2) * scale, h / 2 + (y - (top + bottom) / 2) * scale];
  const thick = Math.max(Math.min(w, h) / 75, 1);
  const steps = trace[0].path.length;
  const last = Math.floor(upTo * (steps - 1));
  trace.forEach(({ path }, side) => {
    for (let s = 1; s <= last; s++) if (path[s] && path[s - 1]) stroke(c, [place(path[s - 1]), place(path[s])], faded(COLORS[side], 0.2 + (0.35 * s) / steps), thick * 2.6);
  });
  trace.forEach(({ echoes }, side) => {
    echoes.forEach(({ step, points }, i) => {
      if (step > last || points.some((p) => !p)) return;
      const color = faded(COLORS[side], 0.25 + (0.75 * (i + 1)) / echoes.length);
      for (const bone of BONES) stroke(c, bone.map((p) => place(points[p])), color, i === echoes.length - 1 ? thick * 1.5 : thick);
    });
  });
}

/** The rings on the cover: the logo, drawn by two hands that open. Not a sign. */
export function drawRings(canvas, upTo = 1) {
  const [c, w, h] = prepare(canvas);
  const size = Math.min(w / 2.6, h / 2.3);
  const parts = 40;
  [-1, 1].forEach((side, hand) => {
    [0.38, 0.55, 0.72, 0.87, 1].forEach((radius, ring) => {
      const main = ring === 3;
      for (let i = 0; i < parts * upTo; i++) {
        const [a, b] = [i, i + 1].map((k) => Math.PI * (0.08 + (0.84 * k) / parts));
        const at = (angle) => [w / 2 + side * (size * 0.12 + size * radius * Math.sin(angle)), h / 2 - size * radius * Math.cos(angle)];
        stroke(c, [at(a), at(b)], faded(COLORS[hand], (main ? 1 : 0.5) * (0.3 + (0.7 * i) / parts)), size * (main ? 0.1 : 0.035));
      }
    });
  });
}
