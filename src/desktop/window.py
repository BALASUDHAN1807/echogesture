"""The window of the app: Practise, Sign anything and Words."""
import json
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from desktop.detector import advice
from desktop.engine import Engine
from desktop.languages import LANGUAGES
from desktop.paint import icon, logo
from desktop.progress import Progress, next_word
from desktop.trace import trace_of
from desktop.verdict import Verdict, judge, name
from desktop.widgets import GuessBars, Picker, Stage, TraceView, WordCard

try:
    from PySide6.QtTextToSpeech import QTextToSpeech
except ImportError:
    QTextToSpeech = None

STYLE = """
QWidget { color: #0e1b3d; }
QMainWindow, QDialog, #page, #side, QScrollArea, QScrollArea > QWidget > QWidget { background: #f2f6f9; }
QScrollArea { border: none; }
QPushButton { min-height: 26px; padding: 7px 17px; border: 2px solid #c9d4de; border-radius: 9px; background: white; font-weight: 600; }
QPushButton:hover { border-color: #0e1b3d; }
QPushButton:focus, QComboBox:focus { border-color: #0b7f7b; }
QPushButton:disabled { color: #7c879d; }
QPushButton#main { background: #ffc93c; border-color: #ffc93c; }
QPushButton#main:hover { background: #ffd768; border-color: #ffd768; }
QPushButton#main:focus { border-color: #0e1b3d; }
QPushButton#main:disabled { background: #d9c58c; border-color: #d9c58c; }
QPushButton#dark { background: transparent; color: white; border-color: #5a6b95; }
QPushButton#dark:hover, QPushButton#dark:focus { border-color: white; }
QPushButton#dark:disabled { color: #8f9bb8; }
QPushButton#nav { background: transparent; border: none; border-bottom: 3px solid transparent; border-radius: 0; padding: 7px 14px; }
QPushButton#nav:hover, QPushButton#nav:focus { border-bottom-color: #c9d4de; }
QPushButton#nav:checked { border-bottom-color: #0e1b3d; }
QPushButton#link { background: transparent; border: none; color: #0b6d69; padding: 4px 0; text-decoration: underline; }
QComboBox { min-height: 26px; padding: 6px 12px; border: 2px solid #c9d4de; border-radius: 9px; background: white; font-weight: 600; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox QAbstractItemView { background: white; selection-background-color: #d5f1ef; selection-color: #0e1b3d; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 0; }
QScrollBar::handle:vertical { background: #c0cad6; border-radius: 4px; min-height: 40px; margin: 0 0 0 4px; }
QScrollBar::handle:vertical:hover { background: #93a1b5; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: transparent; border: none; height: 0; }
QToolTip { background: white; color: #0e1b3d; border: 1px solid #c9d4de; }
QLabel#brand { font-size: 19px; font-weight: 700; }
QLabel#target { font-size: 46px; font-weight: 700; }
QLabel#title { font-size: 32px; font-weight: 700; }
QLabel#verdict { font-size: 23px; font-weight: 700; }
QLabel#line { font-size: 23px; font-weight: 600; }
QLabel#soft { color: #4a5874; }
QLabel#cover { color: white; font-size: 17px; }
#result { background: white; border: 2px solid #c9d4de; border-radius: 12px; }
#result[kind="yes"] { background: #d5f1ef; border-color: #7cc9c4; }
#result[kind="unsure"] { background: #fff3cf; border-color: #ecd48b; }
"""

COVER = "Your fingertips draw each sign as a trail of light. The video stays on this computer."
ABOUT = """<h3>EchoGesture</h3>
<p><b>It knows {count} words of {name}</b>, and can't follow sentences. American and Indian signs are different languages. {note}</p>
<p><b>It can be wrong.</b> {accuracy} Don't rely on it for medical, legal or emergency communication.</p>
<p><b>Your video is never sent or saved.</b> The app turns it into points on this computer, and only keeps the drawings of signs that
you got right.</p>
<p>A student project by Balasudhan R, first made for the Samsung PRISM XR Hackathon 2026. The American signs were learned from the
<a href="https://github.com/dxli94/WLASL">WLASL</a> dataset, the Indian signs from <a href="https://zenodo.org/records/4010759">INCLUDE</a>
by IIT Madras and AI4Bharat with hand points from <a href="https://zenodo.org/records/6674324">OpenHands</a>
(<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>). For academic and non-commercial use only.</p>"""


def label(text="", kind=None, wrap=True):
    made = QLabel(text)
    made.setWordWrap(wrap)
    made.setTextFormat(Qt.PlainText)
    if kind:
        made.setObjectName(kind)
    return made


def button(text, action, kind=None):
    made = QPushButton(text)
    made.setCursor(Qt.PointingHandCursor)
    made.clicked.connect(lambda: action())
    if kind:
        made.setObjectName(kind)
    return made


def row(*parts, stretch=True):
    made = QHBoxLayout()
    made.setSpacing(10)
    for part in parts:
        made.addWidget(part)
    if stretch:
        made.addStretch()
    return made


def data_folder():
    return Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation))


class Window(QMainWindow):
    def __init__(self, camera=0, folder=None):
        super().__init__()
        self.setWindowTitle("EchoGesture")
        self.setWindowIcon(icon())
        self.setStyleSheet(STYLE)
        self.resize(1180, 760)
        self.folder = Path(folder) if folder else data_folder()
        self.language = LANGUAGES[self._kept_language()]
        self.progress = None
        self.target = None
        self.line = []
        self.view = "practise"
        self.live = False           # the camera is on
        self.busy = False           # something is starting, or a file is being read
        self.voice = None

        self.engine = Engine(self.language.id, camera)
        self.engine.opened.connect(self._opened)
        self.engine.picture.connect(lambda picture, frame: self.stage.show_picture(picture, frame, self.live) if self.showing else None)
        self.engine.status.connect(self._say)
        self.engine.state.connect(self.stage_state)
        self.engine.answer.connect(self._answer)
        self.engine.closed.connect(self._closed)
        self.showing = False        # pictures are coming

        self._build()
        self.countdown = QTimer(self, interval=800)
        self.countdown.timeout.connect(self._count)
        self.use_language(self.language.id)
        self.engine.start()

    # ------------------------------------------------------------ the screens
    def _build(self):
        brand = QLabel()
        brand.setPixmap(logo(68))
        brand.setScaledContents(True)
        brand.setFixedSize(34, 34)
        self.tabs = QButtonGroup(self)
        self.nav = {}
        for view, text in (("practise", "Practise"), ("anything", "Sign anything"), ("words", "Words")):
            tab = button(text, lambda view=view: self.show_view(view), "nav")
            tab.setCheckable(True)
            self.tabs.addButton(tab)
            self.nav[view] = tab
        self.picker = Picker()
        self.picker.setAccessibleName("Sign language")
        for language in LANGUAGES.values():
            self.picker.addItem(language.short, language.id)
        self.picker.activated.connect(lambda: self.use_language(self.picker.currentData()))
        header = QHBoxLayout()
        header.setSpacing(10)
        for part in (brand, label("EchoGesture", "brand", False)):
            header.addWidget(part)
        header.addStretch()
        for tab in self.nav.values():
            header.addWidget(tab)
        header.addStretch()
        header.addWidget(label("Sign language", None, False))
        header.addWidget(self.picker)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._sign_page())
        self.pages.addWidget(self._words_page())
        self.fact = label("", "soft", False)
        footer = row(self.fact, stretch=True)
        footer.addWidget(button("About this app", self.about, "link"))
        page = QWidget(objectName="page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 16, 28, 10)
        layout.setSpacing(14)
        layout.addLayout(header)
        layout.addWidget(self.pages, 1)
        layout.addLayout(footer)
        self.setCentralWidget(page)
        self.nav["practise"].setChecked(True)

    def _sign_page(self):
        self.stage = Stage()
        self.cover = QWidget(self.stage)
        self.message = label(COVER, "cover")
        self.camera_button = button("Turn on camera", self.turn_on, "main")
        self.file_button = button("Use a video file", self.choose_file, "dark")
        cover = QVBoxLayout(self.cover)
        cover.setContentsMargins(28, 28, 28, 28)
        cover.setSpacing(16)
        cover.addStretch()
        cover.addWidget(self.message)
        cover.addLayout(row(self.camera_button, self.file_button))
        over = QVBoxLayout(self.stage)
        over.setContentsMargins(0, 0, 0, 0)
        over.addWidget(self.cover)

        self.status = label("", None)
        self.timer_button = button("Use a 3-second timer", self.start_timer)
        self.off_button = button("Turn off camera", self.turn_off)
        self.strip = QWidget()
        strip = QHBoxLayout(self.strip)
        strip.setContentsMargins(0, 0, 0, 0)
        strip.addWidget(self.status, 1)
        strip.addWidget(self.timer_button)
        strip.addWidget(self.off_button)
        self.strip.hide()

        # Practise
        self.practise = QWidget()
        self.word = label("", "target")
        self.hard = label("The app often mixes this one up, so don't worry if it says no.", "soft")
        ask = QVBoxLayout(self.practise)
        ask.setContentsMargins(0, 0, 0, 0)
        ask.addWidget(label("Sign this word"))
        ask.addWidget(self.word)
        ask.addWidget(self.hard)
        ask.addLayout(row(button("See how it's signed", lambda: QDesktopServices.openUrl(QUrl(self.language.help_for(self.target)))),
                          button("Another word", self.another)))
        # Sign anything
        self.anything = QWidget()
        self.any_title = label("", "title")
        self.line_label = label("", "line")
        self.speak_button = button("Say it aloud", self.speak)
        self.undo_button = button("Remove last word", self.undo)
        ask = QVBoxLayout(self.anything)
        ask.setContentsMargins(0, 0, 0, 0)
        ask.addWidget(self.any_title)
        ask.addWidget(label("Make one sign at a time and lower your hands after each one. The words line up here."))
        ask.addWidget(self.line_label)
        ask.addLayout(row(self.speak_button, self.undo_button))
        self.anything.hide()

        self.steps = label("1.  Turn on the camera and sit back, so it sees your head and both shoulders.\n\n"
                           "2.  Make one sign, then lower your hands.\n\n3.  The app tells you which word it saw.")
        self.result = QFrame(objectName="result")
        self.verdict, self.detail = label("", "verdict"), label()
        self.trace, self.guesses = TraceView(), GuessBars()
        self.next_button = button("Next word", self.another, "main")
        box = QVBoxLayout(self.result)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(10)
        for part in (self.verdict, self.detail, self.trace, self.guesses):
            box.addWidget(part)
        box.addLayout(row(self.next_button))
        self.result.hide()

        side = QWidget(objectName="side")
        right = QVBoxLayout(side)
        right.setContentsMargins(0, 0, 10, 0)
        right.setSpacing(18)
        for part in (self.practise, self.anything, self.steps, self.result):
            right.addWidget(part)
        right.addStretch()
        scroll = QScrollArea(widgetResizable=True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(side)
        scroll.setMinimumWidth(350)
        left = QVBoxLayout()
        left.setSpacing(12)
        left.addWidget(self.stage, 1)
        left.addWidget(self.strip)
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(30)
        layout.addLayout(left, 3)
        layout.addWidget(scroll, 2)
        return page

    def _words_page(self):
        self.score = label()
        self.clear_button = button("Delete my progress", self.clear)
        self.cards = QWidget()
        self.grid = QGridLayout(self.cards)
        self.grid.setContentsMargins(0, 0, 8, 8)
        self.grid.setSpacing(12)
        self.words_scroll = QScrollArea(widgetResizable=True)
        self.words_scroll.setWidget(self.cards)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(label("Your words", "title"))
        top = QHBoxLayout()
        top.addWidget(self.score, 1)
        top.addWidget(self.clear_button)
        layout.addLayout(top)
        layout.addWidget(self.words_scroll, 1)
        return page

    # ------------------------------------------------------------ choices
    def _kept_language(self):
        try:
            kept = json.loads((self.folder / "settings.json").read_text(encoding="utf-8"))["language"]
            return kept if kept in LANGUAGES else "asl"
        except (OSError, ValueError, KeyError, TypeError):
            return "asl"

    def use_language(self, id):
        """Everything that belongs to one sign language: its words, progress, help and notes."""
        self.language = LANGUAGES[id]
        self.engine.language = id
        self.progress = Progress(self.language.words, self.folder / f"words-{id}.json")
        self.picker.setCurrentIndex(self.picker.findData(id))
        self._cancel_timer()
        self.any_title.setText(f"Sign any of the {len(self.language.words)} words")
        self.fact.setText(f"{self.language.name}, {len(self.language.words)} words. It can be wrong, and your video is never sent or saved.")
        self.line = []
        self._show_line()
        self.target = None
        self.another()
        if self.view == "words":
            self._list_words()
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / "settings.json").write_text(json.dumps({"language": id}), encoding="utf-8")
        except OSError:
            pass                    # keep it for this visit

    def show_view(self, view):
        self.view = view
        self.nav[view].setChecked(True)
        self.engine.paused = view == "words"
        self.practise.setVisible(view == "practise")
        self.anything.setVisible(view == "anything")
        self.result.hide()
        self.steps.show()
        if view == "words":
            self._cancel_timer()
            self._list_words()
        self.pages.setCurrentIndex(1 if view == "words" else 0)

    def another(self):
        self.choose(next_word(self.language, self.progress, self.target))

    def choose(self, word):
        self.target = word
        self.word.setText(name(word))
        self.hard.setVisible(word in self.language.hard)
        self.result.hide()
        self.steps.show()

    # ------------------------------------------------------------ camera and files
    def _wait(self, message):
        """Something is starting: no second start until it is done."""
        self.busy = True
        self.message.setText(message)
        self.result.hide()          # an old answer must not look like the new one
        self.steps.show()
        for part in (self.camera_button, self.file_button, self.picker):
            part.setEnabled(False)

    def turn_on(self):
        self._wait("Getting ready. The first time takes a few seconds.")
        self.engine.turn_on_camera()

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a video of one sign", "", "Videos (*.mp4 *.mov *.webm *.avi *.mkv *.m4v);;All files (*)")
        if path:
            self.read_file(path)

    def read_file(self, path):
        self._wait("Opening the video.")
        self.engine.read_file(path)

    def turn_off(self):
        self._cancel_timer()
        self.off_button.setEnabled(False)
        self.engine.stop()

    def _opened(self, live):
        self.live, self.showing = live, True
        self.stage.clear()
        self.cover.hide()
        self.strip.show()
        self.timer_button.setVisible(live)
        self.off_button.setText("Turn off camera" if live else "Close the video")
        self.off_button.setEnabled(True)
        if live:
            self.busy = False
            self.picker.setEnabled(True)

    def _closed(self, message):
        self.live = self.showing = self.busy = False
        self._cancel_timer()
        self.stage.clear()
        self.cover.show()
        self.strip.hide()
        self.message.setText(message)
        for part in (self.camera_button, self.file_button, self.picker):
            part.setEnabled(True)

    def _say(self, text):
        if not self.countdown.isActive() and self.status.text() != text:
            self.status.setText(text)

    def stage_state(self, state):
        self.stage.set_state(state)

    # ------------------------------------------------------------ the timer
    def start_timer(self):
        if self.live and not self.countdown.isActive():
            self.left = 4
            self.countdown.start()
            self._count()

    def _count(self):
        self.left -= 1
        self.stage.set_count(str(self.left) if self.left else "")
        self.status.setText(f"Get ready to sign: {self.left}" if self.left else "Sign now. You have 3 seconds.")
        if not self.left:
            self.countdown.stop()
            self.engine.record()

    def _cancel_timer(self):
        self.countdown.stop()
        self.stage.set_count("")

    # ------------------------------------------------------------ the answer
    def _answer(self, frames, guesses, language):
        if language != self.language.id or self.view == "words":
            return                  # changed while reading
        tip, trace = advice(frames), None
        if guesses is None:
            verdict = Verdict("unsure", "I couldn't see a sign", tip)
        else:
            verdict, trace = judge(guesses, self.target if self.view == "practise" else None, tip), trace_of(frames)
            if verdict.word:
                self.progress.add(verdict.word, trace)
                if self.view == "anything":
                    self.line.append(verdict.word)
                    self._show_line()
        self.verdict.setText(verdict.title)
        self.detail.setText(verdict.detail)
        self.result.setProperty("kind", verdict.kind)
        self.result.style().polish(self.result)
        self.trace.setVisible(trace is not None)
        self.guesses.setVisible(guesses is not None)
        if trace is not None:
            self.trace.play(trace)
            self.guesses.show_guesses(guesses)
        self.next_button.setVisible(self.view == "practise" and verdict.kind == "yes")
        self.steps.hide()
        self.result.show()
        self._say(verdict.title)

    def _show_line(self):
        self.line_label.setText(" ".join(w.lower() if i else name(w) for i, w in enumerate(self.line)))
        self.line_label.setVisible(bool(self.line))
        self.undo_button.setVisible(bool(self.line))
        self.speak_button.setVisible(bool(self.line) and QTextToSpeech is not None and bool(QTextToSpeech.availableEngines()))

    def undo(self):
        self.line = self.line[:-1]
        self._show_line()

    def speak(self):
        if self.voice is None:
            self.voice = QTextToSpeech(self)
        self.voice.stop()
        self.voice.say(self.line_label.text())

    # ------------------------------------------------------------ the words page
    def _list_words(self):
        count = len(self.progress)
        total = len(self.language.words)
        self.score.setText(f"You have drawn {count} of {total}. Choose a word to practise it." if count else
                           f"Each word you sign correctly leaves its drawing here. There are {total} to collect. Choose one to start.")
        self.clear_button.setVisible(count > 0)
        while self.grid.count():
            self.grid.takeAt(0).widget().deleteLater()
        self.shown = []
        for word in self.language.words:
            card = WordCard(word, self.progress.words.get(word))
            card.clicked.connect(lambda _=False, word=word: self._practise(word))
            self.shown.append(card)
        self._arrange()

    def _practise(self, word):
        self.show_view("practise")
        self.choose(word)

    def _arrange(self):
        columns = max((self.width() - 70) // (WordCard.WIDTH + self.grid.spacing()), 1)
        for column in range(self.grid.columnCount()):
            self.grid.setColumnStretch(column, 0)
        for column in range(columns):
            self.grid.setColumnStretch(column, 1)
        for i, card in enumerate(self.shown):
            self.grid.addWidget(card, i // columns, i % columns)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.view == "words":
            self._arrange()

    def clear(self):
        if QMessageBox.question(self, "Delete my progress", "Delete all your drawings? This can't be undone.") == QMessageBox.Yes:
            self.progress.clear()
            self._list_words()

    def about(self):
        box = QMessageBox(self)
        box.setWindowTitle("About EchoGesture")
        box.setIconPixmap(logo(64))
        box.setTextFormat(Qt.RichText)
        box.setText(ABOUT.format(count=len(self.language.words), name=self.language.name, note=self.language.note, accuracy=self.language.accuracy))
        box.exec()

    def closeEvent(self, event):
        self.hide()                 # stopping can take a moment
        self.engine.shut_down()
        super().closeEvent(event)
