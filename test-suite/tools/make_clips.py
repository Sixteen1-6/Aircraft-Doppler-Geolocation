"""Make test clips from real recordings: find the fly-overs, cut the clip, check its place and clock, draw the sets.

    python test-suite/tools/make_clips.py windows SITES.json --date 2024-04-07 --out PRIVATE/windows.json
    python test-suite/tools/make_clips.py cut RECORDING.wav PRIVATE/a.flac --at 1260
    python test-suite/tools/make_clips.py check PRIVATE/cut.json --out PRIVATE/checked.json --picture PRIVATE/pictures
    python test-suite/tools/make_clips.py draw PRIVATE/checked.json --private PRIVATE --dev 20 --sealed 20

For the curator only: every file it writes, except the clips and clips.json that `draw` adds to the suite, says where
and when a clip was recorded. Keep PRIVATE outside the repository. A session that has seen it can't run a blind test.

windows  Which propeller planes passed each recorder that day, from the same flight data the pipeline uses, and a
         window to cut for each kind: "rich" (two or more passes within 3 km, 5 minutes apart) and "sparse" (at most
         one within 6 km: the right answer is "not located"). The window is drawn at random among all that qualify,
         not the best one, so the suite doesn't favour easy clips.
         SITES.json: [{"id": "r1", "lat": 40.1, "lon": -83.0, "intervals": [["2024-04-07T13:00:00Z", "...T23:00:00Z"]]}]
cut      A continuous piece as 4 kHz mono FLAC without metadata. 4 kHz is the rate the pipeline works at.
check    Slides the curves that the day's real flights would make at the site over the clip. Reports how far the
         recorder's clock was off, which passes are heard, the chance that luck lines them up as well (the same curves
         at random other times in the clip), and where around the site the curves fit best. A place or a start time is
         only as good as this check. It takes one clip with --site and --start, or a list: the entries that `windows`
         wrote, with "file" added. In a list, a window that can't be confirmed by itself takes the clock error of
         another window of the same recorder.
draw     Splits the checked clips by recorder, at random, into development and sealed clips, names them, copies them
         into the suite and writes one answer key for each set to PRIVATE. Each entry also needs "source", "licence" and
         "credit". Entries that all carry a "set" keep it: that is for lots drawn before the windows were chosen, so
         that the two sets share no date either. A recorder or a date found in both sets stops it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import random
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

SUITE = Path(__file__).resolve().parents[1]
REPO = SUITE.parent
sys.path.insert(0, str(REPO / "flyover-locate"))

from flyloc import adsb, dem, geo  # noqa: E402 - found through the path above

CONUS = (24.0, -125.0, 50.0, -66.0)      # the pipeline's box (settings.py), so both use one cached day
C = 343.0                                # speed of sound, m/s
GEOID = -30.0                            # ellipsoid minus sea level over the lower 48 states, m (the pipeline's value)
CLIP_S = 2400                            # 40 minutes, as TS01-TS20
CLIP_FS = 4000

NEAR_M, FAR_M = 3000.0, 6000.0           # a pass within NEAR_M is usable; one beyond FAR_M is not expected to be heard
MARGIN_S = 180.0                         # a usable pass is at least this far inside the clip
APART_S = 300.0                          # and the first and last usable passes are at least this far apart
MIN_SPEED = 15.0                         # m/s, slower is taxiing or hovering

FS, WIN_S, HOP_S = 2000, 2.0, 0.25       # the check's spectrogram
F_LO, F_HI = 30.0, 600.0
CURVE_S = 60.0                           # seconds of curve on each side of closest approach
JITTER_S = 1.5                           # each pass may sit this far from the common clock (ADS-B latency)
HEARD_P = 0.01
LUCK_P = 0.001
SPREAD_S = 2.0


def utc(s):
    """An ISO time as epoch seconds; UTC when it has no offset."""
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1) + "\n")


# ------------------------------------------------------------------------------------------------------ the flights

class Day:
    """One UTC day's flights over the lower 48 states."""

    def __init__(self, date):
        if not adsb.cache_path(date, CONUS).exists():
            adsb.fetch(date)
        self.z = adsb.read_cache(adsb.extract(date, CONUS))
        self.lat = np.asarray(self.z["pts"][:, 1], np.float32)
        self.lon = np.asarray(self.z["pts"][:, 2], np.float32)
        self.table = adsb.type_table()

    def flights(self, lat, lon, reach_m=20000.0):
        """Every aircraft except known jets that came within about reach_m of a place, as 1 s tracks."""
        dlat = reach_m / 111000.0
        dlon = dlat / np.cos(np.radians(lat))
        rows = np.flatnonzero((np.abs(self.lat - lat) < dlat) & (np.abs(self.lon - lon) < dlon))
        craft = np.searchsorted(self.z["start"], rows, side="right") - 1
        items = []
        for k in np.unique(craft):
            kind = adsb.classify(str(self.z["type"][k]), str(self.z["cat"][k]), self.table)
            if kind != "jet":
                items.append((*(str(self.z[c][k]) for c in ("icao", "reg", "type", "desc")), kind,
                              np.array(self.z["pts"][rows[craft == k]])))
        return adsb.flights_from_points(items, geoid=GEOID)


def ground(lat, lon):
    return float(dem.DEM((lat, lon, lat, lon))(lat, lon))


def passes(flights, lat, lon, ground_m):
    """Every closest approach within FAR_M of the place, in the order they are heard. Of one aircraft's approaches
    less than CURVE_S apart (a wobble in its distance) only the closest counts."""
    here = geo.ecef(lat, lon, ground_m + GEOID)
    out = []
    for fl in flights:
        d = np.linalg.norm(fl.track.P - here, axis=1)
        low = np.flatnonzero((d[1:-1] <= d[:-2]) & (d[1:-1] < d[2:]) & (d[1:-1] <= FAR_M)) + 1
        for i in low:
            if fl.speed[i] >= MIN_SPEED:
                out.append({"heard_utc": float(fl.track.t[i] + d[i] / C), "slant_m": round(float(d[i])),
                            "speed_ms": round(float(fl.speed[i]), 1), "class": fl.cls, "type": fl.type,
                            "registration": fl.reg, "icao": fl.icao, "flight": fl})
    kept = []
    for p in sorted(out, key=lambda p: p["slant_m"]):
        if not any(q["icao"] == p["icao"] and abs(q["heard_utc"] - p["heard_utc"]) < CURVE_S for q in kept):
            kept.append(p)
    return sorted(kept, key=lambda p: p["heard_utc"])


def public(p):
    """A pass without its track, for a JSON file."""
    return {k: v for k, v in p.items() if k != "flight"}


# ------------------------------------------------------------------------------------------------------ windows

def kind_of(heard, near, start, seconds=CLIP_S):
    """'rich', 'sparse' or None for a window. heard: when each pass is heard; near: whether it is a propeller plane
    within NEAR_M."""
    inside = (heard >= start) & (heard <= start + seconds)
    usable = heard[near & (heard >= start + MARGIN_S) & (heard <= start + seconds - MARGIN_S)]
    if len(usable) >= 2 and usable.max() - usable.min() >= APART_S:
        return "rich"
    return "sparse" if inside.sum() <= 1 else None


def pick_windows(found, intervals, rng, seconds=CLIP_S):
    """One start time of each kind, drawn at random among the whole minutes that qualify."""
    heard = np.array([p["heard_utc"] for p in found])
    near = np.array([p["slant_m"] <= NEAR_M and p["class"] == "prop" for p in found], bool)
    starts = {"rich": [], "sparse": []}
    for a, b in intervals:
        for s in np.arange(np.ceil(utc(a) / 60) * 60, utc(b) - seconds + 1, 60):
            kind = kind_of(heard, near, s, seconds)
            if kind:
                starts[kind].append(float(s))
    return {k: rng.choice(v) for k, v in starts.items() if v}


def cmd_windows(a):
    sites, day, rng, out = json.loads(Path(a.sites).read_text()), Day(a.date), random.Random(a.seed), []
    for s in sites:
        found = passes(day.flights(s["lat"], s["lon"]), s["lat"], s["lon"], ground(s["lat"], s["lon"]))
        for kind, start in pick_windows(found, s["intervals"], rng, a.seconds).items():
            inside = [p for p in found if start <= p["heard_utc"] <= start + a.seconds]
            out.append({"id": s["id"], "kind": kind, "date_utc": a.date, "lat": s["lat"], "lon": s["lon"],
                        "start_utc": iso(start), "seconds": a.seconds, "passes": [public(p) for p in inside]})
    write_json(a.out, out)
    n = {k: sum(w["kind"] == k for w in out) for k in ("rich", "sparse")}
    print(f"{a.date}: {len(sites)} recorders; {n['rich']} have a window with two or more usable passes, "
          f"{n['sparse']} have one with at most one pass -> {a.out}")


# ------------------------------------------------------------------------------------------------------ cut

def decode(path, fs):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(fs), "-f", "s16le", "-"],
                       check=True, capture_output=True)
    return np.frombuffer(r.stdout, "<i2")


def dead_runs(x, fs, shortest_s=0.5):
    """(start, length) in seconds of every stretch without a single changing sample: a gap filled with silence."""
    still = np.concatenate([[False], np.diff(x) == 0, [False]])
    edge = np.flatnonzero(np.diff(still.astype(np.int8)))
    return [(round(i / fs, 2), round((j - i) / fs, 2)) for i, j in zip(edge[::2], edge[1::2])
            if j - i >= shortest_s * fs]


def cmd_cut(a):
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a.at:.6f}", "-t", f"{a.seconds:.6f}", "-i", a.audio,
                    "-map", "0:a:0", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
                    "-ac", "1", "-ar", str(CLIP_FS), "-sample_fmt", "s16", "-c:a", "flac",
                    "-compression_level", "8", str(out)], check=True)
    x = decode(out, CLIP_FS)
    gaps, clipped = dead_runs(x, CLIP_FS), float(np.mean(np.abs(x.astype(np.int32)) >= 32767))
    print(f"{out}: {len(x) / CLIP_FS:.2f} s, {out.stat().st_size / 1e6:.1f} MB, {clipped:.4%} of samples clipped")
    if abs(len(x) / CLIP_FS - a.seconds) > 0.01 or gaps:
        sys.exit(f"not usable: asked for {a.seconds} s; stretches of dead silence: {gaps or 'none'}")


# ------------------------------------------------------------------------------------------------------ check

def tone_map(x, fs=FS):
    """How far each time and frequency stands above its surroundings, in dB: rows every HOP_S, columns every
    1 / WIN_S Hz from F_LO. Steady tones and wideband noise are taken out."""
    n, hop = int(WIN_S * fs), int(HOP_S * fs)
    lo, hi = int(F_LO * WIN_S), int(F_HI * WIN_S)
    win, view = np.hanning(n).astype(np.float32), np.lib.stride_tricks.sliding_window_view(x, n)[::hop]
    level = np.empty((len(view), hi - lo + 1), np.float32)
    for i in range(0, len(view), 512):
        power = np.abs(np.fft.rfft(view[i:i + 512] * win, axis=1)[:, lo:hi + 1]) ** 2
        level[i:i + 512] = 10 * np.log10(power + 1e-3)
    block = int(60 / HOP_S)                                        # the background: medians of a minute, joined up
    mid = np.arange(0, len(level), block)
    base = np.array([np.median(level[i:i + 2 * block], axis=0) for i in mid])
    at = np.clip((np.arange(len(level)) - block) / block, 0, len(mid) - 1)
    i = np.minimum(at.astype(int), max(len(mid) - 2, 0))
    w = (at - i)[:, None].astype(np.float32)
    level -= base[i] * (1 - w) + base[np.minimum(i + 1, len(mid) - 1)] * w
    level -= np.median(level, axis=1, keepdims=True)
    side = 4
    level[:, side:-side] -= 0.5 * (level[:, 2 * side:] + level[:, :-2 * side])
    level[:, :side] = level[:, -side:] = 0
    return np.clip(level, -3, 12)


def curve(p, here):
    """Seconds from the moment closest approach is heard, and heard / emitted pitch there."""
    off = np.arange(-CURVE_S, CURVE_S + 1e-9, 2 * HOP_S)
    ratio = p["flight"].track.ratio(p["heard_utc"] + off, here, C)
    ok = np.isfinite(ratio)
    return off[ok], ratio[ok]


def brightness(tones, off, ratio, at_s, pitches):
    """Mean brightness along the curve with its closest approach heard at_s into the clip, for the best pitch.
    Times wrap around the clip's end. Returns (brightness, pitch), each as long as at_s."""
    from numba import njit, prange

    global _follow
    if _follow is None:
        @njit(parallel=True, fastmath=True, cache=False)
        def _follow(tones, rows, cols, first, best, arg):
            for k in prange(len(first)):
                total = np.zeros(cols.shape[1], np.float32)
                for i in range(cols.shape[0]):                    # time outside, pitch inside: along the memory
                    line = tones[(first[k] + rows[i]) % tones.shape[0]]
                    for j in range(cols.shape[1]):
                        total[j] += line[cols[i, j]]
                arg[k] = np.argmax(total)
                best[k] = total[arg[k]]
    cols = np.round((pitches[None] * ratio[:, None] - F_LO) * WIN_S).astype(np.int32)
    keep = (cols.min(axis=0) >= 0) & (cols.max(axis=0) < tones.shape[1])
    cols, pitches = np.ascontiguousarray(cols[:, keep]), pitches[keep]
    first = np.round((np.asarray(at_s, float) - WIN_S / 2) / HOP_S).astype(np.int64)
    best, arg = np.zeros(len(first)), np.zeros(len(first), np.int64)
    _follow(tones, np.round(off / HOP_S).astype(np.int64), cols, first, best, arg)
    return best / len(off), pitches[arg]


_follow = None
PITCHES = np.arange(40.0, 500.0, 0.5)


def tail(score):
    """Each entry's chance: the share of entries at least as high."""
    order = np.sort(score)
    return (len(score) - np.searchsorted(order, score, side="left")) / len(score)


def line_up(tones, curves, predicted, search_s, draws=20000, seed=0):
    """One clock error for all passes. Each pass is scored at every time in the clip, so its chance at the predicted
    time is its rank among all other times; the passes' chances are combined, and the best clock error within
    +-search_s is compared with the best when every pass is moved by its own random amount."""
    n = len(tones)
    raw = [brightness(tones, *c, t + np.arange(n) * HOP_S, PITCHES)[0] for c, t in zip(curves, predicted)]
    reach = int(JITTER_S / HOP_S)
    chance = np.array([tail(np.max([np.roll(s, k) for k in range(-reach, reach + 1)], axis=0)) for s in raw])
    weight = -np.log(chance)
    k = np.arange(-int(search_s / HOP_S), int(search_s / HOP_S) + 1)
    total = weight[:, k % n].sum(axis=0)
    # the peak is flat over the jitter's width: take its middle
    top = np.flatnonzero(total >= total.max() - 1e-9)
    run = top[np.abs(top - top[0]) <= 4 * reach]
    best = int(k[int(np.round(run.mean()))])
    rng = np.random.default_rng(seed)
    move = rng.integers(0, n, (draws, len(raw)))
    window = k[::max(1, reach)]
    luck = np.zeros(draws)
    for i in range(0, draws, 500):
        at = (move[i:i + 500, :, None] + window[None, None]) % n
        luck[i:i + 500] = sum(weight[j][at[:, j]] for j in range(len(raw))).max(axis=1)
    p_luck = (1 + int((luck >= total.max()).sum())) / (draws + 1)
    near = np.arange(-reach, reach + 1)
    own = np.array([(best + near[int(np.argmax(s[(best + near) % n]))]) * HOP_S for s in raw])
    return best * HOP_S, p_luck, chance[:, best % n], own


def fit_place(tones, heard, start, lat, lon, ground_m, clock, reach_m=4000.0, step_m=500.0):
    """Where around the site the heard passes' curves are brightest: metres east and north of it."""
    side = np.arange(-reach_m, reach_m + 1, step_m)
    shifts = np.arange(-6.0, 6.01, HOP_S)
    best = (-np.inf, 0.0, 0.0)
    for east in side:
        for north in side:
            here = geo.ecef(*geo.offset(lat, lon, east, north), ground_m + GEOID)
            total = np.zeros(len(shifts))
            for p in heard:
                off, ratio = curve(p, here)
                pitch = p["pitch_hz"] * np.arange(0.97, 1.0301, 0.0025)
                total += brightness(tones, off, ratio, p["heard_utc"] - start + clock + shifts, pitch)[0]
            if total.max() > best[0]:
                best = (float(total.max()), float(east), float(north))
    return best[1:]


def check(audio, lat, lon, start_utc, search_s=120.0, day=None, picture=None):
    """The check's findings as a dict; see the module's text."""
    start = utc(start_utc)
    x = decode(audio, FS)
    seconds = len(x) / FS
    tones = tone_map(x.astype(np.float32))
    day = day or Day(iso(start)[:10])
    ground_m = ground(lat, lon)
    here = geo.ecef(lat, lon, ground_m + GEOID)
    found = [p for p in passes(day.flights(lat, lon), lat, lon, ground_m)
             if -search_s <= p["heard_utc"] - start <= seconds + search_s]
    curves = [curve(p, here) for p in found]
    use = [i for i, p in enumerate(found) if p["slant_m"] <= NEAR_M and len(curves[i][0]) > CURVE_S / HOP_S / 2
           and MARGIN_S / 3 <= p["heard_utc"] - start <= seconds - MARGIN_S / 3]
    out = {"start_given_utc": iso(start), "seconds": round(seconds, 2), "clock_error_s": None, "luck": None,
           "confirmed": False}
    if use:
        clock, luck, chance, own = line_up(tones, [curves[i] for i in use],
                                           [found[i]["heard_utc"] - start for i in use], search_s)
        for i, q, t in zip(use, chance, own):
            pitch = brightness(tones, *curves[i], [found[i]["heard_utc"] - start + t], PITCHES)[1][0]
            found[i].update(chance=round(float(q), 4), heard=bool(q < HEARD_P), own_clock_error_s=float(t),
                            pitch_hz=float(pitch))
        out["luck"] = luck
        heard = [found[i] for i in use if found[i]["heard"]]
        if heard:
            own = np.array([p["own_clock_error_s"] for p in heard])
            clock = float(np.median(own))
            spread = float(np.max(np.abs(own - clock)))
            out.update(clock_error_s=round(clock, 2), clock_spread_s=round(spread, 2),
                       start_true_utc=iso(start - clock),
                       confirmed=len(heard) >= 2 and luck <= LUCK_P and spread <= SPREAD_S)
            if len(heard) >= 2:
                east, north = fit_place(tones, heard, start, lat, lon, ground_m, clock)
                out["best_fit_from_site_m"] = {"east": east, "north": north}
    for p in found:
        p["heard_clip_s"] = round(p["heard_utc"] - start + (out["clock_error_s"] or 0.0), 1)
    out["passes"] = [public(p) for p in found]
    if picture:
        draw_check(picture, tones, found, curves, start, out)
    return out


def draw_check(path, tones, found, curves, start, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(22, 6))
    end = len(tones) * HOP_S / 60
    ax.imshow(tones[:, ::2].T, origin="lower", aspect="auto", cmap="magma", vmin=0, vmax=9,
              extent=[0, end, F_LO, F_HI], interpolation="nearest")
    for p, (off, ratio) in zip(found, curves):
        color, m = ("cyan" if p.get("heard") else "white"), p["heard_clip_s"] / 60
        if "pitch_hz" in p:
            ax.plot(m + off / 60, p["pitch_hz"] * ratio * 1.04, color=color, lw=0.8, ls="--")
        ax.text(m, F_HI - 10, f"{p['type']} {p['slant_m']} m", color=color, rotation=90, va="top", fontsize=8)
    ax.set(xlim=(0, end), ylim=(F_LO, F_HI), xlabel="minutes into the clip", ylabel="Hz",
           title=f"clock error {out['clock_error_s']} s, luck {out['luck']}, confirmed: {out['confirmed']}")
    fig.tight_layout()
    fig.savefig(path, dpi=70)
    plt.close(fig)


def show(out):
    for p in out["passes"]:
        state = "" if "heard" not in p else f"chance {p['chance']:.4f} {'HEARD' if p['heard'] else '-'}"
        print(f"  {p['heard_clip_s']:7.1f} s  {p['type'] or '?':<5} {p['class']:<7} {p['slant_m']:5d} m  {state}")
    print("  clock error {clock_error_s} s, spread {s} s, luck {luck}, best fit {b} m from the site: {v}".format(
        **out, s=out.get("clock_spread_s"), b=out.get("best_fit_from_site_m"),
        v="CONFIRMED" if out["confirmed"] else "not confirmed"), flush=True)


def settle(entries):
    """Give every entry its true start: from its own check when that confirmed it, else from another window of the
    same recorder. An entry with neither has none, and can't be used."""
    clocks = {}
    for e in entries:
        if e["check"]["confirmed"]:
            clocks.setdefault(e["id"], []).append((e["check"]["clock_error_s"], e["check"]["clock_spread_s"]))
    for e in entries:
        own = e["check"]["confirmed"]
        known = [(e["check"]["clock_error_s"], e["check"]["clock_spread_s"])] if own else clocks.get(e["id"], [])
        e["passes"] = e["check"].pop("passes")
        if known:
            errors = [c for c, _ in known]
            mid = float(np.median(errors))
            spread = max(max(s for _, s in known), max(abs(c - mid) for c in errors))
            e.update(true_start_utc=iso(utc(e["start_utc"]) - mid), clock_from="itself" if own else "the recorder",
                     clock_uncertainty_s=round(max(spread, 0.5 if own else 2.0), 2))
    return entries


def cmd_check(a):
    if not a.audio.endswith(".json"):
        lat, lon = map(float, a.site.split(","))
        out = check(a.audio, lat, lon, a.start, a.search, picture=a.picture)
        show(out)
        if a.out:
            write_json(a.out, out)
        return
    entries, days = json.loads(Path(a.audio).read_text()), {}
    for e in sorted(entries, key=lambda e: e["date_utc"]):
        if e["date_utc"] not in days:
            days = {e["date_utc"]: Day(e["date_utc"])}                       # one day in memory at a time
        print(e["file"])
        picture = Path(a.picture) / f"{Path(e['file']).stem}.png" if a.picture else None
        e["check"] = check(e["file"], e["lat"], e["lon"], e["start_utc"], a.search, days[e["date_utc"]], picture)
        show(e["check"])
    settle(entries)
    if a.out:
        write_json(a.out, entries)
    print(f"{sum(e['check']['confirmed'] for e in entries)} of {len(entries)} confirmed; "
          f"{sum('true_start_utc' in e for e in entries)} have a true start")


# ------------------------------------------------------------------------------------------------------ draw

KEY_FIELDS = ("kind", "lat", "lon", "date_utc", "true_start_utc", "clock_uncertainty_s", "passes", "source", "licence",
              "credit")


def split(clips, n_dev, n_sealed, rng):
    """Two lists of clips. All clips of one recorder ("id") go to the same set, and each set gets its share of
    rich and sparse clips."""
    groups = {}
    for c in clips:
        groups.setdefault(c["id"], []).append(c)
    order = list(groups.values())
    rng.shuffle(order)
    order.sort(key=lambda g: sorted(c["kind"] for c in g))           # stable: random inside each make-up
    sets, want = ([], []), (n_dev, n_sealed)
    for g in order:
        i = min((0, 1), key=lambda i: ((len(sets[i]) + len(g)) / max(want[i], 1e-9), i))
        if len(sets[i]) + len(g) > want[i]:
            i = 1 - i
        if len(sets[i]) + len(g) <= want[i]:
            sets[i].extend(g)
    for s in sets:
        rng.shuffle(s)
    return sets


def presplit(clips, rng):
    """The two lists for clips whose set was drawn earlier, in random order. The sets may share no recorder and no
    date."""
    sets = [[c for c in clips if c["set"] == name] for name in ("development", "sealed")]
    if len(sets[0]) + len(sets[1]) != len(clips):
        sys.exit("a clip's set must be development or sealed")
    for k in ("id", "date_utc"):
        both = {c[k] for c in sets[0]} & {c[k] for c in sets[1]}
        if both:
            sys.exit(f"{len(both)} {k} in both sets")
    for s in sets:
        rng.shuffle(s)
    return sets


def cmd_draw(a):
    private = Path(a.private).resolve()
    if private == REPO or REPO in private.parents:
        sys.exit("the answers must stay outside the repository: choose another --private folder")
    clips = json.loads(Path(a.clips).read_text())
    for c in clips:
        missing = [k for k in (*KEY_FIELDS, "id", "file") if k not in c]
        if missing:
            sys.exit(f"{c.get('file')}: no {', '.join(missing)}")
    seed = secrets.token_hex(16)                                     # kept with the sealed key, never printed
    rng = random.Random(seed)
    dev, sealed = presplit(clips, rng) if all("set" in c for c in clips) else split(clips, a.dev, a.sealed, rng)
    if (len(dev), len(sealed)) != (a.dev, a.sealed):
        sys.exit(f"{len(clips)} clips give {len(dev)} development and {len(sealed)} sealed ones, "
                 f"not {a.dev} and {a.sealed}")
    suite = json.loads((SUITE / "clips.json").read_text())
    number = max(int(c["clip"][2:]) for c in suite["clips"]) + 1
    for name, chosen in (("development", dev), ("sealed", sealed)):
        key = []
        for c in chosen:
            cid, number = f"TS{number:02d}", number + 1
            dst = SUITE / "clips" / f"{cid}.flac"
            shutil.copyfile(c["file"], dst)
            x = decode(dst, CLIP_FS)
            suite["clips"].append({
                "clip": cid, "file": f"clips/{cid}.flac", "set": name, "date_utc": c["date_utc"],
                "duration_s": round(len(x) / CLIP_FS), "sample_rate_hz": CLIP_FS, "channels": 1,
                "format": "FLAC 16-bit", "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()})
            key.append({"clip": cid, "set": name, **{k: c[k] for k in KEY_FIELDS}})
        extra = {"seed": seed} if name == "sealed" else {}
        path = private / f"{name}_key.json"
        write_json(path, {"note": "Answers. For the grader only.", **extra, "clips": key})
        blob = subprocess.run(["git", "hash-object", "--no-filters", str(path)], check=True, capture_output=True,
                              text=True).stdout.strip()
        with open(SUITE / "sealed" / "MANIFEST.tsv", "a") as f:
            f.write(f"{blob}\texternal-curator\texternal/{key[0]['clip']}-{key[-1]['clip']}/key\tnever-committed\t"
                    "none\n")
        print(f"{name}: {key[0]['clip']} to {key[-1]['clip']}; key {path}")
    write_json(SUITE / "clips.json", suite)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("windows")
    p.add_argument("sites")
    p.add_argument("--date", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--seconds", type=int, default=CLIP_S)
    p.add_argument("--seed", help="repeat an earlier draw (default: a new one)")
    p.set_defaults(run=cmd_windows)
    p = sub.add_parser("cut")
    p.add_argument("audio")
    p.add_argument("out")
    p.add_argument("--at", type=float, required=True, help="seconds into the recording")
    p.add_argument("--seconds", type=float, default=CLIP_S)
    p.set_defaults(run=cmd_cut)
    p = sub.add_parser("check")
    p.add_argument("audio", help="a clip, or a JSON list of entries from `windows` with \"file\" added")
    p.add_argument("--site", help="LAT,LON of a single clip (write --site=LAT,LON)")
    p.add_argument("--start", help="when the recorder's clock says a single clip starts, UTC")
    p.add_argument("--search", type=float, default=120.0, help="how far the clock may be off, s (default 120)")
    p.add_argument("--out", help="write the findings here, as JSON")
    p.add_argument("--picture", help="write a spectrogram with the predicted curves here (for a list: a folder)")
    p.set_defaults(run=cmd_check)
    p = sub.add_parser("draw")
    p.add_argument("clips", help="JSON list: file, id and " + ", ".join(KEY_FIELDS))
    p.add_argument("--private", required=True, help="folder for the answer keys, outside the repository")
    p.add_argument("--dev", type=int, required=True)
    p.add_argument("--sealed", type=int, required=True)
    p.set_defaults(run=cmd_draw)
    a = ap.parse_args(argv)
    a.run(a)


if __name__ == "__main__":
    main()
