import assert from "node:assert/strict";
import test from "node:test";
import { N_POINTS } from "../js/features.js";
import { SignDetector, advice } from "../js/detector.js";

/** A person with shoulders in place and, if ``hand`` is given, a right hand with its wrist there. */
function person(hand) {
  const f = new Float32Array(N_POINTS * 3);
  f.set([0.6, 0.4, 1], 3);
  f.set([0.4, 0.4, 1], 6);
  if (hand) for (let p = 28; p < 49; p++) f.set([hand[0], hand[1], 1], p * 3);
  return f;
}

/** Plays scenes of [milliseconds, function of time that gives a frame] at 20 pictures a second. */
function play(...scenes) {
  const detector = new SignDetector();
  const events = [];
  let time = 1000;
  for (const [length, make] of scenes) {
    for (let t = 0; t < length; t += 50, time += 50) {
      const event = detector.push(make(t), time);
      if (event) events.push(event === "start" ? "start" : event.length);
    }
  }
  return { events, detector };
}

const away = () => person();
const lap = () => person([0.45, 0.85]); // hands resting low in the picture
const wave = (t) => person([0.45 + 0.1 * Math.sin(t / 120), 0.4]);
const hold = () => person([0.45, 0.4]);

test("one sign between rests gives one start and one end", () => {
  const { events } = play([1000, away], [1500, wave], [1500, away]);
  assert.equal(events.length, 2);
  assert.equal(events[0], "start");
  assert.ok(events[1] >= 28 && events[1] <= 42, `${events[1]} frames`);
});
test("hands resting low in the picture are not a sign", () => assert.deepEqual(play([4000, lap]).events, []));
test("nobody in the picture is not a sign", () => assert.deepEqual(play([3000, () => new Float32Array(N_POINTS * 3)]).events, []));
test("holding still after moving ends the sign", () => assert.equal(play([500, away], [1200, wave], [2500, hold]).events.length, 2));
test("two signs with a rest between them are two signs", () => assert.equal(play([500, lap], [1200, wave], [900, lap], [1200, wave], [900, lap]).events.length, 4));
test("a flicker is thrown away", () => {
  assert.deepEqual(play([500, away], [250, wave], [1000, away]).events, ["start", 0]);
});
test("endless movement stops after five seconds", () => {
  const { events } = play([300, away], [5600, wave]);
  assert.equal(events[0], "start");
  assert.ok(events[1] <= 110);
});
test("losing the hand for a moment does not cut the sign in two", () => assert.equal(play([500, away], [700, wave], [250, away], [700, wave], [900, away]).events.length, 2));
test("a sign that moves only the fingers is seen, and it ends when they stop", () => {
  const tap = (t) => {
    const f = person([0.45, 0.4]);
    for (const tip of [4, 8, 12]) f[(28 + tip) * 3 + 1] += 0.03 * Math.sin(t / 60);
    return f;
  };
  assert.equal(play([1000, hold], [1000, tap], [1500, hold]).events.length, 2);
});
test("advice fits what went wrong", () => {
  assert.match(advice([]), /quick/);
  assert.match(advice(Array(20).fill(new Float32Array(N_POINTS * 3))), /shoulders/);
  assert.match(advice(Array(20).fill(person())), /hands inside/);
  assert.match(advice(Array(4).fill(hold())), /slow/);
});
