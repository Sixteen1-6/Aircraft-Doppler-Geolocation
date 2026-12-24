// Sends a locked recording to the mailbox (visitors/mailbox/mailbox.js) and asks how far its search is.

export const PIECE = 1 << 20;                                 // bytes, as in mailbox.js: small enough to try again cheaply
const TRIES = 8, GIVE_UP = 60_000;                            // ms without an answer, for one piece

/** The mailbox said no. why is its code; words says it to the visitor. */
export class Refused extends Error {
  constructor(why, words) { super(why); this.name = 'Refused'; this.words = words ?? WHY[why] ?? 'It wasn\u2019t taken. Please try again later.'; }
}
const WHY = {
  visitor: 'You have sent as many recordings today as one visitor can. Please come back tomorrow.',
  busy: 'Two recordings are already on their way from you. Wait until they have arrived, or try again in an hour.',
  full: 'The line is full right now. Please come back tomorrow.',
  large: 'It is too large.',
};
const refused = said => { let {why, words} = {}; try { ({why, words} = JSON.parse(said)); } catch { /* not from the mailbox */ } return new Refused(why, words); };

/** One piece, or none. moved(bytes) is called as they leave, which fetch() can't tell. */
function put(method, url, body, moved) {
  return new Promise((done, fail) => {
    const x = new XMLHttpRequest();
    x.open(method, url);
    x.timeout = GIVE_UP;
    x.upload.onprogress = e => moved(e.loaded);
    x.onload = () => x.status < 300 ? done(x.responseText) : fail(x.status < 500 || x.status === 503 ? refused(x.responseText) : new TypeError(`HTTP ${x.status}`));
    x.onerror = x.ontimeout = () => fail(new TypeError('no connection'));
    x.send(body);
  });
}

/** Sends all of it. moved(bytes) counts what has left, stuck(true) says that there is no connection at the moment.
 *  Resolves to what where() says. */
export async function send(mailbox, name, bytes, {moved = () => {}, stuck = () => {}, pause = s => new Promise(r => setTimeout(r, s * 1000))} = {}) {
  const again = async f => {
    for (let turn = 1; ; turn++) {
      try {
        const said = await f();
        stuck(false);
        return said;
      } catch (error) {
        if (error instanceof Refused || turn === TRIES) throw error;
        stuck(true);
        await pause(Math.min(20, 2 ** turn));
      }
    }
  };
  for (let at = 0, n = 0; at < bytes.length; at += PIECE, n++) {
    await again(() => put('PUT', `${mailbox}/${name}/${n}`, bytes.subarray(at, at + PIECE), sent => moved(Math.min(bytes.length, at + sent))));
    moved(Math.min(bytes.length, at + PIECE));
  }
  return JSON.parse(await again(() => put('POST', `${mailbox}/${name}`, null, () => {})));
}

/** Where a recording is: {state, seconds, ahead, opens, trouble, progress}, or null if the mailbox doesn't know it. */
export async function where(mailbox, name) {
  const r = await fetch(`${mailbox}/${name}`, {cache: 'no-store'});
  if (r.status === 404) return null;
  if (!r.ok) throw new TypeError(`HTTP ${r.status}`);
  return r.json();
}

/** {perDay, left}: how many searches can still start today. */
export const today = async mailbox => (await fetch(`${mailbox}/`, {cache: 'no-store'})).json();
