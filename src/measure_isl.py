"""Measure the Indian Sign Language model once on the test videos, before and after INT8.

    python measure_isl.py ../data/isl_app_test.npz ../results/isl/app_test.json
"""
import json
import sys
from pathlib import Path

import numpy as np

from augment import degrade
from config import MODEL_DIR
from features import load_sequences, resample, to_model_input
from main import predict_from_features

SURE = 0.4      # the same limit as web/js/verdict.js


def measure(seqs, truth, model, harsh=False):
    clips = [resample(s) for s in seqs]
    if harsh:
        clips = [degrade(s, seed=i) for i, s in enumerate(clips)]
    P = np.stack([predict_from_features(to_model_input(s), model)[0] for s in clips])
    order, sure = np.argsort(-P, 1), P.max(1) >= SURE
    right = order[:, 0] == truth
    out = {f"top{k}": (order[:, :k] == truth[:, None]).any(1).mean() for k in (1, 3, 5)}
    out |= {"clear_answers": sure.mean(), "clear_answers_right": right[sure].mean()}
    return {k: round(100 * float(v), 1) for k, v in out.items()}, right


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Use: python measure_isl.py ../data/isl_app_test.npz ../results/isl/app_test.json")
    folder = MODEL_DIR / "isl"
    classes = json.loads((folder / "isl_classes.json").read_text())
    seqs, labels = load_sequences(sys.argv[1])
    truth = np.array([classes.index(w) for w in labels])
    report = {"videos": len(truth), "words": len(classes)}
    if (folder / "isl_fp32.onnx").exists():
        report["before_int8"], _ = measure(seqs, truth, folder / "isl_fp32.onnx")
    report["int8"], right = measure(seqs, truth, folder / "isl_int8.onnx")
    report["int8_harsh_conditions"], _ = measure(seqs, truth, folder / "isl_int8.onnx", harsh=True)
    report["right_per_word"] = {w: f"{int(right[truth == i].sum())} of {int((truth == i).sum())}" for i, w in enumerate(classes)}
    Path(sys.argv[2]).write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "right_per_word"}, indent=1))
