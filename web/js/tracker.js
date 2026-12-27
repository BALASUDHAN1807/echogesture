/* Finds the body and hand points in a picture, with MediaPipe Holistic, on this device. */
import { toFrame } from "./features.js";

const FILES = ["holistic_solution_packed_assets.data", "holistic_solution_simd_wasm_bin.wasm", "pose_landmark_full.tflite"];

/** Downloads the big files first, so the page can say how far it is. The browser keeps them for next time. */
async function warmUp(base, sizes, onProgress) {
  const total = FILES.reduce((sum, name) => sum + sizes[name], 0);
  let done = 0;
  await Promise.all(
    FILES.map(async (name) => {
      const reply = await fetch(base + name);
      if (!reply.ok) throw new Error(`Could not load ${name} (${reply.status})`);
      const reader = reply.body.getReader();
      for (let part = await reader.read(); !part.done; part = await reader.read()) {
        done += part.value.length;
        onProgress(Math.min(done / total, 1));
      }
    }),
  );
}

const loadScript = (src) =>
  new Promise((resolve, reject) => {
    const script = Object.assign(document.createElement("script"), { src, onload: resolve, onerror: () => reject(new Error(`Could not load ${src}`)) });
    document.head.append(script);
  });

/** True when the browser only pretends to have a graphics card. Then the processor itself is about 6 times faster. */
function noGraphics() {
  const gl = document.createElement("canvas").getContext("webgl");
  const info = gl?.getExtension("WEBGL_debug_renderer_info");
  return /swiftshader|llvmpipe|software|basic render/i.test(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : "");
}

export class Tracker {
  #result = null;

  static async load(base, sizes, onProgress = () => {}) {
    await warmUp(base, sizes, onProgress);
    if (!window.Holistic) await loadScript(`${base}holistic.js`);
    const tracker = new Tracker();
    tracker.holistic = new window.Holistic({ locateFile: (name) => base + name });
    // The same settings as src/features.py
    tracker.holistic.setOptions({ selfieMode: false, modelComplexity: 1, smoothLandmarks: true, minDetectionConfidence: 0.4, minTrackingConfidence: 0.4, useCpuInference: noGraphics() });
    tracker.holistic.onResults((result) => { tracker.#result = result; });
    await tracker.holistic.initialize();
    return tracker;
  }

  /** The points in one picture (a video, an image or a canvas). */
  async read(image) {
    const [width, height] = [image.videoWidth || image.width, image.videoHeight || image.height];
    this.#result = null;
    await this.holistic.send({ image });
    return toFrame(this.#result ?? {}, width / height);
  }

  /** Forget the person in the last picture. Needed before another video. */
  reset() {
    this.holistic.reset();
  }
}
