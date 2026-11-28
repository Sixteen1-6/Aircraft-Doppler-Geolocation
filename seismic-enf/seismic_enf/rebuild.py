"""One call from "grid + time span" to a second-by-second grid-frequency record.

    find channels  ->  probe each for a hum line  ->  download the best  ->  agree  ->  CSV

Nothing is hand-picked: every run asks the public catalogue which channels recorded at that time,
listens to a short sample of each, and keeps the ones whose hum wanders like a grid.
"""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import consensus, fdsn, mseed
from .grids import CONUS_BOX, NOMINAL_HZ, assign_grid
from .track import hum_score, track_on_grid

HARMONICS = (1, 2, 3)        # 60, 120, 180 Hz (or their aliases at the channel's sample rate)
CHUNK_S = 3 * 3600


def cache_dir():
    d = os.environ.get("SEISMIC_ENF_CACHE", os.path.join(os.path.expanduser("~"), ".cache", "seismic-enf"))
    os.makedirs(d, exist_ok=True)
    return d


def _ckey(*parts):
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:16]


def channels_for(grid, t0, t1, log=print):
    """Catalogue of channels on `grid` recording during [t0, t1] (cached per grid and day)."""
    p = os.path.join(cache_dir(), f"catalogue_{grid}_{_ckey(fdsn.iso(t0)[:13], fdsn.iso(t1)[:13])}.json")
    if os.path.exists(p):
        with open(p) as fh:
            return json.load(fh)
    allc = fdsn.catalogue(t0, t1, CONUS_BOX)
    out = [c for c in allc if assign_grid(c["lat"], c["lon"]) == grid]
    log(f"catalogue: {len(allc)} channels in the US recorded then; {len(out)} on {grid}")
    with open(p, "w") as fh:
        json.dump(out, fh)
    return out


CHANNEL_ORDER = {"HHZ": 0, "HNZ": 1, "EHZ": 2}


def _temporary(net):
    """FDSN temporary-deployment codes start with a digit or X, Y, Z (dense, short-lived arrays)."""
    return net[0].isdigit() or net[0] in "XYZ"


def probe_order(chans):
    """Order for probing: permanent networks first, then round-robin across networks so one dense
    array cannot fill the budget, one channel per station before any station's second channel."""
    by_sta = {}
    for c in chans:
        net, sta, _, cha = c["sid"].split(".")
        by_sta.setdefault((net, sta), []).append(c)
    for v in by_sta.values():
        v.sort(key=lambda c: CHANNEL_ORDER.get(c["sid"].split(".")[3], 9))
    out = []
    for rank in range(3):                      # first channel of every station, then the second, ...
        for temp in (False, True):
            nets = {}
            for (net, sta), v in sorted(by_sta.items()):
                if _temporary(net) == temp and len(v) > rank:
                    nets.setdefault(net, []).append(v[rank])
            queues = [list(q) for q in nets.values()]
            while any(queues):
                for q in queues:
                    if q:
                        out.append(q.pop(0))
    return out


def _segments(ch, t0, t1):
    raw = fdsn.fetch(ch, t0 - 10, t1 + 10)   # 10 s overlap so edge frames are complete
    return mseed.read_segments(raw) if raw else []


def probe_one(ch, t0, seconds):
    """Score one channel on a short sample: best harmonic and how grid-like its hum is."""
    try:
        segs = _segments(ch, t0, t0 + seconds)
    except RuntimeError:
        raise
    except Exception as e:   # a malformed record should not stop the scan
        return dict(ch, score=0.0, harmonic=None, error=str(e)[:80])
    best = dict(ch, score=0.0, harmonic=None)
    for h in HARMONICS:
        f, _ = track_on_grid(segs, t0, seconds, h, NOMINAL_HZ)
        s = hum_score(f, NOMINAL_HZ)
        if s > best["score"]:
            best.update(score=round(s, 3), harmonic=h)
    return best


def probe(chans, t0, seconds=600, workers=6, log=print, max_channels=1200):
    """Probe every channel (cached). Returns all results, best first."""
    p = os.path.join(cache_dir(), f"probe_{_ckey(fdsn.iso(t0), seconds, len(chans), max_channels)}.json")
    if os.path.exists(p):
        with open(p) as fh:
            return json.load(fh)
    todo = probe_order(chans)
    if max_channels:
        todo = todo[:max_channels]
    log(f"probing {len(todo)} channels with {seconds // 60} min of data each ({workers} at a time) ...")
    res = []
    with ThreadPoolExecutor(workers) as ex:
        for k, r in enumerate(ex.map(lambda c: probe_one(c, t0, seconds), todo), 1):
            res.append(r)
            if k % 100 == 0:
                log(f"  {k}/{len(todo)} probed, {sum(x['score'] >= 0.5 for x in res)} with a usable hum line")
    res.sort(key=lambda r: -r["score"])
    with open(p, "w") as fh:
        json.dump(res, fh)
    return res


def pick(probed, keep=30, min_score=0.5):
    """Best channel per station (two sensors on one digitiser are not independent), best first."""
    out, seen = [], set()
    for r in probed:
        net, sta = r["sid"].split(".")[:2]
        if r["score"] < min_score or (net, sta) in seen:
            continue
        seen.add((net, sta))
        out.append(r)
        if len(out) >= keep:
            break
    return out


def station_track(ch, t0, n):
    """1 s hum track of one channel for [t0, t0 + n), downloaded in 3 h pieces (cached)."""
    p = os.path.join(cache_dir(), f"track_{ch['sid']}_{ch['harmonic']}_{int(t0)}_{n}.npz")
    if os.path.exists(p):
        return np.load(p)["f"].astype(float)
    f = np.full(n, np.nan)
    for a in range(t0, t0 + n, CHUNK_S):
        b = min(a + CHUNK_S, t0 + n)
        segs = _segments(ch, a, b)
        if segs:
            f[a - t0:b - t0], _ = track_on_grid(segs, a, b - a, ch["harmonic"], NOMINAL_HZ)
    np.savez_compressed(p, f=f.astype(np.float32))
    return f


def rebuild(grid, start, end, out_dir=".", keep=30, probe_s=600, lead_s=1800, workers=6,
            max_channels=1200, log=print):
    """Grid-frequency record for `grid` over [start, end) (UTC datetimes). Writes CSV.gz + JSON."""
    s0, s1 = int(start.timestamp()), int(end.timestamp())
    t0, t1 = s0 - lead_s, s1 + lead_s
    chans = channels_for(grid, t0, t1, log)
    if not chans:
        raise SystemExit(f"no channels on {grid} at that time")
    probed = probe(chans, s0, probe_s, workers, log, max_channels)
    chosen = pick(probed, keep)
    log(f"{len(chosen)} stations kept (best channel per station, hum score >= 0.5): "
        + ", ".join(f"{c['sid']}({c['score']:.2f})" for c in chosen[:12]) + (" ..." if len(chosen) > 12 else ""))
    if len(chosen) < 2:
        raise SystemExit("fewer than 2 stations carry a usable hum line; no record can be checked")
    n = t1 - t0
    log(f"downloading {len(chosen)} stations x {n / 3600:.1f} h ...")
    with ThreadPoolExecutor(workers) as ex:
        tr = list(ex.map(lambda c: station_track(c, t0, n), chosen))
    tracks = {c["sid"]: f for c, f in zip(chosen, tr) if np.isfinite(f).mean() > 0.02}
    res = consensus.build(tracks, log)
    body = slice(lead_s, lead_s + (s1 - s0))
    f, cnt, spr = res["f"][body], res["n_sources"][body], res["spread_mhz"][body]
    q = consensus.quality(cnt)
    cov = float(np.isfinite(f).mean())
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.join(out_dir, f"{grid}_{start:%Y%m%dT%H%M}_{end:%Y%m%dT%H%M}")
    with gzip.open(stem + ".csv.gz", "wt") as fh:
        fh.write("time_utc,f_hz,n_sources,spread_mhz,quality\n")
        for k in range(len(f)):
            if np.isfinite(f[k]):
                ts = dt.datetime.fromtimestamp(s0 + k, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                sp = "" if not np.isfinite(spr[k]) else f"{spr[k]:.2f}"
                fh.write(f"{ts},{f[k]:.6f},{int(cnt[k])},{sp},{q[k]}\n")
    used = {i: d for i, d in res["stations"].items() if d["windows_used"] > 0}
    meta = dict(
        grid=grid, start=start.isoformat(), end=end.isoformat(), coverage=round(cov, 4),
        median_stations=float(np.median(cnt)) if len(cnt) else 0.0,
        channels_on_grid=len(chans), channels_probed=len(probed),
        with_hum=sum(r["score"] >= 0.5 for r in probed), kept=len(chosen), agreement_core=res["core"],
        stations=[dict(c, **res["stations"].get(c["sid"], {})) for c in chosen],
        networks_used=sorted({i.split(".")[0] for i in used}),
        timing="each value is the hum frequency over an 8 s frame centred on that UTC second",
        data="public FDSN archives via the EarthScope federated catalogue; cite each network used",
        built=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    with open(stem + ".json", "w") as fh:
        json.dump(meta, fh, indent=1)
    log(f"{grid}: {cov * 100:.1f}% of seconds covered, median {meta['median_stations']:.0f} agreeing stations "
        f"({len(used)} used) -> {stem}.csv.gz")
    return stem, meta
