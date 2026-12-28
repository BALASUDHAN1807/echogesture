"""Pictures from a video file or a camera."""
import sys
import threading
import time

import cv2
import numpy as np

from config import T

LONGEST = 12            # seconds in a video file


class VideoError(Exception):
    """Its text is shown to the person."""


def even_pictures(path, stopped=lambda: False):
    """Gives (number, picture) for 32 pictures in RGB, evenly spread over a video file, or for all when there are fewer."""
    video = cv2.VideoCapture(str(path))
    try:
        if not video.isOpened() or video.get(cv2.CAP_PROP_FRAME_WIDTH) < 1:
            raise VideoError("This file can't be opened. Try an MP4 or WebM video.")
        promised = video.get(cv2.CAP_PROP_FRAME_COUNT)          # some files don't say, or say something strange
        rate = video.get(cv2.CAP_PROP_FPS)
        rate = rate if 1 <= rate <= 240 else 30
        if promised / rate > LONGEST:
            raise VideoError(f"That video is too long. Use a clip with one sign, up to {LONGEST} seconds.")
        count = 0
        while video.grab():                                     # so count the pictures that are really there
            count += 1
            if stopped():
                return
            if count / rate > LONGEST and video.get(cv2.CAP_PROP_POS_MSEC) > LONGEST * 1000:
                raise VideoError(f"That video is too long. Use a clip with one sign, up to {LONGEST} seconds.")
        if count == 0 or promised > 0 and count < 0.8 * promised:
            raise VideoError("This video is damaged or not complete. Try another file.")
    finally:
        video.release()

    wanted = set(np.linspace(0, count - 1, min(T, count)).round().astype(int).tolist())
    video = cv2.VideoCapture(str(path))
    try:
        for i in range(count):
            if stopped() or not video.grab():
                return
            if i in wanted:
                ok, picture = video.retrieve()
                if not ok:
                    raise VideoError("This video is damaged or not complete. Try another file.")
                yield len([w for w in wanted if w <= i]), cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)
    finally:
        video.release()


class Camera:
    """Always gives the newest picture, so that a slow computer does not fall behind. ``source`` is a camera number, or a
    video file that is played again and again, for tests and demos."""

    def __init__(self, source=0):
        self._file = not isinstance(source, int)
        system = {"win32": cv2.CAP_DSHOW, "darwin": cv2.CAP_AVFOUNDATION}.get(sys.platform, cv2.CAP_ANY)
        self._video = cv2.VideoCapture(source) if self._file else cv2.VideoCapture(source, system)
        if not self._file:
            self._video.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self._video.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        ok, picture = self._video.read()
        if not ok:
            self._video.release()
            raise VideoError("The camera didn't start. Connect it, close other apps that use it, and allow desktop apps to use "
                             "the camera in your system's privacy settings. You can also use a video file.")
        self._new = threading.Condition()
        self._picture, self._number, self._given = picture, 1, 0
        self._open = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        failed = 0
        pause = 1 / min(max(self._video.get(cv2.CAP_PROP_FPS), 10), 60) if self._file else 0
        while self._open and failed < 30:
            ok, picture = self._video.read()
            if not ok and self._file:
                self._video.set(cv2.CAP_PROP_POS_FRAMES, 0)
            failed = 0 if ok else failed + 1
            if ok:
                with self._new:
                    self._picture, self._number = picture, self._number + 1
                    self._new.notify_all()
            time.sleep(pause if ok else 0.03)
        self._open = False
        self._video.release()
        with self._new:
            self._new.notify_all()

    def read(self):
        """The newest picture in RGB. Waits for one that was not given before. Raises VideoError when the camera stopped."""
        with self._new:
            self._new.wait_for(lambda: self._number > self._given or not self._open, timeout=5)
            if self._number <= self._given:
                raise VideoError("The camera stopped. Turn it on again to go on.")
            self._given = self._number
            return cv2.cvtColor(self._picture, cv2.COLOR_BGR2RGB)

    def close(self):
        self._open = False
        self._thread.join(timeout=3)
