"""What to tell the person after a sign."""
from dataclasses import dataclass

SURE = 0.4          # below this the app says that it is not sure
CLOSE = 0.12


def name(word):
    return word[0] + word[1:].lower()


@dataclass(frozen=True)
class Verdict:
    kind: str           # yes, no or unsure
    title: str
    detail: str
    word: str = None    # the word that was signed correctly, or None


def judge(guesses, target, tip):
    """``guesses`` are (word, chance), best first. ``target`` is the word to practise, or None for any word."""
    best, chance = guesses[0]
    sure = chance >= SURE
    if target is None:
        if sure:
            return Verdict("yes", name(best), "That's the word the app saw.", best)
        return Verdict("unsure", "I'm not sure about that one", tip)
    if sure and best == target:
        return Verdict("yes", f"Yes, that's {name(target)}", "The drawing is now in your words.", target)
    rank = [word for word, _ in guesses].index(target)
    if rank < 3 and guesses[rank][1] >= CLOSE:
        detail = (f"It looks like {name(target)}, but not clearly enough yet. {tip}" if rank == 0
                  else f"It's between {name(best)} and {name(target)}. Compare the two signs.")
        return Verdict("unsure", "Close. Try once more", detail)
    if sure:
        return Verdict("no", f"That looked like {name(best)}", f"Check how {name(target)} is signed, then try again.")
    return Verdict("unsure", "I couldn't tell", tip)
