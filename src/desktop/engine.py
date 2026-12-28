"""Reads the camera or a video file in the background, so that the window never waits for it."""
import logging
import queue
import threading
import time

from PySide6.QtCore import QThread, Signal

from desktop.detector import SignDetector, hand_seen
from desktop.languages import LANGUAGES
from desktop.video import Camera, VideoError, even_pictures

READY = "Ready. Make the sign, then lower your hands."
SLOW = "This computer is slow right now, so it can miss signs. Use the 3-second timer and sign slowly."
MOVE_BACK = "Move back until the camera sees your head and both shoulders."
SLOWEST = 4             # pictures a second. Below this the start of a sign is often missed
RECORDING = 3.0         # seconds that the timer records

log = logging.getLogger("echogesture")


class Engine(QThread):
    loaded = Signal()                       # the tracker is ready
    opened = Signal(bool)                   # pictures are coming, True for the camera and False for a file
    picture = Signal(object, object)        # a picture in RGB and the points in it
    status = Signal(str)
    state = Signal(str)                     # idle, signing or reading
    answer = Signal(object, object, str)    # the frames of a sign, the guesses (or None without a hand) and the language
    closed = Signal(str)                    # no more pictures, and why

    def __init__(self, language, camera=0, parent=None):
        super().__init__(parent)
        self.language = language            # the window sets these two at any time
        self.paused = False
        self._camera = camera
        self._jobs = queue.Queue()
        self._stop = threading.Event()
        self._record = threading.Event()
        self._tracker = None

    # Called by the window
    def turn_on_camera(self):
        self._begin(("camera", None))

    def read_file(self, path):
        self._begin(("file", path))

    def _begin(self, job):
        self.stop()
        self._jobs.put(job)

    def stop(self):
        self._stop.set()
        self._record.clear()

    def record(self):
        """Read the next 3 seconds as one sign."""
        self._record.set()

    def shut_down(self):
        self.stop()
        self._jobs.put(None)
        self.wait(10000)

    # In the background
    def run(self):
        try:
            self._load()
        except Exception:                   # shown when someone starts: maybe it works by then
            log.exception("The sign reader did not load")
        while (job := self._jobs.get()) is not None:
            if not self._jobs.empty():
                continue                    # something newer is waiting
            self._stop.clear()
            kind, path = job
            message = "The camera is off." if kind == "camera" else "The video is closed."
            try:
                self._load()
                if kind == "camera":
                    self._watch()
                elif self._read(path):
                    message = "Done. Try another file, or use your camera."
            except VideoError as error:
                message = str(error)
            except Exception:
                log.exception("Reading stopped")
                message = "Something went wrong while reading. Try again, or restart the app."
            self.state.emit("idle")
            self.closed.emit(message)

    def _load(self):
        if self._tracker is None:
            from desktop.tracker import Tracker     # MediaPipe takes a few seconds to load
            self._tracker = Tracker()
            self.loaded.emit()

    def _guess(self, frames):
        from desktop.tracker import guess
        language = self.language
        self.state.emit("reading")
        guesses = guess(frames, LANGUAGES[language]) if len(frames) > 1 and hand_seen(frames) else None
        self.answer.emit(frames, guesses, language)
        self.state.emit("idle")

    def _read(self, path):
        """Reads a file as one sign. False when it was closed before the end."""
        self._tracker.reset()
        frames = []
        for number, picture in even_pictures(path, self._stop.is_set):
            if number == 1:
                self.opened.emit(False)
                self.state.emit("reading")
            frames.append(self._tracker.read(picture))
            self.picture.emit(picture, frames[-1])
            self.status.emit(f"Reading the video: {round(number / 32 * 100)}%")
        if self._stop.is_set():
            return False
        self._guess(frames)
        return True

    def _watch(self):
        """Reads picture after picture until the camera is turned off."""
        camera = Camera(self._camera)
        try:
            self._tracker.reset()
            self.opened.emit(True)
            self.status.emit(READY)
            detector, language, times, recording, quiet_until = SignDetector(), self.language, [], None, 0.0
            while not self._stop.is_set():
                picture = camera.read()
                if self.paused:
                    detector, recording = SignDetector(), None
                    continue
                frame = self._tracker.read(picture)
                now = time.perf_counter()
                self.picture.emit(picture, frame)
                times = [*times[-11:], now]
                if language != self.language:           # a sign that began in the other language does not count
                    detector, language, recording = SignDetector(), self.language, None
                    self._record.clear()
                    self.state.emit("idle")
                if self._record.is_set():
                    self._record.clear()
                    recording = (now, [])
                    self.state.emit("signing")
                if recording:
                    recording[1].append(frame)
                    if now - recording[0] >= RECORDING:
                        self._guess(recording[1])
                        detector, recording, quiet_until = SignDetector(), None, now + 2.5
                    continue
                event = detector.push(frame, now)
                if event == "start":
                    self.state.emit("signing")
                    self.status.emit("Watching your sign")
                elif event is not None:
                    self._guess(event)
                    quiet_until = now + 2.5
                elif not detector.signing and now > quiet_until:
                    slow = len(times) == 12 and 11 / (now - times[0]) < SLOWEST
                    self.status.emit(MOVE_BACK if not (frame[1, 2] and frame[2, 2]) else SLOW if slow else READY)
        finally:
            camera.close()
