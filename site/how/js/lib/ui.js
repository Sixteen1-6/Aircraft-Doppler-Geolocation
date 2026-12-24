// Buttons, sliders, choices and numbers that change inside a sentence. Styles: style.css.
let ids = 0;

/** h('p', {class: 'small', onclick: f}, 'text', other, …): makes an element. */
export function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k in el && typeof v === 'boolean') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...kids.flat().filter(x => x !== null && x !== undefined && x !== false));
  return el;
}

/** The row under a picture that holds its controls. */
export const row = (...kids) => h('div', {class: 'row'}, ...kids);

export const button = (label, onclick, {main = false} = {}) => h('button', {type: 'button', class: main ? 'main' : null, onclick}, label);

/** Stops a picture that moves by itself, and lets it go on. before() is called ahead of a new start. */
export function pausing(s, before = () => {}) {
  const b = button('', () => { if (s.playing) s.pause(); else { before(); s.play(); } });
  s.changed = () => { b.textContent = s.playing ? 'Pause' : 'Play'; };
  s.changed();
  return b;
}

/** A slider with its name and value above it. write(v) turns the number into words. .value reads or sets it (setting
 *  does not call change). kind: 'hear', 'know' or 'you' colours the number like the thing it stands for. */
export function slider({label, min, max, step = 'any', value, write = v => String(v), change = () => {}, kind = ''}) {
  const id = `sl${++ids}`, out = h('output', {for: id, class: kind, 'aria-live': 'off'}), input = h('input', {type: 'range', id, min, max, step, value});
  const show = () => {
    out.textContent = write(+input.value);
    input.setAttribute('aria-valuetext', out.textContent);
    input.style.setProperty('--at', `${(input.value - input.min) / (input.max - input.min) * 100}%`);
  };
  input.addEventListener('input', () => { show(); change(+input.value); });
  const el = h('div', {class: 'slider'}, h('label', {for: id}, label), out, input);
  Object.defineProperty(el, 'value', {get: () => +input.value, set: v => { input.value = v; show(); }});
  el.input = input;
  show();
  return el;
}

/** One of a few: choice({label, options: [['a', 'Words'], …], value: 'a', change}). .value reads or sets it. */
export function choice({label, options, value, change = () => {}, hidden = false}) {
  const name = `ch${++ids}`;
  const inputs = options.map(([v, words]) => {
    const input = h('input', {type: 'radio', name, id: `${name}-${v}`, value: v, checked: v === value});
    input.addEventListener('change', () => { if (input.checked) change(v); });
    return [input, h('label', {}, input, h('span', {}, words))];
  });
  const el = h('fieldset', {class: 'choice'}, h('legend', {class: hidden ? 'sr' : null}, label), ...inputs.map(([, l]) => l));
  Object.defineProperty(el, 'value', {get: () => inputs.find(([i]) => i.checked)?.[0].value, set: v => inputs.forEach(([i]) => { i.checked = i.value === String(v); })});
  return el;
}

/** On or off. .on reads or sets it. */
export function toggle({label, on = false, change = () => {}}) {
  const input = h('input', {type: 'checkbox', id: `tg${++ids}`, checked: on});
  input.addEventListener('change', () => change(input.checked));
  const el = h('label', {class: 'toggle'}, input, h('span', {}, label));
  Object.defineProperty(el, 'on', {get: () => input.checked, set: v => { input.checked = v; }});
  return el;
}

/** "Try this": short things to do, each a button that sets the picture up. tries([['Words', f], …]) */
export const tries = list => h('div', {class: 'tries', role: 'group', 'aria-label': 'Try this'}, h('span', {}, 'Try this'),
  ...list.map(([words, f]) => h('button', {type: 'button', onclick: f}, words)));

/** A big number with a name: readout('Distance', 'you') gives an element with .set('3.6 km', 'more words'). */
export function readout(label, kind = '') {
  const b = h('b', {class: kind}), more = h('span');
  const el = h('div', {class: 'readout'}, h('small', {}, label), b, more);
  el.set = (v, words = '') => { if (b.textContent !== v) b.textContent = v; if (more.textContent !== words) more.textContent = words; };
  return el;
}

/** What a picture says at this moment, in words: say.set('…') writes only new words, so that nobody hears them twice. */
export function says(first = '') {
  const p = h('p', {class: 'says', 'aria-live': 'polite'}, first);
  p.set = words => { if (p.textContent !== words) p.textContent = words; };
  return p;
}

/** The line right under a picture: says() and, beside it, up to three readouts. */
export const tells = (say, ...numbers) => h('div', {class: 'tells'}, say, ...numbers.length ? [h('div', {class: 'readouts'}, ...numbers)] : []);

/** Words that change with the picture. In the text: <output data-live="speed">104 m/s</output>.
 *  live(root, {speed: '90 m/s'}) fills every one with that name in the chapter that holds root. Screen readers read the
 *  new number with its sentence, not by itself at every change. */
export function live(root, values) {
  const home = root.closest('.chap') || root;
  for (const [k, v] of Object.entries(values)) for (const el of home.querySelectorAll(`[data-live="${k}"]`)) {
    if (el.textContent !== String(v)) { el.setAttribute('aria-live', 'off'); el.textContent = v; }
  }
}

/** A number in the text you can pull left and right: <span class="pull" data-pull="speed">104</span>. Dragging, or the
 *  arrow keys, calls change(value). Returns {set(v)}. */
export function pull(el, {min, max, step = 1, value, write = v => String(v), per = 3, label = '', change = () => {}}) {
  let v = value, x0 = 0, v0 = 0, on = false;
  el.tabIndex = 0;
  el.setAttribute('role', 'slider');
  if (label) el.setAttribute('aria-label', label);
  el.setAttribute('aria-valuemin', min); el.setAttribute('aria-valuemax', max);
  const show = () => { el.textContent = write(v); el.setAttribute('aria-valuenow', v); el.setAttribute('aria-valuetext', write(v)); };
  const to = n => { const q = Math.min(max, Math.max(min, Math.round(n / step) * step)); if (q !== v) { v = +q.toFixed(6); show(); change(v); } };
  el.addEventListener('pointerdown', e => { on = true; x0 = e.clientX; v0 = v; el.setPointerCapture(e.pointerId); e.preventDefault(); el.focus({preventScroll: true}); });
  el.addEventListener('pointermove', e => { if (on) to(v0 + (e.clientX - x0) / per * step); });
  for (const end of ['pointerup', 'pointercancel']) el.addEventListener(end, () => { on = false; });
  el.addEventListener('keydown', e => {
    const d = {ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1}[e.key];
    if (d && !(e.altKey || e.ctrlKey || e.metaKey)) { e.preventDefault(); to(v + d * step * (e.shiftKey ? 10 : 1)); }
  });
  show();
  return {set: n => { v = n; show(); }, get value() { return v; }};
}
