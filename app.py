"""Starts the EchoGesture desktop app.

    python app.py                       uses the first camera
    python app.py --camera 1            uses another camera
    python app.py --camera sign.mp4     plays a video again and again as if it were the camera
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))


def main():
    parser = argparse.ArgumentParser(description="Practise sign language with your camera.")
    parser.add_argument("--camera", default="0", help="number of the camera (0 is the first), or a video file")
    camera = parser.parse_args().camera
    if not camera.isdigit() and not Path(camera).is_file():
        parser.error(f"no such video: {camera}")

    import cv2  # noqa: F401  On Linux it points Qt to its own plugins, so take that back before the window opens
    os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from desktop.window import Window

    app = QApplication(sys.argv[:1])
    app.setApplicationName("EchoGesture")
    app.setStyle("Fusion")                                  # looks the same on every system
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)   # the colours are made for a light window
    font = app.font()
    font.setPointSize(11)
    app.setFont(font)
    window = Window(int(camera) if camera.isdigit() else camera)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
