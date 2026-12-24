// The mailbox: takes locked recordings from the upload page, starts a search on GitHub for each, and tells the page how
// far it is. It exists because a public page has no way to hand GitHub a file from somebody who has no account there.
//
// It runs as a Cloudflare Worker (visitors/README.md says how it gets there). It can't open what it holds: a recording is
// locked with the project's key, and what a search tells about itself is locked with the visitor's.
//
//   the page      PUT  /NAME/0, 1, 2 ...   the locked recording in pieces of PIECE bytes
//                 POST /NAME               that was all of it: get in line
//                 GET  /NAME               where it is now
//                 GET  /                   how many can still start today
//   locate.yml    GET  /NAME/0, 1, 2 ...   the pieces
//                 PUT  /NAME/progress      what the search has done so far
//                 POST /NAME/done, failed or later
//
// NAME is what nameOf() in site/locate/lock.js makes. locate.yml shows who it is with a token that GitHub signs for each
// of its runs, so there is no password between the two.
import {DurableObject} from 'cloudflare:workers';

const PIECE = 1 << 20, BIGGEST = 25_000_000, PROGRESS = 16_000;
const MINUTE = 60_000, HOUR = 60 * MINUTE, DAY = 24 * HOUR;
const SENDING = HOUR, SEARCHING = 90 * MINUTE, WAITING = 3 * DAY, REMEMBERED = 2 * DAY;   // how long each may take
const AT_ONCE = 2;                             // recordings that one visitor can be sending at the same time
const GITHUB = 'https://token.actions.githubusercontent.com';
const PAGES = /^(https:\/\/(sixteen1-6|oaydas)\.github\.io|http:\/\/localhost(:\d+)?)$/;

export default {
  fetch: (request, env) => env.MAILBOX.get(env.MAILBOX.idFromName('the only one')).fetch(request),
};

const midnight = (t = Date.now()) => t - t % DAY;             // the day is UTC, as in visitors/gate.py
const fromUrl64 = t => Uint8Array.from(atob(t.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));

/** An answer other than "yes": a code for the page, which puts it in words. */
class No extends Error {
  constructor(status, why) { super(why); this.status = status; }
}

/** One object holds everything, so nothing is counted twice and the line has one order. */
export class Mailbox extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    // state: sending, waiting, starting, searching, done, failed. moved: when it got there. started: when its search did.
    this.sql.exec(`CREATE TABLE IF NOT EXISTS requests(name TEXT PRIMARY KEY, state TEXT, who TEXT, moved INTEGER,
      started INTEGER, progress BLOB);
      CREATE TABLE IF NOT EXISTS pieces(name TEXT, n INTEGER, bytes BLOB, PRIMARY KEY(name, n));
      CREATE TABLE IF NOT EXISTS notes(what TEXT PRIMARY KEY, value)`);
  }

  one(query, ...values) { return this.sql.exec(query, ...values).toArray()[0]; }
  count(where, ...values) { return this.one(`SELECT count(*) AS n FROM requests WHERE ${where}`, ...values).n; }
  note(what) { return this.one('SELECT value FROM notes WHERE what = ?', what)?.value ?? 0; }
  write(what, value) { this.sql.exec('INSERT OR REPLACE INTO notes VALUES (?, ?)', what, value); }

  async fetch(request) {
    const from = request.headers.get('Origin') ?? '';
    const headers = PAGES.test(from) ? {'Access-Control-Allow-Origin': from, Vary: 'Origin'} : {};
    if (request.method === 'OPTIONS') {
      return new Response(null, {status: 204, headers: {...headers, 'Access-Control-Allow-Methods': 'GET, PUT, POST', 'Access-Control-Max-Age': '86400'}});
    }
    headers['Cache-Control'] = 'no-store';
    try {
      const said = await this.route(request);
      return said instanceof ArrayBuffer ? new Response(said, {headers}) : Response.json(said ?? {}, {headers});
    } catch (error) {
      if (!(error instanceof No)) console.error(error);
      return Response.json({why: error instanceof No ? error.message : 'broken'}, {status: error.status ?? 500, headers});
    }
  }

  async route(request) {
    const {pathname, origin} = new URL(request.url), what = `${request.method} `;
    if (what + pathname === 'GET /') return this.today();
    const [, name, part] = /^\/([0-9a-f]{20})(?:\/(\d{1,2}|progress|done|failed|later))?$/.exec(pathname) ?? [];
    if (!name) throw new No(404, 'unknown');
    if (this.note('address') !== origin) this.write('address', origin);
    const piece = /\d/.test(part) ? Number(part) : null;
    if (what === 'PUT ' && piece !== null) return this.take(name, piece, request);
    if (what === 'POST ' && !part) return this.complete(name);
    if (what === 'GET ' && !part) return this.state(name);
    if (!part) throw new No(405, 'unknown');
    await this.fromTheSearch(request);
    if (what === 'GET ' && piece !== null) return this.give(name, piece);
    if (what === 'PUT ' && part === 'progress') return this.progress(name, request);
    if (what === 'POST ') return this.end(name, part);
    throw new No(405, 'unknown');
  }

  // ---- the page
  today() {
    const started = this.count('started >= ?', midnight());
    return {perDay: this.env.PER_DAY, left: Math.max(0, this.env.PER_DAY - started), waiting: this.count("state = 'waiting'"), next: midnight() + DAY};
  }

  /** A visitor, for the limit of each per day: a fingerprint of the address that means nothing without this day's salt. */
  async visitor(request) {
    const day = midnight(), address = request.headers.get('CF-Connecting-IP') ?? '';
    if (this.note('salted') !== day) {
      this.write('salt', crypto.randomUUID());
      this.write('salted', day);
    }
    const network = address.includes(':') ? address.split(':').slice(0, 4).join(':') : address;   // IPv6: one household
    const print = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`${this.note('salt')} ${network}`));
    return Array.from(new Uint8Array(print).slice(0, 8), b => b.toString(16).padStart(2, '0')).join('');
  }

  async take(name, n, request) {
    const bytes = await request.arrayBuffer(), who = await this.visitor(request);
    if (!bytes.byteLength || bytes.byteLength > PIECE || (n + 1) * PIECE > BIGGEST + PIECE) throw new No(413, 'large');
    const known = this.one('SELECT state FROM requests WHERE name = ?', name);
    if (known && known.state !== 'sending') throw new No(409, 'sent');
    if (!known) {
      this.tidy();
      if (n || new TextDecoder().decode(bytes.slice(0, 8)) !== 'DOPPLER1') throw new No(400, 'unknown');
      if (this.count("who = ? AND state != 'sending'", who) >= this.env.PER_VISITOR) throw new No(429, 'visitor');
      if (this.count("who = ? AND state = 'sending'", who) >= AT_ONCE) throw new No(429, 'busy');
      if (this.count("state IN ('sending', 'waiting')") >= this.env.LINE) throw new No(503, 'full');
      this.sql.exec("INSERT INTO requests VALUES (?, 'sending', ?, ?, NULL, NULL)", name, who, Date.now());
      await this.wake();
    }
    this.sql.exec('INSERT OR REPLACE INTO pieces VALUES (?, ?, ?)', name, n, bytes);
  }

  async complete(name) {
    const known = this.one('SELECT state FROM requests WHERE name = ?', name);
    if (known?.state === 'sending') {
      const {n, last, size} = this.one('SELECT count(*) AS n, max(n) AS last, sum(length(bytes)) AS size FROM pieces WHERE name = ?', name);
      if (n !== last + 1 || size > BIGGEST) throw new No(400, 'unknown');
      this.move(name, 'waiting');
      await this.next();
    }
    return this.state(name);
  }

  state(name) {
    const r = this.one('SELECT * FROM requests WHERE name = ?', name);
    if (!r) throw new No(404, 'unknown');
    const said = {state: r.state, seconds: Math.round((Date.now() - r.moved) / 1000)};
    if (r.state === 'waiting') {
      const {left, next} = this.today();
      said.ahead = this.count("state = 'waiting' AND rowid < (SELECT rowid FROM requests WHERE name = ?)", name);
      if (!left || this.note('full') === midnight()) said.opens = next + DAY * Math.floor(said.ahead / this.env.PER_DAY);
      else if (this.note('trouble')) said.trouble = true;
    }
    if (r.progress) said.progress = btoa(Array.from(new Uint8Array(r.progress), b => String.fromCharCode(b)).join(''));
    return said;
  }

  // ---- the line
  move(name, state) { this.sql.exec('UPDATE requests SET state = ?, moved = ? WHERE name = ?', state, Date.now(), name); }

  /** Starts as many searches as may start today, the oldest first. */
  async next() {
    while (this.today().left && this.note('full') !== midnight()) {
      const r = this.one("SELECT name FROM requests WHERE state = 'waiting' ORDER BY rowid LIMIT 1");
      if (!r) break;
      this.move(r.name, 'starting');
      this.sql.exec('UPDATE requests SET started = ? WHERE name = ?', Date.now(), r.name);
      const well = await this.start(r.name);
      this.write('trouble', well ? 0 : 1);
      if (well) continue;
      this.move(r.name, 'waiting');
      this.sql.exec('UPDATE requests SET started = NULL WHERE name = ?', r.name);
      break;
    }
    await this.wake();
  }

  async start(name) {
    try {
      const r = await fetch(`https://api.github.com/repos/${this.env.REPO}/actions/workflows/locate.yml/dispatches`, {
        method: 'POST', body: JSON.stringify({ref: this.env.REF, inputs: {name, mailbox: this.note('address')}}),
        headers: {Authorization: `Bearer ${this.env.MAILBOX_TOKEN}`, Accept: 'application/vnd.github+json', 'User-Agent': 'doppler-mailbox'}});
      if (!r.ok) console.error(`GitHub said ${r.status}: ${(await r.text()).slice(0, 300)}`);
      return r.ok;
    } catch (error) {
      console.error(error);
      return false;
    }
  }

  // ---- the search
  /** Throws unless the request comes from a run of locate.yml in our own repository. */
  async fromTheSearch(request) {
    const {REPO, REF} = this.env;
    try {
      const [head, body, signature] = request.headers.get('Authorization').replace('Bearer ', '').split('.');
      const {kid} = JSON.parse(new TextDecoder().decode(fromUrl64(head))), c = JSON.parse(new TextDecoder().decode(fromUrl64(body)));
      if (!this.keys?.[kid]) {
        const {keys} = await (await fetch(`${GITHUB}/.well-known/jwks`)).json();
        this.keys = Object.fromEntries(keys.map(k => [k.kid, k]));
      }
      const how = {name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256'}, key = await crypto.subtle.importKey('jwk', this.keys[kid], how, false, ['verify']);
      const now = Date.now() / 1000;
      if (await crypto.subtle.verify(how, key, fromUrl64(signature), new TextEncoder().encode(`${head}.${body}`))
        && c.iss === GITHUB && c.aud === new URL(request.url).origin && c.exp > now && c.nbf < now + 60
        && c.repository === REPO && c.event_name === 'workflow_dispatch'
        && c.workflow_ref === `${REPO}/.github/workflows/locate.yml@refs/heads/${REF}`) return;
    } catch { /* whatever is wrong with it, it is not from there */ }
    throw new No(403, 'unknown');
  }

  running(name) {
    const r = this.one("SELECT state FROM requests WHERE name = ? AND state IN ('starting', 'searching')", name);
    if (!r) throw new No(404, 'unknown');
    return r.state;
  }

  give(name, n) {
    const r = this.running(name) && this.one('SELECT bytes FROM pieces WHERE name = ? AND n = ?', name, n);
    if (!r) throw new No(404, 'end');
    if (this.running(name) === 'starting') this.move(name, 'searching');
    return r.bytes;
  }

  async progress(name, request) {
    const bytes = await request.arrayBuffer();
    this.running(name);
    if (bytes.byteLength > PROGRESS) throw new No(413, 'large');
    this.sql.exec('UPDATE requests SET progress = ? WHERE name = ?', bytes, name);
    this.move(name, 'searching');
  }

  async end(name, how) {
    this.running(name);
    if (how === 'later') {                                     // locate.yml counts for itself, and says today is full
      this.write('full', midnight());
      this.move(name, 'waiting');
      this.sql.exec('UPDATE requests SET started = NULL WHERE name = ?', name);
    } else {
      this.move(name, how);
      this.sql.exec('DELETE FROM pieces WHERE name = ?', name);
    }
    await this.next();
  }

  // ---- housekeeping
  tidy() {
    const now = Date.now(), old = (states, age) => [`state IN (${states}) AND moved < ?`, now - age];
    for (const [where, when] of [old("'sending'", SENDING), old("'waiting'", WAITING), old("'done', 'failed'", REMEMBERED)]) {
      this.sql.exec(`DELETE FROM requests WHERE ${where}`, when);
    }
    this.sql.exec(`UPDATE requests SET state = 'failed', moved = ? WHERE state IN ('starting', 'searching') AND started < ?`, now, now - SEARCHING);
    this.sql.exec("DELETE FROM pieces WHERE name NOT IN (SELECT name FROM requests WHERE state NOT IN ('done', 'failed'))");
  }

  /** Looks in again in ten minutes while anything is here: for what got stuck, and for the line after midnight. */
  async wake() {
    if (!this.count('1')) return;
    const soon = Date.now() + (this.note('trouble') ? 2 : 10) * MINUTE;
    await this.ctx.storage.setAlarm(this.count("state = 'waiting'") ? Math.min(soon, midnight() + DAY + 5000) : soon);
  }

  async alarm() {
    this.tidy();
    await this.next();
  }
}
