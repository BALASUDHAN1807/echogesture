# Indian Sign Language model: where the work stands (28 December 2026)

This branch adds Indian Sign Language (ISL) to EchoGesture. **The live app on `main` still uses American signs only.**

## Data
- [OpenHands v1 poses](https://zenodo.org/records/6674324), file `INCLUDE.zip`, 663 MB, md5 `f99f6f3ea50d5d94e0ffae44130a6672`. MediaPipe points
  for the [INCLUDE](https://zenodo.org/records/4010759) videos by IIT Madras and AI4Bharat.
- Licence: CC BY 4.0 on both pages. Another source calls INCLUDE non-commercial, so treat it as study use and credit the makers.
- 4,284 videos, 262 words. `thin` and `Nice` are left out because only one run of takes exists: 260 words.
- The points were made with an unknown MediaPipe setting. The app uses complexity 1, so the model must still be checked on real videos.

## Results
| Test | Right | Notes |
|---|---|---|
| New test, 4 fine-tuned models together | **74.7 %** (top 3: 90.3 %, top 5: 94.1 %) | 896 videos, takes never seen in training |
| New test, one model, fine-tuned | 71.8 to 74.6 % | four seeds |
| New test, one model, from zero | 72.5 % | one seed, so fine-tuning helps little or not at all by the end |
| Official INCLUDE test, one model | see `results/isl/off_ft_s1.txt` | do not quote as the real score: 95.6 % of these videos have a repeat of the same take in training |

With the app's 40 % limit it answers 53 % of the time, and 87.2 % of those answers are right.
On the test, 170 words were always right and 38 never. Many of those 38 were read as a word with nearly the same meaning (male and Man, female and Woman),
so they may be the same sign. See `results/isl/per_word.json`.

## Files
- `src/prepare_include.py`, `src/split_include.py`: from the download to training and test files
- `src/train.py --init`: fine-tuning
- `src/models/isl/`: four fine-tuned checkpoints, the American base model and the word list, in the order of the outputs

## Do it again
    cd src
    python prepare_include.py INCLUDE.zip ../data/include.npz
    python split_include.py ../data/include.npz ../data
    python train.py --train ../data/isl_train.npz --val ../data/isl_test.npz --save-last --epochs 120 --seed 1 --init models/isl/pretrained_wlasl.pt --out isl_s1.pt

`train.py` overwrites `src/models/classes.json`, which the live American app needs. Put it back afterwards with `git checkout src/models/classes.json`.

## Next
1. Find the words that share one sign and join them. Choose the words for the app with a part of the *training* videos, not with the test, or the score becomes too good.
2. Train the final models on the chosen words and measure once on the test.
3. Convert to INT8 without replacing the American model, and check the score again.
4. Check it on real ISL videos through the app's own camera path. Ask someone who knows ISL to check the words.
5. Add a language choice to the app: American or Indian. Words, progress and help links must be separate for each.
6. Update the READMEs, credits and `AI_DISCLOSURE.md`. Publish only after Balasudhan says yes.
