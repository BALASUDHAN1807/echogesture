"""Run from the repository root: python -m pytest   (needs src/requirements.txt)"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import main  # noqa: E402
from config import MODEL_IN_DIM, T  # noqa: E402
from features import normalize_sequence  # noqa: E402

DEMO = ROOT / "docs" / "SRMIST_EchoGesture_demo.mp4"


def blank_video(path):
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (160, 120))
    for _ in range(5):
        out.write(np.zeros((120, 160, 3), np.uint8))
    out.release()
    return path


def test_model_returns_probabilities_for_100_words():
    probs, _ = main.predict_from_features(np.zeros((T, MODEL_IN_DIM), np.float32))
    assert probs.shape == (100,) and probs.sum() == pytest.approx(1, abs=1e-3)


def test_features_do_not_depend_on_position_or_size():
    rng = np.random.default_rng(0)
    pts, mask = rng.random((4, 49, 2)).astype(np.float32), np.ones((4, 49), bool)
    assert np.allclose(normalize_sequence(pts, mask), normalize_sequence(pts * 2 + 5, mask), atol=1e-3)


def test_predict_on_a_real_video():
    r = main.predict(str(DEMO))
    assert r["prediction"] == r["top5"][0] and len(r["top5"]) == 5 and 0 < r["confidence"] <= 1


def test_missing_broken_or_empty_video_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        main.predict(str(tmp_path / "nope.mp4"))
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(b"not a video")
    with pytest.raises(ValueError, match="readable"):
        main.predict(str(broken))
    with pytest.raises(ValueError, match="person"):
        main.predict(str(blank_video(tmp_path / "blank.mp4")))


def test_one_bad_clip_does_not_stop_a_batch(tmp_path, monkeypatch):
    clips, out = tmp_path / "clips", tmp_path / "out.jsonl"
    clips.mkdir()
    (clips / "a.mp4").write_bytes(b"bad")
    blank_video(clips / "b.mp4")
    monkeypatch.setattr(sys, "argv", ["main.py", "--clips", str(clips), "--out", str(out)])
    main.main()
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert [r["clip_id"] for r in rows] == ["a", "b"]
    assert all(r["prediction"] is None and r["error"] for r in rows)
