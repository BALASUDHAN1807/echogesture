/*
 * Turns body and hand points into the numbers that the model reads.
 * The same maths as src/features.py. tests/features.test.js checks that both give the same result.
 *
 * A frame is a Float32Array of 49 points x 3 values (x, y, present):
 * 7 body points, then 21 points of the signer's left hand, then 21 of the right hand.
 */
export const STEPS = 32;
export const POSE_IDS = [0, 11, 12, 13, 14, 15, 16]; // nose, shoulders, elbows, wrists
export const N_POSE = POSE_IDS.length;
export const N_HAND = 21;
export const N_POINTS = N_POSE + 2 * N_HAND;
export const MODEL_DIM = N_POINTS * 2 + 2 * N_HAND * 2 + (N_POSE + 2) + N_POINTS * 2;
const MIN_VISIBILITY = 0.5;
const VELOCITY_GAIN = 4;
const HANDS = [N_POSE, N_POSE + N_HAND];

/** One MediaPipe result as a frame. x is multiplied by the picture's shape, so distances are true. */
export function toFrame(result, aspect) {
  const frame = new Float32Array(N_POINTS * 3);
  const put = (point, landmark) => frame.set([landmark.x * aspect, landmark.y, 1], point * 3);
  if (result.poseLandmarks) {
    POSE_IDS.forEach((id, j) => {
      const landmark = result.poseLandmarks[id];
      if (landmark.visibility >= MIN_VISIBILITY) put(j, landmark);
    });
  }
  [result.leftHandLandmarks, result.rightHandLandmarks].forEach((hand, h) => hand?.forEach((landmark, i) => put(HANDS[h] + i, landmark)));
  return frame;
}

const median = (values) => {
  const sorted = Float64Array.from(values).sort();
  const half = sorted.length >> 1;
  return sorted.length % 2 ? sorted[half] : (sorted[half - 1] + sorted[half]) / 2;
};

/** Rounds like numpy: a half goes to the even number. */
const round = (v) => {
  const floor = Math.floor(v);
  const rest = v - floor;
  return rest < 0.5 ? floor : rest > 0.5 ? floor + 1 : floor + (floor % 2);
};

/** Moves every frame to the middle of the shoulders and makes size and tilt the same for everyone. */
export function normalize(frames) {
  const shoulders = frames.map((f) => {
    const dx = f[3] - f[6];
    const dy = f[4] - f[7];
    return { dx, dy, width: Math.hypot(dx, dy), good: f[5] > 0 && f[8] > 0 && Math.hypot(dx, dy) > 1e-4 };
  });
  const good = shoulders.flatMap((s, i) => (s.good ? [i] : []));
  let scale = 0.35;
  let angle = 0;
  let origin;
  if (good.length) {
    scale = median(good.map((i) => shoulders[i].width));
    angle = Math.atan2(median(good.map((i) => shoulders[i].dy)), median(good.map((i) => shoulders[i].dx)));
    origin = (i) => {
      const f = frames[good.reduce((best, k) => (Math.abs(i - k) < Math.abs(i - best) ? k : best))];
      return [(f[3] + f[6]) / 2, (f[4] + f[7]) / 2];
    };
  } else {
    let [x, y, n] = [0, 0, 0];
    for (const f of frames) for (let p = 0; p < f.length; p += 3) if (f[p + 2]) [x, y, n] = [x + f[p], y + f[p + 1], n + 1];
    origin = () => (n ? [x / n, y / n] : [0, 0]);
  }
  const cos = Math.cos(-angle);
  const sin = Math.sin(-angle);
  return frames.map((f, i) => {
    const [ox, oy] = origin(i);
    const out = new Float32Array(f.length);
    for (let p = 0; p < f.length; p += 3) {
      if (!f[p + 2]) continue;
      const x = (f[p] - ox) / scale;
      const y = (f[p + 1] - oy) / scale;
      out.set([x * cos - y * sin, x * sin + y * cos, 1], p);
    }
    return out;
  });
}

/** Picks 32 frames, evenly spread over the sign. */
export function resample(frames, steps = STEPS) {
  return Array.from({ length: steps }, (_, i) => frames[round((i * (frames.length - 1)) / (steps - 1))]);
}

/** 32 normalized frames as the model's input: places, hand shapes, what was seen, and speed. */
export function toModelInput(frames) {
  const input = new Float32Array(frames.length * MODEL_DIM);
  frames.forEach((f, t) => {
    let at = t * MODEL_DIM;
    const add = (v) => { input[at++] = Math.max(-8, Math.min(8, v)); };
    for (let p = 0; p < N_POINTS; p++) { add(f[p * 3]); add(f[p * 3 + 1]); }
    for (const hand of HANDS) {
      const [wrist, middle] = [hand * 3, (hand + 9) * 3];
      const palm = Math.max(Math.hypot(f[middle] - f[wrist], f[middle + 1] - f[wrist + 1]), 1e-3);
      for (let p = hand; p < hand + N_HAND; p++) {
        const seen = f[p * 3 + 2];
        add(((f[p * 3] - f[wrist]) / palm) * seen);
        add(((f[p * 3 + 1] - f[wrist + 1]) / palm) * seen);
      }
    }
    for (let p = 0; p < N_POSE; p++) add(f[p * 3 + 2]);
    for (const hand of HANDS) add(f[hand * 3 + 2]);
    const last = frames[t - 1];
    for (let p = 0; p < N_POINTS; p++) {
      const both = last ? f[p * 3 + 2] * last[p * 3 + 2] : 0;
      add(both ? (f[p * 3] - last[p * 3]) * VELOCITY_GAIN : 0);
      add(both ? (f[p * 3 + 1] - last[p * 3 + 1]) * VELOCITY_GAIN : 0);
    }
  });
  return input;
}

export const framesToInput = (frames) => toModelInput(resample(normalize(frames)));
