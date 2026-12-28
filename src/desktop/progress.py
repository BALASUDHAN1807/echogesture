"""The words that someone signed correctly, kept on this computer only, in one file for each sign language."""
import json
import os
import random


def _is_trace(trace):
    """Whether a kept drawing is whole. Damaged ones are left out."""
    def point(p):
        return p is None or (isinstance(p, list) and len(p) == 2 and all(isinstance(v, (int, float)) for v in p))
    try:
        return len(trace) == 2 and all(
            all(point(p) for p in hand["path"]) and len(hand["path"]) > 1
            and all(isinstance(e["step"], int) and len(e["points"]) == 21 and all(point(p) for p in e["points"]) for e in hand["echoes"])
            for hand in trace)
    except (TypeError, KeyError):
        return False


class Progress:
    def __init__(self, words, path):
        self.path, self.words = path, {}
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.words = {word: saved[word] for word in words if word in saved and _is_trace(saved[word])}
        except (OSError, ValueError, TypeError):
            pass                            # nothing saved, or not readable: start fresh

    def __contains__(self, word):
        return word in self.words

    def __len__(self):
        return len(self.words)

    def add(self, word, trace):
        self.words[word] = trace
        self._save()

    def clear(self):
        self.words = {}
        self._save()

    def _save(self):
        """Writes a new file first, so that a crash can't leave half a file."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            new = self.path.with_suffix(".new")
            new.write_text(json.dumps(self.words), encoding="utf-8")
            os.replace(new, self.path)
        except OSError:
            pass                            # the disk is full or locked: keep it for this visit


def next_word(language, progress, current=None, choose=random.choice):
    """Easy words first, the ones that the app mixes up last, and never the same word twice in a row."""
    def left(words):
        return [w for w in words if w != current and w not in progress]
    for words in (left(language.easy), left(w for w in language.words if w not in language.hard), left(language.words)):
        if words:
            return choose(words)
    return choose([w for w in language.words if w != current])
