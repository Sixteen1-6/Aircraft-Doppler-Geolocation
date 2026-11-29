"""v3.2 modes K and C, the verdict (PLAN_v3.2 §1.2 steps 5-6, §1.4, PR-5c): a given start is a hypothesis to test.

Read after the given run's evidence (kt_evidence.py: WORK/evidence_k.json) and every decoy run's (WORK/D<kk>/
evidence_k.json: the whole K or C procedure, seeding, scoring, evidence and heard test, rerun with every window moved
by the decoy's offset, modes.decoys), with mode A's holdout.json (common.WORK_A) alongside:

  1. Decoys (§1.2 step 5, §1.4 check 1). The given time must beat every decoy, KC_DECOYS random starts within
     +-KC_DECOY_SPAN of it and every whole-hour alternative, on the best answer's p_luck: smaller is better, and a tie
     counts against the given time (no answer anywhere is a tie at 1). p = (1 + random decoys at least as good) /
     (KC_DECOYS + 1), reported.
  2. The offset scan (§1.4 check 2, kt_evidence.offset_scan): flagged when the best start lies outside +-tau.
  3. Mode A alongside (§1.4 check 3): a conflict when both are "located" and their answers are more than
     KC_CONFLICT_KM apart or their starts more than tau + CLOCK_SLACK apart (answers only, never evidence values).

The table (§1.4), in order:
  checks 1 or 2 fail                        -> A's verdict, with "the given time is not supported; best offset X"
  K/C located, A located elsewhere          -> "conflict: given time suspect", both answers listed, nothing located
  K/C located (A not located, or the same)  -> "located (given time)", A noted
  K/C not located or ambiguous              -> A's verdict, K/C's noted
X is the best decoy's offset when a decoy beat the given time with any evidence, else the scan's best offset: about
whole hours, or about the recording length, points to a known mistake. A rejected time is never combined with other
evidence, and nothing is refused: the report warns and falls back.

Writes WORK/result_k.json and prints one "VERDICT (K): ..." (or "(C)") line, then the answers. Modes K and C only, never
in a decoy run. `kt_verdict.py --decoys` prints "DECOYS <n>" (run.sh runs that many decoy runs first).
"""
import sys

import numpy as np

from common import (
    CLOCK_SLACK,
    KC_CONFLICT_KM,
    KC_DECOYS,
    KC_VERSION,
    RUN,
    WORK,
    WORK_A,
    dist_m,
    read_json,
    write_json,
)

from modes import decoy_folder, describe


def decoy_check(p_given, decoys):
    """§1.4 check 1. decoys: [{"k", "kind" ("random" | "hour"), "offset_s", "label", "p_luck"}]. A decoy is at least as
    good when its best p_luck is <= the given one's (ties count against the given time). Returns {"beaten", "p",
    "at_least_as_good" (the decoys that are), "best" (the decoy with the smallest p_luck, nearest offset first)}."""
    tol = 1e-12 + 1e-9 * p_given
    worse = [d for d in decoys if d["p_luck"] <= p_given + tol]
    n_rand = sum(d["kind"] == "random" for d in decoys)
    k_rand = sum(d["kind"] == "random" for d in worse)
    best = min(decoys, key=lambda d: (d["p_luck"], abs(d["offset_s"]))) if decoys else None
    return {"beaten": bool(decoys) and not worse, "p": (1.0 + k_rand) / (n_rand + 1.0), "n_random": n_rand,
            "n_hour": len(decoys) - n_rand, "at_least_as_good": [d["k"] for d in worse], "best": best}


def mode_a_answer(hold):
    """Mode A's verdict and answer from its holdout.json (None: no result). Returns (verdict, answer or None): the
    answer {"lat", "lon", "rec_start_utc"} of its finalist when A says located."""
    if hold is None:
        return "not located: mode A has no result (no holdout.json)", None
    v = hold.get("verdict", "")
    if not v.startswith("located") or not hold.get("finalists"):
        return v, None
    r = hold["candidates"][hold["finalists"][0]]
    return v, {"lat": r["lat"], "lon": r["lon"], "rec_start_utc": r["rec_start_utc"]}


def conflicts(kc, a, tau):
    """§1.4 check 3 on answers only: more than KC_CONFLICT_KM apart, or starts more than tau + CLOCK_SLACK apart."""
    d = float(dist_m(kc["lat"], kc["lon"], a["lat"], a["lon"]))
    return d > KC_CONFLICT_KM * 1000.0 or abs(kc["rec_start_utc"] - a["rec_start_utc"]) > tau + CLOCK_SLACK, d


def decide(mode, ev, decoys, hold_a, tau):
    """The K/C verdict (the docstring's table). ev: the given run's evidence; decoys: [decoy dicts with "p_luck"];
    hold_a: mode A's holdout.json (None without one); tau: the given start's tolerance. Returns the result dict
    (result_k.json), its "verdict" the text after "VERDICT (<mode>): "."""
    best = ev["answers"][ev["best"]] if ev.get("best") is not None else None
    kc_ans = None if best is None else {"lat": best["lat"], "lon": best["lon"], "rec_start_utc": best["rec_start_utc"],
                                        "window": best["window"], "p_luck": best["p_luck"],
                                        "evidence": best["evidence"], "members": len(best["members"])}
    dc = decoy_check(ev["best_p_luck"], decoys)
    scan = ev.get("scan")
    scan_ok = scan is None or not scan["flagged"]
    a_verdict, a_ans = mode_a_answer(hold_a)
    k_loc = ev["verdict"] == "located"
    out = {"mode": mode, "pipeline_version": KC_VERSION, "kc_verdict": ev["verdict"], "kc_answer": kc_ans,
           "best_p_luck": ev["best_p_luck"], "e_others": ev["e_others"], "decoys": dc,
           "decoy_p_luck": [{"k": d["k"], "kind": d["kind"], "offset_s": d["offset_s"], "p_luck": d["p_luck"]}
                            for d in decoys],
           "scan": None if scan is None else {k: scan[k] for k in ("best_offset", "best_in", "best_out", "flagged",
                                                                     "tau", "pad")},
           "mode_a": {"verdict": a_verdict, "answer": a_ans}, "conflict": None, "located": None,
           "best_outside_region": ev.get("best_outside_region")}
    if not (dc["beaten"] and scan_ok):
        why = []
        if not dc["beaten"]:
            why.append(f"{len(dc['at_least_as_good'])} of {len(decoys)} decoy start(s) do as well" if decoys
                       else "no decoy could be run")
        if not scan_ok:
            why.append(f"the offset scan peaks at {scan['best_offset']:+.0f} s, outside +-{tau:g} s")
        b = dc["best"]
        if not dc["beaten"] and b is not None and b["p_luck"] < 1.0 and b["p_luck"] <= ev["best_p_luck"]:
            off, x = b["offset_s"], f"best offset {b['offset_s']:+.0f} s ({b['label']})"
        elif not scan_ok:
            off, x = scan["best_offset"], f"best offset {scan['best_offset']:+.0f} s (offset scan)"
        else:
            off, x = None, "best offset: none stands out (nothing confirms at the given time or any decoy)"
        out.update(row=4, offset_s=off,
                   verdict=f"{a_verdict} (mode A's verdict); the given time is not supported ({'; '.join(why)}); {x}")
        return out
    if k_loc and a_ans is not None:
        bad, d = conflicts(kc_ans, a_ans, tau)
        out["conflict"] = {"distance_m": d, "start_diff_s": kc_ans["rec_start_utc"] - a_ans["rec_start_utc"],
                           "conflict": bool(bad)}
        if bad:
            out.update(row=2, verdict=f"conflict: given time suspect; nothing located (mode {mode} and mode A are "
                                      f"located {d / 1000:.1f} km apart, starts "
                                      f"{kc_ans['rec_start_utc'] - a_ans['rec_start_utc']:+.0f} s apart)")
            return out
    if k_loc:
        out.update(row=1, located=kc_ans, verdict=f"located (given time); mode A: {a_verdict}")
        return out
    out.update(row=3, verdict=f"{a_verdict} (mode A's verdict); mode {mode}: {ev['verdict']}")
    return out


def given_tau(run):
    """The given start's tolerance (the run's first searched window's, when the given start is another mode's)."""
    ws = [w for w in run["windows"] if w.get("searched", True)]
    return float((ws or run["windows"])[0]["tol"])


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if RUN is None:
        raise SystemExit("kt_verdict.py is mode K's and C's: set INPUTS to an inputs.json")
    if "--decoys" in argv:
        print(f"DECOYS {len(RUN['decoys'])}")
        return
    if RUN.get("decoy"):
        raise SystemExit("kt_verdict.py reads the decoys: run it without KC_DECOY")
    ev = read_json(WORK / "evidence_k.json")
    decoys, missing = [], []
    for d in RUN["decoys"]:
        p = WORK / decoy_folder(d["k"]) / "evidence_k.json"
        if not p.exists():
            missing.append(d["k"])
            continue
        e = read_json(p)
        decoys.append(dict(d, p_luck=float(e["best_p_luck"]), verdict=e["verdict"]))
    if missing:
        raise SystemExit(f"kt_verdict.py: decoy run(s) {missing} have no evidence_k.json (run.sh runs them first)")
    n_rand = sum(d["kind"] == "random" for d in decoys)
    if n_rand < KC_DECOYS:
        print(f"note: only {n_rand} of {KC_DECOYS} random decoys fit on the ADS-B day")
    hold_a = read_json(WORK_A / "holdout.json") if (WORK_A / "holdout.json").exists() else None
    tau = given_tau(RUN)
    res = decide(RUN["mode"], ev, decoys, hold_a, tau)
    res["run"] = describe(RUN)
    write_json(WORK / "result_k.json", res, indent=1, default=float)
    print(f"VERDICT ({RUN['mode']}): {res['verdict']}")
    a = res["kc_answer"]
    if a is not None:
        print(f"  mode {RUN['mode']} best answer: {a['lat']:.5f}, {a['lon']:.5f}, recording start "
              f"{np.datetime64(int(round(a['rec_start_utc'])), 's')} UTC, window {a['window']}; p_luck "
              f"{a['p_luck']:.4g}, E[others] {res['e_others']:.3f}; own verdict: {res['kc_verdict']}")
    dc = res["decoys"]
    print(f"  decoys: {'beaten' if dc['beaten'] else 'NOT beaten'} ({dc['n_random']} random, {dc['n_hour']} "
          f"whole-hour; p = {dc['p']:.3f}); offset scan: "
          + ("not run" if res["scan"] is None else f"best {res['scan']['best_offset']:+.0f} s"
             + (" FLAGGED" if res["scan"]["flagged"] else " (inside +-tau)")))
    ma = res["mode_a"]
    if ma["answer"] is not None:
        print(f"  mode A: {ma['verdict']}: {ma['answer']['lat']:.5f}, {ma['answer']['lon']:.5f}, recording start "
              f"{np.datetime64(int(round(ma['answer']['rec_start_utc'])), 's')} UTC")
    else:
        print(f"  mode A: {ma['verdict']}")
    if res.get("best_outside_region"):
        b = res["best_outside_region"]
        print(f"  best answer outside the region: {b['lat']:.5f}, {b['lon']:.5f}, p_luck {b['p_luck']:.4g}")


if __name__ == "__main__":
    main()
