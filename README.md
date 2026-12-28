# EchoGesture: practise sign language with your camera

EchoGesture knows 100 words of American Sign Language and 151 words of Indian Sign Language. It shows you a word, watches you sign it, and tells you which word it saw. Your video never leaves your device.

**Try it: https://echogesture.vercel.app** (about 27 MB the first time, then it also works without internet)

> The live app has the American signs. The Indian signs are finished in this branch and not published yet: see [`ISL.md`](ISL.md).

![The app says yes to the sign for help, and shows the hands' path](docs/app.png)

## The problem

People who learn sign language mostly practise alone, with nobody to say whether a sign was right. EchoGesture gives that answer in a second or two, without sending a video of you to anyone.

## What it does

- **American or Indian:** each language has its own words, model, progress and links to videos
- **Practise:** signs the reliable words first, says "yes", "close" or "that looked like...", and links to videos of the real sign
- **Sign anything:** make signs one by one and the words line up, with a button to say them aloud
- **Words:** each word you sign correctly leaves a drawing of your hands
- **Says when it isn't sure** instead of guessing, with a tip about light, distance or speed
- Works with a camera or a video file, on computers and phones, and offline after the first visit

It is **not a translator**. It knows single words, not sentences. No ISL teacher has checked the Indian words yet. Don't rely on it for medical, legal or emergency communication.

## How it works

MediaPipe turns each picture into body and hand points, and the picture is thrown away. A small INT8 temporal CNN reads 32 steps of those points and gives the word. The model was trained from scratch in Python (`src/`). The app (`web/`) runs the same steps in the browser.

```
camera -> MediaPipe points -> find the start and end of the sign -> 32 steps -> 1.7 MB model -> word
```

First made for the Samsung PRISM XR Hackathon 2026, Track 2.

## Results in the app

American, in Chrome, on the same 258 real test videos: **84% right**. When the app gives a clear answer, about 3 times out of 4, it is right about 95% of the time. Details and limits are in [`web/README.md`](web/README.md).

Indian, in Chrome, on 498 real test videos of 151 words: **91% right** for a whole video and **84% right** live. When the app gives a clear answer live, about 2 times out of 3, it is right about 95% of the time. The same few people are probably in the training videos too, so expect less for new people. See [`ISL.md`](ISL.md).

## Results of the model in Python (WLASL100 test split, 258 real videos, 100 words)

| Metric | Target | Measured |
|---|---|---|
| Top-1 accuracy (INT8) | >= 70 % | 84.11 % (top-5: 95.35 %) |
| Model size (INT8) | < 20 MB | 1.68 MB |
| Model latency p95 | <= 50 ms | 1.09 ms, classifier only, 2-core x86 cloud CPU |
| Accuracy drop under degradation | <= 5 pt | 1.94 pt |
| Average power | <= 500 mW | not measured (needs a phone) |

Full metrics are in [`results/results.csv`](results/results.csv). Limits and the full-pipeline latency
(about 1.4 s per clip on the same CPU, mostly MediaPipe) are described in [`src/README.md`](src/README.md).

## Repository layout

| Path | Contents |
|---|---|
| `web/` | the app: screens, camera, tests and [its own README](web/README.md) |
| `src/main.py` | `predict(video_path) -> dict`, the inference entry point |
| `src/` | feature extraction, augmentation, model, training, INT8 conversion, evaluation |
| `src/models/echogesture_int8.onnx` | the quantized model (5-seed ensemble, 1.68 MB) |
| `src/README.md` | setup, inference, how to reproduce training, design notes |
| `src/Dockerfile` | inference-only container |
| `src/models/isl/isl_int8.onnx` | the quantized Indian model (4-seed ensemble, 1.42 MB) |
| `results/results.csv` | measured metrics |
| `results/predictions_wlasl100_test.jsonl` | `predict()` output for the 258 WLASL100 test videos |
| `docs/SRMIST_EchoGesture_demo.mp4` | 2-minute demo video: real test clips captioned by the model, plus a stress test |
| `docs/SRMIST_EchoGesture.pptx`, `.pdf` | presentation |
| [Canva version](https://www.canva.com/d/swOz12dXGJAmoNb) | the same presentation, designed in Canva (view link) |
| `ISL.md` | Indian Sign Language: data, results, limits and how to do it again |
| `AI_DISCLOSURE.md` | how AI tools were used in this project |

## Quick start

The app: `cd web && npm ci && npm run build && node serve.mjs`, then open http://localhost:8080.

The Python code (Python 3.11):

```bash
cd src
pip install -r requirements.txt
python main.py --clips <folder of clips> --out ../results/predictions.jsonl
```

Tests, from the repository root: `pip install pytest && python -m pytest tests`

App tests: `cd web && npm test`

## Licence of the data

The American model was trained on [WLASL](https://github.com/dxli94/WLASL), which allows academic and computational use only, and no commercial use. The same goes for this app.

The Indian model was trained on MediaPipe points from [OpenHands](https://zenodo.org/records/6674324) for the [INCLUDE](https://zenodo.org/records/4010759) videos by IIT Madras and AI4Bharat, both [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The points were rescaled, and two pairs of words were joined.

## Author

Balasudhan R. How AI tools were used is described in [`AI_DISCLOSURE.md`](AI_DISCLOSURE.md).
