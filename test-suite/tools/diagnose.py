"""Where did a graded run lose the truth? For development clips only: this reads the answer key.

    RECORDING=walkthrough/oyster_bay/us/recordings/TS01_v4 WALK_DATA=... \
        python test-suite/tools/diagnose.py TS01 --key /outside/the/repo/answer_key.json

Follows the true site through a finished run: which audible passes the picker measured (and how well), and
for every search (pair of fly-overs) whether the true flight pair survived pairing, the quiet check, the
coarse and fine audio scores, the hold-out check and the traffic check. Prints distances, never coordinates.
"""
import argparse
import datetime as dt
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "walkthrough/oyster_bay/us"))

import grade  # noqa: E402

import common  # noqa: E402

DEV = ("TS01", "TS02", "TS03", "TS04", "TS05", "TS06")      # graded before v4 was written (BLIND.md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("--key", help="plaintext answer key outside the repo (or set ANSWER_KEY_FILE)")
    ap.add_argument("--force", action="store_true", help="allow a clip that is not development data")
    a = ap.parse_args()
    if a.clip not in DEV and not a.force:
        sys.exit(f"{a.clip} is not development data ({', '.join(DEV)}): diagnosing it would open its answer")
    key = next(c for c in grade.load_key(a.key)["clips"] if c["clip"] == a.clip)
    site = grade.site_coords(key["zenodo_record"])
    t_true = dt.datetime.fromisoformat(key["true_start_utc"].replace("Z", "+00:00")).timestamp()
    cfg, work, rec = common.CFG, common.WORK, common.REC
    km = lambda r: common.dist_m(site[0], site[1], r["lat"], r["lon"]) / 1000
    print(f"{a.clip} ({key['difficulty']}; {key['state']}, {key['grid']} grid); run {cfg['name']}")
    passes = key["passes"]
    print(f"\nkey: {len(passes)} propeller passes within 6 km, {sum(p['heard_in_audio'] for p in passes)} heard")
    fly = cfg.get("flyovers") or []
    fits = {f["name"]: common.read_json(rec / f["fit"])["fit"] for f in fly}
    used = {}
    for p in sorted(passes, key=lambda p: p["heard_clip_s"]):
        m = [f for f in fly if abs(f["t"] - p["heard_clip_s"]) <= 8.0]
        tag = ""
        if m:
            f = fits[m[0]["name"]]
            used[m[0]["name"]] = p
            tag = (f" -> picked as {m[0]['name']} ({f['t_cpa_rx']:.1f} s, fit {f['v']:.0f} m/s at {f['d']:.0f} m, "
                   f"f0 {f['f0']:.0f} Hz)")
        print(f"  {p['heard_clip_s']:7.1f} s  {p['registration'] or p['icao']:<8} {p['type']:<5} "
              f"{p['slant_m']:5d} m  {p['ground_speed_kt'] * 0.5144:4.0f} m/s  "
              f"{'heard' if p['heard_in_audio'] else 'not heard'}{tag}")
    for f in fly:
        if f["name"] not in used:
            ft = fits[f["name"]]
            print(f"  picked {f['name']} at {f['t']:.1f} s ({ft['v']:.0f} m/s at {ft['d']:.0f} m, "
                  f"f0 {ft['f0']:.0f} Hz) "
                  f"matches NO pass in the key")

    z, _ = common.load_cache()
    icao = z["icao"]
    searches = cfg.get("searches") or [{"dir": "", "events": ["E1", "E2"]}]
    print()
    for s in searches:
        w = work / s["dir"] if s["dir"] else work
        e1, e2 = s["events"]
        head = f"search {e1}+{e2}:"
        if e1 not in used or e2 not in used:
            print(f"{head} not a true pair ({' and '.join(n for n in (e1, e2) if n not in used)} matches no key pass)")
            continue
        pa, pb = used[e1], used[e2]
        ta, tb = t_true + pa["heard_clip_s"], t_true + pb["heard_clip_s"]

        def has(path, pa=pa, pb=pb, ta=ta, tb=tb):
            if not path.exists():
                return None, None
            Q = np.load(path)
            m = ((icao[Q["row_a"]] == pa["icao"]) & (icao[Q["row_b"]] == pb["icao"])
                 & (np.abs(Q["t_a"] - ta) < 60) & (np.abs(Q["t_b"] - tb) < 60))
            return Q, np.flatnonzero(m)

        P, i2 = has(w / "pairs.npz")
        if P is None:
            print(f"{head} no pairs.npz")
            continue
        if not i2.size:
            ev = [common.read_json(rec / f"{n}.json")["constraints"] for n in (e1, e2)]
            why = []
            for n, p, c in zip((e1, e2), (pa, pb), ev):
                v, d = p["ground_speed_kt"] * 0.5144, p["slant_m"]
                if not c["v_min"] <= v <= c["v_max"]:
                    why.append(f"{n} speed {v:.0f} outside {c['v_min']:.0f}-{c['v_max']:.0f} m/s")
                if not c["d_min"] <= d <= c["d_max"]:
                    why.append(f"{n} slant {d} outside {c['d_min']:.0f}-{c['d_max']:.0f} m")
                if not c["k_min"] <= v * v / d <= c["k_max"]:
                    why.append(f"{n} k {v * v / d:.2f} outside {c['k_min']:.2f}-{c['k_max']:.2f}")
            gap = (pb["heard_clip_s"] - pa["heard_clip_s"]) - (ev[1]["t_rec"] - ev[0]["t_rec"])
            print(f"{head} true pair DROPPED in step 2 (gap error {gap:+.1f} s; {'; '.join(why) or 'windows ok'})")
            continue
        j = int(i2[0])
        d2 = common.dist_m(site[0], site[1], P["lat"][j], P["lon"][j]) / 1000
        line = f"{head} step 2 kept ({d2:.2f} km off{', strip' if P['strip'][j] > 0 else ''})"
        Q, i3 = has(w / "pairs_quiet.npz")
        if Q is None or not i3.size:
            Cq, ic = has(w / "pairs_checked.npz")
            v = f"{int(Cq['quiet_violations'][ic[0]])} planes, first {Cq['first_violator'][ic[0]]}" if Cq is not None \
                and ic.size else "?"
            print(f"{line}; DROPPED by the quiet check ({v})")
            continue
        cz = w / "coarse.npz"
        if cz.exists():
            Cz = np.load(cz)
            rank = int(np.flatnonzero(Cz["order"] == i3[0])[0]) + 1
            line += (f"; quiet ok; coarse rank {rank} of {len(Cz['order'])} "
                     f"({Cz['pair_score'][i3[0]]:.2f} vs top {Cz['pair_score'][Cz['order'][0]]:.2f})")
        rj = w / "ranked.json"
        if rj.exists():
            ranked = common.read_json(rj)
            cons = [r for r in ranked if r["trace_check"]["consistent"] is not False]
            seen, order = set(), []
            for r in cons:
                if (r["hex1"], r["hex2"]) not in seen:
                    seen.add((r["hex1"], r["hex2"]))
                    order.append(r)
            hit = [i for i, r in enumerate(order) if (r["hex1"], r["hex2"]) == (pa["icao"], pb["icao"])]
            anyh = [r for r in ranked if (r["hex1"], r["hex2"]) == (pa["icao"], pb["icao"])]
            if hit:
                r = order[hit[0]]
                line += (f"; fine: distinct-pair rank {hit[0] + 1} of {len(order)} ({r['total']:.2f} vs top "
                         f"{order[0]['total']:.2f}), {km(r) * 1000:.0f} m off, clock "
                         f"{r['rec_start_utc'] - t_true:+.2f} s")
            elif anyh:
                line += f"; fine: in the fine pass but fails the trace check ({km(anyh[0]) * 1000:.0f} m off)"
            else:
                line += "; NOT in the fine pass"
        print(line)

    for name, label in (("holdout.json", "step 5"), ("traffic.json", "step 6")):
        p = work / name
        if not p.exists():
            continue
        H = common.read_json(p)
        cands = H["candidates"]
        near = [(i, c) for i, c in enumerate(cands) if km(c) <= 2.0]
        print(f"\n{label} verdict: {H['verdict']}")
        fin = H.get("finalists", H.get("answers", []))
        for i in fin[:3]:
            c = cands[i]
            a_ = c.get("answer") or {"lat": c["lat"], "lon": c["lon"],
                                     "rec_start_utc": c.get("rec_start_refined_utc", c["rec_start_utc"])}
            print(f"  answer #{i + 1}: {km(a_) * 1000:.0f} m off, clock {a_['rec_start_utc'] - t_true:+.2f} s")
        if not near:
            print(f"  no candidate within 2 km of the site ({len(cands)} candidates)")
        for i, c in near[:6]:
            if name == "holdout.json":
                print(f"  true-site candidate #{i + 1} [{'+'.join(c['search_events'])} #{c['audio_rank']}]: "
                      f"{km(c) * 1000:.0f} m off, clock {c['rec_start_utc'] - t_true:+.2f} s, hold-outs "
                      f"{c['holdout_confirmed']}/{len(c['holdout_ids'])}, evidence {c['holdout_evidence']:.2f}")
            else:
                better = sum(1 for o in cands if o["Z2"] > c["Z2"])
                conf = [q for q in c["passes"] if q["confirmed"]]
                print(f"  true-site candidate #{i + 1} [{'+'.join(c['search_events'])} #{c['audio_rank']}]: "
                      f"{km(c) * 1000:.0f} m off, clock {c['rec_start_refined_utc'] - t_true:+.2f} s, "
                      f"{len(conf)}/{c['n_tests']} passes found, Z2 {c['Z2']:.1f}, Z {c['Z']:.1f}, own-shift p "
                      f"{c['p_own_shifts']:.3f} ({better} candidates have a larger Z2)")
                for q in c["passes"]:
                    print(f"      {q['heard_s']:7.1f} s {q['plane']:<16} {q['dist_m']:5d} m  brightness "
                          f"{q['brightness']:5.2f}  p {q['p']:.4f}  f0 {q['f0']:.0f} Hz"
                          f"{'  FOUND' if q['confirmed'] else ''}")
    os._exit(0)


if __name__ == "__main__":
    main()
