"""The desktop app without a window: start and stop of signs, answers, progress, drawings and video files."""
import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from desktop.detector import SignDetector, advice  # noqa: E402
from desktop.languages import LANGUAGES  # noqa: E402
from desktop.progress import Progress, next_word  # noqa: E402
from desktop.trace import trace_of  # noqa: E402
from desktop.verdict import SURE, judge  # noqa: E402
from desktop.video import Camera, VideoError, even_pictures  # noqa: E402

EMPTY = np.zeros((49, 3), np.float32)


def person(hand=None):
    """Someone with shoulders in place and, if ``hand`` is given, a right hand with its wrist there."""
    frame = EMPTY.copy()
    frame[1], frame[2] = (0.6, 0.4, 1), (0.4, 0.4, 1)
    if hand:
        frame[28:] = (*hand, 1)
    return frame


def away(_):
    return person()


def lap(_):
    return person((0.45, 0.85))             # hands resting low in the picture


def wave(t):
    return person((0.45 + 0.1 * math.sin(t / 0.12), 0.4))


def hold(_):
    return person((0.45, 0.4))


def tap(t):                                 # only the fingers move
    frame = person((0.45, 0.4))
    frame[[32, 36, 40], 1] += 0.03 * math.sin(t / 0.06)
    return frame


def play(*scenes):
    """Plays scenes of (seconds, function of time that gives a frame) at 20 pictures a second."""
    detector, events, now = SignDetector(), [], 1.0
    for length, make in scenes:
        for i in range(round(length * 20)):
            event = detector.push(make(i * 0.05), now)
            now += 0.05
            if event is not None:
                events.append(event if event == "start" else len(event))
    return events


def test_one_sign_between_rests():
    events = play((1, away), (1.5, wave), (1.5, away))
    assert events[0] == "start" and len(events) == 2 and 28 <= events[1] <= 42


@pytest.mark.parametrize("scenes, count", [
    ([(4, lap)], 0),                                                        # hands low in the picture
    ([(3, lambda t: EMPTY)], 0),                                            # nobody there
    ([(0.5, away), (1.2, wave), (2.5, hold)], 2),                           # holding still ends the sign
    ([(0.5, lap), (1.2, wave), (0.9, lap), (1.2, wave), (0.9, lap)], 4),    # two signs
    ([(0.5, away), (0.7, wave), (0.25, away), (0.7, wave), (0.9, away)], 2),        # the hand is lost for a moment
    ([(1, hold), (1, tap), (1.5, hold)], 2),
])
def test_starts_and_stops(scenes, count):
    assert len(play(*scenes)) == count


def test_a_flicker_is_thrown_away_and_endless_movement_stops():
    assert play((0.5, away), (0.25, wave), (1, away)) == ["start", 0]
    assert play((0.3, away), (5.6, wave))[1] <= 110


def test_advice_fits_what_went_wrong():
    assert "quick" in advice([])
    assert "shoulders" in advice([EMPTY] * 20)
    assert "hands inside" in advice([person()] * 20)
    assert "slow" in advice([hold(0)] * 4)


def test_answers():
    assert judge([("BOOK", 0.8), ("GO", 0.1)], "BOOK", "").word == "BOOK"
    close = judge([("BOOK", SURE - 0.01), ("GO", 0.1)], "BOOK", "tip")
    assert (close.kind, close.word) == ("unsure", None)
    assert "looked like Go" in judge([("GO", 0.9), ("EAT", 0.05), ("TELL", 0.02), ("BOOK", 0.01)], "BOOK", "").title
    unsure = judge([("GO", 0.1), ("BOOK", 0.05)], None, "tip")
    assert (unsure.word, unsure.detail) == (None, "tip") and "Go" not in unsure.title


def test_progress_survives_and_damaged_data_is_ignored(tmp_path):
    file = tmp_path / "new folder" / "words.json"
    trace = trace_of([wave(t / 20) for t in range(40)])
    Progress(["BOOK", "GO"], file).add("BOOK", trace)
    kept = Progress(["BOOK", "GO"], file)
    assert len(kept) == 1 and kept.words["BOOK"] == trace
    for bad in ("{oops", "null", "[1]", '{"HACK": [[], []], "GO": "x"}', '{"GO": [{"path": [1, 2], "echoes": []}, {}]}', "\x00"):
        file.write_text(bad)
        assert len(Progress(["BOOK", "GO"], file)) == 0
    kept.clear()
    assert len(Progress(["BOOK", "GO"], file)) == 0
    blocked = Progress(["GO"], file / "not a folder" / "words.json")
    blocked.add("GO", trace)
    assert "GO" in blocked


def test_next_word_is_easy_first_and_never_the_same_again(tmp_path):
    language, progress = LANGUAGES["isl"], Progress(LANGUAGES["isl"].words, tmp_path / "w.json")
    assert all(next_word(language, progress, "DOG") in set(language.easy) - {"DOG"} for _ in range(50))
    progress.words = dict.fromkeys(w for w in language.words if w not in language.hard)
    assert next_word(language, progress) in language.hard
    progress.words = dict.fromkeys(language.words)
    assert next_word(language, progress, "DOG", random.Random(1).choice) != "DOG"


@pytest.mark.parametrize("language", LANGUAGES.values(), ids=LANGUAGES)
def test_languages(language):
    assert language.model.is_file() and len(set(language.words)) == len(language.words)
    assert set(language.easy) | set(language.hard) <= set(language.words) and not set(language.easy) & set(language.hard)
    assert language.help_for(language.words[0]).startswith("https://") and " " not in language.help_for("GOOD AFTERNOON")


def test_drawings():
    left, right = trace_of([person((0.4 + t / 200, 0.4)) for t in range(40)])
    assert left["echoes"] == [] and set(map(str, left["path"])) == {"None"}
    assert len(right["echoes"]) == 5 and right["path"][-1][0] > right["path"][0][0]
    assert len(json.dumps([left, right])) < 5000


def video(path, pictures, rate=10):
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), rate, (160, 120))
    for i in range(pictures):
        out.write(np.random.default_rng(i).integers(0, 255, (120, 160, 3), np.uint8))
    out.release()
    return path


def test_reading_video_files(tmp_path):
    assert [n for n, _ in even_pictures(video(tmp_path / "ok.mp4", 50))] == list(range(1, 33))
    assert len(list(even_pictures(video(tmp_path / "short.mp4", 5)))) == 5
    with pytest.raises(VideoError, match="too long"):
        list(even_pictures(video(tmp_path / "long.mp4", 130)))
    for content in (b"", b"this is not a video"):
        (tmp_path / "bad.mp4").write_bytes(content)
        with pytest.raises(VideoError, match="can't be opened"):
            list(even_pictures(tmp_path / "bad.mp4"))
    closed = iter([False] * 60 + [True] * 100)
    assert len(list(even_pictures(tmp_path / "ok.mp4", lambda: next(closed)))) < 32


def test_camera_gives_new_pictures_and_closes(tmp_path):
    camera = Camera(str(video(tmp_path / "loop.mp4", 5, 30)))
    assert all(camera.read().shape == (120, 160, 3) for _ in range(12))     # it starts again at the end
    camera.close()
    with pytest.raises(VideoError, match="stopped"):
        for _ in range(3):
            camera.read()
