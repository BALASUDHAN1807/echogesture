/*
 * Decides when a sign starts and ends in live video: it starts when a hand comes up and ends when the hands
 * go down, leave the picture, or stop moving.
 */
import { N_POSE, N_HAND } from "./features.js";

const HANDS = [N_POSE, N_POSE + N_HAND];
const RAISED = 1.5; // a hand counts as up when its wrist is less than this many shoulder widths below the shoulders
// Slower than this is standing still, in shoulder widths per second. Fingers get more room, because the tracker shakes a little there
const STILL = { wrist: 0.35, finger: 0.45 };
const TIPS = [4, 8, 12, 16, 20];
export const TIMES = { start: 120, down: 450, still: 900, before: 250, shortest: 350, longest: 5000 }; // milliseconds

const seen = (frame, point) => frame[point * 3 + 2] > 0;

/** Each hand's wrist and fingertips, measured from the shoulders, and whether the hand is up. */
function readHands(frame) {
  const shoulders = seen(frame, 1) && seen(frame, 2);
  const width = shoulders ? Math.max(Math.hypot(frame[3] - frame[6], frame[4] - frame[7]), 0.05) : 0.35;
  const top = shoulders ? (frame[4] + frame[7]) / 2 : 0;
  return HANDS.map((hand) => {
    if (!seen(frame, hand)) return null;
    const at = (point) => [frame[(hand + point) * 3] / width, (frame[(hand + point) * 3 + 1] - top) / width];
    const wrist = at(0);
    return { wrist, tips: TIPS.map(at), up: !shoulders || wrist[1] < RAISED };
  });
}

/** Whether a hand moved between two pictures. Some signs, like "no", move only the fingers. */
function hasMoved(hand, before, seconds) {
  if (!before) return true;
  const speed = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) / seconds;
  return speed(hand.wrist, before.wrist) > STILL.wrist || hand.tips.filter((tip, i) => speed(tip, before.tips[i]) > STILL.finger).length >= 2;
}

export class SignDetector {
  signing = false;
  #recent = []; // the last moments before a sign starts
  #sign = [];
  #upSince = null;
  #began = 0;
  #lastUp = 0;
  #lastMove = 0;
  #last = null;

  /** Gives "start" when a sign begins, the frames of the sign when it ends, and null in between. */
  push(frame, time) {
    const now = readHands(frame);
    const up = now.some((hand) => hand?.up);
    if (this.#last) {
      const seconds = Math.max((time - this.#last.time) / 1000, 0.001);
      if (now.some((hand, i) => hand?.up && hasMoved(hand, this.#last.hands[i], seconds))) this.#lastMove = time;
    }
    this.#last = { hands: now, time };
    if (up) this.#lastUp = time;
    this.#upSince = up ? (this.#upSince ?? time) : null;

    if (!this.signing) {
      this.#recent.push({ frame, time });
      if (up && time - this.#upSince >= TIMES.start && this.#lastMove >= this.#upSince) {
        this.signing = true;
        this.#began = this.#upSince;
        this.#sign = this.#recent.filter((r) => r.time >= this.#upSince - TIMES.before);
        this.#recent = [];
        return "start";
      }
      while (this.#recent.length && time - this.#recent[0].time > 1500) this.#recent.shift();
      return null;
    }

    this.#sign.push({ frame, time });
    const start = this.#sign[0].time;
    const down = time - this.#lastUp >= TIMES.down;
    const still = time - this.#lastMove >= TIMES.still;
    if (down || still || time - start >= TIMES.longest) return this.stop(down ? this.#lastUp + TIMES.before : still ? this.#lastMove + TIMES.before : time);
    return null;
  }

  /** Ends the sign now. Gives its frames, or an empty list when it was too short to be a sign. */
  stop(end = Infinity) {
    const sign = this.#sign.filter((s) => s.time <= end);
    this.signing = false;
    this.#sign = [];
    this.#upSince = null;
    const long = sign.length > 1 && this.#lastUp - this.#began >= TIMES.shortest;
    return long ? sign.map((s) => s.frame) : [];
  }
}

/** What to tell someone when the app could not read a sign, from what the camera saw. */
export function advice(frames) {
  if (!frames.length) return "That was very quick. Sign a little slower.";
  const share = (test) => frames.filter(test).length / frames.length;
  if (share((f) => seen(f, 1) && seen(f, 2)) < 0.6) return "Move back a little, so the camera sees both shoulders.";
  if (share((f) => HANDS.some((h) => seen(f, h))) < 0.5) return "Keep your hands inside the picture and try brighter light.";
  if (frames.length < 8) return "This device is a bit slow, so sign more slowly.";
  return "Start with your hands down, make the sign once, then lower them.";
}
