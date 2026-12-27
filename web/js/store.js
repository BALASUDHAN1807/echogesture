/* Progress, kept in this browser only. Everything still works when the browser does not allow storage. */
const KEY = "echogesture-words";

/** Whether a kept drawing is whole. Older or damaged ones are left out. */
const isTrace = (t) => Array.isArray(t) && t.length === 2 && t.every((hand) => Array.isArray(hand?.path) && Array.isArray(hand.echoes) && hand.echoes.every((e) => Array.isArray(e?.points)));

export class Progress {
  constructor(words, storage) {
    this.storage = storage;
    this.words = {};
    try {
      const saved = JSON.parse(storage.getItem(KEY)) ?? {};
      for (const word of words) if (isTrace(saved[word])) this.words[word] = saved[word];
    } catch { /* nothing saved, or not readable: start fresh */ }
  }
  has(word) { return word in this.words; }
  get count() { return Object.keys(this.words).length; }
  add(word, trace) { this.words[word] = trace; this.#save(); }
  clear() { this.words = {}; this.#save(); }
  #save() {
    try { this.storage.setItem(KEY, JSON.stringify(this.words)); } catch { /* full or blocked: keep it for this visit */ }
  }
}

/** The next word to practise: easy ones first, the ones that the app mixes up last, never the same twice in a row. */
export function nextWord(words, { easy, hard }, progress, current, random = Math.random) {
  const open = (list) => list.filter((w) => w !== current && !progress.has(w));
  const choices = [open(easy), open(words.filter((w) => !hard.includes(w))), open(words), words.filter((w) => w !== current)].find((list) => list.length);
  return choices[Math.floor(random() * choices.length)];
}
