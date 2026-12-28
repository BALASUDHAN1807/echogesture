# Indian Sign Language: where the work stands (28 December 2026)

This branch adds Indian Sign Language (ISL) to EchoGesture: a model for 151 words and a language choice in the app.
**The live app on `main` still uses American signs only. Publish only after Balasudhan says yes.**

## Results
498 test videos of 151 words. The runs of takes in the test were never used for training or for choosing words.

| Test | Right | In the first 3 | Clear answers (40 % or more) | Clear answers that are right |
|---|---|---|---|---|
| Dataset points, before INT8 | 92.6 % | 98.0 % | 73.3 % | 97.3 % |
| Dataset points, INT8 | 92.4 % | 97.6 % | 73.5 % | 97.0 % |
| Dataset points, INT8, harsh conditions | 84.3 % | 94.8 % | 60.2 % | 95.3 % |
| **Real videos in the app, whole clip** | **91.2 %** | 96.8 % | 71.1 % | 97.7 % |
| **Real videos in the app, live** | **83.5 %** | 90.8 % | 66.1 % | 95.1 % |

How to read these numbers:
- They are for 151 words that the model can tell apart. The hardest words were left out, so don't compare them with a score on all words.
- The same few people sign in many videos, and the dataset does not say who. They are probably in training and test, so new people will get a lower score. That has not been measured.
- Live, no sign was found in 33 videos, mostly because the tracker lost the small hands in these full-body videos.
- Harsh conditions cost 8.1 points. The American model loses 1.9.
- Book, Location, Photograph, Tool and Wide were never right on the dataset points. They stay in the score, and the app calls them hard.

## The mistake that was fixed: stretched people
The downloaded points have the two sides of the picture mixed up: x was multiplied by the height and y by the width.
The first version of `prepare_include.py` did not know this, so everybody in training was 1.8 times too tall. The test had the same
mistake, so its score looked good (74.7 % on 260 words), but in the app only 1 of the first 4 real videos was right.
Now the points agree with the app's own points, and `tests/test_include.py` checks it.

**Out of date because of this:** `src/models/isl/new_ft_s*.pt`, `src/models/isl/classes.json` and the files
`new_*.txt`, `off_*.txt` and `per_word.json` in `results/isl/`. Don't use them.

## Data
- [OpenHands v1 poses](https://zenodo.org/records/6674324), file `INCLUDE.zip`, 663 MB, md5 `f99f6f3ea50d5d94e0ffae44130a6672`. MediaPipe points
  for the [INCLUDE](https://zenodo.org/records/4010759) videos by IIT Madras and AI4Bharat.
- Licence: CC BY 4.0 on both pages. Another source calls INCLUDE non-commercial, so treat it as study use and credit the makers.
- 4,284 videos, 262 words. `thin` and `Nice` are left out because only one run of takes exists.

## How the words were chosen
Only with training videos. The runs of takes were split in three parts, models were trained on two and asked about the third (`src/choose_words.py`).
- **Kept, 151:** found in at least 60 % of the held-back videos and in two separate runs, and right at least half of the times that the model says the word.
- **Joined, 2 pairs:** Cold and Winter, Clothing and Dress. The model mixes them up, the meanings are close, and the hands do the same in the videos.
- **Not joined:** pairs like Gift and Baby, Week and Month, or Red and Pink. The model mixes them up too, but they are different signs.
- **Left out, 107:** 32 have only one run in training, so nothing could check them (such as Beautiful, Deaf and Sad). 75 were too unreliable (such as Good, Money, Night and Thursday).

The limits were set before the results were seen. All numbers are in `src/models/isl/words.json`.

## Files
- `src/prepare_include.py`, `src/split_include.py`, `src/choose_words.py`: from the download to the training and test files
- `src/train.py`, `src/convert.py`, `src/measure_isl.py`: training, INT8 and the score
- `src/models/isl/`: `isl_int8.onnx` and `isl_classes.json` (what the app uses), `app_s*.pt` (its four models), `words.json`, `pretrained_wlasl.pt` (the start for fine-tuning)
- `web/tests/check_videos.mjs`: plays real videos through the app's own code in Chrome

## Do it again
    cd src
    python prepare_include.py INCLUDE.zip ../data/include.npz
    python split_include.py ../data/include.npz ../data
    python choose_words.py folds ../data/include.npz ../data
    for k in 0 1 2; do for s in 1 2; do python train.py --train ../data/isl_cv${k}_train.npz --val ../data/isl_cv${k}_val.npz --save-last \
        --epochs 120 --seed $s --init models/isl/pretrained_wlasl.pt --classes ../data/isl_cv_classes.json --out isl_cv${k}_s$s.pt; done; done
    python choose_words.py predict ../data ../data/isl_cv.npz
    python choose_words.py pairs ../data/isl_cv.npz
    python choose_words.py choose ../data/isl_cv.npz models/isl/words.json
    python choose_words.py data ../data models/isl/words.json
    for s in 1 2 3 4; do python train.py --train ../data/isl_app_train.npz --val ../data/isl_app_train.npz --save-last \
        --epochs 120 --seed $s --init models/isl/pretrained_wlasl.pt --classes models/isl/isl_classes.json --out isl/app_s$s.pt; done
    python convert.py --calib ../data/isl_app_train.npz --ckpt "isl/app_s*.pt" --classes models/isl/isl_classes.json --out models/isl/isl_int8.onnx
    python measure_isl.py ../data/isl_app_test.npz ../results/isl/app_test.json

Always give `--classes` and `--out`: without them the scripts write the files of the American model.

## Next
1. Ask someone who knows ISL to check the 151 words and the two joined pairs.
2. Try the app with people who are not in the dataset, at a normal distance from a camera, and on a phone.
3. When Balasudhan says yes: remove the "not published yet" note in `README.md`, merge into `main`, and test the live link in both languages.
4. Later: find signs also when the tracker loses the hand for a moment (`web/js/detector.js`). Test American signs again after that change.
