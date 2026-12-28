/* Puts the finished website in dist/: the page, the model and the tools it needs, so nothing comes from another site. */
import { createHash } from "node:crypto";
import { cp, mkdir, readFile, readdir, rm, stat, writeFile } from "node:fs/promises";

const from = (path) => new URL(path, import.meta.url);
const pkg = JSON.parse(await readFile(from("package.json")));
const dist = from("dist/");
await rm(dist, { recursive: true, force: true });

const vendor = {
  "node_modules/@mediapipe/holistic/": ["holistic.js", "holistic.binarypb", "holistic_solution_packed_assets.data", "holistic_solution_packed_assets_loader.js",
    "holistic_solution_simd_wasm_bin.js", "holistic_solution_simd_wasm_bin.wasm", "pose_landmark_full.tflite"],
  "node_modules/onnxruntime-web/dist/": ["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"],
  "../src/models/": ["echogesture_int8.onnx", "classes.json"],
  "../src/models/isl/": ["isl_int8.onnx", "isl_classes.json"],
};
const hash = createHash("sha256");
for (const [folder, names] of Object.entries(vendor)) for (const name of names) hash.update(await readFile(from(folder + name)));
const version = hash.digest("hex").slice(0, 10);
const home = new URL(`vendor/${version}/`, dist);
await mkdir(home, { recursive: true });
const sizes = {};
for (const [folder, names] of Object.entries(vendor)) {
  for (const name of names) {
    await cp(from(folder + name), new URL(name, home));
    sizes[name] = (await stat(from(folder + name))).size;
  }
}

const page = ["index.html", "app.css", "icon.svg", "manifest.webmanifest"];
for (const name of page) await cp(from(name), new URL(name, dist));
await cp(from("js/"), new URL("js/", dist), { recursive: true });
await cp(from("node_modules/@fontsource-variable/atkinson-hyperlegible-next/files/atkinson-hyperlegible-next-latin-wght-normal.woff2"), new URL("font.woff2", dist));
const settings = { ...JSON.parse(await readFile(from("settings.json"))), version, sizes };
for (const language of Object.values(settings.languages)) language.words = JSON.parse(await readFile(new URL(language.classes, home)));
await writeFile(new URL("settings.json", dist), JSON.stringify(settings));

const files = ["./", ...page.slice(1), "font.woff2", "settings.json", ...(await readdir(from("js/"))).map((f) => `js/${f}`)];
const all = createHash("sha256");
for (const file of files) all.update(await readFile(new URL(file === "./" ? "index.html" : file, dist)));
const worker = (await readFile(from("sw.js"), "utf8")).replace("__VERSION__", all.digest("hex").slice(0, 10)).replace("__VENDOR__", version).replace("__FILES__", JSON.stringify(files));
await writeFile(new URL("sw.js", dist), worker);
console.log(`dist/ is ready. ${pkg.name}, tools ${version}, ${Math.round(Object.values(sizes).reduce((a, b) => a + b) / 1e6)} MB before compression`);
