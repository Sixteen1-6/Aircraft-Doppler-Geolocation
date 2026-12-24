// The upload page: from a sound file to a locked request, and from a private link to the answer. What happens to the
// request in between is in visitors/README.md. setup.json says where requests go: to GitHub, or, when visitors/serve.py
// shows this page, to that computer itself.
import {GIVE_OR_TAKE, length, LONGEST, SHORTEST, when, ZONES} from "./when.js";
import {lengthOf, reduce, SoundError} from "./sound.js";
import {lock, nameOf, newReplyKey, openAnswer, zip} from "./lock.js";

const $ = id => document.getElementById(id), STORE = "doppler-requests";
const setup = await (await fetch("setup.json", {cache: "no-store"})).json(), here = setup.send === "here";
const say = (id, text, wrong = false) => { $(id).textContent = text; $(id).classList.toggle("wrong", wrong); };
const linkFor = key => `${location.href.split("#")[0]}#answer=${key}`;

// ---- requests that were made in this browser, in case the link gets lost
function remembered() {
  try {
    const list = JSON.parse(localStorage.getItem(STORE) ?? "[]");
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
  $("earlier").hidden = !list.length;
  $("list").replaceChildren(...list.map(({key, about}) => {
    const li = document.createElement("li"), a = document.createElement("a"), b = document.createElement("button");
    a.href = `#answer=${key}`;
    a.textContent = about;
    b.type = "button";
    b.textContent = "Forget it";
    b.onclick = () => remember(remembered().filter(x => x.key !== key));
    li.append(a, b);
    return li;
  }));
}

// ---- the form
let file = null, seconds = null, made = null;

for (const [zone, name] of ZONES) $("zone").add(new Option(name, zone));
for (const [s, name] of GIVE_OR_TAKE) $("tol").add(new Option(name, s, s === 300, s === 300));
$("date").max = new Date().toISOString().slice(0, 10);
const mine = Intl.DateTimeFormat().resolvedOptions().timeZone;
if (ZONES.some(([z]) => z === mine)) $("zone").value = mine;

const typed = () => when({date: $("date").value, time: $("time").value, tol: Number($("tol").value), zone: $("zone").value, seconds});

function checkWhen(full) {
  $("tol").disabled = !$("time").value;
  if (!$("date").value && !full) return say("when-note", "");
  const w = typed();
  say("when-note", w.problem ?? w.notes.join(" "), Boolean(w.problem));
  return w;
}
for (const id of ["date", "time", "tol", "zone"]) $(id).addEventListener("input", () => checkWhen(false));

function checkFile() {
  if (!file) return say("file-note", "Choose a sound file.", true), false;
  if (seconds === null) return say("file-note", `The length can't be read yet. It must be ${SHORTEST} to ${LONGEST} minutes.`), true;
  const l = length(seconds);
  say("file-note", l.problem ?? l.note ?? `${Math.round(seconds / 60)} minutes long: good.`, Boolean(l.problem));
  return !l.problem;
}
async function choose(f) {
  if (!f) return;
  [file, seconds] = [f, null];
  $("drop").querySelector("b").textContent = f.name;
  $("drop").querySelector("span").textContent = "Choose another one, or drop it here";
  say("file-note", "Reading the length \u2026");
  const s = await lengthOf(f).catch(() => null);
  if (f !== file) return;
  seconds = s;
  checkFile();
  checkWhen(false);
}
$("file").addEventListener("change", () => choose($("file").files[0]));
for (const kind of ["dragover", "dragleave", "drop"]) $("drop").addEventListener(kind, e => {
  e.preventDefault();
  $("drop").classList.toggle("over", kind === "dragover");
  if (kind === "drop") choose(e.dataTransfer.files[0]);
});

function checkBoxes() {
  const missing = !$("us").checked ? "us" : !$("mine").checked ? "mine" : null;
  say("check-note", !missing ? "" : missing === "us" ? "It only works for recordings from the lower 48 states." : "Please confirm this too.", Boolean(missing));
  return missing;
}
for (const id of ["us", "mine"]) $(id).addEventListener("change", () => $("check-note").textContent && checkBoxes());

const save = () => {
  const url = URL.createObjectURL(made.blob), a = Object.assign(document.createElement("a"), {href: url, download: made.name});
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 60e3);
};

$("form").addEventListener("submit", async e => {
  e.preventDefault();
  const fine = checkFile(), w = checkWhen(true), box = checkBoxes();
  if (!fine) return $("file").focus();
  if (w.problem) return $("date").focus();
  if (box) return $(box).focus();
  $("lock").disabled = true;
  $("progress").hidden = false;
  $("progress").removeAttribute("value");
  say("lock-note", "Reading the recording \u2026");
  try {
    const {samples, seconds: whole} = await reduce(file, LONGEST * 60, part => $("progress").value = part);
    seconds = whole;
    if (!checkFile()) throw new SoundError($("file-note").textContent);
    const key = newReplyKey(), {request} = typed();
    const locked = await lock({...request, reply: key}, samples, setup.key), name = await nameOf(key);
    remember([{key, about: `Recording of ${$("date").value}, locked on ${new Date().toLocaleString("en-US", {dateStyle: "medium", timeStyle: "short"})}`}, ...remembered()]);
    if (here) {
      say("lock-note", "Sending it to the search \u2026");
      const r = await fetch("api/requests", {method: "POST", body: locked});
      if (!r.ok) throw new SoundError((await r.text()).slice(0, 300));
      location.hash = `answer=${key}`;
    } else {
      made = {blob: new Blob([zip(`${name}.locked`, locked)], {type: "application/zip"}), name: `recording-${name.slice(0, 6)}.zip`};
      $("name").textContent = made.name;
      $("link").value = linkFor(key);
      $("open").href = `https://github.com/${setup.repo}/issues/new?template=recording.yml`;
      $("send").hidden = false;
      $("h2s").focus();
      $("send").scrollIntoView();
      save();
    }
    say("lock-note", "");
  } catch (error) {
    console.error(error);
    say("lock-note", error instanceof SoundError ? `This file can't be used: ${error.message.replace(/\.$/, "")}.`
      : "Something went wrong here in the browser. A shorter file or a WAV file may work.", true);
  } finally {
    $("lock").disabled = false;
    $("progress").hidden = true;
  }
});
$("again").addEventListener("click", e => { e.preventDefault(); save(); });
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("link").value);
  } catch {
    $("link").select();
    document.execCommand("copy");
  }
  $("copy").textContent = "Copied";
  setTimeout(() => $("copy").textContent = "Copy", 2000);
});

// ---- the answer
let waiting = 0;

async function fetchAnswer(key) {
  const name = await nameOf(key);
  const r = await fetch(here ? `api/answers/${name}.bin` : `https://raw.githubusercontent.com/${setup.repo}/answers/${name}.bin?${Date.now()}`, {cache: "no-store"});
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return openAnswer(new Uint8Array(await r.arrayBuffer()), key);
}

// Where a place lies on the map of the states in us.json, which is 975 by 610 (site/tools/day.py has the same formula)
function onMap(lat, lon) {
  const rad = Math.PI / 180, s0 = Math.sin(29.5 * rad), n = (s0 + Math.sin(45.5 * rad)) / 2, c = 1 + s0 * (2 * n - s0);
  const plane = (la, lo) => {
    const ring = Math.sqrt(c - 2 * n * Math.sin(la * rad)) / n;
    return [ring * Math.sin(n * lo * rad), ring * Math.cos(n * lo * rad)];
  };
  const [x, y] = plane(lat, lon + 96), [x0, y0] = plane(38.7, -0.6);
  return [487.5 + 1300 * (x - x0), 305 + 1300 * (y - y0)];
}

async function drawPlace(place, sure) {
  const us = await (await fetch("../data/us.json")).json(), svg = $("us-map");
  const make = (tag, props) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(props)) e.setAttribute(k, v); return e; };
  const [x, y] = onMap(place.lat, place.lon);
  svg.replaceChildren(...["states", "outline"].map(name => make("path", {d: us[name], class: name})),
    make("circle", {cx: x, cy: y, r: 26, fill: "none", stroke: "#ff6aa9", "stroke-width": 4}), make("circle", {cx: x, cy: y, r: 8, fill: sure ? "#ff6aa9" : "none", stroke: "#ff6aa9", "stroke-width": 4}));
  svg.removeAttribute("hidden");               // an SVG has no .hidden of its own
}

function button(text, act) {
  const b = Object.assign(document.createElement("button"), {type: "button", textContent: text});
  b.onclick = act;
  return b;
}

function show(a) {
  const sure = a.outcome === "located", p = a.place;
  $("verdict").textContent = {located: "\u2713 Located", ambiguous: "? Ambiguous: this is only the best guess", "not located": "\u2715 Not located", failed: "\u2715 No answer"}[a.outcome];
  $("says").textContent = a.outcome === "failed" ? "The search didn't finish" : a.outcome === "not located" || !p ? "No place stands out" : `${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}`.replace(/-/g, "\u2212");
  $("reason").textContent = a.reason[0].toUpperCase() + a.reason.slice(1) + "." + (!p ? "" : a.outcome === "not located" ? " The best guess is in the pages below, but it is probably wrong." : ` The recording started on ${a.date} at ${p.start_utc.slice(11)} UTC.`);
  $("links").replaceChildren();
  if (p && a.outcome !== "not located") {
    const map = Object.assign(document.createElement("a"), {className: "go", textContent: "See it on a map", target: "_blank", rel: "noopener noreferrer",
      href: `https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lon}#map=14/${p.lat}/${p.lon}`});
    $("links").append(map);
    drawPlace(p, sure);
  }
  if (!a.math) return;
  const pages = {math: a.math, report: a.report}, open = which => {
    for (const k of Object.keys(pages)) $(`tab-${k}`).setAttribute("aria-selected", k === which);
    $("view").srcdoc = pages[which];
  };
  for (const k of Object.keys(pages)) $(`tab-${k}`).onclick = () => open(k);
  $("links").append(button("Save both pages", () => {
    for (const [k, text] of Object.entries(pages)) {
      const url = URL.createObjectURL(new Blob([text], {type: "text/html"}));
      Object.assign(document.createElement("a"), {href: url, download: `recording-${k}.html`}).click();
      setTimeout(() => URL.revokeObjectURL(url), 60e3);
    }
  }));
  $("pages").hidden = false;
  open("math");
}

async function look(key, mine) {
  const wait = here ? 5000 : 60_000;
  try {
    const answer = await fetchAnswer(key);
    if (mine !== waiting) return;
    if (answer) return show(answer);
    $("says").textContent = "Not there yet";
    $("reason").textContent = here ? "The search is running or waiting for its turn. It usually takes about 10 minutes, and this page shows the answer as soon as it is there."
      : "We start each request by hand, at most 4 a day, and the search usually takes about 10 minutes. This page looks again every minute. You can also close it and come back with this link.";
  } catch (error) {
    if (mine !== waiting) return;
    console.error(error);
    $("says").textContent = "The answer can't be opened";
    $("reason").textContent = error instanceof TypeError || /HTTP/.test(error.message) ? "There is no connection to where it is kept. This page tries again every minute." : "Is the link complete? It must be the whole private link that you got when you locked the recording.";
  }
  setTimeout(() => mine === waiting && look(key, mine), wait);
}

function route() {
  const key = /^#answer=([A-Za-z0-9_-]{43})$/.exec(location.hash)?.[1];
  waiting++;
  $("ask").hidden = Boolean(key);
  $("answer").hidden = !key;
  $("pages").hidden = true;
  $("us-map").setAttribute("hidden", "");
  $("verdict").textContent = $("reason").textContent = "";
  $("links").replaceChildren();
  if (!key) return showEarlier();
  $("says").textContent = "Looking for your answer";
  look(key, waiting);
}
addEventListener("hashchange", () => { route(); scrollTo(0, 0); });
if (!setup.key) {
  $("closed").hidden = false;
  $("lock").disabled = true;
}
$("who").hidden = here;
if (here) $("lock").textContent = "Search";
say("lock-note", here ? "It is shrunk in your browser, searched on the computer that shows this page, and deleted there afterwards." : "It is shrunk and locked here in your browser. Nothing is sent yet.");
checkWhen(false);
route();
