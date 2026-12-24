// The upload page: from a sound file to a locked request, and from a private link to the answer. What happens to the
// request in between is in visitors/README.md. setup.json says where requests go: to GitHub, or, when visitors/serve.py
// shows this page, to that computer itself. Without a key there, everything can be tried and nothing can be sent.
import {GIVE_OR_TAKE, length, LONGEST, SHORTEST, when, ZONES} from './when.js';
import {lengthOf, reduce, SoundError} from './sound.js';
import {lock, nameOf, newReplyKey, openAnswer, zip} from './lock.js';
import {country, sky} from './sky.js';
import {FASTER, strip} from './strip.js';
import {ribbon} from './day.js';
import {show} from './answer.js';
import {download, standalone} from './keep.js';
import {pin} from '../how/js/lib/stage.js';
import {choice, h} from '../how/js/lib/ui.js';
import {json, picture} from '../how/js/lib/data.js';
import {joined} from '../how/js/lib/maps.js';
import {stop} from '../how/js/lib/sound.js';

const $ = id => document.getElementById(id), STORE = 'doppler-requests';
const setup = await (await fetch('setup.json', {cache: 'no-store'})).json(), here = setup.send === 'here', open = Boolean(setup.key);
const say = (id, text, wrong = false) => { $(id).textContent = text; $(id).classList.toggle('wrong', wrong); };
const linkFor = key => `${location.href.split('#')[0]}#answer=${key}`;

// ---- requests that were made in this browser, in case the link gets lost
function remembered() {
  try {
    const list = JSON.parse(localStorage.getItem(STORE) ?? '[]');
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}
function remember(list) {
  try {
    localStorage.setItem(STORE, JSON.stringify(list));
  } catch { /* a browser that keeps nothing: the visitor has the link */ }
  showEarlier();
}
function showEarlier() {
  const list = remembered();
  $('earlier').hidden = !list.length;
  $('list').replaceChildren(...list.map(({key, about}) => {
    const li = document.createElement('li'), a = document.createElement('a'), b = document.createElement('button');
    a.href = `#answer=${key}`;
    a.textContent = about;
    b.type = 'button';
    b.textContent = 'Forget it';
    b.onclick = () => remember(remembered().filter(x => x.key !== key));
    li.append(a, b);
    return li;
  }));
}

// ---- the pictures
/** The country beside the text, or under it on a phone. */
const beside = host => (w, h) => {
  const words = host.nextElementSibling;
  if (w >= 900) { const left = words.offsetLeft + words.offsetWidth - 40, W = Math.min((w - left) * 1.06, h / .626 * .98); return {x: left + (w - left - W) / 2, y: (h - W * .626) / 2 - 10, w: W}; }
  const top = words.offsetTop + words.offsetHeight, W = w * 1.02;
  return {x: (w - W) / 2, y: top + Math.max(6, (h - top - 50 - W * .626) / 2), w: W};
};
const skies = new Map();
const night = id => { if (!skies.has(id)) skies.set(id, sky($(id), beside($(id))).catch(() => {})); };

const tape = strip($('strip'), {label: 'An hour of sound as a picture of pitch against time, with falling lines where planes pass'});
let example = null, file = null, samples = null, seconds = null, made = null, turn = 0;

picture('hour-clean.webp').then(p => {
  example = {levels: p.px, w: p.w, h: p.h, low: p.f[0], high: p.f[1], seconds: p.t[1], even: true, marks: [[2156, 'a plane passes'], [3077, 'another one']]};
  if (!file) tape.show(example);
  drawWho();
}, () => {});
json('us.json').then(us => $('usa').setAttribute('d', joined(us.outline)), () => {});

/** The three small pictures under "Who will see it?": noise, the recording, the pin. */
async function drawWho(p = example, noise = null) {
  if (!p) return;
  const all = ['see-all', 'see-us', 'see-you'].map(id => { const cv = $(id), k = Math.min(2, devicePixelRatio || 1); cv.width = cv.clientWidth * k; cv.height = cv.clientHeight * k; return cv.getContext('2d'); });
  const [a, b, c] = all, {width: w, height: h} = a.canvas;
  if (!w) return;
  const {colour} = await import('../how/js/lib/stage.js'), n = 130 * 60;
  const bytes = noise || crypto.getRandomValues(new Uint8Array(n));
  a.imageSmoothingEnabled = false;
  a.drawImage(colour(Uint8Array.from({length: n}, (_, i) => bytes[(i + 600) % bytes.length] * .75), 130, 60), 0, 0, w, h);
  b.drawImage(colour(p.levels, p.w, p.h), 0, 0, w, h);
  const shapes = await country(), k = w / 975 * 1.5;
  c.fillStyle = '#05152d'; c.fillRect(0, 0, w, h);
  c.translate(w / 2 - 560 * k, h * .62 - 300 * k); c.scale(k, k);
  c.fillStyle = '#1c3f6e'; c.fill(shapes.land); c.strokeStyle = '#8fbdf566'; c.lineWidth = 1 / k; c.stroke(shapes.states);
  c.setTransform(1, 0, 0, 1, 0, 0);
  pin(c, w / 2, h * .72, {size: w / 260, edge: '#05152d'});
}

// ---- the time
for (const [zone, name] of ZONES) $('zone').add(new Option(name, zone));
$('date').max = new Date().toISOString().slice(0, 10);
const mine = Intl.DateTimeFormat().resolvedOptions().timeZone;
if (ZONES.some(([z]) => z === mine)) $('zone').value = mine;

const NONE = 'none';
const tol = choice({label: 'How sure is that time, give or take?', value: NONE, options: [...GIVE_OR_TAKE.map(([s, name]) => [String(s), name]), [NONE, 'I don\u2019t know the time']],
  change(v) { if (v === NONE) $('time').value = ''; else if (!$('time').value) $('time').value = '12:00'; checkWhen(false); }});
$('tol').append(tol);
const day = ribbon($('ribbon'), {changed(t) { $('time').value = t; if (tol.value === NONE) tol.value = '1800'; checkWhen(false); }});
const typed = () => when({date: $('date').value, time: $('time').value, tol: Number(tol.value) || 0, zone: $('zone').value, seconds});

function checkWhen(full) {
  const w = typed(), known = {date: $('date').value, zone: $('zone').value, time: $('time').value, seconds, search: null};
  if (w.request) { const s = Date.parse(w.request.start); known.search = [s - w.request.tol * 1000, s + w.request.tol * 1000]; }
  day.set(known);
  if (!$('date').value && !full) say('when-note', '');
  else say('when-note', w.problem ?? w.notes.join(' '), Boolean(w.problem));
  progress();
  return w;
}
for (const id of ['date', 'zone']) $(id).addEventListener('input', () => checkWhen(false));
$('time').addEventListener('input', () => { if (!$('time').value) tol.value = NONE; else if (tol.value === NONE) tol.value = '300'; checkWhen(false); });

// ---- the recording
function checkFile() {
  if (!file) return say('file-note', 'Choose a recording first.', true), false;
  if (seconds === null) return say('file-note', `The length can't be read yet. It must be ${SHORTEST} minutes to ${LONGEST / 60} hours.`), true;
  const l = length(seconds);
  say('file-note', l.problem ?? l.note ?? `${Math.round(seconds / 60)} minutes long: good. Look for lines that fall. Each one is something that passed.`, Boolean(l.problem));
  return !l.problem;
}
const why = error => error instanceof SoundError ? `This file can't be used: ${error.message.replace(/\.$/, '')}.` : 'Something went wrong here in the browser. A shorter file or a WAV file may work.';

/** Draws the samples in a worker, or here where there is none. */
const drawing = x => new Promise((done, fail) => {
  const own = () => import('./draw.js').then(m => done(m.drawn(x)), fail);
  try {
    const w = new Worker(new URL('draw.js', import.meta.url), {type: 'module'});
    w.onmessage = e => { done(e.data); w.terminate(); };
    w.onerror = e => { e.preventDefault(); w.terminate(); own(); };
    w.postMessage(x);
  } catch { own(); }
});

async function choose(f) {
  if (!f) return;
  const me = ++turn;
  [file, samples, seconds, made] = [f, null, null, null];
  stop();
  $('ticket').hidden = $('listen').hidden = true;
  $('form').hidden = false;
  $('h2r').textContent = f.name;
  $('file-about').textContent = 'This is drawn on your device. Nothing has been sent.';
  $('choose').textContent = 'Choose another one';
  $('reading').hidden = false;
  $('reading').removeAttribute('value');
  tape.wait();
  say('file-note', 'Reading it \u2026');
  $('recording').scrollIntoView();
  const s = await lengthOf(f).catch(() => null);
  if (me !== turn) return;
  seconds = s;
  checkWhen(false);
  try {
    if (s === null || checkFile()) {
      say('file-note', s > 3600 ? 'Listening through it. This can take a few minutes \u2026' : 'Listening through it \u2026');
      const r = await reduce(f, LONGEST * 60, part => { if (me === turn) $('reading').value = part; });
      if (me !== turn) return;
      seconds = r.seconds;
      if (checkFile()) samples = r.samples;
      $('reading').removeAttribute('value');
      const p = await drawing(r.samples);
      if (me !== turn) return;
      tape.show({...p, samples: r.samples});
      tape.stage.say(`Your recording as a picture of pitch against time, ${Math.round(p.seconds / 60)} minutes long`);
      $('listen').hidden = false;
      drawWho(p);
    }
  } catch (error) {
    if (me !== turn) return;
    console.error(error);
    say('file-note', why(error), true);
    file = null;
    if (example) tape.show(example);
  }
  $('reading').hidden = true;
  checkWhen(false);
}
$('file').addEventListener('change', () => { choose($('file').files[0]); $('file').value = ''; });
let hovering = 0;
for (const kind of ['dragenter', 'dragover', 'dragleave', 'drop']) document.addEventListener(kind, e => {
  if ($('ask').hidden || !e.dataTransfer?.types.includes('Files')) return;
  e.preventDefault();
  if (kind === 'dragenter') hovering++;
  if (kind === 'dragleave') hovering--;
  if (kind === 'drop') { hovering = 0; choose(e.dataTransfer.files[0]); }
  document.body.classList.toggle('over', hovering > 0);
});
$('listen').textContent = `Hear it ${FASTER} times faster`;
$('listen').addEventListener('click', () => {
  const b = $('listen'), off = () => { b.classList.remove('on'); b.textContent = `Hear it ${FASTER} times faster`; };
  if (b.classList.contains('on')) { stop(); off(); } else { b.classList.add('on'); b.textContent = 'Stop'; tape.listen(off); }
});

// ---- sending
function progress() {
  const done = [Boolean(samples), Boolean(typed().request), $('us').checked && $('mine').checked, Boolean(made)];
  [...$('flight').children].forEach((li, i) => li.classList.toggle('done', done[i]));
}
const missingBox = () => !$('us').checked ? 'us' : !$('mine').checked ? 'mine' : null;
for (const id of ['us', 'mine']) $(id).addEventListener('change', () => { progress(); if ($('lock-note').classList.contains('wrong')) say('lock-note', ''); });
const save = () => download(made.name, made.blob);

async function publicKey() {
  if (open) return setup.key;
  const pair = await crypto.subtle.generateKey({name: 'RSA-OAEP', modulusLength: 3072, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256'}, true, ['encrypt', 'decrypt']);
  return crypto.subtle.exportKey('jwk', pair.publicKey);       // the other half is thrown away: nobody can open it
}

$('form').addEventListener('submit', async e => {
  e.preventDefault();
  const fine = checkFile() && samples, w = checkWhen(true), box = missingBox();
  if (!fine) { if (file && $('reading').hidden === false) say('file-note', 'One moment, it is still being read.'); return $('recording').scrollIntoView(); }
  if (w.problem) return $('when').scrollIntoView(), $('date').focus({preventScroll: true});
  if (box) return say('lock-note', box === 'us' ? 'It only works for recordings from the lower 48 states.' : 'Please confirm this too.', true), $(box).focus();
  $('lock').disabled = true;
  say('lock-note', here ? 'Sending it to the search \u2026' : 'Locking it \u2026');
  try {
    const key = newReplyKey(), locked = await lock({...w.request, reply: key}, samples, await publicKey()), name = await nameOf(key);
    if (open) remember([{key, about: `Recording of ${$('date').value}, locked on ${new Date().toLocaleString('en-US', {dateStyle: 'medium', timeStyle: 'short'})}`}, ...remembered()]);
    if (here) {
      const r = await fetch('api/requests', {method: 'POST', body: locked});
      if (!r.ok) throw new SoundError((await r.text()).slice(0, 300));
      location.hash = `answer=${key}`;
    } else {
      made = {blob: new Blob([zip(`${name}.locked`, locked)], {type: 'application/zip'}), name: `recording-${name.slice(0, 6)}.zip`};
      $('name').textContent = made.name;
      $('link').value = open ? linkFor(key) : 'Your private link will be here';
      if (open) $('open').href = `https://github.com/${setup.repo}/issues/new?template=recording.yml`;
      $('ticket').hidden = false;
      $('ticket').scrollIntoView();
      $('h2t').focus({preventScroll: true});
      const seal = $('sealed').seal ??= strip($('sealed'), {label: 'The recording turns into noise, which is what the locked file looks like'});
      seal.show({...tape.picture, marks: []}, {drawn: true});
      setTimeout(() => seal.seal(locked), 700);
      drawWho(tape.picture, locked);
      if (open) save();
    }
    say('lock-note', '');
  } catch (error) {
    console.error(error);
    say('lock-note', why(error), true);
  } finally {
    $('lock').disabled = false;
    progress();
  }
});
$('again').addEventListener('click', e => { e.preventDefault(); if (open) save(); });
$('copy').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('link').value);
  } catch {
    $('link').select();
    document.execCommand('copy');
  }
  $('copy').textContent = 'Copied';
  setTimeout(() => $('copy').textContent = 'Copy', 2000);
});

// ---- the answer
let waiting = 0;
const status = (title, words) => { $('wait-h').textContent = title; if ($('wait-p').textContent !== words) $('wait-p').textContent = words; };

async function fetchAnswer(key) {
  const name = await nameOf(key);
  const r = await fetch(here ? `api/answers/${name}.bin` : `https://raw.githubusercontent.com/${setup.repo}/answers/${name}.bin?${Date.now()}`, {cache: 'no-store'});
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return openAnswer(new Uint8Array(await r.arrayBuffer()), key);
}

const EXAMPLES = {
  '#example': ['example.json', 'an hour of sound from Oyster Bay, New York, with the start known to 5 minutes', '#example-unsure', 'See one where it isn\u2019t sure'],
  '#example-unsure': ['example-unsure.json', 'the first 20 minutes of the same hour from Oyster Bay, New York, with the start known to 30 minutes. That is too little: the real place isn\u2019t even among the points', '#example', 'See one where it is sure'],
};
async function present(a, isExample) {
  if (a.outcome === 'failed' || !a.run) return status('The search didn\u2019t finish', `${a.reason[0].toUpperCase()}${a.reason.slice(1)}. ${isExample ? '' : 'You can send the recording again.'}`);
  $('wait').hidden = true;
  $('answer').hidden = false;
  $('shown').hidden = !isExample;
  if (isExample) {
    const [, what, other, words] = EXAMPLES[location.hash], link = (href, text) => h('a', {href}, text);
    $('shown').replaceChildren(h('b', {}, 'An example. '), `This is the real answer for ${what}. Your own answer also names each plane by its registration. `, link(other, words), ' or ', link('#', 'try your own recording'), '.');
  }
  const keep = async b => { b.disabled = true; try { download('where-it-was-recorded.html', await standalone(a), 'text/html'); } finally { b.disabled = false; } };
  await show($('answer'), a, {save: setup.save === false ? null : keep});
  $('says')?.focus({preventScroll: true});
}

async function look(key, mine) {
  const wait = here ? 5000 : 60_000;
  try {
    const answer = await fetchAnswer(key);
    if (mine !== waiting) return;
    if (answer) return present(answer);
    status('Not there yet', here ? 'The search is running or waiting for its turn. It usually takes about 10 minutes, and this page shows the answer as soon as it is there.'
      : 'We start each request by hand, at most 4 a day, and the search usually takes about 10 minutes. This page looks again every minute. You can also close it and come back with this link.');
  } catch (error) {
    if (mine !== waiting) return;
    console.error(error);
    status('The answer can\u2019t be opened', error instanceof TypeError || /HTTP/.test(error.message) ? 'There is no connection to where it is kept. This page tries again every minute.' : 'Is the link complete? It must be the whole private link that you got when you locked the recording.');
  }
  setTimeout(() => mine === waiting && look(key, mine), wait);
}

function route(moved) {
  const key = /^#answer=([A-Za-z0-9_-]{43})$/.exec(location.hash)?.[1], isExample = location.hash in EXAMPLES, asking = !key && !isExample;
  if (asking && !$('ask').hidden) return;                      // a link to a part of this page
  const mine = ++waiting;
  stop();
  $('ask').hidden = $('flight').hidden = !asking;
  $('wait').hidden = asking;
  $('answer').hidden = $('shown').hidden = true;
  $('answer').replaceChildren();
  if (moved && asking && !$(location.hash.slice(1))) scrollTo(0, 0); else if (moved && !asking) scrollTo(0, 0);
  if (asking) { night('sky'); drawWho(); return showEarlier(); }
  night('wait-sky');
  status(isExample ? 'One moment' : 'Looking for your answer', '');
  if (!isExample) return look(key, mine);
  fetch(EXAMPLES[location.hash][0]).then(r => r.json()).then(a => mine === waiting && present(a, true)).catch(error => { console.error(error); status('The example can\u2019t be loaded', 'Is there a connection to the internet?'); });
}
addEventListener('hashchange', () => route(true));
$('closed').hidden = open;
if (!open) {
  $('h2t').textContent = 'Locked. This is where it would go on';
  $('open').textContent = 'Not open yet';
  $('open').setAttribute('aria-disabled', 'true');
  $('saved').hidden = $('copy').hidden = true;
}
if (here) {                                                    // the computer that shows this page also searches
  $('who').hidden = true;
  $('lock').textContent = 'Search';
}
say('lock-note', here ? 'It is searched on the computer that shows this page, and deleted there afterwards.' : 'It is locked here in your browser. Nothing is sent yet.');
checkWhen(false);
route(false);
