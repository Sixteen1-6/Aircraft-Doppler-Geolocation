// The upload page: from a sound file to the answer. What happens in between is in visitors/README.md. setup.json says
// where recordings go: to the project's mailbox, or, when visitors/serve.py shows this page, to that computer itself.
// Without a key or a mailbox there, everything can be tried and nothing can be sent.
import {GIVE_OR_TAKE, length, LONGEST, SHORTEST, when, ZONES} from './when.js';
import {lengthOf, RATE, reduce, SoundError} from './sound.js';
import {canCut, cut} from './birds.js';
import {lock, nameOf, newReplyKey, openAnswer, roomBeside, toBytes} from './lock.js';
import {Refused, send, today, where} from './post.js';
import {stand, way} from './way.js';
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
const setup = await (await fetch('setup.json', {cache: 'no-store'})).json(), here = Boolean(setup.here), open = Boolean(setup.key && setup.mailbox), TITLE = document.title;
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
let example = null, file = null, samples = null, seconds = null, turn = 0;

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
  $('zone-box').hidden = !$('time').value;                     // it says where the clock hung that the time was read from
  day.set(known);
  if (!$('date').value && !full) say('when-note', '');
  else say('when-note', w.problem ?? w.notes.join(' '), Boolean(w.problem));
  progress();
  return w;
}
for (const id of ['date', 'zone']) $(id).addEventListener('input', () => checkWhen(false));
$('time').addEventListener('input', () => { if (!$('time').value) tol.value = NONE; else if (tol.value === NONE) tol.value = '300'; checkWhen(false); });

// ---- the clues that nobody has to give: the hum is ticked from the start, the birds aren't, because speech can be
// understood in what is sent for them
const CLUES = ['hum', 'birds'];
const birdsSaid = () => { for (const id of ['see-birds', 'small-birds', 'send-birds']) $(id).hidden = !$('birds').checked; };
$('birds').addEventListener('change', birdsSaid);
birdsSaid();                                                   // Firefox keeps a tick when the page is loaded again
canCut().then(can => {
  if (can) return;
  $('birds').checked = false;
  birdsSaid();
  $('birds').disabled = true;
  $('birds-note').textContent = 'This browser can\u2019t make the pieces of sound for this. iPhones can from iOS 26 on.';
});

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
  [file, samples, seconds] = [f, null, null];
  stop();
  $('listen').hidden = true;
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
  const done = [Boolean(samples), Boolean(typed().request), $('us').checked && $('mine').checked, Boolean(own)];
  [...$('flight').children].forEach((li, i) => li.classList.toggle('done', done[i]));
}
const missingBox = () => !$('us').checked ? 'us' : !$('mine').checked ? 'mine' : null;
for (const id of ['us', 'mine']) $(id).addEventListener('change', () => { progress(); if ($('lock-note').classList.contains('wrong')) say('lock-note', ''); });
let own = null;                                               // the recording that this page is sending: see post()

/** Keeps the page open and the screen on while something is on its way. */
let light = null;
const leaving = e => e.preventDefault();
async function busy(on) {
  $('lock').disabled = on;
  if (on) addEventListener('beforeunload', leaving); else removeEventListener('beforeunload', leaving);
  if (!on) light?.release().catch(() => {});
  light = on ? await navigator.wakeLock?.request('screen').catch(() => null) : null;
}

/** Locks what own holds and sends it, and shows both. */
async function post() {
  const me = own;
  Object.assign(me, {doing: 'lock', failed: null, stuck: false});
  busy(true);
  draw();
  try {
    if (me.ticked.includes('birds') && !me.pieces) {
      me.pieces = await cut(me.file, me.samples.length / RATE, roomBeside(me.samples.length), part => { me.part = part; draw(); }).catch(error => {
        console.error(error);                                  // the planes matter most: it goes without the birds then
        me.ticked = me.ticked.filter(x => x !== 'birds');
        remember(remembered().map(x => x.key === me.key ? {...x, ticked: me.ticked, birds: error instanceof SoundError ? error.message : 'this browser couldn\u2019t cut out the pieces'} : x));
        return null;
      });
      delete me.part;
      draw();
    }
    const locked = await lock({...me.request, reply: me.key}, me.samples, setup.key, me.pieces);
    Object.assign(me, {doing: 'send', sent: 0, size: locked.length});
    draw();
    await send(setup.mailbox, await nameOf(me.key), locked, {moved(n) { me.sent = n; draw(); }, stuck(is) { me.stuck = is; draw(); }});
    own = null;
    if (location.hash === `#answer=${me.key}`) look(me.key, waiting);
  } catch (error) {
    console.error(error);
    me.failed = error instanceof Refused ? error.words : error instanceof TypeError ? 'There was no connection for several minutes.' : why(error);
    draw();
  }
  busy(false);
  progress();
}

$('form').addEventListener('submit', e => {
  e.preventDefault();
  const fine = checkFile() && samples, w = checkWhen(true), box = missingBox();
  if (!fine) { if (file && $('reading').hidden === false) say('file-note', 'One moment, it is still being read.'); return $('recording').scrollIntoView(); }
  if (w.problem) return $('when').scrollIntoView(), $('date').focus({preventScroll: true});
  if (box) return say('lock-note', box === 'us' ? 'It only works for recordings from the lower 48 states.' : 'Please confirm this too.', true), $(box).focus();
  if (!open) return say('lock-note', 'Everything is ready, but sending isn\u2019t open yet. Nothing has left your device.');
  const ticked = CLUES.filter(name => $(name).checked);
  own = {key: newReplyKey(), request: {...w.request, ...$('state').value && {state: $('state').value}, ...$('hum').checked && {hum: true}}, samples, file, ticked, pieces: null};
  remember([{key: own.key, ticked, about: `Recording of ${$('date').value}, sent on ${new Date().toLocaleString('en-US', {dateStyle: 'medium', timeStyle: 'short'})}`}, ...remembered()]);
  location.hash = `answer=${own.key}`;
  post();
});
$('retry').addEventListener('click', post);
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
const path = way($('way'), here);

/** The heading and the words under it; at: where the recording stands (way.js), if that is known. */
function status(title, words, at = null) {
  document.title = title;
  if ($('wait-h').textContent !== title) $('wait-h').textContent = title;
  if ($('wait-p').textContent !== words) $('wait-p').textContent = words;
  $('way').hidden = $('keep').hidden = !at;
  $('retry').hidden = true;
  if (at) path.show(at); else path.forget();
}
/** What this page itself is doing with the recording. */
function draw() {
  if (location.hash !== `#answer=${own.key}`) return;
  const at = stand(own, null, null, {ticked: own.ticked});
  if (!own.failed) return status(at.title, at.words, at), document.title = own.doing === 'send' ? `${Math.floor(at.part.send * 100)}% sent` : at.title;
  status('It wasn\u2019t sent', own.failed);
  $('retry').hidden = false;
}

async function fetchAnswer(name, key) {
  const r = await fetch(`${setup.answers}/${name}.bin?${Date.now()}`, {cache: 'no-store'});
  if (r.status === 404) return null;
  if (!r.ok) throw new TypeError(`HTTP ${r.status}`);
  return openAnswer(new Uint8Array(await r.arrayBuffer()), key);
}

const EXAMPLES = {
  '#example': ['example.json', 'an hour of sound from Oyster Bay, New York, with the start known to 5 minutes', '#example-unsure', 'See one where it isn\u2019t sure'],
  '#example-unsure': ['example-unsure.json', 'the first 20 minutes of the same hour from Oyster Bay, New York, with the start known to 30 minutes. Point 1 is the right place, but 20 minutes are too little for the program to be sure of it', '#example', 'See one where it is sure'],
};
async function present(a, isExample) {
  if (a.outcome === 'failed' || !a.run) return status('The search didn\u2019t finish', `${a.reason[0].toUpperCase()}${a.reason.slice(1)}. ${isExample ? '' : 'You can send the recording again.'}`);
  document.title = isExample ? TITLE : 'Your answer is ready';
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

/** Asks where the recording is until its answer is there. */
async function look(key, mine) {
  let rest = 4;                                                // s until it asks again
  const kept = remembered().find(x => x.key === key);
  try {
    const name = await nameOf(key), said = open ? await where(setup.mailbox, name) : null;
    const answer = !said || said.state === 'done' ? await fetchAnswer(name, key) : null;
    const told = said?.progress ? await openAnswer(toBytes(said.progress), key) : null;
    if (mine !== waiting) return;
    const birds = kept?.birds && `The search went without the birds: ${kept.birds}.`;
    if (answer) return present(birds ? {...answer, notes: [...answer.notes ?? [], birds]} : answer);
    if (said?.state === 'failed') return status('The search didn\u2019t finish', 'Something went wrong on the computer that searched. Please send the recording again.');
    if (said?.state === 'sending') return status('It hasn\u2019t arrived', 'The page was closed before all of it had been sent. Please send the recording again.');
    if (said) {
      const at = stand(null, said, told, {here, ticked: kept?.ticked});
      if (birds) at.notes.send = birds;
      status(at.title, at.words, at);
      if (said.state === 'waiting') rest = said.opens ? 60 : 15;
    } else {
      status('There is no answer here', 'Is the link complete? Answers are taken down after 30 days.');
      rest = 60;
    }
  } catch (error) {
    if (mine !== waiting) return;
    console.error(error);
    if (!(error instanceof TypeError)) return status('The answer can\u2019t be opened', 'Is the link complete? It must be the whole private link that you got when you sent the recording.');
    status('No connection', 'The search goes on without this page. It asks again by itself.');
    rest = 15;
  }
  setTimeout(() => mine === waiting && look(key, mine), rest * 1000);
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
  if (asking) { document.title = TITLE; night('sky'); drawWho(); return showEarlier(); }
  night('wait-sky');
  if (!isExample) {
    $('link').value = linkFor(key);
    if (own?.key === key) return draw();
    status('Looking for your answer', '');
    return look(key, mine);
  }
  status('One moment', '');
  fetch(EXAMPLES[location.hash][0]).then(r => r.json()).then(a => mine === waiting && present(a, true)).catch(error => { console.error(error); status('The example can\u2019t be loaded', 'Is there a connection to the internet?'); });
}
addEventListener('hashchange', () => route(true));
$('closed').hidden = open;
if (here) $('who').hidden = true;                              // the computer that shows this page also searches
say('lock-note', here ? 'It is searched on the computer that shows this page, and deleted there afterwards.' : 'It is locked here in your browser before it leaves.');
if (open) today(setup.mailbox).then(({left, perDay}) => {
  $('left').textContent = left ? `${left} of ${perDay} are left today.` : 'Today\u2019s are used up, so yours would wait in line until tomorrow.';
}, () => {});
checkWhen(false);
route(false);
