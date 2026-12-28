/* Opens a video file and moves through it. A damaged or closed video never says that it is ready, so waiting only for good news can last forever. */
const PATIENCE = 10000; // milliseconds

/** Starts something and waits. True when the good event came, false when a bad one came first or it takes too long. */
function waitFor(video, good, bad, start, patience) {
  return new Promise((resolve) => {
    const events = [good, ...bad];
    const done = ({ type }) => {
      clearTimeout(late);
      for (const name of events) video.removeEventListener(name, done);
      resolve(type === good);
    };
    const late = setTimeout(done, patience, { type: "late" });
    for (const name of events) video.addEventListener(name, done);
    start();
  });
}

/** @returns {Promise<boolean>} true when the picture of that moment is there, false when the video broke or was closed */
export const moveTo = (video, time, patience = PATIENCE) => waitFor(video, "seeked", ["error", "emptied"], () => { video.currentTime = time; }, patience);

/** @returns {Promise<boolean>} whether the browser can open the video at this address */
export async function openVideo(video, url, patience = PATIENCE) {
  if (!(await waitFor(video, "loadedmetadata", ["error"], () => { video.src = url; }, patience))) return false;
  // Videos that were recorded in a browser often don't say how long they are. Going far past the end makes the browser find out
  if (video.duration === Infinity) await moveTo(video, 1e7, patience);
  return !video.error;
}
