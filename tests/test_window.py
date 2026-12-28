"""The real window, off the screen: it opens, reads files, survives wrong ones and keeps both languages apart."""
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)         # OpenCV points Qt to its own plugins on Linux
pytest.importorskip("PySide6")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from desktop.window import Window  # noqa: E402


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    made = Window(camera=99, folder=tmp_path / "kept")
    made.show()
    yield made
    made.close()
    app.processEvents()


def pause(milliseconds):
    """Like the running app. QTest.qWait would keep Python's other threads from working."""
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def wait(test, seconds=60):
    end = time.time() + seconds
    while not test() and time.time() < end:
        pause(20)
    assert test()


def give(window, path):
    window.read_file(str(path))
    assert not window.camera_button.isEnabled()
    wait(lambda: not window.busy)
    assert window.camera_button.isEnabled() and window.picker.isEnabled()
    return window.message.text()


def grey_video(path, pictures=20):
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (160, 120))
    for i in range(pictures):
        out.write(np.full((120, 160, 3), 100 + i, np.uint8))
    out.release()
    return path


def test_files(window, tmp_path):
    (tmp_path / "bad.mp4").write_bytes(b"this is not a video")
    assert "can't be opened" in give(window, tmp_path / "bad.mp4")
    assert "too long" in give(window, ROOT / "docs" / "SRMIST_EchoGesture_demo.mp4")
    assert "Done" in give(window, grey_video(tmp_path / "nobody.mp4"))
    assert window.verdict.text() == "I couldn't see a sign" and window.result.isVisible()
    assert "can't be opened" in give(window, tmp_path / "missing.mp4")
    assert not window.result.isVisible()                    # the answer before must not stay


def test_closing_a_video_while_it_is_read(window, tmp_path):
    window.read_file(str(grey_video(tmp_path / "long.mp4", 110)))
    wait(lambda: window.showing)
    window.turn_off()
    wait(lambda: not window.busy, 10)
    assert window.message.text() == "The video is closed." and window.camera_button.isEnabled()


def test_no_camera(window):
    window.turn_on()
    wait(lambda: not window.busy)
    assert "camera didn't start" in window.message.text()


def test_languages_and_views(window, tmp_path):
    assert window.language.id == "asl"
    window.use_language("isl")
    window.show_view("words")
    assert len(window.shown) == 151 and "151" in window.score.text()
    window.shown[3].click()
    assert window.view == "practise" and window.target == window.language.words[3]
    again = Window(camera=99, folder=tmp_path / "kept")
    assert again.language.id == "isl"
    again.close()
