"""Play real sign videos through the desktop app's own code and measure how often it is right.

    python check_live.py isl videos.json answers.json

videos.json is [{"file": "clip.mp4", "word": "BOOK"}, ...]. Each video is read in two ways:
  whole: 32 even pictures, like "Use a video file"
  live:  12.5 pictures a second through the start and stop detector, with resting hands before and after, like the camera
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from config import N_POSE
from desktop.detector import SignDetector
from desktop.languages import LANGUAGES
from desktop.tracker import Tracker, guess
from desktop.verdict import SURE
from desktop.video import even_pictures

STEP = 0.08         # seconds between two pictures


def live_frames(path, tracker):
    video, frames, due, number = cv2.VideoCapture(str(path)), [], 0.0, 0
    rate = video.get(cv2.CAP_PROP_FPS) or 30
    while True:
        ok, picture = video.read()
        if not ok:
            return frames
        if number / rate >= due - 1e-6:
            frames.append(tracker.read(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)))
            due += STEP
        number += 1


def signs_in(frames):
    def rest(frame):                    # the same person with the hands out of sight
        frame = frame.copy()
        frame[N_POSE:] = 0
        return frame
    detector, signs = SignDetector(), []
    for i, frame in enumerate([rest(frames[0])] * 12 + frames + [rest(frames[-1])] * 18):
        event = detector.push(frame, i * STEP)
        if isinstance(event, list) and event:
            signs.append(event)
    return signs


def score(answers):
    """``answers`` are (word, guesses or None)."""
    first = np.array([bool(g) and g[0][0] == word for word, g in answers])
    three = np.array([bool(g) and word in [w for w, _ in g[:3]] for word, g in answers])
    clear = np.array([bool(g) and g[0][1] >= SURE for _, g in answers])
    return {"videos": len(answers), "right": first.mean(), "in_first_3": three.mean(), "clear_answers": clear.mean(),
            "clear_answers_right": first[clear].mean() if clear.any() else 0.0, "no_sign_found": sum(not g for _, g in answers)}


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in LANGUAGES:
        sys.exit(__doc__)
    language, tracker, answers = LANGUAGES[sys.argv[1]], Tracker(), []
    videos = json.loads(Path(sys.argv[2]).read_text())
    for i, video in enumerate(videos):
        tracker.reset()
        whole = guess([tracker.read(picture) for _, picture in even_pictures(video["file"])], language)
        tracker.reset()
        live = [guess(sign, language)[:5] for sign in signs_in(live_frames(video["file"], tracker))]
        answers.append({**video, "whole": whole[:5], "live": live})
        if i % 25 == 0 or i == len(videos) - 1:
            Path(sys.argv[3]).write_text(json.dumps(answers))
            print(f"{i + 1} of {len(videos)}", flush=True)
    for way in ("whole", "live"):
        rows = score([(a["word"], a[way] if way == "whole" else (a["live"][0] if a["live"] else None)) for a in answers])
        print(way, {k: v if isinstance(v, int) else round(100 * float(v), 1) for k, v in rows.items()})
