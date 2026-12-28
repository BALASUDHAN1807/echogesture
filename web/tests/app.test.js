import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { Progress, nextWord } from "../js/store.js";
import { moveTo, openVideo } from "../js/video.js";
import { traceOf } from "../js/trace.js";
import { SURE, judge } from "../js/verdict.js";

const KEY = "echogesture-words";
const guesses = (...pairs) => pairs.map(([word, chance]) => ({ word, chance }));
const memory = (start) => { const kept = { ...start }; return { kept, getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; } }; };

test("the right word, clearly signed, is a yes", () => assert.deepEqual(judge(guesses(["BOOK", 0.8], ["GO", 0.1]), "BOOK", "").word, "BOOK"));
test("the right word below the limit is not a yes", () => {
  const verdict = judge(guesses(["BOOK", SURE - 0.01], ["GO", 0.1]), "BOOK", "tip");
  assert.equal(verdict.kind, "unsure");
  assert.equal(verdict.word, null);
});
test("another word, clearly signed, is named", () => assert.match(judge(guesses(["GO", 0.9], ["EAT", 0.05], ["TELL", 0.02], ["BOOK", 0.01]), "BOOK", "").title, /looked like Go/));
test("no clear word gives advice and no guess in the title", () => assert.deepEqual(judge(guesses(["GO", 0.1], ["BOOK", 0.05]), null, "tip"), { kind: "unsure", title: "I'm not sure about that one", detail: "tip", word: null }));

test("progress survives a visit, and damaged or strange data is ignored", () => {
  const store = memory();
  new Progress(["BOOK", "GO"], store, KEY).add("BOOK", traceOf([new Float32Array(147), new Float32Array(147)]));
  assert.equal(new Progress(["BOOK", "GO"], store, KEY).count, 1);
  for (const bad of ["{oops", "null", "[1]", '{"HACK":[[],[]],"GO":"x"}']) assert.equal(new Progress(["BOOK", "GO"], memory({ [KEY]: bad }), KEY).count, 0);
  assert.doesNotThrow(() => new Progress(["GO"], { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); } }, KEY).add("GO", [[], []]));
});
test("the next word is an easy one until those are done, and never the same again", () => {
  const progress = new Progress(["A", "B", "C", "D"], memory(), KEY);
  const lists = { easy: ["A", "B"], hard: ["D"] };
  const words = ["A", "B", "C", "D"];
  assert.equal(nextWord(words, lists, progress, "A"), "B");
  progress.add("A", []);
  progress.add("B", []);
  assert.equal(nextWord(words, lists, progress, "B"), "C");
  progress.add("C", []);
  assert.equal(nextWord(words, lists, progress, "C"), "D");
  progress.add("D", []);
  assert.notEqual(nextWord(words, lists, progress, "D"), "D");
});
test("a drawing without hands has no points", () => assert.ok(traceOf([new Float32Array(147), new Float32Array(147)]).every(({ path, echoes }) => path.length === 32 && path.every((p) => p === null) && !echoes.length)));
test("a drawing keeps the path and five echoes of a hand", () => {
  const frames = Array.from({ length: 40 }, (_, t) => {
    const f = new Float32Array(147);
    f.set([0.6, 0.4, 1, 0.4, 0.4, 1], 3);
    for (let p = 28; p < 49; p++) f.set([0.4 + t / 200, 0.4 + p / 500, 1], p * 3);
    return f;
  });
  const [left, right] = traceOf(frames);
  assert.equal(left.echoes.length, 0);
  assert.equal(right.echoes.length, 5);
  assert.ok(right.path.every(Boolean) && right.path.at(-1)[0] > right.path[0][0]);
  assert.ok(JSON.stringify([left, right]).length < 3000);
});
test("each language keeps its own progress, also for words that both have", () => {
  const store = memory();
  new Progress(["DOG"], store, KEY).add("DOG", traceOf([new Float32Array(147), new Float32Array(147)]));
  const other = new Progress(["DOG"], store, "echogesture-words-isl");
  assert.equal(other.count, 0);
  other.clear();
  assert.equal(new Progress(["DOG"], store, KEY).count, 1);
});

for (const [event, there] of [["seeked", true], ["error", false], ["emptied", false], [null, false]]) {
  test(`a video that ${event ? `says "${event}"` : "says nothing"} never leaves the app waiting`, async () => {
    const video = new EventTarget();
    if (event) setTimeout(() => video.dispatchEvent(new Event(event)), 5);
    assert.equal(await moveTo(video, 1.5, 40), there);
    assert.equal(video.currentTime, 1.5);
  });
}

/** Answers a new address with one event, or not at all, and finds its real length when someone goes past the end. */
class FakeVideo extends EventTarget {
  constructor(answer, duration) { super(); Object.assign(this, { answer, length: duration, duration: NaN, error: null }); }
  later(event, change = () => {}) { setTimeout(() => { change(); this.dispatchEvent(new Event(event)); }, 5); }
  set src(_) { if (this.answer) this.later(this.answer, () => { this.duration = this.length; }); }
  set currentTime(time) { this.later("seeked", () => { if (time > this.duration || this.duration === Infinity) this.duration = 2.5; }); }
}
test("opening a file ends in yes or no, never in waiting", async () => {
  assert.equal(await openVideo(new FakeVideo("loadedmetadata", 2), "a", 60), true);
  assert.equal(await openVideo(new FakeVideo("error"), "a", 60), false);
  assert.equal(await openVideo(new FakeVideo(null), "a", 60), false);
});
test("a video that doesn't say how long it is gets measured", async () => {
  const video = new FakeVideo("loadedmetadata", Infinity);
  assert.equal(await openVideo(video, "a", 60), true);
  assert.equal(video.duration, 2.5);
});

const { languages } = JSON.parse(await readFile(new URL("../settings.json", import.meta.url)));
const folders = { asl: "../../src/models/", isl: "../../src/models/isl/" };
for (const [id, language] of Object.entries(languages)) {
  test(`${id}: every word has a name of its own, and the easy and hard lists only hold words that the model knows`, async () => {
    const words = JSON.parse(await readFile(new URL(folders[id] + language.classes, import.meta.url)));
    assert.equal(new Set(words).size, words.length);
    assert.ok(words.every((w) => w && w === w.toUpperCase()));
    assert.deepEqual([...language.easy, ...language.hard].filter((w) => !words.includes(w)), []);
    assert.match(language.help, /^https:\/\/.*\{word\}/);
  });
}
test("people who used the app before keep their progress", () => assert.equal(languages.asl.progress, KEY));
test("the languages share no model, word list or progress", () => {
  for (const part of ["model", "classes", "progress", "help"]) assert.equal(new Set(Object.values(languages).map((l) => l[part])).size, Object.keys(languages).length);
});
