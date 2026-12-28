# AI Disclosure

## AI assistant used

**Claude** (Anthropic), used through the Claude app.

## What it did

- Proposed the overall approach: landmark-only recognition with MediaPipe, a small temporal CNN, and INT8 quantization.
- Wrote the source code in `src/`: feature extraction and normalisation, augmentation, model, training,
  ONNX export and INT8 quantization, evaluation and `predict()`.
- Found the training data, ran landmark extraction, training, quantization and evaluation, and produced
  `results/results.csv` and `results/predictions_wlasl100_test.jsonl`.
- Made the demo video and the presentation in `docs/`.
- Built a web version of the app (December 2026), and then rewrote it as the desktop app in `src/desktop/`, only in Python:
  the start and stop detection, the screens, the tests and the measurements.
- Added Indian Sign Language (December 2026): prepared the INCLUDE points, found and fixed the mixed-up picture sides in them,
  chose and joined the words, trained and converted the model, checked it on the real videos, and built the language choice.
  No ISL signer has checked the words yet.
- Wrote the README files and this disclosure.

## What the team did

- Chose Track 2 and the project direction, and directed the work.
- Reviewed and submitted the project.

## Third-party models, data and libraries

- **MediaPipe Holistic** (Google): pretrained landmark detector, used unchanged.
- **WLASL** (Li et al., 2020): word list, splits and videos for the first 100 glosses
  (videos obtained from the GitHub repository `4n-ngth/WLASL100_I3D`).
- **INCLUDE** (Sridhar et al., 2020, IIT Madras and AI4Bharat): videos of Indian Sign Language words, CC BY 4.0,
  https://zenodo.org/records/4010759
- **OpenHands** (AI4Bharat): MediaPipe points for the INCLUDE videos, CC BY 4.0, https://zenodo.org/records/6674324
- **SPOTER supplementary data** (Boháček and Hrúz, 2022): public 2D landmark files for WLASL100.
- PyTorch, ONNX and ONNX Runtime for training and inference, OpenCV for video, and PySide6 (Qt) for the window.

No pretrained sign-language recognition model was used. The American classifier was trained from
scratch, and the Indian one was fine-tuned from an earlier model of this project.
