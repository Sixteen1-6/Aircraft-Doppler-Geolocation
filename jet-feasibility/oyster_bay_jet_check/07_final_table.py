"""Final per-pass table: passes.csv + results.jsonl (first pass) + refine.jsonl (second pass) + envelope_bumps.csv
+ the visual verdicts recorded after looking at the PNGs. Writes final_table.csv and prints markdown."""

import csv
import json
from collections import Counter

import numpy as np

import common as K

with open(K.WORK + "/passes.csv") as fh:
    P = {r["pass_id"]: r for r in csv.DictReader(fh)}
with open(K.WORK + "/envelope_bumps.csv") as fh:
    B = {r["pass_id"]: r for r in csv.DictReader(fh)}
with open(K.WORK + "/results.jsonl") as fh:
    R = {json.loads(ln)["pass_id"]: json.loads(ln) for ln in fh if ln.strip()}
with open(K.WORK + "/refine.jsonl") as fh:
    F = {json.loads(ln)["pass_id"]: json.loads(ln) for ln in fh if ln.strip()}
# visual verdicts (ridge, fringe) from inspecting png/<id>_spec.png and png/<id>_refine.png
V = {
    "ade9c0_0053": ("no", "no"),
    "7c8066_0114": ("no", "no"),
    "ab20e7_0179": ("no", "yes"),
    "a1286c_0291": ("yes", "yes"),
    "aa9093_0316": ("yes", "yes"),
    "a613e7_0370": ("yes", "yes"),
    "a3915a_0461": ("fragment", "no"),
    "a09590_0532": ("faint", "yes*"),
    "a189f2_0601": ("no", "faint"),
    "0d113a_0692": ("yes", "yes"),
    "c08543_0805": ("no", "yes"),
    "ad48a9_0878": ("no", "no"),
    "a32bba_0957": ("yes", "no"),
    "a8222c_1132": ("no", "no"),
    "a38237_1279": ("yes", "no"),
    "a53d80_1958": ("no", "no"),
    "a34e01_3284": ("no", "no"),
    "acc040_3447": ("no", "no"),
    "840a64_0149": ("not inspected", "yes"),
    "a1dfeb_2156": ("yes", "no"),
    "ace391_3079": ("yes", "no"),
}
rows = []
for pid, p in P.items():
    if pid not in R:
        continue
    d, f, b = R[pid], F.get(pid), B.get(pid, {})
    lo, hi = d["low"].get("full", {}), d["high"].get("full", {})
    row = dict(
        pass_id=pid,
        heard_s=float(p["t_heard_s"]),
        reg=p["reg"] or p["icao"],
        type=p["type"],
        cls=p["cls"],
        slant_km=round(float(p["slant_m"]) / 1000, 2),
        horiz_km=round(float(p["horiz_m"]) / 1000, 2),
        height_m=int(float(p["height_m"])),
        elev_deg=p["elev_deg"],
        gs_ms=round(float(p["gs_ms"])),
        track_deg=p["track_deg"],
        vrate_fpm=p["vrate_fpm"],
        phase=p["phase"],
        airport=p["airport"],
        alt_src=p["alt_src"],
        p1_low_f0=lo.get("f0"),
        p1_low_z=lo.get("z"),
        p1_low_nullmax=lo.get("null_max_z_max"),
        p1_low_nge=lo.get("n_null_max_ge"),
        p1_low_z7=lo.get("z7"),
        p1_low_null7max=lo.get("null7_max_z_max"),
        p1_high_f0=hi.get("f0"),
        p1_high_z=hi.get("z"),
        p1_high_nullmax=hi.get("null_max_z_max"),
        p1_high_nge=hi.get("n_null_max_ge"),
        p1_high_z7=hi.get("z7"),
        p1_high_null7max=hi.get("null7_max_z_max"),
    )
    if f:
        s1, s2, fr = f.get("S1_all") or {}, f.get("S2_all") or {}, (f.get("fringe") or {}).get("all") or {}
        frc = (f.get("fringe") or {}).get("clean") or {}
        row.update(
            p2_S1_f0=s1.get("f0"),
            p2_S1_z=s1.get("z"),
            p2_S1_nge=f"{s1.get('n_ge')}/{s1.get('n_null')}",
            p2_S2_f0=s2.get("f0"),
            p2_S2_z=s2.get("z"),
            p2_S2_nullmax=s2.get("null_max_z_max"),
            p2_S2_nge=f"{s2.get('n_ge')}/{s2.get('n_null')}",
            p2_S2_rev_nge=f"{(f.get('S2_rev') or {}).get('n_ge')}/{(f.get('S2_rev') or {}).get('n_null')}",
            fringe_h_m=fr.get("h_m"),
            fringe_z=fr.get("z"),
            fringe_nullmax=fr.get("null_max_z_max"),
            fringe_nge=f"{fr.get('n_ge')}/{fr.get('n_null')}",
            fringe_clean_nge=f"{frc.get('n_ge')}/{frc.get('n_null')}",
        )
    row.update(
        bump_db=b.get("b200_2000_bump_db"),
        peak_off_s=b.get("b200_2000_peak_off_s"),
        at_cpa_db=b.get("b200_2000_at_cpa_db"),
        ridge_visible=V.get(pid, ("not inspected", "not inspected"))[0],
        fringe_visible=V.get(pid, ("", "not inspected"))[1],
    )
    rows.append(row)
keys = []
for r in rows:
    for k in r:
        if k not in keys:
            keys.append(k)
rows.sort(key=lambda r: r["slant_km"])
with open(K.WORK + "/final_table.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=keys)
    w.writeheader()
    w.writerows(rows)
g = lambda r, k: "" if r.get(k) is None else r.get(k)
print(
    "| heard s | reg | type | slant km | height m | m/s | phase | tone: best f0 Hz (20 s window) | z | "
    "nulls >= true | ridge visible | fringe h m | fringe z | nulls >= | fringe visible | bump dB | peak offset s |"
)
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    if "p2_S2_f0" in r and r["cls"] == "jet":
        print(
            f"| {r['heard_s']:.0f} | {r['reg']} | {r['type']} | {r['slant_km']} | {r['height_m']} | {r['gs_ms']} | "
            f"{r['phase'][:4]} {r['airport']} | {g(r, 'p2_S2_f0')} | {g(r, 'p2_S2_z')} | "
            f"{g(r, 'p2_S2_nge')} (rev {g(r, 'p2_S2_rev_nge')}) | {r['ridge_visible']} | {g(r, 'fringe_h_m')} | "
            f"{g(r, 'fringe_z')} | {g(r, 'fringe_nge')} | {r['fringe_visible']} | {g(r, 'bump_db')} | "
            f"{g(r, 'peak_off_s')} |"
        )
print()
print(
    "| heard s | reg | type | class | slant km | height m | m/s | phase | pass-1 low f0 | z (null max) | "
    "pass-1 high f0 | z (null max) | bump dB | peak offset s |"
)
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    print(
        f"| {r['heard_s']:.0f} | {r['reg']} | {r['type']} | {r['cls']} | {r['slant_km']} | {r['height_m']} | "
        f"{r['gs_ms']} | {r['phase'][:4]} {r['airport']} | {g(r, 'p1_low_f0')} | "
        f"{g(r, 'p1_low_z')} ({g(r, 'p1_low_nullmax')}) | {g(r, 'p1_high_f0')} | "
        f"{g(r, 'p1_high_z')} ({g(r, 'p1_high_nullmax')}) | {g(r, 'bump_db')} | {g(r, 'peak_off_s')} |"
    )
hs = [r["fringe_h_m"] for r in rows if r.get("fringe_visible", "").startswith("yes") and r.get("fringe_h_m")]
print("\nfringe h of passes with visible fringes:", hs, "median", np.median(hs), "min", min(hs), "max", max(hs))
J = [r for r in rows if r["cls"] == "jet"]
for lim in (2, 3.5, 5, 10):
    s = [r for r in J if r["slant_km"] <= lim]
    bb = [float(r["bump_db"]) for r in s if r["bump_db"] not in ("", None)]
    print(
        f"jets <= {lim} km: n={len(s)} median bump {np.median(bb):.1f} dB, >=6 dB: {sum(b >= 6 for b in bb)}, "
        f"heights {min(r['height_m'] for r in s)}-{max(r['height_m'] for r in s)} m, "
        f"speeds {min(r['gs_ms'] for r in s)}-{max(r['gs_ms'] for r in s)} m/s"
    )

for lim in (2, 3.5, 5, 10):
    s = [r for r in J if r["slant_km"] <= lim]
    print(
        lim,
        dict(Counter(r["type"] for r in s)),
        dict(Counter(r["phase"] for r in s)),
        dict(Counter(r["airport"] for r in s)),
    )
