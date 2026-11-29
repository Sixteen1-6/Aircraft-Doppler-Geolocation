"""Merge passes.csv, results.jsonl and envelope_bumps.csv into summary.csv and print markdown tables."""

import csv
import json

import common as K

with open(K.WORK + "/passes.csv") as fh:
    P = {r["pass_id"]: r for r in csv.DictReader(fh)}
with open(K.WORK + "/envelope_bumps.csv") as fh:
    B = {r["pass_id"]: r for r in csv.DictReader(fh)}
R = {}
with open(K.WORK + "/results.jsonl") as fh:
    for ln in fh:
        if ln.strip():
            d = json.loads(ln)
            R[d["pass_id"]] = d


def best(d, band):
    """Best (window) result of a band: the window with the largest margin over its own null maxima."""
    out = None
    for w, q in (d.get(band) or {}).items():
        m = q["z"] - q["null_max_z_max"]
        if out is None or m > out[0]:
            out = (m, w, q)
    return out


rows = []
for pid, p in P.items():
    if pid not in R:
        continue
    d, b = R[pid], B.get(pid, {})
    row = dict(
        pass_id=pid,
        reg=p["reg"],
        type=p["type"],
        cls=p["cls"],
        slant_m=p["slant_m"],
        horiz_m=p["horiz_m"],
        height_m=p["height_m"],
        gs_ms=p["gs_ms"],
        track_deg=p["track_deg"],
        vrate_fpm=p["vrate_fpm"],
        phase=p["phase"],
        airport=p["airport"],
        alt_src=p["alt_src"],
        t_heard_s=p["t_heard_s"],
        others="; ".join(
            f"{o['reg']} {o['type']} {o['cls']} {o['slant_m'] / 1000:.1f}km {o['dt_s']:+.0f}s" for o in d["others"]
        ),
    )
    for band in ("low", "high"):
        f = (d.get(band) or {}).get("full")
        if f:
            row.update(
                {
                    f"{band}_f0": f["f0"],
                    f"{band}_z": f["z"],
                    f"{band}_nullmax_z": f["null_max_z_max"],
                    f"{band}_nullmax_med": f["null_max_z_median"],
                    f"{band}_nulls_ge": f"{f['n_null_max_ge']}/{f['n_null']}",
                    f"{band}_z7": f["z7"],
                    f"{band}_null7max_z": f["null7_max_z_max"],
                    f"{band}_nulls7_ge": f["n_null7_max_ge"],
                }
            )
            comp = max(
                f.get("competitors") or [{"z": float("nan"), "pass_id": "", "f0": float("nan")}],
                key=lambda c: c["z"] if c["z"] == c["z"] else -9,
            )
            row.update({f"{band}_comp": comp["pass_id"], f"{band}_comp_z": comp["z"], f"{band}_comp_f0": comp["f0"]})
        bb = best(d, band)
        if bb:
            row.update(
                {
                    f"{band}_bestwin": bb[1],
                    f"{band}_bestwin_f0": bb[2]["f0"],
                    f"{band}_bestwin_z": bb[2]["z"],
                    f"{band}_bestwin_nullmax": bb[2]["null_max_z_max"],
                    f"{band}_bestwin_margin": round(bb[0], 2),
                }
            )
    fr = d.get("fringe")
    if fr:
        row.update(
            fringe_h=fr["h_m"],
            fringe_z=fr["z"],
            fringe_nullmax_z=fr["null_max_z_max"],
            fringe_nulls_ge=f"{fr['n_null_max_ge']}/{fr['n_null']}",
        )
    for k in ("b200_2000", "b50_200", "b2000_6000"):
        row[k + "_bump_db"] = b.get(k + "_bump_db", "")
        row[k + "_peak_off_s"] = b.get(k + "_peak_off_s", "")
    rows.append(row)
rows.sort(key=lambda r: float(r["t_heard_s"]))
keys = []
for r in rows:
    for k in r:
        if k not in keys:
            keys.append(k)
with open(K.WORK + "/summary.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=keys)
    w.writeheader()
    w.writerows(rows)

g = lambda r, k: r.get(k, "")
print(
    "| heard s | reg | type | class | slant km | height m | m/s | phase/airport | low f0 Hz | low z (null max) | "
    "high f0 Hz | high z (null max) | fringe z (null max) | bump dB 200-2000 | peak offset s |"
)
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in sorted(rows, key=lambda r: float(r["slant_m"])):
    print(
        f"| {float(r['t_heard_s']):.0f} | {r['reg'] or r['pass_id'][:6]} | {r['type']} | {r['cls']} | "
        f"{float(r['slant_m']) / 1000:.2f} | {r['height_m']} | "
        f"{float(r['gs_ms']):.0f} | {r['phase']} {r['airport']} | {g(r, 'low_f0')} | "
        f"{g(r, 'low_z')} ({g(r, 'low_nullmax_z')}) | "
        f"{g(r, 'high_f0')} | {g(r, 'high_z')} ({g(r, 'high_nullmax_z')}) | "
        f"{g(r, 'fringe_z')} ({g(r, 'fringe_nullmax_z')}) | "
        f"{g(r, 'b200_2000_bump_db')} | {g(r, 'b200_2000_peak_off_s')} |"
    )
print()
print("candidates (any band/window whose true max beats every null max):")
for r in rows:
    for band in ("low", "high"):
        if g(r, f"{band}_bestwin_margin") != "" and r[f"{band}_bestwin_margin"] > 0:
            print(
                f"  {r['pass_id']} {r['reg']} {r['type']} {r['cls']} {float(r['slant_m']) / 1000:.2f} km  "
                f"{band}/{r[f'{band}_bestwin']} "
                f"f0 {r[f'{band}_bestwin_f0']} z {r[f'{band}_bestwin_z']} nullmax {r[f'{band}_bestwin_nullmax']}  "
                f"others: {r['others']}"
            )
    if g(r, "fringe_z") != "" and r["fringe_z"] > r["fringe_nullmax_z"]:
        print(
            f"  {r['pass_id']} {r['reg']} {r['type']} FRINGE h {r['fringe_h']} z {r['fringe_z']} "
            f"nullmax {r['fringe_nullmax_z']}"
        )
