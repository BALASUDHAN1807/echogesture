/* Moves a video to a moment. A damaged or closed video never says that it got there, so waiting only for "seeked" can last forever. */
const PATIENCE = 10000; // milliseconds

/** @returns {Promise<boolean>} true when the picture is there, false when the video broke, was closed or takes too long */
export function moveTo(video, time, patience = PATIENCE) {
  return new Promise((resolve) => {
    const events = ["seeked", "error", "emptied"];
    const done = ({ type }) => {
      clearTimeout(late);
      for (const name of events) video.removeEventListener(name, done);
      resolve(type === "seeked");
    };
    const late = setTimeout(done, patience, { type: "late" });
    for (const name of events) video.addEventListener(name, done);
    video.currentTime = time;
  });
}
