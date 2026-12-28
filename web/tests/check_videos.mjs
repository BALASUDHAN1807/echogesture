/*
 * Plays real sign videos through the app's own code in Chrome, and writes what it said. Not part of "npm test".
 *
 *   npm run build && npm install --no-save playwright-core
 *   node tests/check_videos.mjs isl videos.json answers.json [part] [parts]
 *
 * videos.json is [{"file": "/path/clip.mp4", "word": "BOOK"}, ...]. Each video is read in two ways:
 *   whole: 32 even pictures, like "Use a video file"
 *   live:  12.5 pictures a second through the start and stop detector, with resting hands before and after, like the camera
 * POINTS=1 also keeps the points of the 32 even pictures, to compare them with the points that the model learned from.
 * CHROME is the browser to use, /usr/bin/google-chrome if it is not set.
 */
import { spawn } from "node:child_process";
import { createReadStream, existsSync } from "node:fs";
import { readFile, stat, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { chromium } from "playwright-core";

const [language, list, out, part = "0", parts = "1"] = process.argv.slice(2);
if (!out) throw new Error("Use: node tests/check_videos.mjs asl|isl videos.json answers.json [part] [parts]");
const videos = JSON.parse(await readFile(list)).filter((_, i) => i % Number(parts) === Number(part));
const port = 8100 + Number(part);
const server = spawn(process.execPath, [new URL("../serve.mjs", import.meta.url).pathname], { env: { ...process.env, PORT: port }, stdio: "ignore" });
// The videos come from an address of their own, so the app's folder stays as it is
const files = createServer(async (request, response) => {
  const file = videos[Number(request.url.slice(1))].file;
  const { size } = await stat(file);
  response.writeHead(200, { "Content-Type": "video/mp4", "Content-Length": size, "Access-Control-Allow-Origin": "*" });
  createReadStream(file).pipe(response);
}).listen(port + 50);
const browser = await chromium.launch({ executablePath: process.env.CHROME ?? "/usr/bin/google-chrome", args: ["--no-sandbox"] });
const answers = existsSync(out) ? JSON.parse(await readFile(out)) : [];
const done = new Set(answers.map((a) => a.file));
try {
  const page = await (await browser.newContext({ bypassCSP: true, serviceWorkers: "block" })).newPage();
  for (let tries = 0; ; tries++) {
    try { await page.goto(`http://localhost:${port}/`); break; } catch (error) { if (tries > 20) throw error; await new Promise((r) => { setTimeout(r, 250); }); }
  }
  await page.evaluate(async ([id, keepPoints]) => {
    const [{ Tracker }, { SignModel }, { SignDetector }, { STEPS }] = await Promise.all(["tracker", "model", "detector", "features"].map((m) => import(`/js/${m}.js`)));
    const settings = await (await fetch("settings.json")).json();
    const base = new URL(`vendor/${settings.version}/`, document.baseURI).href;
    const ort = await import(`${base}ort.wasm.min.mjs`);
    ort.env.wasm.wasmPaths = base;
    ort.env.wasm.numThreads = 1;
    const tracker = await Tracker.load(base, settings.sizes);
    const model = await SignModel.load(ort, base, [settings.languages[id].model, settings.languages[id].classes]);
    const video = Object.assign(document.createElement("video"), { muted: true });
    const pick = (guesses) => guesses.slice(0, 5).map(({ word, chance }) => [word, Math.round(chance * 1e4) / 1e4]);
    const at = async (time) => {
      await new Promise((resolve) => { video.onseeked = resolve; video.currentTime = time; });
      return tracker.read(video);
    };
    const rest = (frame) => { const f = frame.slice(); f.fill(0, 7 * 3); return f; }; // the same person with the hands out of sight
    window.check = async (url) => {
      const blob = await (await fetch(url)).blob();
      await new Promise((resolve, reject) => { video.onloadeddata = resolve; video.onerror = () => reject(new Error("This video does not open")); video.src = URL.createObjectURL(blob); });
      const last = Math.max(video.duration - 0.04, 0);
      tracker.reset();
      const whole = [];
      for (let i = 0; i < STEPS; i++) whole.push(await at(Math.min((i * video.duration) / (STEPS - 1), last)));
      tracker.reset();
      const live = [];
      for (let t = 0; t <= last; t += 0.08) live.push(await at(t));
      const detector = new SignDetector();
      const signs = [];
      let time = 0;
      for (const frame of [...Array(12).fill(rest(live[0])), ...live, ...Array(18).fill(rest(live.at(-1)))]) {
        const event = detector.push(frame, (time += 80));
        if (event && event !== "start" && event.length > 1) signs.push(event);
      }
      URL.revokeObjectURL(video.src);
      return { whole: pick(await model.read(whole)), live: await Promise.all(signs.map(async (frames) => pick(await model.read(frames)))), frames: live.length, ...(keepPoints && { points: whole.map((f) => Array.from(f, (v) => Math.round(v * 1e4) / 1e4)) }) };
    };
  }, [language, Boolean(process.env.POINTS)]);
  for (const [i, { file, word }] of videos.entries()) {
    if (done.has(file)) continue;
    try {
      answers.push({ file, word, ...(await page.evaluate((url) => window.check(url), `http://localhost:${port + 50}/${i}`)) });
    } catch (error) { answers.push({ file, word, error: String(error).slice(0, 200) }); }
    if (i % 10 === 0) { await writeFile(out, JSON.stringify(answers)); console.log(`${i + 1} of ${videos.length}`); }
  }
  await writeFile(out, JSON.stringify(answers));
} finally {
  await browser.close();
  files.close();
  server.kill();
}
