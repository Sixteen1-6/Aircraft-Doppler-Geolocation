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
        net, sta = c["sid"].split(".")[:2]
        by_sta.setdefault((net, sta), []).append(c)
    for v in by_sta.values():
        v.sort(key=lambda c: CHANNEL_ORDER.get(c["sid"].split(".")[3], 9))
    out = []
    for rank in range(3):                      # first channel of every station, then the second, ...
        for temp in (False, True):
            nets = {}
            for (net, _sta), v in sorted(by_sta.items()):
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
    except fdsn.DownloadFailed as e:
        return dict(ch, score=0.0, harmonic=None, error=str(e)[:80], failed=True)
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
    """Probe every channel. Returns all results, best first. They are cached, except where a download failed: such a
    channel is asked again the next time."""
    these = _ckey(fdsn.iso(t0), seconds, max_channels, *sorted(c["sid"] for c in chans))
    p = os.path.join(cache_dir(), f"probed_{these}.json")
    res = []
    if os.path.exists(p):
        with open(p) as fh:
            res = json.load(fh)
    todo = probe_order(chans)
    if max_channels:
        todo = todo[:max_channels]
    asked = {r["sid"] for r in res}
    todo = [c for c in todo if c["sid"] not in asked]
    if not todo:
        return res
    log(f"probing {len(todo)} channels with {seconds // 60} min of data each ({workers} at a time) ...")
    with ThreadPoolExecutor(workers) as ex:
        for k, r in enumerate(ex.map(lambda c: probe_one(c, t0, seconds), todo), 1):
            res.append(r)
            if k % 100 == 0:
                log(f"  {k}/{len(todo)} probed, {sum(x['score'] >= 0.5 for x in res)} with a usable hum line")
    res.sort(key=lambda r: -r["score"])
    with open(p, "w") as fh:
        json.dump([r for r in res if not r.get("failed")], fh)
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
    """1 s hum track of one channel for [t0, t0 + n), downloaded in 3 h pieces, and how many of these failed. The track
    is cached if none did."""
    p = os.path.join(cache_dir(), f"hum_{ch['sid']}_{ch['harmonic']}_{int(t0)}_{n}.npz")
    if os.path.exists(p):
        return np.load(p)["f"].astype(float), 0
    f, failed = np.full(n, np.nan), 0
    for a in range(t0, t0 + n, CHUNK_S):
        b = min(a + CHUNK_S, t0 + n)
        try:
            segs = _segments(ch, a, b)
        except fdsn.DownloadFailed:
            failed += 1
            continue
        if segs:
            f[a - t0:b - t0], _ = track_on_grid(segs, a, b - a, ch["harmonic"], NOMINAL_HZ)
    f = f.astype(np.float32)                 # as in the cache, so that a second run gives the same record
    if not failed:
        np.savez_compressed(p, f=f)
    return f.astype(float), failed


def save_tracks(path, t0, ids, rows, lat, lon):
    """Per-station tracks, stored compactly: (f - 60 Hz) in 0.1 mHz steps as int16, -32768 where no hum line.
    The tracker is good to about 1 mHz, so nothing useful is lost. load_tracks() reverses it."""
    n = len(rows[0]) if rows else 0
    q = np.full((len(rows), n), -32768, np.int16)
    for k, f in enumerate(rows):
        ok = np.isfinite(f)
        q[k, ok] = np.clip(np.round((f[ok] - NOMINAL_HZ) * 1e4), -32767, 32767).astype(np.int16)
    np.savez_compressed(path, t0=np.int64(t0), ids=np.array(ids), f_dmhz=q, lat=np.asarray(lat), lon=np.asarray(lon),
                        units="f = 60 + f_dmhz / 1e4 Hz; -32768 = no line")


def load_tracks(path):
    """-> (t0, ids, {id: 1 s array in Hz})."""
    z = np.load(path)
    if "f_dmhz" in z:
        q = z["f_dmhz"]
        F = np.where(q == -32768, np.nan, NOMINAL_HZ + q.astype(float) / 1e4)
    else:                                   # first version: float32 Hz
        F = z["f"].astype(float)
    ids = [str(i) for i in z["ids"]]
    return int(z["t0"]), ids, dict(zip(ids, F))


def rebuild(grid, start, end, out_dir=".", keep=30, probe_s=600, lead_s=1800, workers=6,
            max_channels=1200, log=print, known=()):
    """Grid-frequency record for `grid` over [start, end) (UTC datetimes). Writes CSV.gz + JSON.
    known: stations that agreed on other days (consensus.build)."""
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
    tracks = {c["sid"]: f for c, (f, _) in zip(chosen, tr) if np.isfinite(f).mean() > 0.02}
    if not tracks:
        raise SystemExit("nothing could be had from the stations kept")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.join(out_dir, f"{grid}_{start:%Y%m%dT%H%M}_{end:%Y%m%dT%H%M}")
    # Keep the evidence: every downloaded station's 1 s hum track (float32, NaN where no line), so the record
    # can be audited or rebuilt later with consensus.build() and no download at all.
    ids = sorted(tracks)
    pos = {c["sid"]: (c["lat"], c["lon"]) for c in chosen}
    save_tracks(stem + ".tracks.npz", t0, ids, [tracks[i] for i in ids],
                [pos[i][0] for i in ids], [pos[i][1] for i in ids])
    meta = dict(
        grid=grid, start=start.isoformat(), end=end.isoformat(), coverage=0.0, median_stations=0.0,
        channels_on_grid=len(chans), channels_probed=len(probed),
        with_hum=sum(r["score"] >= 0.5 for r in probed), kept=len(chosen), agreement_core=[],
        failed_downloads=sum(r.get("failed", False) for r in probed) + sum(failed for _, failed in tr),
        stations=chosen, networks_used=[],
        timing="each value is the hum frequency over an 8 s frame centred on that UTC second",
        data="public FDSN archives via the EarthScope federated catalogue; cite each network used", built="")
    return stem, _write(stem, t0, tracks, known, meta, log)


def rebuild_offline(stem, known=(), log=print):
    """Writes the record `stem` (a path without its ending) again from its saved tracks and its JSON file, with today's
    rules of agreement. Needs no network."""
    with open(stem + ".json") as fh:
        meta = json.load(fh)
    t0, _, tracks = load_tracks(stem + ".tracks.npz")
    return _write(stem, t0, tracks, known, meta, log)


def _write(stem, t0, tracks, known, meta, log):
    """Lets the stations agree on a record, and writes CSV.gz + JSON. Returns `meta` with what came out of it."""
    res = consensus.build(tracks, log, known)
    s0, s1 = (int(dt.datetime.fromisoformat(meta[k]).timestamp()) for k in ("start", "end"))
    body = slice(s0 - t0, s1 - t0)
    f, cnt, spr = res["f"][body], res["n_sources"][body], res["spread_mhz"][body]
    q = consensus.quality(cnt)
    with gzip.open(stem + ".csv.gz", "wt") as fh:
        fh.write("time_utc,f_hz,n_sources,spread_mhz,quality\n")
        for k in range(len(f)):
            if np.isfinite(f[k]):
                ts = dt.datetime.fromtimestamp(s0 + k, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                sp = "" if not np.isfinite(spr[k]) else f"{spr[k]:.2f}"
                fh.write(f"{ts},{f[k]:.6f},{int(cnt[k])},{sp},{q[k]}\n")
    used = [i for i, d in res["stations"].items() if d["windows_used"] > 0]
    meta = dict(meta, coverage=round(float(np.isfinite(f).mean()), 4),
                median_stations=float(np.median(cnt)) if len(cnt) else 0.0, agreement_core=res["core"],
                stations=[dict(c, **res["stations"].get(c["sid"], {})) for c in meta["stations"]],
                networks_used=sorted({i.split(".")[0] for i in used}),
                built=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    with open(stem + ".json", "w") as fh:
        json.dump(meta, fh, indent=1)
    log(f"{meta['grid']}: {meta['coverage'] * 100:.1f}% of seconds covered, median {meta['median_stations']:.0f} "
        f"agreeing stations ({len(used)} used) -> {stem}.csv.gz")
    return meta


def recheck(tracks_path, record_path, log=print, known=()):
    """Rebuild a record offline from its saved per-station tracks and compare it with the saved record.
    Needs no network: this is how a record stays checkable after the archives change or close."""
    from .compare import load
    t0, ids, tracks = load_tracks(tracks_path)
    res = consensus.build(tracks, log, known)
    saved = load(record_path)
    n = len(res["f"])
    got = {t0 + k: res["f"][k] for k in range(n) if np.isfinite(res["f"][k])}
    both = sorted(set(saved) & set(got))
    d = np.array([got[t] - saved[t] for t in both]) * 1000
    if not len(d):
        return dict(stations=len(ids), seconds_in_saved_record=len(saved), seconds_rebuilt_in_span=0)
    return dict(stations=len(ids), seconds_in_saved_record=len(saved), seconds_rebuilt_in_span=len(both),
                share_within_0p2_mhz=round(float(np.mean(np.abs(d) <= 0.2)), 4),
                median_abs_diff_mhz=round(float(np.median(np.abs(d))), 3),
                p99_abs_diff_mhz=round(float(np.percentile(np.abs(d), 99)), 3),
                max_abs_diff_mhz=round(float(np.max(np.abs(d))), 3),
                note="tracks are stored in 0.1 mHz steps; where two stations nearly tie, the weighted median can "
                     "pick the other one, which moves that second by a few mHz")
