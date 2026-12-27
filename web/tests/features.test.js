/* The browser must give the same numbers as src/features.py. reference.json was written by tests/make_reference.py. */
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import * as ort from "onnxruntime-web";
import { MODEL_DIM, N_POINTS, framesToInput, toFrame } from "../js/features.js";
import { SignModel } from "../js/model.js";

const cases = JSON.parse(await readFile(new URL("reference.json", import.meta.url)));
const models = new URL("../../src/models/", import.meta.url);
const model = new SignModel(
  ort,
  await ort.InferenceSession.create(await readFile(new URL("echogesture_int8.onnx", models))),
  JSON.parse(await readFile(new URL("classes.json", models))),
);

for (const c of cases) {
  const frames = c.frames.map((f) => Float32Array.from(f));
  test(`same model input as Python: ${c.name}`, () => {
    const input = framesToInput(frames);
    assert.equal(input.length, 32 * MODEL_DIM);
    let worst = 0;
    c.input.forEach((want, i) => {
      const step = Math.floor(i / MODEL_DIM) * 5;
      worst = Math.max(worst, Math.abs(input[step * MODEL_DIM + (i % MODEL_DIM)] - want));
    });
    assert.ok(worst < 0.002, `largest difference ${worst}`);
  });
  test(`same word as Python: ${c.name}`, async () => {
    const [best] = await model.read(frames);
    assert.equal(best.word, model.words[c.top]);
    assert.ok(Math.abs(best.chance - c.chance) < 0.02, `${best.chance} and ${c.chance}`);
  });
}

test("a MediaPipe result without hands becomes a frame without hands", () => {
  const frame = toFrame({ poseLandmarks: Array.from({ length: 33 }, (_, i) => ({ x: 0.5, y: 0.25, visibility: i < 13 ? 0.9 : 0.1 })) }, 2);
  assert.equal(frame.length, N_POINTS * 3);
  assert.deepEqual([...frame.slice(0, 3)], [1, 0.25, 1]);
  assert.equal(frame[3 * 3 + 2], 0); // an elbow that cannot be seen clearly
  assert.ok(frame.slice(7 * 3).every((v) => v === 0));
});
