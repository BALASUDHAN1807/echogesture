import { SignDetector, advice } from "./detector.js";
import { SignModel } from "./model.js";
import { STEPS } from "./features.js";
import { Tracker } from "./tracker.js";
import { COLORS, drawRings, drawTrace, traceOf } from "./trace.js";
import { judge, name } from "./verdict.js";
import { Progress, nextWord } from "./store.js";

const $ = (id) => document.getElementById(id);
const [main, stage, video, overlay, cover, camera] = ["main", "stage", "video", "overlay", "cover", "camera"].map($);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const settings = await (await fetch("settings.json")).json();
let storage = null;
try { storage = window.localStorage; } catch { /* blocked by the browser */ }
const words = settings.words;
const progress = new Progress(words, storage ?? { getItem: () => null, setItem() {} });

let view = "practise";
let target = null;
let engine = null; // the tracker and the model, once they are loaded
let stream = null;
let busy = false; // reading a sign or a file
let timer = null; // a sign that is recorded with the timer
let line = [];
let answered = -Infinity; // when the last answer came

// ---------------------------------------------------------------- small helpers
const say = (text) => { if ($("status").textContent !== text) $("status").textContent = text; };
const state = (now) => { stage.dataset.state = now; };
const READY = "Ready. Make the sign, then lower your hands.";
const SLOW = "This device is slow, so it can miss signs. Use the 3-second timer and sign slowly.";
const SLOWEST = 4; // pictures a second. Below this the start of a sign is often missed

function choose(word) {
  target = word;
  $("target").textContent = name(word);
  $("hard").hidden = !settings.hard.includes(word);
  $("how").href = `https://www.signasl.org/sign/${word.toLowerCase()}`;
  $("result").hidden = true;
}

function show(next) {
  view = main.dataset.view = next;
  for (const button of document.querySelectorAll("nav button")) button.setAttribute("aria-pressed", button.dataset.view === next);
  $("result").hidden = true;
  if (next === "words") listWords();
}

// ---------------------------------------------------------------- loading the tracker and the model
async function load() {
  if (engine) return engine;
  const bar = $("progress");
  $("cover-message").textContent = `Getting the sign reader ready. It's about ${settings.megabytes} MB, only the first time.`;
  bar.hidden = false;
  bar.value = 0;
  const base = new URL(`vendor/${settings.version}/`, document.baseURI).href;
  const ort = await import(`${base}ort.wasm.min.mjs`);
  ort.env.wasm.wasmPaths = base;
  ort.env.wasm.numThreads = 1;
  const [tracker, model] = await Promise.all([Tracker.load(base, settings.sizes, (part) => { bar.value = part; }), SignModel.load(ort, base)]);
  bar.hidden = true;
  engine = { tracker, model };
  return engine;
}

function trouble(message) {
  turnOff();
  $("cover-message").textContent = message;
  $("progress").hidden = true;
}

function hold(on) {
  busy = on;
  camera.disabled = on;
  $("file").disabled = on;
}

const LOADING_FAILED = "The sign reader didn't load. Check your internet connection and try again.";

// ---------------------------------------------------------------- the camera
const CAMERA_ERRORS = {
  NotAllowedError: "The browser blocked the camera. Allow it for this page (look for the camera icon near the address), then try again.",
  NotFoundError: "No camera was found. Connect one, or use a video file.",
  NotReadableError: "Another app is using the camera. Close it, then try again.",
};

async function turnOn() {
  hold(true);
  try {
    if (!navigator.mediaDevices?.getUserMedia) return trouble("This browser can't use a camera here. Try a newer browser, or use a video file.");
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } } });
    } catch (error) {
      return trouble(CAMERA_ERRORS[error.name] ?? "The camera didn't start. Try again, or use a video file.");
    }
    try {
      await load();
    } catch (error) {
      console.error(error);
      return trouble(LOADING_FAILED);
    }
    if (!stream) return undefined; // turned off while loading
    stream.getVideoTracks()[0].addEventListener("ended", () => trouble("The camera stopped. Turn it on again to go on."));
    video.srcObject = stream;
    await video.play();
    stage.classList.remove("plain");
    stage.style.aspectRatio = `${video.videoWidth} / ${video.videoHeight}`;
    engine.tracker.reset();
    cover.hidden = true;
    $("strip").hidden = false;
    say(READY);
    watch(stream);
  } finally {
    hold(false);
  }
  return undefined;
}

function turnOff() {
  stream?.getTracks().forEach((track) => track.stop());
  stream = timer = null;
  video.srcObject = null;
  video.removeAttribute("src");
  stage.style.aspectRatio = "";
  overlay.getContext("2d").clearRect(0, 0, overlay.width, overlay.height);
  cover.hidden = false;
  $("strip").hidden = $("count").hidden = true;
  $("cover-message").textContent = "The camera is off.";
  state("idle");
}

const nextPicture = () => new Promise((resolve) => {
  if (document.hidden) setTimeout(resolve, 250);
  else requestAnimationFrame(resolve);
});

/** Reads picture after picture until the camera is turned off. */
async function watch(mine) {
  const detector = new SignDetector();
  const trail = [];
  const times = []; // when the last pictures were read
  while (stream === mine) {
    await nextPicture();
    if (stream !== mine) break;
    if (document.hidden || view === "words" || video.readyState < 2) continue;
    let frame;
    try {
      frame = await engine.tracker.read(video);
    } catch (error) {
      console.error(error);
      trouble("The hand tracker stopped. Reload the page and try again.");
      break;
    }
    if (stream !== mine) break;
    const now = performance.now();
    trail.push({ frame, now });
    times.push(now);
    if (times.length > 12) times.shift();
    const slow = times.length === 12 && 11000 / (now - times[0]) < SLOWEST;
    while (now - trail[0].now > 900) trail.shift();
    paint(trail);
    if (timer) {
      if (now >= timer.start) timer.frames.push(frame);
      if (now >= timer.start + 3000) {
        const { frames } = timer;
        timer = null;
        await finish(frames);
      }
      continue;
    }
    const event = detector.push(frame, now);
    if (event === "start") {
      state("signing");
      say("Watching your sign");
    } else if (event) {
      await finish(event);
    } else if (!detector.signing && now - answered > 2500) {
      say(frame[5] && frame[8] ? (slow ? SLOW : READY) : "Move back until the camera sees your head and both shoulders.");
    }
  }
}

/** The live trail of the fingertips over the camera picture. */
function paint(trail) {
  const [w, h] = [video.videoWidth, video.videoHeight];
  if (overlay.width !== w) [overlay.width, overlay.height] = [w, h];
  const c = overlay.getContext("2d");
  c.clearRect(0, 0, w, h);
  c.lineCap = "round";
  [7, 28].forEach((hand, side) => {
    c.strokeStyle = `rgb(${COLORS[side].join(" ")})`;
    for (const tip of [4, 8, 12, 16, 20]) {
      const at = (hand + tip) * 3;
      for (let i = 1; i < trail.length; i++) {
        const [a, b] = [trail[i - 1].frame, trail[i].frame];
        if (!a[at + 2] || !b[at + 2]) continue;
        c.lineWidth = ((tip === 8 ? 8 : 4) * i) / trail.length;
        c.beginPath();
        c.moveTo(a[at] * h, a[at + 1] * h); // x was multiplied by width / height
        c.lineTo(b[at] * h, b[at + 1] * h);
        c.stroke();
      }
    }
  });
}

async function startTimer() {
  if (timer || !stream) return;
  const count = $("count");
  timer = { start: Infinity, frames: [] };
  const mine = timer;
  for (const number of [3, 2, 1]) {
    count.textContent = number;
    count.hidden = false;
    say(`Get ready to sign: ${number}`);
    await new Promise((resolve) => { setTimeout(resolve, 800); });
    if (timer !== mine) { count.hidden = true; return; }
  }
  count.hidden = true;
  state("signing");
  say("Sign now. You have 3 seconds.");
  mine.start = performance.now();
}

// ---------------------------------------------------------------- the answer
async function finish(frames) {
  state("reading");
  say("Reading your sign");
  const handSeen = frames.some((f) => f[7 * 3 + 2] || f[28 * 3 + 2]);
  if (frames.length < 2 || !handSeen) {
    answer({ kind: "unsure", title: "I couldn't see a sign", detail: advice(frames), word: null }, null, []);
  } else {
    const guesses = await engine.model.read(frames);
    const verdict = judge(guesses, view === "practise" ? target : null, advice(frames));
    const trace = traceOf(frames);
    if (verdict.word) {
      progress.add(verdict.word, trace);
      if (view === "anything") { line.push(verdict.word); showLine(); }
    }
    answer(verdict, trace, guesses.slice(0, 3));
  }
  state("idle");
  say($("verdict").textContent); // also right under the picture, because the answer can be off the screen on a phone
  answered = performance.now();
}

function answer(verdict, trace, guesses) {
  const box = $("result");
  $("steps").hidden = true;
  box.hidden = true;
  box.dataset.kind = verdict.kind;
  $("verdict").textContent = verdict.title;
  $("detail").textContent = verdict.detail;
  $("next").hidden = !(view === "practise" && verdict.kind === "yes");
  $("trace").hidden = !trace;
  $("guesses").replaceChildren(...guesses.map(({ word, chance }) => {
    const item = document.createElement("li");
    const percent = `${Math.round(chance * 100)}%`;
    const [label, bar, number] = ["span", "i", "span"].map((tag) => document.createElement(tag));
    label.textContent = name(word);
    number.textContent = percent;
    bar.style.setProperty("--share", percent);
    item.append(label, bar, number);
    return item;
  }));
  box.hidden = false;
  if (trace) play($("trace"), (part) => drawTrace($("trace"), trace, part));
}

function play(canvas, draw, length = 900) {
  if (calm) { draw(1); return; }
  const start = performance.now();
  const step = (now) => {
    const part = Math.min((now - start) / length, 1);
    draw(part);
    if (part < 1 && canvas.isConnected) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function showLine() {
  $("line").textContent = line.map((w, i) => (i ? w.toLowerCase() : name(w))).join(" ");
  $("undo").hidden = !line.length;
  $("speak").hidden = !line.length || !("speechSynthesis" in window);
}

// ---------------------------------------------------------------- a video file
async function readFile(file) {
  if (busy || !file) return;
  if (stream) turnOff();
  if (view === "words") show("anything");
  hold(true);
  const url = URL.createObjectURL(file);
  try {
    try { await load(); } catch (error) { console.error(error); trouble(LOADING_FAILED); return; }
    const opened = await new Promise((resolve) => {
      video.onloadeddata = () => resolve(true);
      video.onerror = () => resolve(false);
      video.src = url;
    });
    if (!opened || !video.videoWidth) { trouble("This browser can't open that file. Try an MP4 or WebM video."); return; }
    if (!Number.isFinite(video.duration) || video.duration > 12) { trouble("That video is too long. Use a clip with one sign, up to 12 seconds."); return; }
    stage.classList.add("plain");
    stage.style.aspectRatio = `${video.videoWidth} / ${video.videoHeight}`;
    cover.hidden = true;
    $("strip").hidden = false;
    $("timer").hidden = true;
    $("off").textContent = "Close the video";
    state("reading");
    engine.tracker.reset();
    const frames = [];
    for (let i = 0; i < STEPS && video.src === url; i++) {
      say(`Reading the video: ${Math.round(((i + 1) / STEPS) * 100)}%`);
      await new Promise((resolve) => {
        video.onseeked = resolve;
        video.currentTime = Math.min((i * video.duration) / (STEPS - 1), Math.max(video.duration - 0.04, 0));
      });
      frames.push(await engine.tracker.read(video));
      paint(frames.map((frame) => ({ frame })));
    }
    if (video.src !== url) return;
    await finish(frames);
    say("Done. Choose another file or turn on the camera.");
    cover.hidden = false;
    $("cover-message").textContent = "Done. Try another file, or use your camera.";
  } finally {
    video.onloadeddata = video.onerror = video.onseeked = null;
    URL.revokeObjectURL(url);
    $("strip").hidden = !stream;
    $("timer").hidden = false;
    $("off").textContent = "Turn off camera";
    $("file").value = "";
    hold(false);
  }
}

// ---------------------------------------------------------------- the words page
function listWords() {
  $("score").textContent = progress.count
    ? `You have drawn ${progress.count} of ${words.length}. Choose a word to practise it.`
    : `Each word you sign correctly leaves its drawing here. There are ${words.length} to collect. Choose one to start.`;
  $("clear").hidden = !progress.count;
  $("grid").replaceChildren(...words.map((word) => {
    const [item, button, label] = ["li", "button", "b"].map((tag) => document.createElement(tag));
    const drawing = document.createElement(progress.has(word) ? "canvas" : "div");
    if (!progress.has(word)) drawing.className = "empty";
    button.type = "button";
    label.textContent = name(word);
    button.setAttribute("aria-label", `${name(word)}${progress.has(word) ? ", done" : ""}`);
    button.append(drawing, label);
    button.addEventListener("click", () => { show("practise"); choose(word); window.scrollTo(0, 0); });
    item.append(button);
    return item;
  }));
  for (const [i, word] of words.entries()) if (progress.has(word)) drawTrace($("grid").children[i].querySelector("canvas"), progress.words[word]);
}

// ---------------------------------------------------------------- start
for (const button of document.querySelectorAll("nav button")) button.addEventListener("click", () => show(button.dataset.view));
camera.addEventListener("click", turnOn);
$("off").addEventListener("click", turnOff);
$("timer").addEventListener("click", startTimer);
$("file").addEventListener("change", (event) => readFile(event.target.files[0]));
$("another").addEventListener("click", () => choose(nextWord(words, settings, progress, target)));
$("next").addEventListener("click", () => choose(nextWord(words, settings, progress, target)));
$("undo").addEventListener("click", () => { line.pop(); showLine(); });
$("speak").addEventListener("click", () => {
  speechSynthesis.cancel();
  speechSynthesis.speak(Object.assign(new SpeechSynthesisUtterance($("line").textContent), { lang: "en-US" }));
});
$("clear").addEventListener("click", () => { if (window.confirm("Delete all your drawings? This can't be undone.")) { progress.clear(); listWords(); } });
window.addEventListener("pagehide", () => stream?.getTracks().forEach((track) => track.stop()));

choose(nextWord(words, settings, progress, null));
play($("demo"), (part) => drawRings($("demo"), part), 1400);
new ResizeObserver(() => { if (!cover.hidden) drawRings($("demo")); }).observe($("demo"));
if (settings.accuracy) $("accuracy").textContent = settings.accuracy;
if ("serviceWorker" in navigator && window.isSecureContext) navigator.serviceWorker.register("sw.js").catch((error) => console.warn(error));
document.documentElement.dataset.ready = "yes";
