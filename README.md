# EchoGesture: practise sign language with your camera

EchoGesture is a desktop app, written only in Python. It knows 100 words of American Sign Language and 151 words of Indian Sign Language. It shows you a word, watches you sign it, and tells you which word it saw. Your video never leaves your computer, and it works without internet.

![The app says yes to an Indian sign, and shows the path of the hands](docs/app.png)

![The words page in Indian mode, with the drawings of collected signs](docs/app-words.png)

## The problem

People who learn sign language mostly practise alone, with nobody to say whether a sign was right. EchoGesture gives that answer in a second or two, without sending a video of you to anyone.

## What it does

- **American or Indian:** each language has its own words, model, progress and links to videos
- **Practise:** signs the reliable words first, says "yes", "close" or "that looked like...", and links to videos of the real sign
- **Sign anything:** make signs one by one and the words line up, with a button to say them aloud
- **Words:** each word you sign correctly leaves a drawing of your hands
- **Says when it isn't sure** instead of guessing, with a tip about light, distance or speed
- Works with a camera or a video file, without internet once it is installed

It is **not a translator**. It knows single words, not sentences. No ISL teacher has checked the Indian words yet. Don't rely on it for medical, legal or emergency communication.

## How it works

MediaPipe turns each picture into body and hand points, and the picture is thrown away. A small INT8 temporal CNN reads 32 steps of those points and gives the word. Training, measuring and the app use the same Python code for the points, so what was measured is what runs.

```
camera or file -> MediaPipe points -> find the start and end of the sign -> 32 steps -> model of the chosen language -> word
```

First made for the Samsung PRISM XR Hackathon 2026, Track 2.

## Results in the app

Measured with `src/check_live.py`, which plays real test videos through the app's own code. The live rows go through the start and stop detector at 12.5 pictures a second, with resting hands before and after.

| Signs | Test | Videos | Right | In the first 3 | Clear answers | Clear answers that are right |
|---|---|---|---|---|---|---|
| American, 100 words | whole video | 258 | 83.7 % | 93.8 % | 78 % | 96.0 % |
| American, 100 words | **live** | 258 | **84.9 %** | 92.2 % | 77 % | 96.5 % |
| Indian, 151 words | whole video | 498 | 92.0 % | 97.2 % | 70 % | 97.1 % |
| Indian, 151 words | **live** | 498 | **84.7 %** | 91.6 % | 68 % | 95.5 % |

The app only names a word when the model gives it at least 40 %. That is a clear answer. Otherwise it says that it isn't sure.

Expect less for new people. The people in the test videos are probably in the training videos too, the 40 % limit and the American lists of easy and hard words were chosen with the American test set, and nobody outside the datasets has been measured yet. In 30 of the Indian live videos no sign was found, mostly because the tracker lost the small hands in these full-body videos. How the Indian words were chosen is in [`ISL.md`](ISL.md).

## Results of the American model (WLASL100 test split, 258 real videos, 100 words)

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
| `app.py` | starts the desktop app |
| `src/desktop/` | the app: window, camera, start and stop of signs, answers, progress and drawings |
| `src/main.py` | `predict(video_path) -> dict`, the inference entry point |
| `src/` | feature extraction, augmentation, model, training, INT8 conversion, evaluation |
| `src/models/echogesture_int8.onnx` | the quantized model (5-seed ensemble, 1.68 MB) |
| `src/README.md` | setup, inference, how to reproduce training, design notes |
| `src/models/isl/isl_int8.onnx` | the quantized Indian model (4-seed ensemble, 1.42 MB) |
| `results/results.csv`, `results/app_results.csv` | measured metrics of the American model, and of the app |
| `results/predictions_wlasl100_test.jsonl` | `predict()` output for the 258 WLASL100 test videos |
| `docs/SRMIST_EchoGesture_demo.mp4` | 2-minute demo video: real test clips captioned by the model, plus a stress test |
| `docs/SRMIST_EchoGesture.pptx`, `.pdf` | presentation |
| [Canva version](https://www.canva.com/d/swOz12dXGJAmoNb) | the same presentation, designed in Canva (view link) |
| `ISL.md` | Indian Sign Language: data, results, limits and how to do it again |
| `AI_DISCLOSURE.md` | how AI tools were used in this project |

## Quick start

You need **Python 3.11** (3.10 and 3.12 also work, newer ones don't, because MediaPipe 0.10.21 is not made for them) and about 2 GB of space.

On Windows, in the main folder of the project:

```
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

On Linux or macOS:

```
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Another camera: `python app.py --camera 1`. A video file as if it were the camera: `python app.py --camera sign.mp4`.

`predict()` for a folder of clips: `cd src && python main.py --clips <folder of clips> --out ../results/predictions.jsonl`

Tests: `pip install pytest && python -m pytest tests`

## The files of the app

| File in `src/desktop/` | What it does |
|---|---|
| `languages.py` | For each sign language: the model, easy and hard words, help link and notes |
| `video.py` | Pictures from a camera or a video file. Notices damaged and too long files |
| `tracker.py` | Points in each picture, and the model's guesses. Uses `src/features.py`, like the training |
| `detector.py` | Decides when a sign starts and ends, and gives advice when it could not be read |
| `verdict.py` | Decides what to say: yes, close, another word, or not sure |
| `progress.py` | Keeps the collected words on this computer, and chooses the next word |
| `trace.py`, `paint.py` | The drawing of a sign, small enough to keep |
| `engine.py` | Reads the camera in the background, so that the window never waits |
| `window.py`, `widgets.py` | The screens |

## Privacy

- The video is turned into points on your computer. It is never sent or saved.
- The app opens no internet connection. Only "See how it's signed" opens a page in your browser: signasl.org for American signs, and a YouTube search for Indian signs.
- Progress is one small file of drawings for each language, in your user folder. You can delete it on the Words page.

## Licence of the data

The American model was trained on [WLASL](https://github.com/dxli94/WLASL), which allows academic and computational use only, and no commercial use. The same goes for this app.

The Indian model was trained on MediaPipe points from [OpenHands](https://zenodo.org/records/6674324) for the [INCLUDE](https://zenodo.org/records/4010759) videos by IIT Madras and AI4Bharat, both [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The points were rescaled, and two pairs of words were joined.

## Author

Balasudhan R. How AI tools were used is described in [`AI_DISCLOSURE.md`](AI_DISCLOSURE.md).
