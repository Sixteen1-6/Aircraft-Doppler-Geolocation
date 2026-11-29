"""Step-through trace of one pipeline run: what each step did, with its equations, the code that does it,
the numbers from this run and pictures.

    python trace_report.py --logs LOGPREFIX [--key ANSWER_KEY.json] --out DIR
    (RECORDING=recordings/<name> and WALK_DATA as for the steps; LOGPREFIX is the path the runner wrote
     its logs to, e.g. $WALK_DATA/oyster_bay_auto -> oyster_bay_auto.pick.log, .pairs.log, ...)

Writes DIR/index.html and DIR/fig/*.png. Open index.html in a browser and step through with the buttons
or the arrow keys. Everything is read from the run's saved outputs; nothing is recomputed except the
model curves drawn on the spectrogram, which use the same afg functions the scorer used.
"""
import argparse
import ast
import html
import os
import re
import urllib.request
from pathlib import Path

import matplotlib
import numpy as np

import common
from common import CFG, REC, REPO, WORK, C

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from afg import audio
from afg.geo import geodetic_to_ecef
from afg.physics import doppler_from_track, doppler_linear
from afg.tracks import Flights, Resampled

AFG = REPO / "audio-flyover-geolocation/skills/en/audio-flyover-geolocation/scripts"
US = Path(__file__).resolve().parent
plt.rcParams.update({"figure.dpi": 110, "font.size": 9, "axes.titlesize": 10, "axes.edgecolor": "#888",
                     "savefig.bbox": "tight"})


# ---------------------------------------------------------------- source snippets ("step through the code")

def func_src(path, name):
    """(repo-relative path, first line, text) of a function definition, found with ast."""
    src = Path(path).read_text()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
            lines = src.splitlines()[node.lineno - 1:node.end_lineno]
            return os.path.relpath(path, REPO), node.lineno, "\n".join(lines)
    return os.path.relpath(path, REPO), 0, f"# {name} not found"


def block_src(path, start, end, max_lines=60):
    """Lines from the first line matching `start` up to (not including) the next matching `end`."""
    lines = Path(path).read_text().splitlines()
    i0 = next(i for i, ln in enumerate(lines) if re.search(start, ln))
    i1 = next((i for i in range(i0 + 1, len(lines)) if re.search(end, lines[i])), min(len(lines), i0 + max_lines))
    return os.path.relpath(path, REPO), i0 + 1, "\n".join(lines[i0:min(i1, i0 + max_lines)])


# ---------------------------------------------------------------- run outputs

def logs(prefix):
    out = {}
    for k in ("pick", "pairs", "quiet", "score", "holdout", "traffic"):
        p = Path(f"{prefix}.{k}.log")
        out[k] = p.read_text() if p.exists() else ""
    return out


def num(pattern, text, cast=float, default=None):
    m = re.search(pattern, text)
    return cast(m.group(1).replace(",", "")) if m else default


def load_event(path):
    e = common.read_json(REC / path)
    return e, common.read_trace((REC / path).parent / e["trace_csv"], 3)


# ---------------------------------------------------------------- figures

def spec_crop(ax, spec, t0, t1, f0, f1, vmax=12):
    t, f, W = spec["t"], spec["f"], spec["W"]
    ts, fs = (t >= t0) & (t <= t1), (f >= f0) & (f <= f1)
    A = W[np.ix_(fs, ts)]
    step = max(1, A.shape[1] // 1600)
    if step > 1:                                          # max-pool in time so thin curves stay visible
        n = A.shape[1] // step * step
        A = A[:, :n].reshape(A.shape[0], -1, step).max(axis=2)
    ax.imshow(A, origin="lower", aspect="auto", cmap="magma", vmin=0, vmax=vmax,
              extent=[t[ts][0], t[ts][-1], f[fs][0], f[fs][-1]], interpolation="nearest")
    ax.set_xlim(t0, t1)
    ax.set_ylim(f0, f1)
    ax.set_xlabel("recording time (s)")
    ax.set_ylabel("Hz")


def fig_overview(spec, view, boxes, verdicts, events, hold, out):
    fig, axs = plt.subplots(2, 1, figsize=(13, 6.4), sharex=True)
    dur = float(spec["duration"])
    for ax, (name, sp) in zip(axs, (("plain", spec), ("steady tones removed", view))):
        spec_crop(ax, sp, 0, dur, 40, 420)
        ax.set_title(f"whole recording, {name}")
        for b in boxes:
            v = verdicts.get((round(b["core_t0"]), round(b["core_t1"])), "")
            keep = v.startswith("KEEP")
            ax.add_patch(plt.Rectangle((b["core_t0"], b["fmin"]), b["core_t1"] - b["core_t0"], b["fmax"] - b["fmin"],
                                       fill=False, lw=0.8 if keep else 0.5, ls="-" if keep else ":",
                                       ec="#7cf2a7" if keep else "#aaaaaa"))
        for k, e in enumerate(events, 1):
            ax.annotate(f"E{k}", (e["fit"]["t_cpa_rx"], 405), color="#fb8761", ha="center", fontsize=9, weight="bold")
        for k, h in enumerate(hold, 1):
            ax.annotate(f"H{k}", (h, 392), color="#5ee0ff", ha="center", fontsize=8)
    axs[0].set_xlabel("")
    fig.savefig(out)
    plt.close(fig)


def fig_event(spec, e, tr, title, out, model=None):
    fit = e["fit"]
    t0, t1 = fit["t_cpa_rx"] - 110, fit["t_cpa_rx"] + 110
    fh = fit["f_hi_asym"] if "f_hi_asym" in fit else fit["f0"] * C / (C - fit["v"])
    fl = fit["f_lo_asym"] if "f_lo_asym" in fit else fit["f0"] * C / (C + fit["v"])
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    spec_crop(ax, spec, t0, t1, max(40, fl * 0.8), min(600, fh * 1.15))
    tt = np.linspace(t0, t1, 600)
    ax.plot(tr[:, 0], tr[:, 1], ".", ms=2, color="#7cf2a7", label="traced ridge")
    ax.plot(tt, doppler_linear(tt, fit["f0"], fit["v"], fit["d"], fit["t_cpa_rx"], C), "-", color="white", lw=1,
            label=f"straight pass: f0 {fit['f0']:.1f} Hz, {fit['v']:.0f} m/s, {fit['d']:.0f} m")
    if model is not None:
        ax.plot(model[0], model[1], "--", color="#5ee0ff", lw=1.2, label=model[2])
    ax.set_title(title)
    ax.legend(loc="upper right", fontsize=7)
    fig.savefig(out)
    plt.close(fig)


def fig_pairs_map(P, Q, finals, answer, key, out):
    fig, ax = plt.subplots(figsize=(9, 5.2))
    strip = P.get("strip", np.zeros(len(P["lat"])))
    ax.scatter(P["lon"][strip == 0], P["lat"][strip == 0], s=2, c="#999",
               label=f"crossing pairs ({int((strip == 0).sum())})")
    ax.scatter(P["lon"][strip > 0], P["lat"][strip > 0], s=2, c="#4a90d9",
               label=f"strip pairs ({int((strip > 0).sum())})")
    ax.scatter(Q["lon"], Q["lat"], s=5, facecolors="none", edgecolors="#2a9d5c", lw=0.4,
               label=f"pass the quiet check ({len(Q['lat'])})")
    ax.scatter([r["lon"] for r in finals], [r["lat"] for r in finals], s=30, marker="s", facecolors="none",
               edgecolors="#fb8761", label="the 15 checked by the hold-out")
    if answer:
        ax.scatter([answer["lon"]], [answer["lat"]], s=140, marker="*", c="#fb8761", label="pipeline's answer")
    if key:
        ax.scatter([key["lon"]], [key["lat"]], s=80, marker="x", c="#c0392b", label="truth (grading)")
    ax.set_xlim(-125, -66)
    ax.set_ylim(24, 50)
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.set_title("every candidate flight pair: where its microphone would be")
    ax.legend(loc="lower left", fontsize=7, markerscale=2)
    ax.set_aspect(1.25)
    fig.savefig(out)
    plt.close(fig)


def fig_geometry(R, r, out):
    """The best candidate in local km: both real tracks around their closest approach, and the microphone."""
    from afg.geo import ecef_to_enu
    obs = geodetic_to_ecef(r["lat"], r["lon"], r["elev"] + 2.0)
    fig, ax = plt.subplots(figsize=(5.6, 5.0))
    planes = ((r["fid1"], r["t1_cpa"], "#fb8761", "plane 1 (E1)"), (r["fid2"], r["t2_cpa"], "#5ee0ff", "plane 2 (E2)"))
    for fid, tc, col, lab in planes:
        a, b = R.flight_slice(fid, tc - 180, tc + 180)
        if b - a < 5:
            continue
        en = ecef_to_enu(R.ecef[a:b], r["lat"], r["lon"], r["elev"])
        k = int(np.argmin(np.linalg.norm(R.ecef[a:b] - obs, axis=1)))
        ax.plot(en[:, 0] / 1000, en[:, 1] / 1000, "-", color=col, lw=1.4, label=lab)
        ax.annotate("", xy=(en[min(k + 30, len(en) - 1), 0] / 1000, en[min(k + 30, len(en) - 1), 1] / 1000),
                    xytext=(en[k, 0] / 1000, en[k, 1] / 1000), arrowprops=dict(arrowstyle="->", color=col))
        ax.plot([0, en[k, 0] / 1000], [0, en[k, 1] / 1000], ":", color=col, lw=1)
        ax.plot(en[k, 0] / 1000, en[k, 1] / 1000, "o", color=col, ms=4)
        ax.annotate(f"{np.linalg.norm(R.ecef[a + k] - obs) / 1000:.2f} km slant\nheight {en[k, 2]:.0f} m",
                    (en[k, 0] / 1000, en[k, 1] / 1000), fontsize=7, color=col, xytext=(5, 5),
                    textcoords="offset points")
    ax.plot(0, 0, "*", ms=14, color="white", mec="black", label="microphone")
    span = max(4.0, 1.6 * max(abs(v) for ln in ax.lines for v in np.r_[ln.get_xdata()[-1:], ln.get_ydata()[-1:]]))
    ax.set_xlim(-span, span)
    ax.set_ylim(-span, span)
    ax.set_xlabel("east (km)")
    ax.set_ylabel("north (km)")
    ax.set_aspect("equal")
    ax.grid(alpha=.3)
    ax.legend(fontsize=7, loc="best")
    ax.set_title("best candidate: both planes at closest approach")
    fig.savefig(out)
    plt.close(fig)


def fig_quiet(evs, quiet, out):
    fig, ax = plt.subplots(figsize=(12, 1.9))
    for a, b in common.DETECTIONS:
        ax.axvspan(a, b, ymin=0.55, ymax=0.95, color="#aaaaaa", lw=0)
    for t in common.HOLDOUT_S:
        ax.axvspan(t - common.GUARD - common.HOLD_HALF, t + common.GUARD + common.HOLD_HALF, ymin=0.05, ymax=0.45,
                   color="#5ee0ff", alpha=.5, lw=0)
    for e in evs:
        ax.axvspan(e["t_rec"] - common.GUARD - e["half_span_s"], e["t_rec"] + common.GUARD + e["half_span_s"],
                   color="#fb8761", alpha=.6, lw=0)
    for a, b in quiet:
        ax.axvspan(a, b, ymin=0.45, ymax=0.55, color="#2a9d5c", lw=0)
    ax.set_xlim(0, common.REC_LEN)
    ax.set_yticks([])
    ax.set_xlabel("recording time (s)")
    ax.set_title("orange: the two search fly-overs; grey: every detection; blue: hold-outs; green: the quiet "
                 "stretches checked")
    fig.savefig(out)
    plt.close(fig)


def fig_scores(Cz, finals, key_rank, out):
    ps = Cz["pair_score"][np.isfinite(Cz["pair_score"])]
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    ax.hist(ps, bins=60, color="#888")
    ax.axvline(ps.max(), color="#fb8761", lw=1.2, label=f"best {ps.max():.2f}")
    if key_rank is not None:
        ax.axvline(key_rank, color="#c0392b", lw=1, ls="--", label=f"true pair {key_rank:.2f}")
    ax.set_xlabel("coarse audio score of each pair (mean dB under both curves)")
    ax.set_ylabel("pairs")
    ax.legend(fontsize=7)
    fig.savefig(out)
    plt.close(fig)


def model_curve(R, r, k, ev):
    """The scorer's curve for event k at hypothesis r, on the recording clock (afg CurveModel physics)."""
    fid, tc = (r["fid1"], r["t1_cpa"]) if k == 0 else (r["fid2"], r["t2_cpa"])
    a, b = R.flight_slice(fid, tc - 200, tc + 200)
    obs = geodetic_to_ecef(r["lat"], r["lon"], r["elev"] + 2.0)
    t_rx, ratio, _ = doppler_from_track(R.t[a:b], R.ecef[a:b], R.vel[a:b], obs, 1.0, C)
    return t_rx - r["rec_start_utc"], ev["f0"] * r["scales"][k] * ratio


def fig_holdout_hits(spec, shown, hol_full, figdir):
    """For each hold-out a finalist confirmed: its traced ridge with the confirming plane's real-path curve, with the
    same pitch (+-8 %) and clock (+-5 s) freedom the check allows. Returns [(file name, caption, hit)]."""
    out = []
    if not shown.get("holdout_hits") or not (WORK / "tracks_holdout.npz").exists():
        return out
    F2 = Flights(WORK / "tracks_holdout.npz")
    R2 = Resampled(F2, dt=1.0)
    obs = geodetic_to_ecef(shown["lat"], shown["lon"], shown["elev"] + 2.0)
    for hit in shown["holdout_hits"]:
        j = hit["holdout"]
        if hit.get("fit"):                               # v3: any fly-over the finalist's search held out
            e, tr = load_event(hit["fit"])
        elif 0 <= j < len(hol_full):
            e, tr = hol_full[j]
        else:
            continue
        label = hit.get("name", f"H{j + 1}")
        for fid in np.flatnonzero(F2.hex == hit["icao"]):
            a, b = R2.flight_slice(fid, hit["utc"] - 200, hit["utc"] + 200)
            if b - a < 10:
                continue
            t_rx, ratio, _ = doppler_from_track(R2.t[a:b], R2.ecef[a:b], R2.vel[a:b], obs, 1.0, C)
            tt, ff = tr[:, 0], tr[:, 1]
            best = (np.inf, 1.0, 0.0)
            for dl in np.arange(-5, 5.01, 0.5):
                rr = np.interp(tt + shown["rec_start_utc"] + dl, t_rx, ratio, left=np.nan, right=np.nan)
                okk = np.isfinite(rr)
                if okk.mean() < 0.5:
                    continue
                for sc in 1 + np.linspace(-0.08, 0.08, 33):
                    rob = 1.4826 * np.median(np.abs(ff[okk] - sc * e["fit"]["f0"] * rr[okk]))
                    if rob < best[0]:
                        best = (rob, sc, dl)
            name = f"hold_{label}.png"
            fig_event(spec, e, tr, f"{label}: confirmed by {hit['plane']} ({hit['dist_m'] / 1000:.1f} km)",
                      figdir / name,
                      (t_rx - shown["rec_start_utc"] - best[2], best[1] * e["fit"]["f0"] * ratio,
                       f"{hit['plane']}: real-path curve, miss {best[0]:.2f} Hz"))
            step = (f" The check allowed a pitch step of {hit['pitch_step'] * 100:+.0f} % at closest approach (a "
                    f"power change); this figure shows one pitch.") if hit.get("pitch_step") else ""
            out.append((name, f"Hold-out {label} at the finalist: the confirming plane's real curve (cyan) on the "
                              f"hold-out's traced ridge.{step}", hit))
            break
    return out


def traffic():
    """Step 6's output and the candidate it reports (the answer, or the best candidate when it abstained)."""
    p = WORK / "traffic.json"
    if not p.exists():
        return None, None
    T = common.read_json(p)
    if not T.get("candidates"):
        return T, None
    return T, T["candidates"][T["answers"][0] if T["answers"] else T["best"]]


def overlap_rule(T):
    """Which rule for the audio of the candidate's own two fly-overs wrote this traffic.json:
    "mask"  the current step 6 (it stores n_overlap): the own stretches are masked at every clock shift alike, a
            pass is read there on its clear part only, and the own two planes are not tested;
    "skip"  an older one (n_overlap_skipped): every pass overlapping an own stretch was left out, at shift 0 only;
    "8s"    an older one still: only passes heard within SAME_DT (8 s) of them were left out.
    With no candidate there is nothing to tell, and the answer is "mask"."""
    cs = (T or {}).get("candidates") or []
    return "mask" if not cs or "n_overlap" in cs[0] else "skip" if "n_overlap_skipped" in cs[0] else "8s"


def null_rule(T):
    """Which null of clock shifts wrote this traffic.json:
    "tiles"   the current step 6 (its null has "tiles"): the circle of shifts cut into tiles edge to edge, the own
              clock window one of them, a tile counted only if it is the highest within +-suppress_tiles tiles;
              each candidate's own p conditioned on step 3's quiet check at every tile's centre;
    "blocks"  an older one: blocks of shifts from GUARD_S after the own window round to GUARD_S before it.
    With no null at all the answer is "tiles"."""
    nl = (T or {}).get("null")
    return "tiles" if not nl or "tiles" in nl else "blocks"


OWN_RULE = {   # the rule in words, to follow "their ridges are blanked first, and"
    "mask": "the stretches of audio they fill count as unusable at the true clock and at every shifted one alike, "
            "so a predicted pass laid there is read on its clear part only; passes of the candidate's own two "
            "aircraft are not tested.",
    "skip": "a predicted pass whose stretch of audio overlaps either of them is not counted, whatever the aircraft "
            "(the rule of the older step 6 that wrote this run's traffic.json).",
    "8s": "the passes heard within 8 s of them are left out (the rule of the older step 6 that wrote this run's "
          "traffic.json)."}
OLD_OVERLAP = {
    "skip": ("This run's traffic.json was written by an older step 6, which left out, at the candidate's own clock "
             "only, every pass whose stretch of audio overlaps its own two fly-overs."),
    "8s": ("This run's traffic.json was written by an older step 6, which left out only the passes heard within "
           "8 s of the candidate's own two fly-overs.")}


def overlap_note(tb):
    """The counts of passes near the candidate's own fly-overs, as a clause to follow its predicted passes."""
    if "n_overlap" in tb:
        return (f"; {tb['n_overlap']} of its nearest predicted passes overlap its own two search stretches and are "
                f"tested on their clear part; {tb.get('n_own_plane_skipped', 0)} passes of its own two planes not "
                f"tested (usually its two fly-overs among them)")
    if "n_overlap_skipped" in tb:
        return (f"; {tb['n_overlap_skipped']} left out: they overlap its own two fly-overs (those two usually "
                f"among them)")
    return ""


def self_check(T):
    """Step 6's self-check of the null in words: (the counts with "passed" or "failed", a sentence on what that
    means, the counts in short), or None when traffic.json has none. Works on older traffic.json files (no
    "rate", "expected", "informative" or "leak"; no per-search alarm, whose entries in per_search carry "leak")."""
    sc = (T or {}).get("self_check")
    if not sc or "answers_away_from_best" not in sc:
        return None
    n, lucky, allowed = sc["answers_away_from_best"], sc["with_own_shift_p_le_0.05"], sc.get("allowed")
    leak = sc.get("leak", None if allowed is None else lucky > allowed)
    extra = ([f"about {sc['expected']:.0f} expected by chance"] if "expected" in sc else []) + \
            ([f"up to {allowed} allowed"] if allowed is not None else [])
    counts = f"{lucky} of {n} other answers look lucky at their own clock" + (f" ({', '.join(extra)})" if extra
                                                                              else "")
    fl = sc.get("floor")                                  # the count at the floor (step 6 with the tiled null)
    if fl:
        counts += (f"; {fl['count']} at the floor of their own p (about {fl['expected']:.1f} expected, up to "
                   f"{fl['allowed']} allowed)")
    over = [s for s in sc.get("per_search") or [] if s.get("leak")]     # searches over their own bound
    if over:
        counts += "; over its own bound: " + ", ".join(
            f"search {s['search']}, {s['lucky']} of {s['n']} ({s['allowed']} allowed"
            + (f"; at the floor {s['floor_count']}, {s['floor_allowed']} allowed" if "floor_count" in s else "")
            + ")" for s in over)
    word = "" if leak is None else ": failed" if leak else ": passed"
    if leak:
        tail = bool(fl and fl.get("leak"))
        say = ("The null fails its self-check: wrong answers do better at their own clock than chance allows"
               + (" in the far tail (at the floor of their own p)" if tail and sc.get("leak_pooled") is False
                  else " in at least one search" if over and sc.get("leak_pooled") is False else "")
               + ", so step 6's p-values may be too small, and the run cannot be called located.")
    elif leak is False:
        say = "The null passes its self-check."
    else:
        say = ""
    if sc.get("informative") is False and not leak:
        say += (" There are too few other answers for this check to catch a rate twice as high as chance, so "
                "passing it says little.")
    short = (f"{lucky} of {n} lucky" + (f" ({allowed} allowed)" if allowed is not None else "")
             + (f"; {fl['count']} at the floor ({fl['allowed']} allowed)" if fl else "")
             + (f"; searches over their own bound: {len(over)}" if over else "") + word)
    return counts + word, say.strip(), short


def fig_traffic_passes(spec, x, figdir, max_panels=6):
    """Step 6 at one candidate: every found pass's stretch of the spectrogram with the curve its real ADS-B path
    draws at that spot and clock, at the pitch the check found. Returns the file name, or None."""
    found = sorted((p for p in x.get("passes", []) if p["confirmed"]), key=lambda p: p["p"])[:max_panels]
    if not found or not (WORK / "tracks_traffic.npz").exists():
        return None
    R2 = Resampled(Flights(WORK / "tracks_traffic.npz"), dt=1.0)
    obs = geodetic_to_ecef(x["lat"], x["lon"], x["elev"] + 2.0)
    shift = x.get("shift_s", 0.0)
    cols = len(found) if len(found) <= 4 else int(np.ceil(len(found) / 2))      # one row up to four panels
    rows = int(np.ceil(len(found) / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(3.3 * cols, 2.7 * rows), squeeze=False, layout="constrained")
    dur = float(spec["t"][-1])
    for ax, p in zip(axes.ravel(), sorted(found, key=lambda p: p["heard_s"])):
        a, b = R2.flight_slice(p["fid"], p["te"] - p["half_s"] - 60, p["te"] + p["half_s"] + 60)
        t_rx, ratio, _ = doppler_from_track(R2.t[a:b], R2.ecef[a:b], R2.vel[a:b], obs, 1.0, C)
        t, f, tc = t_rx - x["rec_start_utc"] + shift, p["f0"] * ratio, p["heard_s"] + shift
        m = np.abs(t - tc) <= p["half_s"]
        m &= (t >= 0) & (t <= dur)                           # the part of the pass that is inside the recording
        spec_crop(ax, spec, max(0.0, tc - p["half_s"] - 10), min(dur, tc + p["half_s"] + 10),
                  max(40, f[m].min() * 0.88), min(600, f[m].max() * 1.12))
        ax.plot(t[m], f[m], "--", color="#5ee0ff", lw=1.0)
        ax.set_title(f"{p['plane']}: {p['dist_m'] / 1000:.1f} km, p {p['p']:.0e}", fontsize=8)
        ax.tick_params(labelsize=7)
    for ax in axes.ravel()[len(found):]:
        ax.axis("off")
    fig.savefig(figdir / "traffic_passes.png")
    plt.close(fig)
    return "traffic_passes.png"


def fig_traffic_null(T, figdir):
    """Step 6's one test: the best Z of any candidate in every other tile (or, in older files, block) of shifts,
    and the observed best. With tiles, only the tiles kept by the suppression are drawn (the rest count as 0)."""
    vals = np.asarray(T.get("null", {}).get("values", []), float)
    if vals.size == 0:
        return None
    tiles = null_rule(T) == "tiles"
    if tiles:
        vals = vals[vals > 0]
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    hi = max(vals.max() if vals.size else 0.0, T["Z_best"]) * 1.08 + 0.5
    ax.hist(vals, bins=np.linspace(0, hi, 45), color="#8f8ca3")
    ax.axvline(T["null"]["q_alpha"], color="#2a6fdb", ls="--", lw=1.2,
               label=f"{100 - 1.0 / len(T.get('families', [1])):g} % of the null")
    ax.axvline(T["Z_best"], color="#fb8761", lw=2.2, label=f"this run's best candidate: Z {T['Z_best']:.1f}")
    ax.set_xlabel("best Z of any candidate of its family, with every candidate's traffic moved to another time")
    nl = T["null"]
    ax.set_ylabel(f"tiles of shifts that count ({vals.size} of {nl['blocks']})" if tiles else "blocks of shifts")
    ax.set_title(f"is the best candidate better than luck? family-wise p {T['p_family']:.4f}")
    ax.legend(fontsize=8)
    fig.savefig(figdir / "traffic_null.png")
    plt.close(fig)
    return "traffic_null.png"


# Each entry's parts are joined by ",\qquad "; the slides split them there and show one part per line.
TRAFFIC_EQS = [
    r"S(\tau)=\max_{f_0}\ \frac{1}{HK}\sum_{k=1}^{K}\sum_{h=1}^{H}"
    r"\min\!\big(\max(W(t_k+\tau,\ h\,f_0\,\rho(t_k)),0),\ W_{99}\big),"
    r"\qquad \rho(t)=\frac{1}{1+\dot r(t)/c},"
    r"\qquad H=2\ \text{(the curve and its second harmonic; 1 where the harmonic is above the spectrogram)}",
    r"p_j(\tau)=\frac{1+\#\{\tau':\ |\tau'-\tau|>60\ \mathrm s,\ S_j(\tau')\ge S_j(\tau)\}}"
    r"{1+\#\{\tau':\ |\tau'-\tau|>60\ \mathrm s\}},"
    r"\qquad T(\tau)=\sum_{j:\ p_j(\tau)\le 0.05}\ln\frac1{p_j(\tau)},"
    r"\qquad Z(\tau)=-\ln P\big(T'\ge T(\tau)\mid N(\tau)\ \text{live passes, luck}\big),"
    r"\qquad Z_c=\max_{|\tau|\le 4\ \mathrm s} Z(\tau)",
    r"M_F(k)=\max_{c\in F}\ \max_{\tau\in\text{tile }k} Z_c(\tau),"
    r"\qquad \tilde M_F(k)=M_F(k)\ \text{if}\ M_F(k)=\max_{|k'-k|\le 7} M_F(k')\text{, else }0,"
    r"\qquad p_F=\frac{1+\#\{k\ne k_0:\ \tilde M_F(k)\ \ge\ \tilde M_F(k_0)\}}{K},"
    r"\qquad p_\mathrm{fw}=\min\big(1,\ (\text{families})\times\min_F p_F\big)"]
FAMILY_EQ = {   # the family test as the step 6 that wrote traffic.json had it (null_rule)
    "tiles": TRAFFIC_EQS[2],
    "blocks": r"p_F=\frac{1+\#\{\text{blocks } b:\ \max_{c\in F} Z_c(b)\ \ge\ \max_{c\in F} Z_c(0)\}}"
              r"{1+\#\{\text{blocks}\}},"
              r"\qquad p_\mathrm{fw}=\min\big(1,\ (\text{families})\times\min_F p_F\big)"}


def traffic_eqs(T):
    """TRAFFIC_EQS with the family test of the step 6 that wrote T."""
    return TRAFFIC_EQS[:2] + [FAMILY_EQ[null_rule(T)]]


TRAFFIC_PLAIN = (
    "A candidate is a spot and a recording clock. The flight archive then says which other propeller planes and "
    "helicopters passed within 10 km during the recording, when, and what Doppler curve each would draw at that "
    "spot. Step 6 looks for each of those curves, and its second harmonic, in the spectrogram itself, with the "
    "engine pitch left free. Evidence must come from audio that did not choose the candidate, by the same rule at "
    "its own clock and at every shifted one: the ridges of its own two fly-overs are blanked and their stretches "
    "of audio count as unusable, so a predicted pass laid there is read on its clear part only, and the passes of "
    "its own two aircraft are not tested. The same curve laid at every other time of the recording, more than "
    "60 s from the predicted one, shows how bright it gets by luck, which gives each pass a p-value (j is the "
    "pass, tau the time shift; when no placement that far away is as bright, an exponential tail fitted to the "
    "brightest 1 % of them gives the p-value instead). The passes of a candidate are combined into one number Z, "
    "counting at each shift only the N(tau) passes that can be heard there (live), the best within 4 s of "
    "its own clock. Finally every candidate's whole set of passes is moved together to every other time. The "
    "candidates form two families (the pairs step 4 refined, and the pairs further down its coarse ranking), each "
    "tested on its own. The shifts are cut into tiles 8.8 s wide, edge to edge, the candidates' own clock window "
    "one of them (k0 of K), and a tile counts only if it is the highest within 7 tiles (about 60 s) either side, "
    "the same rule at every tile, so a broad ridge counts once and the own tile is one more tile for a wrong "
    "candidate. A family's p counts the other tiles in which one of its candidates does as well as the family's "
    "best does in its own tile. Both families are paid for: the family-wise p is the number of families times the "
    "smaller p. Each candidate's own p (for the self-check) counts only the tiles at whose centre step 3's quiet "
    "check would also have let its pair through. Located needs a family-wise p of at most 0.01, no other answer "
    "with a candidate above its own family's null, a null that passes its self-check, and at least 200 other "
    "tiles.")
TRAFFIC_PLAIN_BLOCKS = TRAFFIC_PLAIN.split(" The shifts are cut into tiles")[0] + (
    " A family's p counts the blocks of shifts in which one of its candidates does as well as the family's best "
    "does at the candidates' own clocks (the older step 6 that wrote this run's traffic.json). Both families are "
    "paid for: the family-wise p is the number of families times the smaller p. Located needs a family-wise p of "
    "at most 0.01, no other answer with a candidate above its own family's null, a null that passes its "
    "self-check, and at least 200 blocks.")


def traffic_plain(T):
    """TRAFFIC_PLAIN for the null of the step 6 that wrote T."""
    return TRAFFIC_PLAIN if null_rule(T) == "tiles" else TRAFFIC_PLAIN_BLOCKS


# ---------------------------------------------------------------- the report

MATHJAX = "https://cdnjs.cloudflare.com/ajax/libs/mathjax/3.2.2/es5/tex-svg.js"


def local_mathjax(out):
    """Put a copy of MathJax (one self-contained file, cached in $WALK_DATA/vendor) next to the report, so its
    equations render offline. Returns the script's src: the local file, or the web copy if it can't be fetched."""
    cache = common.DATA / "vendor" / "mathjax-3.2.2-tex-svg.js"
    try:
        if not cache.exists():
            cache.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(MATHJAX, headers={"User-Agent": "aircraft-doppler-geolocation reports"})
            cache.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        (Path(out) / "mathjax.js").write_bytes(cache.read_bytes())
        return "mathjax.js"
    except OSError:
        return MATHJAX

def tex(s):
    return html.escape(s, quote=False)


def code_block(ref):
    path, line, text = ref
    return (f'<details><summary><code>{html.escape(path)}:{line}</code></summary>'
            f'<pre><code>{html.escape(text)}</code></pre></details>')


def page(meta, steps):
    nav = "".join(f'<li><button type="button" data-i="{i}"><span class="n">{i}</span>'
                  f'{html.escape(s["title"])}</button></li>' for i, s in enumerate(steps))
    body = []
    for i, s in enumerate(steps):
        nums = "".join(f'<tr><td>{html.escape(k)}</td><td class="v">{html.escape(str(v))}</td></tr>'
                       for k, v in s["numbers"])
        eqs = "".join(f'<div class="eq">\\[{tex(e)}\\]</div>' for e in s["equations"])
        figs = "".join(f'<figure><img src="fig/{f}" alt="{html.escape(c)}" loading="lazy">'
                       f'<figcaption>{html.escape(c)}</figcaption></figure>' for f, c in s["figures"])
        code = "".join(code_block(c) for c in s["code"])
        body.append(f'''<section class="step" id="s{i}" data-i="{i}"{' hidden' if i else ''}>
<h2><span class="n">{i}</span>{html.escape(s["title"])}</h2>
<p class="plain">{s["plain"]}</p>
{('<h3>Equations</h3>' + eqs) if eqs else ''}
{('<h3>This run</h3><div class="tw"><table>' + nums + '</table></div>') if nums else ''}
{figs}
{('<h3>The code that does it</h3>' + code) if code else ''}
</section>''')
    return TEMPLATE.replace("{{TITLE}}", html.escape(meta["title"])).replace("{{QUERY}}", meta["query"]) \
        .replace("{{VERDICT}}", meta["verdict"]).replace("{{NAV}}", nav).replace("{{BODY}}", "\n".join(body))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True)
    ap.add_argument("--key")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    (out / "fig").mkdir(parents=True, exist_ok=True)
    L = logs(a.logs)
    key = common.read_json(a.key) if a.key else None
    spec = audio.load_spec(REPO / CFG["spec"])
    view = audio.steady_view(spec, 20.0)
    evs, _, _ = common.events()
    ev_full = [load_event(p) for p in CFG["events"]]
    hol_full = [load_event(h["fit"]) for h in CFG.get("holdouts", []) if h.get("fit")]
    boxes = common.read_json(REPO / "work" / f"{CFG['name']}.boxes.json")
    verdicts = {}
    for ln in L["pick"].splitlines():
        m = re.match(r"\s+c\d+ box (\d+)-(\d+) s.*-> (.*)$", ln)
        if m:
            verdicts[(int(m.group(1)), int(m.group(2)))] = m.group(3)
    P = dict(np.load(WORK / "pairs.npz"))
    Q = dict(np.load(WORK / "pairs_quiet.npz"))
    Cz = np.load(WORK / "coarse.npz")
    H = common.read_json(WORK / "holdout.json")
    finals = H["candidates"]
    fin_idx = H.get("finalists", [])
    answer = finals[fin_idx[0]] if fin_idx else None
    best = finals[0]
    R = Resampled(Flights(WORK / "tracks_pairs.npz"), dt=1.0)
    steps = []
    A = lambda name: AFG / "afg" / name

    # 0 audio and spectrogram
    fig_overview(spec, view, boxes, verdicts, [e for e, _ in ev_full], common.HOLDOUT_S, out / "fig/overview.png")
    steps.append({"title": "Audio to spectrogram",
        "plain": "The audio is cut into 1 s slices every 0.2 s. Each slice's strength at every pitch from 18 to 600 Hz "
                 "is measured with a Fourier transform. Each pitch row then has its usual level subtracted, so the "
                 "picture shows how many dB a pitch stands above normal. A second view also removes tones that hold "
                 "one pitch for more than ~10 s (engines, pumps); a plane's sweep crosses each pitch in about a second "
                 "and survives.",
        "equations": [r"X_m[k]=\sum_{n=0}^{N-1}x[mH+n]\,w[n]\,e^{-2\pi i kn/N_\mathrm{FFT}},"
                      r"\quad w[n]=\tfrac12-\tfrac12\cos\tfrac{2\pi n}{N}",
                      r"W_m[k]=10\log_{10}P_m[k]-\operatorname{median}_{120\,\mathrm s}\big(10\log_{10}P[k]\big)"
                      r"-\operatorname{median}_k(\cdot)",
                      r"S_m[k]=W_m[k]-\max\!\big(0,\operatorname{median}_{|j-m|\le 50}W_j[k]\big)"],
        "numbers": [("recording length", f"{spec['duration']:.0f} s"), ("slices (columns)", f"{spec['t'].size:,}"),
                    ("pitch rows", f"{spec['f'].size:,} ({spec['f'][1] - spec['f'][0]:.3f} Hz apart)"),
                    ("UTC date given", CFG["date"])],
        "figures": [("overview.png", "The whole recording, plain (top) and with steady tones removed (bottom). Green "
                                     "boxes: detections kept as fly-overs; dotted grey: detections dropped. E1/E2: the "
                                     "two search fly-overs; H: hold-outs.")],
        "code": [func_src(A("audio.py"), "stft_power"), func_src(A("audio.py"), "whiten"),
                 func_src(A("audio.py"), "remove_steady")]})

    # 1 detection and picking
    kept = [v for v in verdicts.values() if v.startswith("KEEP")]
    steps.append({"title": "Find the fly-overs",
        "plain": "The detector looks for falling tones in 60 s windows. The picker then traces and fits each of the "
                 "strongest falling detections and keeps it if the fit looks like a plane: a small miss (at most 1 % "
                 "of the pitch), a plane-like speed (30–160 m/s) and distance (150 m–15 km). The strongest kept "
                 "fly-over and the strongest other one within 20 min become the search events; the rest are hold-outs.",
        "equations": [r"\text{keep if}\ \ \mathrm{rms}\le 0.01\,f_0,\quad 30\le v\le 160\ \mathrm{m/s},"
                      r"\quad 150\le d\le 15\,000\ \mathrm m"],
        "numbers": [("detections", len(boxes)), ("tried (strongest falling)", len(verdicts)), ("kept", len(kept)),
                    ("search fly-overs (s)", ", ".join(f"{e['fit']['t_cpa_rx']:.1f}" for e, _ in ev_full)),
                    ("hold-outs (s)", ", ".join(f"{t:.1f}" for t in common.HOLDOUT_S) or "none")],
        "figures": [],
        "code": [block_src(US / "pick_events.py", r"    def measure\(b\):", r"if len\(kept\) < 2", 90),
                 block_src(US / "pick_events.py", r"# v2: the strongest fly-over", r"for k, e in enumerate\(search")]})

    # 2 fitting each fly-over
    figs = []
    for k, (e, tr) in enumerate(ev_full, 1):
        fig_event(spec, e, tr, f"E{k}: traced ridge and straight-pass fit", out / f"fig/E{k}.png")
        figs.append((f"E{k}.png", f"Search fly-over E{k}."))
    for k, (e, tr) in enumerate(hol_full, 1):
        fig_event(spec, e, tr, f"H{k} (hold-out)", out / f"fig/H{k}.png")
        figs.append((f"H{k}.png", f"Hold-out H{k}."))
    nums = []
    for k, (e, _) in enumerate(ev_full, 1):
        f = e["fit"]
        nums += [(f"E{k}: heard closest / f0", f"{f['t_cpa_rx']:.1f} s / {f['f0']:.2f} Hz"),
                 (f"E{k}: speed / distance / k=v²/d",
                  f"{f['v']:.1f} m/s / {f['d']:.0f} m / {f['v'] ** 2 / f['d']:.2f}"),
                 (f"E{k}: miss (rms)", f"{f['rms_hz']:.2f} Hz"),
                 (f"E{k}: search windows", f"v {e['constraints']['v_min']:.0f}-{e['constraints']['v_max']:.0f}, "
                                          f"k {e['constraints']['k_min']:.2f}-{e['constraints']['k_max']:.2f}")]
    steps.append({"title": "Measure each fly-over",
        "plain": "The bright ridge of each fly-over is traced (best falling path through the picture), then fitted "
                 "with a straight, steady pass. The flat ends give the speed, the steep middle gives speed² ÷ "
                 "distance, and the middle is when the plane was heard closest. The fits only set generous search "
                 "windows; the final scoring uses the planes' real paths.",
        "equations": [r"f_\mathrm{heard}=\frac{f_0}{1+\dot R/c},\qquad R=\sqrt{d^2+v^2\tau^2},"
                      r"\quad \dot R=\frac{v^2\tau}{R},\quad t_r=\tau+\frac{R}{c}",
                      r"v=c\,\frac{f_\mathrm{hi}-f_\mathrm{lo}}{f_\mathrm{hi}+f_\mathrm{lo}},"
                      r"\qquad \left.\frac{df}{dt}\right|_\mathrm{CPA}=-\frac{f_0}{c}\,\frac{v^2}{d}",
                      r"v\pm[\max(3\sigma_v,0.2v)+0.04v],\qquad k\pm[\max(3\sigma_k,0.08k)+0.04k]"],
        "numbers": nums, "figures": figs,
        "code": [func_src(A("audio.py"), "track_ridge"), func_src(A("physics.py"), "doppler_linear"),
                 func_src(A("physics.py"), "search_constraints")]})

    # 3 flight data
    steps.append({"title": "All flights that day",
        "plain": "Every aircraft adsb.lol recorded over the continental US that day is loaded; jets are set aside. "
                 "Each propeller plane's path is resampled every 4 s for the search.",
        "equations": [],
        "numbers": [("propeller/unknown flight pieces", num(r"(\d+) propeller/unknown flight pieces", L["pairs"], int)),
                    ("samples at 4 s", f"{num(r'pieces over the US, ([0-9]+) samples', L['pairs'], int, 0):,}"),
                    ("samples fast enough for E1", num(r"fast enough: (\d+) samples", L["pairs"], int)),
                    ("samples fast enough for E2", num(r"for E1, (\d+) \(", L["pairs"], int))],
        "figures": [], "code": [func_src(US / "common.py", "resample")]})

    # 4 pairing
    fig_pairs_map(P, Q, finals, answer, key, out / "fig/pairs.png")
    fig_geometry(R, best, out / "fig/geometry.png")
    steps.append({"title": "Pair flights and place the microphone",
        "plain": "At closest approach a plane is abeam of the microphone, so the microphone lies on the line through "
                 "the plane at right angles to its heading. For every plane that could be E1 and every plane heard the "
                 "measured gap later that could be E2, the two lines cross at the one possible spot. Nearly parallel "
                 "tracks never cross; their spot is a strip along the shared line, bounded by both curves' steepness.",
        "equations": [r"s=\frac{\mathbf g\cdot\mathbf u_B}{\mathbf n_A\cdot\mathbf u_B},"
                      r"\quad \mathbf o=s\,\mathbf n_A,\quad d=\sqrt{r^2+h^2}",
                      r"k_A=\frac{v_A^2}{d_A}\in[k_\min,k_\max]_\mathrm{E1},"
                      r"\quad k_B=\frac{v_B^2}{d_B}\in[k_\min,k_\max]_\mathrm{E2}",
                      r"\Big|\big(t_B+\tfrac{d_B}{c}\big)-\big(t_A+\tfrac{d_A}{c}\big)-\Delta\Big|\lt 12\ \mathrm s"],
        "numbers": [("measured gap Δ", f"{evs[1]['t_rec'] - evs[0]['t_rec']:.1f} s"),
                    ("sample pairs checked", f"{num(r'([0-9]+) nearby sample pairs', L['pairs'], int, 0):,}"),
                    ("flight pairs that fit", f"{len(P['lat']):,}"),
                    ("of which strips (near-parallel)", f"{int((P.get('strip', np.zeros(1)) > 0).sum()):,}")],
        "figures": [("pairs.png", "Where each candidate pair puts the microphone."),
                    ("geometry.png", "The best-scoring candidate in local kilometres: both planes' real tracks "
                                     "and the lines to the microphone at closest approach.")],
        "code": [block_src(US / "step2_pairs.py", r"# \(1\) tracks that cross", r"if not ok.any\(\)", 70)]})

    # 4b (v3.1) the given clock, when the config has one
    clk = CFG.get("clock")
    if clk:
        kept = re.search(r"(\d+) of (\d+) consistent hypotheses start within ([\d.]+) s of the given clock",
                         L["holdout"])
        steps.append({"title": "Given start time",
            "plain": "This run was told when the recording started (the given start T0, within a tolerance τ). "
                     "Step 2 then pairs only planes heard at the fly-overs' own UTC moments, and keeps a pair only if "
                     "the clock it implies is the given one. Step 5 keeps only finalists whose refined start is within "
                     "τ + 4 s of T0. The start time itself is not shown in the reports.",
            "equations": [r"\Big|\,t_\mathrm{plane}+\frac{d}{c}-t_{E_k}-T_0\Big|"
                          r"\le\tau+t_{\mathrm{tol},k}+4\ \mathrm s",
                          r"\big|\,T_{0,\mathrm{finalist}}-T_0\big|\le\tau+4\ \mathrm s"],
            "numbers": [("start time", f"given, ± {clk['tol_s']:g} s"),
                        ("step 2: flight pairs kept", f"{len(P['lat']):,}"),
                        ("step 5: consistent hypotheses within the window",
                         f"{kept.group(1)} of {kept.group(2)}" if kept else "-"),
                        ("step 5: finalists checked", f"{len(finals)}")],
            "figures": [],
            "code": [block_src(US / "step2_pairs.py", r"if CLOCK:  ", r"idx = np.flatnonzero\(m\)", 12),
                     block_src(US / "step5_holdout.py", r"if CLOCK:  ", r"seen, n0 = set\(\), len\(hyps\)", 12)]})

    # 5 quiet check
    quiet = common.quiet_intervals(evs)
    fig_quiet(evs, quiet, out / "fig/quiet.png")
    steps.append({"title": "Quiet check",
        "plain": "The recording hears no plane between the two search fly-overs, except where something was detected. "
                 "So at the right spot no propeller plane passed within 3 km (a helicopter within 2.5 km) during those "
                 "quiet stretches. Each pair fixes the recording clock, so the check uses that pair's own clock.",
        "equations": [r"T_0=t_A+\frac{d_A}{c}-t_\mathrm{rec,E1},\qquad t_\mathrm{rec}=t+\frac{r}{c}-T_0",
                      r"\text{reject if } t_\mathrm{rec}\in\text{quiet and } r\le 3\ \mathrm{km}"],
        "numbers": [("quiet stretches (s)", ", ".join(f"{a:.0f}–{b:.0f}" for a, b in quiet) or "none"),
                    ("pairs passing", f"{len(Q['lat']):,} of {len(P['lat']):,}")],
        "figures": [("quiet.png", "Which parts of the recording count as quiet.")],
        "code": [func_src(US / "common.py", "quiet_intervals"),
                 block_src(US / "step3_quiet.py", r"# the tree is asked for a block of pairs",
                           r"keep = viol == 0")]})

    # 6 scoring
    m = re.search(r"best coarse score ([\d.]+)", L["score"]) if key else None
    tp = float(m.group(1)) if m else None
    fig_scores(Cz, finals, tp, out / "fig/scores.png")
    figs = [("scores.png", "Coarse audio score of every pair.")]
    runner = next((r for r in finals[1:] if (r["hex1"], r["hex2"]) != (best["hex1"], best["hex2"])), None)
    for k, (e, tr) in enumerate(ev_full):
        m1 = model_curve(R, best, k, evs[k])
        fig_event(spec, e, tr, f"E{k + 1} under the audio's #1 candidate", out / f"fig/score_E{k + 1}.png",
                  (m1[0], m1[1], f"#1 {best['flight1' if k == 0 else 'flight2']}: real-path curve"))
        figs.append((f"score_E{k + 1}.png", f"E{k + 1}: the curve the #1 candidate's real flight path makes "
                                            f"(cyan), over the traced ridge and the straight-pass fit."))
    steps.append({"title": "Score against the audio",
        "plain": "For each candidate spot the scorer computes, from each plane's real ADS-B path, the exact pitch the "
                 "microphone would have heard every second (sound travel time, turns and climbs included), and adds up "
                 "how bright the spectrogram is along both curves. Each pitch may shift ±8 %; both events share one "
                 "clock shift of a few seconds.",
        "equations": [r"\dot R_i=\frac{(\mathbf p_i-\mathbf o)\cdot\mathbf u_i}{\lVert\mathbf p_i-\mathbf o\rVert},"
                      r"\quad t_{r,i}=\tau_i+\frac{R_i}{c},\quad \mathrm{ratio}_i=\frac{1}{1+\dot R_i/c}",
                      r"E(\sigma,\delta)=\frac{1}{2N}\sum_i\sum_{h=1}^{2}"
                      r"\operatorname{clip}\big(W(t_i,\,h\sigma f_0\,\mathrm{ratio}(t_i+T_0+\delta)),0,30\big)",
                      r"\mathrm{score}=\max_\delta\big[\max_\sigma E_1+\max_\sigma E_2\big]"],
        "numbers": [("spots scored", f"{num(r'([0-9]+) spots', L['score'], int, 0):,}"),
                    ("#1", f"{best['flight1']} + {best['flight2']}: {best['total']:.2f}"),
                    ("#1 recording start", str(np.datetime64(int(round(best['rec_start_utc'])), 's')) + " UTC"),
                    ("runner-up",
                     f"{runner['flight1']} + {runner['flight2']}: {runner['total']:.2f}" if runner else "-"),
                    ("audio lead", f"{H['margin'] * 100:.1f} %")],
        "figures": figs,
        "code": [func_src(A("physics.py"), "doppler_from_track"), func_src(A("scoring.py"), "_event_scores"),
                 func_src(A("scoring.py"), "score_point")]})

    # 7 trace check
    rows = []
    for r in finals[:5]:
        for k, ev in enumerate(r["trace_check"]["events"]):
            rows.append((f"{r['flight1'].split('/')[2]}+{r['flight2'].split('/')[2]} E{k + 1}",
                         f"miss {ev['rms_hz']:.2f} Hz, allowed {max(4 * ev['ref_hz'], ev['ref_hz'] + 1):.2f} Hz: "
                         f"{'pass' if ev['ok'] else 'FAIL'}"))
    steps.append({"title": "Trace check",
        "plain": "A wrong curve can collect brightness by crossing clutter. So a candidate's real-path curve must also "
                 "follow the traced ridge points closely.",
        "equations": [r"\mathrm{robust\ rms}\big(f_\mathrm{model}(t_i)-f_i\big)"
                      r"\le\max\big(4\,r_\mathrm{fit},\ r_\mathrm{fit}+1\ \mathrm{Hz}\big)"],
        "numbers": rows, "figures": [], "code": [func_src(A("scoring.py"), "trace_check")]})

    # 8 hold-out and verdict
    luck = H.get("luck", {})
    q = luck.get("per_holdout", [])
    rows = [("verdict", H["verdict"])]
    if luck.get("per_flyover"):                          # v3: every fly-over some search held out
        tt = {f["name"]: f["t"] for f in H.get("flyovers", [])}
        rows += [(f"{n} at {tt.get(n, 0):.1f} s", f"luck rate {qq:.4f} ({luck['tries_per_flyover'][n]} tries), a "
                  f"confirmation is worth ln(1/q) = {np.log(1 / qq):.1f}") for n, qq in luck["per_flyover"].items()]
    else:
        rows += [(f"H{j + 1} at {t:.1f} s",
                  f"luck rate {q[j]:.4f}, a confirmation is worth ln(1/q) = {np.log(1 / q[j]):.1f}")
                 for j, t in enumerate(common.HOLDOUT_S) if j < len(q)]
    rows += [(f"#{i + 1} {r['flight1'].split('/')[2]} + {r['flight2'].split('/')[2]}",
              f"{r.get('holdout_confirmed', 0)} confirmed, evidence {r.get('holdout_evidence', 0):.1f}")
             for i, r in enumerate(finals)]
    shown = finals[fin_idx[0]] if fin_idx else max(finals, key=lambda r: r.get("holdout_evidence", 0))
    figs = [(f, c) for f, c, _ in fig_holdout_hits(spec, shown, hol_full, out / "fig")]
    steps.append({"title": "Hold-out check and verdict",
        "plain": "Fly-overs the search never used test each finalist. On that finalist's own clock, a real plane must "
                 "pass within 10 km at the hold-out's moment, and its real curve at that spot must run along the "
                 "hold-out's traced ridge. To know how often luck does that, every hold-out is checked again at 20 "
                 "wrong times at every finalist. A confirmation then counts by how rare it is: a flat trace that any "
                 "distant plane can match counts little, a real sweep counts a lot.",
        "equations": [r"\Big|\,t+\frac{r}{c}-T_0-t_\mathrm{hold}\Big|\le 15\ \mathrm s,\quad r\le 10\ \mathrm{km},"
                      r"\quad \mathrm{robust\ rms}\le\max(4r_\mathrm{fit},r_\mathrm{fit}+1)",
                      r"q_j=\frac{\text{confirmations at wrong times}+1}{\text{tries}+1},"
                      r"\qquad \mathrm{evidence}_i=\sum_{j\ \mathrm{confirmed}}\ln\frac{1}{q_j}",
                      r"\mathbb E[\text{others reaching it}]=(N-1)\sum_{S:\ \sum_{j\in S}\ln(1/q_j)\ \ge\ E^*}"
                      r"\ \prod_{j\in S}q_j\prod_{j\notin S}(1-q_j)\ \lt\ 0.5"],
        "numbers": rows, "figures": figs,
        "code": [func_src(US / "step5_holdout.py", "curve_fits"),
                 block_src(US / "step5_holdout.py", r"# luck per hold-out", r"# v3: finalists of different", 40)]})

    # 9 the traffic check (v4): the verdict
    T, tb = traffic()
    if T is not None:
        rows = [("verdict", T["verdict"])]
        figs = []
        if tb is not None:
            nl = T["null"]
            rows += [("candidates checked", f"{len(T['candidates'])} ({T['n_answers']} distinct answers)"),
                     ("best candidate", f"{tb['flight1']} + {tb['flight2']} (search "
                                        f"{'+'.join(tb['search_events'])}, audio rank {tb['audio_rank']})"),
                     ("its predicted passes", f"{sum(q['confirmed'] for q in tb['passes'])} of {tb['n_tests']} found, "
                                              f"Z {tb['Z']:.1f} (without the best pass: Z2 {tb['Z2']:.1f})"
                      + overlap_note(tb)),
                     ("null: best Z of any candidate of its family at other shifts",
                      (f"{nl['blocks']} other tiles, {nl['kept']} of them the highest within "
                       f"+-{nl['suppress_tiles']} tiles: " if null_rule(T) == "tiles" else
                       f"{nl['blocks']} blocks: median {nl['median']:.1f}, ")
                      + f"{100 - 1.0 / len(T.get('families', [1])):g} % level {nl['q_alpha']:.1f}, "
                      f"max {nl['max']:.1f}"),
                     ("family-wise p", f"{T['p_family']:.4f} over {len(T.get('families', [1]))} families "
                                       f"(without each candidate's best pass: "
                                       f"{T['p_family_without_best_pass']:.4f})")]
            sc = self_check(T)
            if sc:
                rows.append(("self-check of the null", sc[0]))
            if overlap_rule(T) != "mask":
                rows.append(("passes near the own fly-overs", OLD_OVERLAP[overlap_rule(T)]))
            rows += [(f"{q['plane']} at {q['heard_s']:.0f} s",
                      f"{q['dist_m'] / 1000:.1f} km, pitch {q['f0']:.0f} Hz, p {q['p']:.1e}"
                      f"{' (found)' if q['confirmed'] else ''}") for q in tb["passes"]]
            if tb.get("refit"):
                rf = tb["refit"]
                rows.append(("final fit", f"{rf['curves']} curves together: spot moved {rf['moved_m']:.0f} m, clock "
                                          f"{rf['rec_start_utc'] - tb['rec_start_utc']:+.2f} s"))
            figs = [(f, c) for f, c in (
                (fig_traffic_passes(view, tb, out / "fig"),
                 "Each found pass: the spectrogram around the predicted moment, with the curve the plane's real "
                 "path draws at the candidate's spot and clock (cyan)."),
                (fig_traffic_null(T, out / "fig"),
                 ("The one test of the run: the best Z of any candidate of the best candidate's family in every "
                  "other tile of shifts that is the highest within about 60 s (grey; the other tiles count as 0), "
                  "and that family's best in the candidates' own tile (orange)." if null_rule(T) == "tiles" else
                  "The one test of the run: the best Z of any candidate of the best candidate's family in every "
                  "other block of shifts (grey), and that family's best at the candidates' own clocks (orange)."))
                ) if f]
        steps.append({"title": "Traffic check and verdict (step 6)", "plain": traffic_plain(T),
                      "equations": traffic_eqs(T), "numbers": rows, "figures": figs,
                      "code": [func_src(US / "step6_traffic.py", "profile"),
                               func_src(US / "step6_traffic.py", "tail_p"),
                               func_src(US / "step6_traffic.py", "tpm_z"),
                               block_src(US / "step6_traffic.py", r"# ---- one scale for every candidate",
                                         r"def echo", 80)]
                      + ([func_src(US / "step6_traffic.py", "suppress"), func_src(US / "step6_traffic.py", "tile_p"),
                          func_src(US / "step6_traffic.py", "tile_veto")] if null_rule(T) == "tiles" else [])})

    if key:
        g = lambda r: common.dist_m(key["lat"], key["lon"], r["lat"], r["lon"]) / 1000
        rows = [(f"#{i + 1} {r['flight1'].split('/')[2]} + {r['flight2'].split('/')[2]}",
                 f"{g(r):.2f} km from the truth") for i, r in enumerate(finals)]
        m = re.search(r"true pair .*?: (step 2 .*?)\n", L["score"])
        steps.append({"title": "Grading (answer key)",
            "plain": "Only after the verdict: how far each finalist is from the true spot, and where the true pair was "
                     "lost if it was.",
            "equations": [], "numbers": ([("true pair", m.group(1))] if m else []) + rows, "figures": [], "code": []})

    meta = {"title": f"Trace: {CFG['name']}",
            "query": html.escape(f"{CFG['name']} · UTC date {CFG['date']} · {CFG['rec_len']:.0f} s of audio"),
            "verdict": html.escape((T["verdict"] if T is not None else H["verdict"])
                                   + (f" · answer {answer['lat']:.5f}, {answer['lon']:.5f}"
                                      if answer and T is None else ""))}
    (out / "index.html").write_text(page(meta, steps).replace("{{MATHJAX}}", local_mathjax(out)))
    print(out / "index.html")


TEMPLATE = r"""<title>{{TITLE}}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap">
<style>
/* Layout: step list on the left, one step at a time on the right; prev/next and arrow keys move. */
:root { --bg: #f7f7fa; --fg: #1c1b24; --muted: #5d5a6e; --rule: #dedce8; --panel: #ffffff; --accent: #b4401f;
  --code: #f0eff5; --font-ui: "IBM Plex Sans", "Helvetica Neue", Arial, sans-serif;
  --font-mono: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg: #121118; --fg: #e9e7f0; --muted: #a29fb3;
  --rule: #2c2a38; --panel: #1a1922; --accent: #fb8761; --code: #201f2b; color-scheme: dark; } }
:root[data-theme="dark"] { --bg: #121118; --fg: #e9e7f0; --muted: #a29fb3; --rule: #2c2a38; --panel: #1a1922;
  --accent: #fb8761; --code: #201f2b; color-scheme: dark; }
body { background: var(--bg); color: var(--fg); font-family: var(--font-ui); font-size: 15px; line-height: 1.55; }
.wrap { max-width: 1250px; margin: 0 auto; padding-left: max(16px, env(safe-area-inset-left, 0px));
  padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 20px 40px; }
header h1 { margin: 0; font-size: 1.4rem; font-weight: 600; }
header p { margin: 4px 0 0; color: var(--muted); }
.verdict { margin-top: 6px; font-family: var(--font-mono); font-size: 13px; color: var(--accent); }
.grid { display: grid; grid-template-columns: 15rem minmax(0, 1fr); gap: 20px; margin-top: 18px; }
@media (max-width: 820px) { .grid { grid-template-columns: minmax(0, 1fr); } }
nav ol { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; position: sticky;
  top: env(safe-area-inset-top, 0px); }
nav button { width: 100%; text-align: left; font: inherit; color: var(--fg); background: transparent;
  border: 1px solid transparent;
  border-radius: 6px; padding: 6px 8px; cursor: pointer; }
nav button:hover { border-color: var(--rule); }
nav button[aria-current="step"] { background: var(--panel); border-color: var(--accent); }
.n { display: inline-block; min-width: 1.6em; color: var(--accent); font-variant-numeric: tabular-nums; }
main { min-width: 0; }
.step { background: var(--panel); border: 1px solid var(--rule); border-radius: 8px; padding: 16px 18px; }
.step h2 { margin: 0 0 6px; font-size: 1.2rem; font-weight: 600; }
.step h3 { margin: 18px 0 6px; font-size: .78rem; letter-spacing: .08em; text-transform: uppercase;
  color: var(--muted); }
.plain { max-width: 75ch; margin: 0; }
.eq { overflow-x: auto; }
.tw { overflow-x: auto; }
table { border-collapse: collapse; font-size: 13.5px; }
td { padding: 4px 14px 4px 0; border-bottom: 1px solid var(--rule); vertical-align: top; }
td.v { font-family: var(--font-mono); font-size: 12.5px; }
figure { margin: 14px 0; }
figure img { max-width: 100%; border: 1px solid var(--rule); border-radius: 4px; background: #fff; }
figcaption { color: var(--muted); font-size: 13px; margin-top: 4px; max-width: 80ch; }
details { margin: 6px 0; } summary { cursor: pointer; }
summary code, pre { font-family: var(--font-mono); font-size: 12px; }
pre { background: var(--code); border-radius: 6px; padding: 10px 12px; overflow-x: auto; max-height: 30rem; }
.pager { display: flex; justify-content: space-between; gap: 8px; margin-top: 12px; }
.pager button { font: inherit; color: var(--fg); background: var(--panel); border: 1px solid var(--rule);
  border-radius: 6px;
  padding: 6px 14px; cursor: pointer; }
.pager button:disabled { opacity: .4; cursor: default; }
button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
</style>
<div class="wrap">
<header><h1>{{TITLE}}</h1><p>{{QUERY}}</p><p class="verdict">{{VERDICT}}</p></header>
<div class="grid">
<nav aria-label="Steps"><ol>{{NAV}}</ol></nav>
<main>{{BODY}}
<div class="pager"><button type="button" id="prev">← Previous step</button>
<button type="button" id="next">Next step →</button></div>
</main></div></div>
<script>
window.MathJax = { tex: { inlineMath: [["\\(", "\\)"]] }, svg: { fontCache: "global" } };
(() => {
  const steps = [...document.querySelectorAll(".step")], navs = [...document.querySelectorAll("nav button")];
  let cur = 0;
  function show(i) {
    cur = Math.max(0, Math.min(steps.length - 1, i));
    steps.forEach((s, k) => { s.hidden = k !== cur; });
    navs.forEach((b, k) => {
      if (k === cur) b.setAttribute("aria-current", "step");
      else b.removeAttribute("aria-current");
    });
    document.getElementById("prev").disabled = cur === 0;
    document.getElementById("next").disabled = cur === steps.length - 1;
  }
  navs.forEach((b) => b.addEventListener("click", () => show(+b.dataset.i)));
  document.getElementById("prev").addEventListener("click", () => show(cur - 1));
  document.getElementById("next").addEventListener("click", () => show(cur + 1));
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") show(cur + 1);
    if (e.key === "ArrowLeft") show(cur - 1);
  });
  show(0);
})();
</script>
<script src="{{MATHJAX}}"></script>
"""

if __name__ == "__main__":
    main()
