"""Split the INCLUDE points into training and test videos, without the same take in both.

    python split_include.py include.npz ../data

People signed each word three or four times in a row, so the videos have neighbouring numbers (MVI_9719 to MVI_9722).
The official INCLUDE test list has a repeat of the same take in training for 95.6 % of its videos, which makes scores
look better than they are. Here one whole run of takes for each word is kept for the test.
The person can still appear in training with other words: the dataset does not say who is signing.
"""
import re
import sys
from pathlib import Path

import numpy as np

GAP = 3      # numbers further apart than this belong to another run


def runs(words, numbers):
    """A number for each video, the same for all takes of one word in one run."""
    run, k = np.zeros(len(words), int), 0
    for w in sorted(set(words)):
        at = np.where(words == w)[0]
        previous = None
        for i in at[np.argsort(numbers[at])]:
            k += previous is None or numbers[i] - previous > GAP
            run[i], previous = k, numbers[i]
    return run


def take_numbers(paths):
    return np.array([int(re.search(r"\d+", p.split("/")[-1])[0]) for p in paths])


def split(paths, seed=7):
    """(training videos, test videos, words left out because only one run exists)."""
    words = np.array(["/".join(p.split("/")[:2]) for p in paths])
    run = runs(words, take_numbers(paths))
    rng, test, single = np.random.default_rng(seed), [], []
    for w in sorted(set(words)):
        its = sorted(set(run[words == w]))
        if len(its) < 2:
            single.append(str(w))
            continue
        if len(its) > 2:                      # a run of one video says little: do not test on it
            its = [r for r in its if (run == r).sum() >= 2]
        test += list(np.where(run == rng.choice(its))[0])
    test = np.array(sorted(test))
    train = np.array([i for i in range(len(words)) if i not in set(test) and words[i] not in single])
    assert not set(run[train]) & set(run[test])
    return words, train, test, single


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Use: python split_include.py include.npz ../data")
    d = np.load(sys.argv[1])
    X, L = d["X"].astype(np.float32), d["L"]
    words, train, test, single = split(d["path"])
    for name, i in (("isl_train", train), ("isl_test", test)):
        np.savez(Path(sys.argv[2]) / f"{name}.npz", X=X[i], L=L[i], y=words[i])
        print(name, len(i), "videos,", len(set(words[i])), "words")
    print("Left out, only one run:", ", ".join(single))
