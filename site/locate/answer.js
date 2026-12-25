// The page of one answer, made from what the search wrote (visitors/job.py). It is the same on the website and in the
// file that a visitor saves.
import {h, button} from '../how/js/lib/ui.js';
import {finding} from './finding.js';
import {replay} from './replay.js';
import {deck, WORTH} from './deck.js';
import {timed} from './chart.js';
import {degrees, inWords, mapLink, onMap, stateOf, UNIT} from './place.js';

const SAME = 2;                                                // km: closer points are the same place at another start
const cap = s => s[0].toUpperCase() + s.slice(1);
const utc = s => new Date(s * 1000).toISOString().slice(11, 19);
const day = date => new Date(`${date}T00:00:00Z`).toLocaleDateString('en-US', {timeZone: 'UTC', day: 'numeric', month: 'long', year: 'numeric'});

/** Where the country and the chart around the place go: beside the words, or on a phone between them. */
const frame = (first, rest) => (w, hh) => {
  if (w >= 900) {
    const left = first.offsetLeft + first.offsetWidth + 20, W = Math.min(w - left + 10, (hh - 40) / .626 * 1.02), r = Math.min((w - left - 40) / 2, hh / 2 - 36);
    return {x: left + (w - left - W) / 2 - 10, y: (hh - W * .626) / 2, w: W, cx: left + (w - left) / 2, cy: hh / 2, r};
  }
  const top = first.offsetTop + first.offsetHeight, H = rest.offsetTop - top, W = Math.min(w * 1.04, H / .626);
  return {x: (w - W) / 2, y: top + (H - W * .626) / 2 + 8, w: W, cx: w / 2, cy: top + H / 2, r: Math.min(w, H) / 2 - 14};
};

/** root: an empty element. a: the answer. save(): keeps the page as a file, if that is possible here. */
export async function show(root, a, {save = null} = {}) {
  const D = a.run, sure = a.outcome === 'located', points = D?.places || [], best = a.place, tracks = timed(D?.tracks || []);
  const likely = D?.likely, signed = v => `${v < 0 ? '\u2212' : '+'}${Math.abs(v).toFixed(1)}`;
  const names = await Promise.all(points.map(p => stateOf(p.lat, p.lon).catch(() => null)));
  const words = h('div', {class: 'say'}), rest = h('div', {class: 'say'}), sky = h('div', {class: 'sky'}), top = h('section', {class: `top-of-answer ${sure ? '' : 'flat'}`, 'aria-labelledby': 'says'}, sky, words, rest);
  const spoken = inWords(a.near, names[0]), count = points.length, reason = `${cap(a.reason)}.`, most = points[0]?.value || 1, lead = a.rules?.LEAD ?? 3, rivals = points.filter(p => p.value > most - lead).length;
  // What stands against the answer: a place outside the state, or outside the power grid that the hum names, or the place
  // that comes out without the birds. Or the planes are sure of one place, and with the hum it would be another.
  const beyond = Boolean(a.outside) && a.reason.includes('outside'), against = Boolean(a.both), shared = a.state && a.reason.includes('on this power grid');
  const doubt = beyond ? shared ? 'A place elsewhere fits better' : a.state ? `A place outside ${a.state} fits better` : 'A place on another power grid fits better' : a.outside || against ? 'The clues contradict each other'
    : a.outcome !== 'ambiguous' ? 'No place stands out' : a.lead < lead ? 'More than one place fits' : 'One place, but not sure';
  words.append(h('p', {class: `verdict ${sure ? 'yes' : 'no'}`}, sure ? 'Located' : a.outcome === 'ambiguous' ? 'Not sure' : 'Not located'),
    h('h1', {id: 'says', tabindex: '-1'}, sure ? spoken.title : doubt));
  const linked = async p => {
    const there = await stateOf(p.lat, p.lon).catch(() => null);
    return [there && `${there}, `, h('a', {href: mapLink(p), target: '_blank', rel: 'noopener noreferrer'}, degrees(p))];
  };
  let map = null;
  if (sure) {
    const zoom = button('Show the country', () => map.zoom(!map.down));
    words.append(...[spoken.address.length && h('p', {class: 'address'}, ...spoken.address.map(line => h('span', {}, line))),
      spoken.line && h('p', {class: 'county'}, spoken.line), h('p', {class: 'coords'}, degrees(best)),
      h('p', {class: 'small'}, `Approximate, give or take 750\u00a0m: the most that a located place was off in our blind test.${a.near?.street ? ' The street is the nearest one to that point.' : ''}`)].filter(Boolean));
    rest.append(h('p', {class: 'lead'}, reason), h('p', {}, `The recording started on ${day(best.start_utc.slice(0, 10))} at ${best.start_utc.slice(11)} UTC.`),
      h('div', {class: 'row'}, h('a', {class: 'btn main', href: mapLink(best), target: '_blank', rel: 'noopener noreferrer'}, 'Open it on a map'), zoom),
      h('p', {class: 'small'}, 'A result is a lead, not proof.'));
    top.zoom = down => { if (map) map.down = down; zoom.textContent = down ? 'Show the country' : 'Go down to the place'; };
  } else {
    if (count) words.append(h('p', {class: 'guesses'}, `The ${count} points that fit best. They are guesses, and the real place may be none of them.`));
    rest.append(h('p', {class: 'lead'}, reason));
    if (beyond && shared) rest.append(h('p', {}, 'You said it was made in ', h('b', {}, a.state), ', and the hum names the power grid. If one of the two may be wrong, look at ', ...await linked(a.outside), '.'));
    else if (beyond && a.state) rest.append(h('p', {}, 'You said it was made in ', h('b', {}, a.state), '. If that may be wrong, look at ', ...await linked(a.outside), ', or send the recording again without a state.'));
    else if (a.outside) rest.append(h('p', {}, beyond ? 'That place is ' : 'Without the birds it would be ', ...await linked(a.outside), '.'));
    if (against) rest.append(h('p', {}, a.both.length > 1 ? 'Either of these places may be right:' : 'This place may still be right:'));
    if (against) for (const p of a.both) rest.append(h('p', {}, ...await linked(p), `, with the start at ${p.start_utc.slice(11)} UTC`));
    if (count) rest.append(h('div', {class: 'row'}, h('a', {class: 'btn main', href: '#', onclick: e => { e.preventDefault(); list.scrollIntoView(); }}, `See the ${count} points`)));
  }
  if (a.notes?.length) rest.append(h('div', {class: 'hints'}, h('b', {}, 'The other clues'), ...a.notes.map(text => h('p', {}, text))));
  root.append(top);

  // ---- the points, ranked
  const rows = [], total = D?.fly_overs?.length || 0;
  const choose = (i, from = 'list') => {
    rows.forEach((r, j) => r.setAttribute('aria-current', j === i ? 'true' : 'false'));
    map?.choose(i);
    if (from === 'map') rows[i].scrollIntoView({block: 'nearest'});
    else if (map && sky.getBoundingClientRect().bottom < 200) top.scrollIntoView();
  };
  const apart = (p, q) => { const [x, y] = onMap(p.lat, p.lon), [u, v] = onMap(q.lat, q.lon); return Math.hypot(x - u, y - v) * UNIT; };
  points.forEach((p, i) => {
    const same = points.slice(0, i).findIndex(q => apart(p, q) < SAME);
    rows.push(h('li', {class: p.value > most - lead ? 'close' : null},
      h('button', {type: 'button', class: 'rank', 'aria-label': `Show point ${i + 1} on the map`, onclick: () => choose(i)}, String(i + 1)),
      h('div', {class: 'what'}, h('b', {}, names[i] ? cap(names[i]) : 'At sea'), h('span', {class: 'num'}, degrees(p)),
        h('small', {}, `${p.lines.length} of ${total} fly-overs fit, start at ${utc(p.start)} UTC${same >= 0 ? `. The same spot as point ${same + 1}, at another time` : ''}`)),
      h('div', {class: 'score'}, h('span', {}, h('i', {style: `width: ${Math.max(2, 100 * p.value / most)}%`})), h('b', {}, p.value.toFixed(1))),
      h('a', {href: mapLink(p), target: '_blank', rel: 'noopener noreferrer', 'aria-label': `Point ${i + 1} on a map`}, 'Map')));
  });
  const list = count ? h('section', {class: 'band points', 'aria-labelledby': 'h-points'},
    h('h2', {id: 'h-points'}, sure ? `The ${count} points that fit best` : `The ${count} best points, ranked`),
    h('div', {class: 'cols'},
      h('p', {}, sure ? `Number 1 is the answer. The others show how well a wrong place can do by luck.`
        : `These are guesses. At most one of them is right, and the real place may be none of them. ${rivals > 1 ? `The first ${rivals} are too close to tell apart.` : against || a.outside ? 'Number 1 is well ahead of the others here, but another place speaks against it.' : a.outcome === 'ambiguous' ? 'Number 1 is well ahead of the others, but that is not enough to be sure.' : 'Number 1 does no better than luck often does.'}`),
      h('p', {class: 'small'}, `The score says how much better a point explains the recording than luck does. ${WORTH} To be the answer, one place must be at least ${lead} points ahead of every other place.${likely?.used ? ` The birds have a part in it: places in their region got ${signed(likely.points_inside)}, all others ${signed(likely.points_outside)}.` : ''}`)),
    h('ol', {}, ...rows)) : null;

  // ---- the fly-overs, the mathematics, everything else
  const second = h('section', {class: 'band tint', 'aria-labelledby': 'h-replay'}), film = h('div');
  second.append(h('h2', {id: 'h-replay'}, sure ? 'The planes that gave it away' : 'What the best guess explains'),
    h('p', {}, sure ? 'Left, each plane on its real path past your microphone. The blue rings are its sound. Right, the line it left in your recording, and in pink the curve that this plane must make at this place.'
      : 'If point 1 were right, these planes would have flown past like this. The pink curve is what each must sound like there, laid on the line in your recording.'), film);
  const slides = h('section', {class: 'deck deep band', 'aria-labelledby': 'h-deck'}, h('h2', {id: 'h-deck'}, 'The math, with your numbers')), stand = h('div', {class: 'slides'});
  slides.append(stand);
  const evidence = h('div', {class: 'report'}), frameOf = () => {
    if (evidence.firstChild) return;
    const f = h('iframe', {title: 'The report that the search wrote', sandbox: 'allow-scripts allow-popups allow-popups-to-escape-sandbox'});
    f.srcdoc = a.report.replace('/*DATA*/null', () => JSON.stringify(D).replace(/</g, '\\u003c'));
    evidence.append(f);
  };
  const last = h('section', {class: 'band', 'aria-labelledby': 'h-keep'}, h('h2', {id: 'h-keep'}, 'Keep it'),
    h('p', {}, save ? 'Your answer is taken down after 30 days, when a later one is published. Save it as one file that works without the internet.' : 'This file holds the whole answer. It works without the internet.'),
    save ? h('div', {class: 'row'}, h('button', {type: 'button', class: 'main', onclick: e => save(e.currentTarget)}, 'Save this answer')) : null,
    a.report ? h('details', {class: 'more', ontoggle: frameOf}, h('summary', {}, 'All the evidence on one page', h('span', {}, 'the report that the search wrote')), evidence) : null);

  const planes = tracks.some(p => p.line && p.leg);
  root.append(...[...sure ? [planes && second, slides, list] : [list, planes && second, slides], last].filter(Boolean));
  map = await finding(sky, {points, sure, tracks, frame: frame(words, rest), picked: i => choose(i, 'map'), zoomed: down => top.zoom?.(down)});
  map.down = false;
  map.say(sure ? `Map of the lower 48 states. The place: ${spoken.title}; then the planes around it.` : `Map of the lower 48 states with ${count} numbered points.`);
  if (planes) replay(film, {run: D, tracks, sure});
  if (D) deck(stand, {run: D, code: a.code || {}, rules: a.rules || {}, lead: a.lead, tracks});
  return map;
}
