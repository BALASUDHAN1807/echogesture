"""Find the ISL words that the model can really tell apart, using the training videos only.

    python choose_words.py folds ../data/include.npz ../data        # makes isl_cv0..2_train.npz and _val.npz
    (train each one: python train.py --train ../data/isl_cv0_train.npz --val ../data/isl_cv0_val.npz --save-last \\
        --epochs 120 --seed 1 --init models/isl/pretrained_wlasl.pt --classes ../data/isl_cv_classes.json --out isl_cv0_s1.pt)
    python choose_words.py predict ../data ../data/isl_cv.npz       # what each model says about runs it never saw
    python choose_words.py pairs ../data/isl_cv.npz                 # words that may share one sign, to read by hand
    python choose_words.py choose ../data/isl_cv.npz models/isl/words.json
    python choose_words.py data ../data models/isl/words.json       # makes isl_app_train.npz and isl_app_test.npz

Nothing is chosen with the test videos of split_include.py: only the last step opens them, to keep the chosen words. Whole runs of takes are held back, like in the real test.
"""
import json
import sys
from pathlib import Path

import numpy as np

from split_include import split, runs, take_numbers

FOLDS = 3
MIXED = 0.25       # two words may share a sign when this share of their videos is read as the other one...
SEPARATE = 0.80    # ...and the model orders a video of each correctly less often than this (0.5 is a coin toss)
RECALL = 0.60      # a chosen word is found in at least this share of its held-back videos,
PRECISION = 0.50   # is right at least this often when the model says it,
RUNS = 2           # and was found in at least this many separate runs of takes
# "pairs" only finds signs with similar movement. These two were joined after looking at the training videos: the meanings
# are close and the hands do the same (shivering fists; pulling at the clothes near the shoulder). Pairs like Gift and Baby
# or Week and Month are different signs in the videos, so they stay apart. An ISL signer should still check this.
JOIN = {"COLD OR WINTER": ["Adjectives/88. cold", "Seasons/63. Winter"],
        "CLOTHING OR DRESS": ["Clothes/46. Clothing", "Clothes/38. Dress"]}
NAMES = {"BIG LARGE": "BIG OR LARGE", "SMALL LITTLE": "SMALL OR LITTLE", "FALL": "AUTUMN", "PANT": "TROUSERS"}      # clearer in the app


def assign(words, run, seed=11):
    """The fold in which each video is held back, or -1 when its word has only one run and must stay in training."""
    rng, fold = np.random.default_rng(seed), np.full(len(words), -1)
    for w in sorted(set(words)):
        its = rng.permutation(sorted(set(run[words == w])))
        if len(its) < 2:
            continue
        start = rng.integers(FOLDS)
        for k, r in enumerate(its):
            fold[run == r] = (start + k) % FOLDS
    return fold


def folds(source, target):
    d = np.load(source)
    X, L = d["X"].astype(np.float32), d["L"]
    words, train, _, _ = split(d["path"])
    run = runs(words, take_numbers(d["path"]))
    fold = np.full(len(words), -1)
    fold[train] = assign(words[train], run[train])
    for k in range(FOLDS):
        held = train[fold[train] == k]
        rest = train[fold[train] != k]
        assert not set(run[held]) & set(run[rest]) and set(words[held]) <= set(words[rest])
        for name, i in (("train", rest), ("val", held)):
            np.savez(Path(target) / f"isl_cv{k}_{name}.npz", X=X[i], L=L[i], y=words[i], run=run[i])
        print(f"fold {k}: {len(rest)} videos to train on, {len(held)} held back, {len(set(words[held]))} words checked")


def predict(folder, target):
    """Chances for every held-back video, from models that did not see its run. Seeds are averaged like in the app."""
    import torch
    from config import MODEL_DIR
    from features import load_sequences
    from model import EchoNet, Ensemble
    from train import fixed
    classes = json.loads((Path(folder) / "isl_cv_classes.json").read_text())
    P, y, run = [], [], []
    for k in range(FOLDS):
        nets = []
        for file in sorted(MODEL_DIR.glob(f"isl_cv{k}_s*.pt")):
            nets.append(EchoNet(len(classes)))
            nets[-1].load_state_dict(torch.load(file, map_location="cpu", weights_only=True))
        path = Path(folder) / f"isl_cv{k}_val.npz"
        seqs, labels = load_sequences(path)
        with torch.no_grad():
            P.append(Ensemble(nets).eval()(fixed(seqs)).softmax(1).numpy())
        y.append(labels)
        run.append(np.load(path)["run"])
        print(f"fold {k}, {len(nets)} models: {(np.array(classes)[P[-1].argmax(1)] == labels).mean():.3f} right")
    np.savez(target, P=np.concatenate(P), y=np.concatenate(y), run=np.concatenate(run), classes=np.array(classes))


def separation(P, y, a, b):
    """How often a random video of word a looks more like a (against b) than a random video of word b does."""
    lean = np.log(P[:, a] + 1e-9) - np.log(P[:, b] + 1e-9)
    left, right = lean[y == a][:, None], lean[y == b][None]
    return float(((left > right) + 0.5 * (left == right)).mean())


def read(source):
    d = np.load(source)
    classes = d["classes"].tolist()
    return d["P"], np.array([classes.index(w) for w in d["y"]]), d["run"], classes


def pairs(source):
    P, y, _, classes = read(source)
    said, checked, found = P.argmax(1), set(y), []
    for a in range(len(classes)):
        for b in range(a + 1, len(classes)):
            ways = [(said[y == i] == j).mean() for i, j in ((a, b), (b, a)) if i in checked]
            if not ways or np.mean(ways) < MIXED:
                continue
            both = a in checked and b in checked
            found.append((float(np.mean(ways)), ways, separation(P, y, a, b) if both else None, classes[a], classes[b]))
    for mean, ways, sep, a, b in sorted(found, reverse=True):
        verdict = "only one of them could be checked" if sep is None else "MAY SHARE A SIGN" if sep < SEPARATE else "different, only confused"
        print(f"{mean:.2f}  each way {' '.join(f'{w:.2f}' for w in ways):9}  order right {'  - ' if sep is None else f'{sep:.2f}'}  {a} | {b}: {verdict}")


def app_name(word):
    """Adjectives/83. big large -> BIG LARGE"""
    name = word.split("/")[1].split(". ", 1)[1].upper()
    return NAMES.get(name, name)


def choose(source, target):
    P, y, run, classes = read(source)
    names = {c: app_name(c) for c in classes}
    assert len(set(names.values())) == len(classes), "two words have the same name"
    for joined, members in JOIN.items():
        for m in members:
            assert m in names, m
            names[m] = joined
    groups = sorted(set(names.values()))
    of = np.array([groups.index(names[c]) for c in classes])
    G = np.stack([P[:, of == g].sum(1) for g in range(len(groups))], 1)
    truth, said = of[y], G.argmax(1)
    words, report = {}, {}
    for g, name in enumerate(groups):
        mine = truth == g
        right = mine & (said == g)
        recall = right.sum() / mine.sum() if mine.any() else 0.0
        precision = right.sum() / max((said == g).sum(), 1)
        keep = bool(recall >= RECALL and precision >= PRECISION and len(set(run[right])) >= RUNS)
        report[name] = {"kept": keep, "videos": int(mine.sum()), "recall": round(float(recall), 3), "precision": round(float(precision), 3)}
        if keep:
            words[name] = [c for c in classes if names[c] == name]
    Path(target).write_text(json.dumps({"words": words, "checked_on_training_runs": report}, indent=1))
    left = [w for w, r in report.items() if not r["kept"]]
    print(f"{len(words)} words kept, {len(left)} left out. All {len(groups)}: {(truth == said).mean():.3f} right on held-back training runs")
    print("Never held back, so not checked:", ", ".join(w for w in left if not report[w]["videos"]))
    print("Too unreliable:", ", ".join(f"{w} {report[w]['recall']:.2f}/{report[w]['precision']:.2f}" for w in left if report[w]["videos"]))


def data(folder, words_file):
    """The training and test videos of the chosen words, under the names that the app uses."""
    name_of = {c: name for name, members in json.loads(Path(words_file).read_text())["words"].items() for c in members}
    for part in ("train", "test"):
        d = np.load(Path(folder) / f"isl_{part}.npz")
        y = d["y"]
        i = np.array([k for k, c in enumerate(y) if c in name_of])
        np.savez(Path(folder) / f"isl_app_{part}.npz", X=d["X"][i], L=d["L"][i], y=np.array([name_of[c] for c in y[i]]))
        print(f"{part}: {len(i)} videos, {len(set(name_of[c] for c in y[i]))} words")


if __name__ == "__main__":
    steps = {"folds": (folds, 2), "predict": (predict, 2), "pairs": (pairs, 1), "choose": (choose, 2), "data": (data, 2)}
    step, count = steps.get(sys.argv[1] if len(sys.argv) > 1 else "", (None, 0))
    if not step or len(sys.argv) != count + 2:
        sys.exit(__doc__)
    step(*sys.argv[2:])
