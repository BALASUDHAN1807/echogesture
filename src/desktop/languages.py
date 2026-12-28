"""The sign languages of the app: for each one its model, words, notes and links to videos of the signs."""
import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from urllib.parse import quote

from config import CLASSES_PATH, MODEL_DIR, MODEL_PATH


@dataclass(frozen=True)
class Language:
    id: str
    short: str
    name: str
    model: Path
    classes: Path
    help: str             # address of a video of the sign, with {word} in it
    easy: tuple           # the most reliable words, practised first
    hard: tuple           # words that the app often mixes up, practised last
    accuracy: str
    note: str = ""

    @cached_property
    def words(self):
        return tuple(json.loads(self.classes.read_text(encoding="utf-8")))

    def help_for(self, word):
        return self.help.replace("{word}", quote(word.lower()))


LANGUAGES = {language.id: language for language in (
    Language(
        id="asl", short="American", name="American Sign Language",
        model=MODEL_PATH, classes=CLASSES_PATH,
        help="https://www.signasl.org/sign/{word}",
        easy=("HELP", "APPLE", "BLUE", "TABLE", "FISH", "YEAR", "COUSIN", "NO", "HAT", "MANY", "MAN", "BIRD", "CAN",
            "TALL", "DARK", "BASKETBALL", "BED", "WHITE", "WORK", "BLACK"),
        hard=("SCHOOL", "CORN", "FINE", "PIZZA", "THIN", "SAME"),
        accuracy="On 258 real test videos it gave a clear answer about 3 times out of 4, and about 95% of "
                 "those answers were right. Expect less with dim light, and with people who sign differently "
                 "from the training videos."),
    Language(
        id="isl", short="Indian", name="Indian Sign Language",
        model=MODEL_DIR / "isl" / "isl_int8.onnx", classes=MODEL_DIR / "isl" / "isl_classes.json",
        help="https://www.youtube.com/results?search_query=ISLRTC+Indian+Sign+Language+{word}",
        easy=("TEACHER", "DOG", "COW", "BIRD", "PLANE", "TEMPLE", "NEWSPAPER", "PEACE", "SICK", "GRANDFATHER",
            "GOOD AFTERNOON", "WE", "ANIMAL", "PLAYER", "CAMERA", "CAT", "STUDENT", "TELEVISION", "LAPTOP", "SHOES"),
        hard=("MEDICINE", "TODAY", "YOU (PLURAL)", "BIG OR LARGE", "WIFE", "FISH", "LOUD", "RACE (ETHNICITY)",
            "EVENING", "HOUR", "BOOK", "MOTHER", "SISTER", "LOCATION", "PHOTOGRAPH", "TOOL", "WIDE"),
        accuracy="On 498 real test videos it gave a clear answer about 2 times out of 3, and about 95% of "
                 "those answers were right. The same few people are probably in the training videos too, so "
                 "expect less for yourself and in dim light.",
        note="The Indian words haven't been checked by an ISL teacher yet, and signs differ between regions."),
)}
