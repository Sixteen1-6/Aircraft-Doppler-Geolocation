"""v3.2 mode K, the picker in K only (PLAN_v3.2 PR-5 "Picker, in K only", PR-5d): K's own measurement of the
picker's boxes. Mode A keeps v3.1's picker by rule; nothing here changes a file the picker or mode A writes.

The mode-A picker (pick_events.py) traces each of its MAX_TRY strongest falling boxes on afg's steady-tone view and
merges two boxes only when they touch (MERGE_GAP). For mode K this script measures the same boxes again (the same
order and tags c1, c2, ...), into the K run's tag folder (WALK_DATA/us/<recording>/K-<hash>/measure/):
  1. Plain re-trace. afg trace --steady 20 --plain-corridor: the first pass finds the curve on the steady view (as
     the picker), the second, model-guided corridor pass runs on the plain spectrogram. The steady view removes
     the flat approach and departure of a pass (afg remove_steady: "not for measuring speed from the asymptotes"),
     so the plain corridor gives the fit its asymptotes back. afg fit as the picker's; no new fit and no new sigma
     inflation (afg's own window floors stay: PLAN_v3.2 PR-5).
  2. Physical merge, in place of MERGE_GAP. The traced pieces in time order (by their first point); a piece joins
     the chain before it when, against the next piece that starts after the chain's last piece starts and ends
     after it ends (a piece inside another's time span is another line, a harmonic or another plane):
       - the last piece is cut where the next one starts (box padding can make traces overlap); what is left ends at
         (t_a, f_a), the next piece starts at (t_b, f_b), the gap is t_b - t_a > 0;
       - the next piece starts below the last one's end, within afg detect's own rise tolerance:
         f_b <= f_a + max(3 Hz, 3 % of f_a);
       - the jump is no more than the ridge's own limit: |f_a - f_b| <= 10 Hz/s x gap + 2 Hz;
       - the joint curve (afg physics.fit_linear over the chain's points and the next piece's) puts the whole gap
         where |u| <= 1, u = v (t - t_cpa) / d: the steep middle, where a 1 s window smears the sweep; or the gap is
         a transient gate's hole: its frames that afg did not gate add up to no more than one analysis window (the
         trace header's win_s: the smear one window leaves beside a gated stretch);
       - one pass, not two planes (5d review): the joint curve lies inside each piece's own afg search windows,
         physics.search_constraints of that piece's own fit (fit_linear, same corr): joint v in [v_min, v_max], joint
         k = v^2/d in [k_min, k_max], joint t_cpa within t_rec +- t_tol. These are afg's floored windows, no new
         number; a piece whose own fit fails or has n_eff < K_MIN_NEFF (8, K's admission bar) gives no constraint.
         The fall and |u| tests are judged on the joint fit itself, so alone they could not refuse two planes;
       - the chain's total fall (the median pitch of its first 5 s to that of its last 5 s, afg detect's 5 s ridge
         smoothing, as a share of the first) is at most 2 v / (c + v), the most a straight pass can fall, with v the
         top of the joint curve's afg speed window (search_constraints' v_max: v + max(3 sigma_v, 20 %) + 4 %, afg's
         own floors, no new inflation: a real engine's pitch wanders by a fraction of a percent). This bound is
         judged on the joint fit, so it rarely binds (a fitted curve falls less than 2v/(c+v) by construction); the
         per-piece window test above is the one that separates two planes.
     Every later piece that starts after the chain's last piece starts and ends after it ends is tried (in time
     order, each logged); of those that pass, the one with the smallest gap joins (ties: the smallest jump), so a
     foreign line overlapping the end of the pass cannot block its true continuation. A chain of two or more is one
     measurement: its pieces' points (each cut as above) in one trace file, fitted by afg fit; it replaces its
     pieces when that fit is admitted (kt_fits.admit_reasons), else the pieces stay apart (logged).
Output: measure/NAME.<tag>.csv/.json (each box, and each merged chain "c3+c1" in time order) and
measure/measure_k.json: every row (status measured, failed, merged or replaced), what the picker did with the
same boxes (candidates.json: picker_status, and picker_kept, the kept fits its boxes meet), the admission and seed
reasons (kt_fits: "admit" and "seed_why", empty lists when the fit is admitted / seeds), and every join tested with
its numbers. kt_seed.py reads it (kt_fits.load_fits, measured=). With no
boxes.json (a hand-written config) it writes rows: null, and K reads the picker's candidates.json as before (PR-5b).
Mode K only.
    INPUTS=inputs.json RECORDING=... python kt_measure.py
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pick_events

import afg_cli
from afg import physics

from diagnostics import clean, gated_fraction
from kt_fits import MEASURE_FILE, admit_reasons, measure_dir, read_candidates, seed_reasons
from settings import (
    K_MERGE_JUMP_HZ,
    K_MERGE_JUMP_HZ_S,
    K_MERGE_RISE_HZ,
    K_MERGE_RISE_REL,
    K_MERGE_SMOOTH_S,
    K_MERGE_U,
    K_MIN_NEFF,
    K_TRACE_STEADY,
    MAX_TRY,
    C,
)

RULE = ("each of the picker's falling boxes (its MAX_TRY strongest, its tags) traced by afg trace --steady "
        f"{K_TRACE_STEADY:g} --plain-corridor (pass 2 on the plain spectrogram) and fitted by afg fit; consecutive "
        "pieces in time order joined when the later one starts below the earlier one's end within max("
        f"{K_MERGE_RISE_HZ:g} Hz, {K_MERGE_RISE_REL * 100:g} %), the jump is at most {K_MERGE_JUMP_HZ_S:g} Hz/s x "
        f"gap + {K_MERGE_JUMP_HZ:g} Hz, the gap lies where the joint curve's |u| <= {K_MERGE_U:g}, and the total "
        "fall is at most 2v/(c+v) at the top of afg's speed window; a chain replaces its pieces when its afg fit is "
        "admitted")


def falling_boxes(boxes):
    """The picker's falling boxes in its order and with its tags (pick_events.main: strongest first, the MAX_TRY
    strongest descending ones, c1, c2, ...)."""
    boxes = sorted(boxes, key=lambda e: -e["score_z"])
    desc = [b for b in boxes if b["trend"] == "descending"][:MAX_TRY]
    return [dict(b, tag=f"c{i + 1}") for i, b in enumerate(desc)]


def _points(csv):
    with open(csv) as fh:
        return sum(1 for ln in fh if ln[:1] not in "#t" and ln.strip())


def fit_row(row, csv, js, tag, afg=None):
    """afg fit on a trace file into row (fit, implausible, notes, points, admission and seed reasons)."""
    afg = afg or pick_events.afg
    afg("fit", csv, "--out", js, "--name", tag)
    e = json.loads(Path(js).read_text())
    f = e["fit"]
    row.update(fit=f, fit_json=str(js), implausible=e.get("implausible"), notes=e.get("notes"),
               residual_share=f["rms_hz"] / f["f0"] if f.get("f0") else None)
    row["admit"] = admit_reasons(f, row["points"])
    row["seed_why"] = seed_reasons(f) if all(isinstance(f.get(k), (int, float)) and math.isfinite(f[k])
                                         for k in ("v", "d")) else ["not finite"]
    return row


def measure_box(b, work, name, spec, afg=None):
    """Trace one box with the plain re-trace and fit it: a row (status "measured", or "failed" with the error;
    trace_csv/points when the trace ran, even if the fit then failed)."""
    afg = afg or pick_events.afg
    tag = b["tag"]
    csv, js = Path(work) / f"{name}.{tag}.csv", Path(work) / f"{name}.{tag}.json"
    row = {"tag": tag, "parts": [tag], "score_z": float(b["score_z"]),
           "box": {k: b[k] for k in ("t0", "t1", "core_t0", "core_t1", "fmin", "fmax", "score_z") if k in b},
           "status": "failed", "error": None}
    try:
        afg("trace", spec, "--steady", K_TRACE_STEADY, "--plain-corridor", "--out", csv, "--t0", b["t0"], "--t1",
            b["t1"], "--fmin", b["fmin"], "--fmax", b["fmax"])
    except RuntimeError as e:
        row["error"] = str(e).splitlines()[-1][:400]
        return row
    row.update(trace_csv=str(csv), points=_points(csv))
    try:
        fit_row(row, csv, js, tag, afg)
        row["status"] = "measured"
    except RuntimeError as e:
        row["error"] = str(e).splitlines()[-1][:400]
    return row


def _corr(csv):
    """afg fit's corr_factor for a trace file: sqrt(window / hop) from its header (afg_cli._trace_meta)."""
    meta = afg_cli._trace_meta(csv)
    return math.sqrt(float(meta.get("win_s", 1.0)) / float(meta.get("hop_s", 1.0)))


def _win_s(csv):
    """The analysis window (s) of a trace file, from its header (afg_cli._trace_meta); None when it is not there."""
    w = afg_cli._trace_meta(csv).get("win_s")
    return float(w) if w is not None else None


def own_window(t, f, corr=1.0, c=C):
    """afg's search windows of one piece on its own: physics.search_constraints of fit_linear over its points (the
    same corr as afg fit). None when the piece is too short to say anything: the fit fails, is not finite, or has
    n_eff below K_MIN_NEFF (K's admission bar)."""
    try:
        fit = physics.fit_linear(np.asarray(t, float), np.asarray(f, float), c=c, corr_factor=corr)
    except Exception:                            # too few points, or a degenerate piece: no constraint
        return None
    vals = [fit.get(k) for k in ("v", "d", "t_cpa_rx")]
    n_eff = fit.get("n_eff")
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in vals) or not (
            isinstance(n_eff, (int, float)) and math.isfinite(n_eff) and n_eff >= K_MIN_NEFF):
        return None
    return physics.search_constraints(fit)


def join_check(chain_t, chain_f, a_t, a_f, b_t, b_f, corr=1.0, c=C, gated=None, win_s=None, windows=None):
    """May piece b (times b_t, pitches b_f, time order) follow a chain whose points are (chain_t, chain_f) and whose
    last piece is a (a_t, a_f)? Returns (ok, info, keep): info the numbers and the reasons it failed (info["why"]),
    keep the mask of the chain's points that stay (a's points from b's first point on are cut).
    gated(t0, t1): the share of gated frames in the gap (None when unknown); win_s: the trace's analysis window (s):
    a gap whose ungated frames add up to no more than win_s is a gate's hole, allowed outside |u| <= 1.
    windows: own_window of each earlier piece of the chain (None entries give no constraint; default: a's own,
    computed here); b's own window is always computed. The joint curve must lie inside every one."""
    tb = float(b_t[0])
    keep = chain_t < tb
    a_keep = a_t < tb
    info = {"why": []}
    if not a_keep.any() or keep.sum() < 2:
        info["why"].append("the next piece starts before the last one's first point")
        return False, info, keep
    ta, fa = float(a_t[a_keep][-1]), float(a_f[a_keep][-1])
    fb = float(b_f[0])
    gap = tb - ta
    tol = max(K_MERGE_RISE_HZ, K_MERGE_RISE_REL * fa)
    jump_max = K_MERGE_JUMP_HZ_S * gap + K_MERGE_JUMP_HZ
    info.update(t_end=ta, f_end=fa, t_start=tb, f_start=fb, gap_s=gap, rise_hz=fb - fa, rise_tol_hz=tol,
                jump_hz=abs(fa - fb), jump_max_hz=jump_max, cut_points=int((~keep).sum()))
    if fb > fa + tol:
        info["why"].append(f"starts {fb - fa:.1f} Hz above the last piece's end (tolerance {tol:.1f} Hz)")
    if abs(fa - fb) > jump_max:
        info["why"].append(f"jump {abs(fa - fb):.1f} Hz > {jump_max:.1f} Hz over a {gap:.1f} s gap")
    t = np.concatenate([chain_t[keep], b_t])
    f = np.concatenate([chain_f[keep], b_f])
    try:
        fit = physics.fit_linear(t, f, c=c, corr_factor=corr)
    except Exception as e:                       # any failure of the joint fit refuses the join
        info["why"].append(f"joint fit failed: {type(e).__name__}")
        return False, info, keep
    v, d, tc = float(fit["v"]), float(fit["d"]), float(fit["t_cpa_rx"])
    u_a, u_b = v * (ta - tc) / d, v * (tb - tc) / d
    vv = float(physics.search_constraints(fit)["v_max"])   # afg's speed window top: v + max(3 sigma, 20 %) + 4 %
    f_first = float(np.median(f[t <= t[0] + K_MERGE_SMOOTH_S]))
    f_last = float(np.median(f[t >= t[-1] - K_MERGE_SMOOTH_S]))
    fall, fall_max = (f_first - f_last) / f_first, 2 * vv / (c + vv)
    share = gated(ta, tb) if gated else None
    ungated = None if share is None else (1.0 - share) * gap
    gate_hole = ungated is not None and win_s is not None and ungated <= win_s
    info.update(joint={"v": v, "d": d, "t_cpa_rx": tc, "sigma_v": float(fit["sigma"]["v"]), "v_max": vv,
                       "f0": float(fit["f0"])}, u_end=u_a,
                u_start=u_b, fall=fall, fall_max=fall_max, gated_share=share, ungated_s=ungated, win_s=win_s,
                gate_hole=bool(gate_hole))
    if not (abs(u_a) <= K_MERGE_U and abs(u_b) <= K_MERGE_U) and not gate_hole:
        info["why"].append(f"gap at u {u_a:+.2f}..{u_b:+.2f}, outside |u| <= {K_MERGE_U:g}, and not a gate's hole"
                           + ("" if ungated is None else f" ({ungated:.1f} s ungated > window {win_s} s)"))
    k = v * v / d
    wins = list(windows) if windows is not None else [own_window(a_t[a_keep], a_f[a_keep], corr, c)]
    wins.append(own_window(b_t, b_f, corr, c))
    outside = []
    for j, w in enumerate(wins):
        if w is None:
            continue
        name = "the next piece" if j == len(wins) - 1 else f"earlier piece {j + 1}"
        if not w["v_min"] <= v <= w["v_max"]:
            outside.append(f"v {v:.0f} m/s outside {name}'s window {w['v_min']:.0f}-{w['v_max']:.0f}")
        if not w["k_min"] <= k <= w["k_max"]:
            outside.append(f"k {k:.2f} outside {name}'s window {w['k_min']:.2f}-{w['k_max']:.2f}")
        if not abs(tc - w["t_rec"]) <= w["t_tol"]:
            outside.append(f"t_cpa {tc:.1f} s outside {name}'s {w['t_rec']:.1f} +- {w['t_tol']:.1f} s")
    info["own_windows"] = [None if w is None else {x: float(w[x]) for x in ("v_min", "v_max", "k_min", "k_max",
                                                                            "t_rec", "t_tol")} for w in wins]
    if outside:
        info["why"].append("not one pass: the joint curve is " + "; ".join(outside))
    if fall > fall_max:
        info["why"].append(f"falls {fall * 100:.1f} % > {fall_max * 100:.1f} % (2v/(c+v) at the top of afg's speed "
                           f"window, {vv:.0f} m/s)")
    return not info["why"], info, keep


def chains(pieces, corr=1.0, c=C, gated=None, win_s=None):
    """Chain the traced pieces (dicts with "tag", "t", "f" and optionally "s", the snr: time order within each) by
    join_check, in time order. Returns (chains, joins): chains a list of (tags, t, f, s) in time order, one per chain
    (a single piece is a chain of one), with the chain's points as join_check cut them; joins every pair tested,
    with its numbers. Every candidate (a later piece that starts after the chain's last piece starts and ends after
    it ends) is tested; of those that pass, the smallest gap joins (ties: the smallest jump)."""
    order = sorted(pieces, key=lambda p: (float(p["t"][0]), float(p["t"][-1])))
    used, out, joins = set(), [], []
    snr = lambda q: np.asarray(q["s"], float) if q.get("s") is not None else np.zeros(len(q["t"]))
    own = {}

    def window(q):
        if q["tag"] not in own:
            own[q["tag"]] = own_window(q["t"], q["f"], corr, c)
        return own[q["tag"]]
    for p in order:
        if p["tag"] in used:
            continue
        used.add(p["tag"])
        tags, t, f, s, last = [p["tag"]], np.asarray(p["t"], float), np.asarray(p["f"], float), snr(p), p
        members = [p]
        while True:
            nxt = [q for q in order if q["tag"] not in used and q["t"][0] > last["t"][0] and q["t"][-1] > last["t"][-1]]
            best = None
            for q in nxt:
                wins = [window(m) for m in members[:-1]] + [None]      # the last piece's own window: its cut points
                lt, lf = np.asarray(last["t"], float), np.asarray(last["f"], float)
                cut = lt < float(q["t"][0])
                wins[-1] = own_window(lt[cut], lf[cut], corr, c) if cut.sum() >= 3 else None
                ok, info, keep = join_check(t, f, lt, lf, np.asarray(q["t"], float), np.asarray(q["f"], float), corr,
                                            c, gated, win_s, wins)
                joins.append({"after": "+".join(tags), "piece": q["tag"], "joined": False, **info})
                if ok and (best is None or (info["gap_s"], info["jump_hz"]) < (best[1]["gap_s"], best[1]["jump_hz"])):
                    best = (q, info, keep, len(joins) - 1)
            if best is None:
                break
            q, info, keep, j = best
            joins[j]["joined"] = True
            t = np.concatenate([t[keep], np.asarray(q["t"], float)])
            f = np.concatenate([f[keep], np.asarray(q["f"], float)])
            s = np.concatenate([s[keep], snr(q)])
            tags.append(q["tag"])
            members.append(q)
            used.add(q["tag"])
            last = q
        out.append((tags, t, f, s))
    return out, joins


def write_trace(path, header, t, f, snr):
    """A trace CSV as afg trace writes it (its comment line, header, one row per point)."""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(header if header.endswith("\n") else header + "\n")
        fh.write("t,f,snr_db\n")
        for row in zip(t, f, snr):
            fh.write("{:.3f},{:.4f},{:.2f}\n".format(*row))


def read_points(csv):
    """(t, f, snr) of an afg trace CSV, in time order."""
    with open(csv) as fh:
        rows = [ln.strip().split(",")[:3] for ln in fh if ln[:1] not in "#t" and ln.strip()]
    a = np.array(rows, float).reshape(-1, 3)
    a = a[np.argsort(a[:, 0], kind="stable")]
    return a[:, 0], a[:, 1], a[:, 2]


def picker_notes(rows, cands):
    """What the picker did with each row's boxes (candidates.json): picker_status of a single box's own row, and
    picker_kept, the kept fits (name, or tag before the pick was finished) whose boxes meet the row's."""
    by_tag = {r.get("tag"): r for r in cands}
    kept = [(set(str(r["tag"]).split("+")), r.get("name") or r["tag"]) for r in cands if r.get("status") == "kept"]
    for row in rows:
        own = by_tag.get(row["tag"])
        if own is not None:
            row["picker_status"] = own.get("status")
            row["picker_drop"] = own.get("drop")
        parts = set(row["parts"])
        row["picker_kept"] = [n for ps, n in kept if ps & parts]


def measure(falling, work, name, spec, cands=(), afg=None, spec_obj=None):
    """Every falling box measured, then chained and merged: (rows, joins, merges). spec: the spectrogram's path;
    spec_obj: the loaded spectrogram, for the gap's gated share (logged only)."""
    work = Path(work)
    rows = [measure_box(b, work, name, spec, afg) for b in falling]
    pieces = []
    for r in rows:
        if r.get("points"):
            t, f, s = read_points(r["trace_csv"])
            pieces.append({"tag": r["tag"], "t": t, "f": f, "s": s})
    src = next((r["trace_csv"] for r in rows if r.get("points")), None)     # the first box that traced (5d review:
    corr = _corr(src) if src else 1.0                                       # the strongest one's trace may fail)
    win = _win_s(src) if src else None
    gated = (lambda a, b: gated_fraction(spec_obj, a, b)) if spec_obj is not None else None
    found, joins = chains(pieces, corr, C, gated, win)
    by_tag = {r["tag"]: r for r in rows}
    merges = []
    for tags, t, f, s in found:
        if len(tags) < 2:
            continue
        tag = "+".join(tags)
        csv, js = work / f"{name}.{tag}.csv", work / f"{name}.{tag}.json"
        with open(by_tag[tags[0]]["trace_csv"]) as fh:
            header = fh.readline()
        write_trace(csv, header, t, f, s)             # the pieces' points, each cut where the next one starts
        parts = [by_tag[tg] for tg in tags]
        m = {"tag": tag, "parts": list(tags), "score_z": max(p["score_z"] for p in parts), "status": "merged",
             "error": None, "trace_csv": str(csv), "points": int(len(t)),
             "box": {"t0": min(p["box"]["t0"] for p in parts), "t1": max(p["box"]["t1"] for p in parts)}}
        try:
            fit_row(m, csv, js, tag, afg)
        except RuntimeError as e:
            m["error"] = str(e).splitlines()[-1][:400]
        ok = m.get("fit") is not None and not m.get("admit")
        merges.append({"tag": tag, "parts": list(tags), "used": ok,
                       "why": [] if ok else (m.get("admit") or [m.get("error") or "fit failed"])})
        if ok:
            for p in parts:
                p["status"], p["replaced_by"] = "replaced", tag
            rows.append(m)
    index = {r["tag"]: i for i, r in enumerate(rows) if r["status"] != "merged"}
    rows.sort(key=lambda r: (min(index[p] for p in r["parts"]), r["status"] != "merged"))
    picker_notes(rows, cands)
    return rows, joins, merges


def main():
    from common import DATA, NAME, REC, REPO, RUN, SPEC, write_json

    if RUN is None or RUN["mode"] != "K":
        raise SystemExit("kt_measure.py is mode K's (v3.2.1: the fallback when the picker stops): set INPUTS to an "
                         "inputs.json with tol_s <= 15 s, and INPUTS_MODE=K when the recording has a config.json")
    t0 = time.time()
    out_dir = measure_dir(DATA, NAME, RUN["tag"])
    out_dir.mkdir(parents=True, exist_ok=True)
    pick_work = REPO / "work"
    boxes_p = pick_work / f"{NAME}.boxes.json"
    doc = {"name": NAME, "spec": str(SPEC), "boxes": str(boxes_p), "max_try": MAX_TRY, "rule": RULE, "rows": None}
    if not boxes_p.exists():
        doc["note"] = "no boxes.json (a hand-written config): mode K reads the picker's candidates.json, if any"
        print(f"kt_measure: no {boxes_p}: nothing to measure; mode K uses the config's fly-overs as in PR-5b")
    else:
        cfg_events = (REC / "config.json").exists()
        cands = read_candidates(pick_work, NAME, cfg_events)
        boxes = json.loads(boxes_p.read_text())
        falling = falling_boxes(boxes)
        print(f"kt_measure: {len(boxes)} boxes, {len(falling)} falling ones traced again (afg trace --steady "
              f"{K_TRACE_STEADY:g} --plain-corridor) into {out_dir}")
        rows, joins, merges = measure(falling, out_dir, NAME, SPEC, cands,
                                      spec_obj=pick_events._load_cached(SPEC))
        doc.update(falling=len(falling), rows=rows, joins=joins, merges=merges)
        for r in rows:
            f = r.get("fit")
            what = (f"heard closest {f['t_cpa_rx']:.1f} s, {f['v']:.0f} m/s, {f['d']:.0f} m, {r['points']} points, "
                    f"residual {r['residual_share'] * 100:.2f} %, n_eff {f.get('n_eff', float('nan')):.1f}"
                    if f else (r.get("error") or "no fit"))
            extra = (f" -> replaced by {r['replaced_by']}" if r["status"] == "replaced" else
                     ("" if not r.get("admit") else f" (not admitted: {', '.join(r['admit'])})")
                     + ("" if not r.get("seed_why") else f" (no seed: {', '.join(r['seed_why'])})"))
            print(f"  {r['tag']} [{r['status']}; picker: {r.get('picker_status') or '-'}]: {what}{extra}")
        for j in joins:
            u = f" at u {j['u_end']:+.2f}..{j['u_start']:+.2f}" if "u_end" in j else ""
            print(f"  join {j['after']} -> {j['piece']}: {'yes' if j['joined'] else 'no'}"
                  + (f" (gap {j['gap_s']:.1f} s{u}, jump {j['jump_hz']:.1f} Hz)" if "gap_s" in j else "")
                  + ("" if j["joined"] else f": {'; '.join(j['why'])}"))
        for m in merges:
            print(f"  merged {m['tag']}: " + ("used" if m["used"] else f"not used ({'; '.join(m['why'])})"))
    doc["seconds"] = round(time.time() - t0, 1)
    write_json(out_dir / MEASURE_FILE, clean(doc), indent=1)
    print(f"wrote {out_dir / MEASURE_FILE} ({doc['seconds']:.0f} s)")


if __name__ == "__main__":
    main()
