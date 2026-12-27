/* What to tell the person after a sign. */
export const SURE = 0.4; // below this the app says that it is not sure. See "How sure is sure?" in web/README.md
const CLOSE = 0.12;

export const name = (word) => word[0] + word.slice(1).toLowerCase();

/** ``guesses`` are {word, chance}, best first. ``target`` is the word to practise, or null for any word. */
export function judge(guesses, target, advice) {
  const [best] = guesses;
  const sure = best.chance >= SURE;
  if (!target) {
    return sure
      ? { kind: "yes", title: name(best.word), detail: "That's the word the app saw.", word: best.word }
      : { kind: "unsure", title: "I'm not sure about that one", detail: advice, word: null };
  }
  if (sure && best.word === target) return { kind: "yes", title: `Yes, that's ${name(target)}`, detail: "The drawing is now in your words.", word: target };
  const rank = guesses.findIndex((g) => g.word === target);
  if (rank < 3 && guesses[rank].chance >= CLOSE) {
    return { kind: "unsure", title: "Close. Try once more", detail: rank === 0 ? `It looks like ${name(target)}, but not clearly enough yet. ${advice}` : `It's between ${name(best.word)} and ${name(target)}. Compare the two signs.`, word: null };
  }
  if (sure) return { kind: "no", title: `That looked like ${name(best.word)}`, detail: `Check how ${name(target)} is signed, then try again.`, word: null };
  return { kind: "unsure", title: "I couldn't tell", detail: advice, word: null };
}
