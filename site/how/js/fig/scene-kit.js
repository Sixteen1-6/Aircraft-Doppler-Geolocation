// What the scenes "The sound" and "Your turn" share: titles whose letters can bend, and a small canvas for soft light.
import {mix} from '../lib/physics.js';

// The letters are kept as outlines (Jost at weight 600, in thousandths of the letter size, y upwards), so a picture can
// move them point by point and they stay sharp. The number says how far on the next letter stands.
const SHAPES = {
  T: [531, 'M6 571H194V0H337V571H526V700H6Z'],
  h: [555, `M194 780H64V0H194ZM361 280V0H491V299Q491 356 474 396Q457 435 422 455Q387 475 333 475Q279 475 242 449Q205 423 186 379Q168 335 168 280H194Q194 309 205 330Q216
    351 237 362Q258 374 285 374Q326 374 344 350Q361 326 361 280Z`],
  e: [555, `M281 -10Q364 -10 424 23Q483 55 519 120L406 155Q386 122 355 105Q325 89 282 89Q244 89 217 106Q190 123 177 155Q163 187 163 233Q164 281 177 313Q191 346 216
    362Q242 379 280 379Q311 379 334 365Q357 351 369 327Q382 303 382 269Q382 262 379 252Q375 241 371 235L406 281H107V201H519Q520 207 520 217Q521 227 521 236Q521 310 493
    362Q465 415 412 442Q358 470 282 470Q206 470 150 441Q94 411 63 358Q33 304 33 230Q33 157 63 103Q94 50 150 20Q206 -10 281 -10Z`],
  s: [439, `M87 159 24 78Q50 53 82 31Q115 10 156 -3Q196 -16 245 -16Q324 -16 369 22Q414 61 414 130Q414 172 395 198Q376 224 345 242Q313 259 276 273Q246 286 223 295Q199 304
    187 315Q174 327 174 342Q174 359 186 367Q199 376 221 376Q254 376 288 359Q323 342 348 315L405 395Q383 417 354 433Q325 450 291 460Q257 470 218 470Q172 470 135 456Q97
    441 75 413Q53 384 53 343Q53 300 73 272Q92 245 122 228Q152 212 184 200Q218 189 240 179Q262 169 273 156Q285 144 285 126Q285 106 271 95Q257 83 231 83Q211 83 189 91Q166
    99 141 116Q116 132 87 159Z`],
  o: [576, `M33 230Q33 159 66 105Q100 50 158 20Q215 -10 288 -10Q361 -10 419 20Q476 50 510 105Q543 159 543 230Q543 302 510 356Q476 410 419 440Q361 470 288 470Q215 470 158
    440Q100 410 66 356Q33 302 33 230ZM165 230Q165 269 182 299Q198 329 226 345Q254 361 288 361Q322 361 350 345Q378 329 394 299Q411 269 411 230Q411 191 394 161Q378 132
    350 116Q322 99 288 99Q254 99 226 116Q198 132 182 161Q165 191 165 230Z`],
  u: [559, `M198 180V460H64V166Q64 84 105 37Q145 -10 227 -10Q276 -10 310 10Q344 31 366 70V0H495V460H366V180Q366 151 354 130Q343 109 323 97Q302 86 274 86Q234 86 216
    111Q198 135 198 180Z`],
  n: [559, `M361 280V0H495V294Q495 377 455 424Q415 470 333 470Q284 470 249 450Q215 429 194 390V460H64V0H194V280Q194 309 205 330Q216 351 237 363Q258 374 285 374Q325 374
    343 350Q361 326 361 280Z`],
  d: [602, `M411 780V0H541V780ZM33 230Q33 154 64 100Q95 46 146 18Q197 -10 254 -10Q312 -10 356 19Q401 48 426 102Q452 156 452 230Q452 305 426 358Q401 412 356 441Q312 470
    254 470Q197 470 146 442Q95 414 64 360Q33 307 33 230ZM167 230Q167 271 184 301Q201 331 230 347Q259 363 292 363Q321 363 348 347Q376 332 394 302Q411 272 411 230Q411 188
    394 158Q376 128 348 113Q321 97 292 97Q259 97 230 113Q201 129 184 159Q167 189 167 230Z`],
  Y: [529, 'M465 700 314 418 164 700H1L242 289V0H387V290L628 700Z'],                       // the o stands 100 closer to it
  r: [390, `M191 460H64V0H191ZM326 325 385 435Q371 453 349 462Q326 471 301 471Q265 471 231 446Q197 420 176 378Q155 335 155 280L191 244Q191 277 200 300Q208 324 225 337Q242
    350 266 350Q286 350 300 343Q313 337 326 325Z`],
  t: [294, 'M5 460V351H289V460ZM84 620V0H209V620Z'],
  // for "How it works" on the front page
  H: [764, 'M123 308H637V437H123ZM546 700V0H689V700ZM76 700V0H219V700Z'],
  w: [728, 'M-4 460 222 -31 366 262 514 -31 739 460H602L500 204L365 495L235 205L134 460Z'],
  i: [271, 'M58 638Q58 607 81 586Q104 565 136 565Q168 565 191 586Q213 607 213 638Q213 670 191 691Q168 711 136 711Q104 711 81 691Q58 670 58 638ZM72 460V0H198V460Z'],
  k: [534, 'M61 780V0H186V780ZM355 460 157 270 376 0H530L312 270L510 460Z'],
  ' ': [300, ''],
};
const FINE = 20;                                             // points on an outline stand no further apart than this

// An outline as closed rings of points [x, y, x, y, …].
function points(d) {
  const rings = [];
  let ring, x = 0, y = 0;
  const bend = (p, q, a, b) => {                             // from x, y by way of p, q to a, b
    const x0 = x, y0 = y, n = Math.ceil((Math.hypot(p - x, q - y) + Math.hypot(a - p, b - q)) / FINE);
    for (let i = 1; i <= n; i++) { const u = i / n; ring.push(x = mix(mix(x0, p, u), mix(p, a, u), u), y = mix(mix(y0, q, u), mix(q, b, u), u)); }
  };
  const straight = (a, b) => bend((x + a) / 2, (y + b) / 2, a, b);
  for (const [, c, list] of d.matchAll(/([A-Z])([^A-Z]*)/g)) {
    const v = list.trim().split(/\s+/).map(Number);
    if (c === 'M') { [x, y] = v; rings.push(ring = [x, y]); for (let i = 2; i < v.length; i += 2) straight(v[i], v[i + 1]); }
    else if (c === 'H') straight(v[0], y);
    else if (c === 'V') straight(x, v[0]);
    else if (c === 'L') straight(v[0], v[1]);
    else if (c === 'Q') bend(...v);
    else straight(ring[0], ring[1]);
  }
  return rings;
}

/** The title as large and where scene.title() puts it, or higher by lift, a part of the height: {size, x, y, width,
 *  letters}. A letter has x, w (the room it takes), left, right, top (its ink) and rings of points [x, y, …], in pixels. */
export function title(words, w, h, lift = 0) {
  const wide = [...words].reduce((sum, c) => sum + SHAPES[c][0], 0) / 1000, size = Math.min(.9 * w / wide, h * .42), k = size / 1000;
  const x = (w - wide * size) / 2, y = h * (.5 - lift) + size * .35;
  let at = x;
  const letters = [...words].map(c => {
    const [step, d] = SHAPES[c], from = at, rings = points(d).map(r => Float32Array.from(r, (v, i) => i % 2 ? y - v * k : from + v * k)), all = rings.flatMap(r => [...r]);
    at += step * k;
    const xs = all.filter((v, i) => i % 2 === 0), ys = all.filter((v, i) => i % 2);
    return {x: from, w: step * k, left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), rings};
  }).filter(l => l.rings.length);
  return {size, x, y, width: wide * size, letters};
}

/** Soft light under the drawing: a small canvas of columns x rows cells, each dx by dy pixels, of which `edge` lie outside
 *  the picture on every side. The browser draws it large. Write the cells into .px (see rgba) and call .show(). */
export function light(host, columns, rows, dx, dy = dx, edge = 0) {
  const cv = document.createElement('canvas'), g = cv.getContext('2d'), image = g.createImageData(columns, rows);
  cv.width = columns; cv.height = rows;
  cv.setAttribute('aria-hidden', 'true');
  Object.assign(cv.style, {inset: 'auto', left: `${-edge * dx}px`, top: `${-edge * dy}px`, width: `${columns * dx}px`, height: `${rows * dy}px`,
    maxWidth: 'none', pointerEvents: 'none'});
  host.querySelector('.light')?.remove();
  cv.className = 'light';
  host.prepend(cv);
  return {px: new Uint32Array(image.data.buffer), show: () => g.putImageData(image, 0, 0)};
}
/** A colour and how dense it is (0 to 1) as one number: the four bytes of a cell, red first. */
export const rgba = (r, g, b, a) => (Math.round(a * 255) << 24 | b << 16 | g << 8 | r) >>> 0;
