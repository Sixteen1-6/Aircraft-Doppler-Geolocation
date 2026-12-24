// The report's pictures are black ink on nothing. Here they become grey levels, and pictures in the night colours.
import {colour} from '../how/js/lib/stage.js';

const kept = new Map();
/** {levels, w, h, image} of a picture in the report. */
export function ink(address) {
  if (!kept.has(address)) kept.set(address, (async () => {
    const img = new Image();
    img.src = address;
    await img.decode();
    const w = img.naturalWidth, h = img.naturalHeight, cv = document.createElement('canvas');
    cv.width = w; cv.height = h;
    const g = cv.getContext('2d', {willReadFrequently: true});
    g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, w, h).data, levels = new Uint8Array(w * h);
    for (let i = 0; i < levels.length; i++) levels[i] = d[4 * i + 3];
    return {levels, w, h, image: colour(levels, w, h)};
  })());
  return kept.get(address);
}
