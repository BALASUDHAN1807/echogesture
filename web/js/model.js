/* The EchoGesture model: 32 steps of points in, one of 100 words out. Runs in the browser. */
import { MODEL_DIM, STEPS, framesToInput } from "./features.js";

export class SignModel {
  constructor(ort, session, words) {
    Object.assign(this, { ort, session, words });
  }

  static async load(ort, base) {
    const [model, words] = await Promise.all(
      ["echogesture_int8.onnx", "classes.json"].map(async (name) => {
        const reply = await fetch(base + name);
        if (!reply.ok) throw new Error(`Could not load ${name} (${reply.status})`);
        return name.endsWith("json") ? reply.json() : reply.arrayBuffer();
      }),
    );
    return new SignModel(ort, await ort.InferenceSession.create(model), words);
  }

  /** The words from most to least likely, each with a chance from 0 to 1. */
  async read(frames) {
    const input = new this.ort.Tensor("float32", framesToInput(frames), [1, STEPS, MODEL_DIM]);
    const [output] = Object.values(await this.session.run({ [this.session.inputNames[0]]: input }));
    const top = Math.max(...output.data);
    const weights = Array.from(output.data, (v) => Math.exp(v - top));
    const sum = weights.reduce((a, b) => a + b, 0);
    return weights.map((w, i) => ({ word: this.words[i], chance: w / sum })).sort((a, b) => b.chance - a.chance);
  }
}
