# EchoGesture on the web

The app that people use: practise 100 words of American or 151 words of Indian Sign Language with a camera or a video file. Everything runs in the visitor's browser.

## Run it

You need Node.js 20 or newer.

```bash
cd web
npm ci
npm run build
node serve.mjs        # http://localhost:8080
npm test
```

A camera only works on `localhost` or on an `https` address.

## How a sign becomes a word

```
camera or file -> MediaPipe Holistic -> 49 points per picture -> start and end of the sign
               -> 32 steps, moved and scaled to the shoulders -> INT8 model of the chosen language -> a chance for each word -> answer
```

| File | What it does |
|---|---|
| `js/tracker.js` | Finds body and hand points. The same MediaPipe model and settings as `src/features.py`. Uses the processor when there is no graphics card |
| `js/detector.js` | Decides when a sign starts and ends, and gives advice when it could not be read |
| `js/features.js` | Turns points into model input. The same maths as `src/features.py`, checked by `tests/features.test.js` |
| `js/model.js` | Runs `src/models/echogesture_int8.onnx` (American) or `src/models/isl/isl_int8.onnx` (Indian). A model is downloaded when it is first needed |
| `js/verdict.js` | Decides what to say: yes, close, another word, or not sure |
| `js/trace.js` | Draws the sign as echoes of the hands |
| `js/video.js` | Opens a video file and moves through it, and notices when a file is damaged or closed |
| `js/store.js` | Keeps progress in this browser, for each language apart |
| `settings.json` | For each language: the model, easy and hard words, help link and notes |
| `js/app.js` | The screens |
| `sw.js` | Keeps the app on the device, so it also opens without internet |
| `build.mjs` | Puts everything in `dist/` |

## Measured in the browser: American

On the 258 WLASL100 test videos, in Chrome. The live rows play each video through the start and stop detector, with resting hands before and after. All numbers are in [`results/browser_results.csv`](../results/browser_results.csv).

| Test | Right | In the first 3 | Clear answers | Clear answers that are right |
|---|---|---|---|---|
| Whole clip | 83.7% | 94.6% | 76% | 96.4% |
| Live, 12.5 pictures a second | 84.9% | 93.4% | 74% | 96.4% |
| Live, 4.2 pictures a second | 84.1% | 91.1% | 72% | 95.2% |
| Live, 3.1 pictures a second | 67.1% | 76.7% | 62% | 91.3% |

Below about 4 pictures a second the app tells the visitor that the device is slow and suggests the timer.

## Measured in the browser: Indian

On 498 INCLUDE test videos of the 151 words, made 640 pixels wide, with `tests/check_videos.mjs`. The numbers are in [`results/isl/browser_results.csv`](../results/isl/browser_results.csv).

| Test | Right | In the first 3 | Clear answers | Clear answers that are right |
|---|---|---|---|---|
| Whole clip | 91.2% | 96.8% | 71% | 97.7% |
| Live, 12.5 pictures a second | 83.5% | 90.8% | 66% | 95.1% |

In 33 of the live videos no sign was found, mostly because the tracker lost the hands. These videos show the whole person from far away, so the hands are small. Someone at a computer sits closer, but that has not been measured.

### How sure is sure?

The app only names a word when the model gives it at least 40%. That limit, and the American lists of easy and hard words in `settings.json`, were chosen by looking at the American test set, so the numbers for new people will be lower. The Indian words and lists were chosen with training videos, except that four words which were never right on the test were added to the hard list. That changes only the hint, not the score. It has not been tested with a group of real learners, and not yet timed on a phone.

## Privacy and safety

- The video is turned into points on the device. It is never sent or saved.
- The site's Content Security Policy (`vercel.json`) lets the page connect only to its own address, so the browser itself blocks sending anything elsewhere.
- Progress is kept in the browser's local storage: small drawings of signs, no video and no pictures. It can be deleted on the Words page.
- "See how it's signed" opens another website in a new tab: signasl.org for American signs, and a YouTube search for Indian signs.
