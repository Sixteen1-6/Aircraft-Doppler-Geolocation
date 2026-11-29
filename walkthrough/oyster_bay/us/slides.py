"""Slide deck for one run: from every flight over the US that day, step by step, down to one spot.

    python slides.py --logs LOGPREFIX [--key ANSWER_KEY.json] --out DIR [--pdf]
    (RECORDING=recordings/<name> and WALK_DATA as for the steps; LOGPREFIX as for trace_report.py)

Writes DIR/index.html (one slide at a time: arrow keys, the buttons or the step list; #N in the address opens
slide N), DIR/<name>-slides.html (the same deck as one self-contained file), DIR/fig/*.png, DIR/run.kml (the
answer, the finalists and both planes' 3-D paths, for Google Earth) and, with --pdf, DIR/slides.pdf. Every slide
names what it read, what it wrote and the code that did it
(click "code"). Nothing is recomputed except the drawings: the numbers come from the run's own outputs.

Maps are drawn on cached Esri web tiles (Light Gray Canvas for the US maps, Topographic for the region and the
streets, World Imagery for the satellite close-up), credited on each map. An answer key with "private": true
is never drawn on a map. Decks belong in the data folder, not the repository: a correct answer for a
volunteer's recording is their location.
"""
import argparse
import base64
import html
import io
import math
import os
import re
import urllib.request
import zipfile
from pathlib import Path

import matplotlib
import numpy as np

import by_hand
import common
import trace_report as tr
from common import CFG, REC, REPO, WORK

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

from afg import audio
from afg.tracks import Flights, Resampled

US, AFG = tr.US, tr.AFG / "afg"
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
TILES = {"light": (ESRI.format("Canvas/World_Light_Gray_Base"),
                   "Basemap: Esri, HERE, Garmin, © OpenStreetMap contributors, and the GIS user community"),
         "streets": (ESRI.format("World_Topo_Map"),
                     "Basemap: Esri, HERE, Garmin, USGS, © OpenStreetMap contributors, and the GIS user community"),
         "sat": (ESRI.format("World_Imagery"),
                 "Imagery: Esri, Maxar, Earthstar Geographics, and the GIS user community")}
UA = {"User-Agent": "aircraft-doppler-geolocation research (non-commercial)"}
RM = 6378137.0
CONUS_BOX = (24.0, 50.0, -125.0, -66.0)                  # lat0, lat1, lon0, lon1
CLASSES = ("jet", "prop", "rotor", "unknown")
D = lambda p: "$WALK_DATA/" + os.path.relpath(p, common.DATA)
Rp = lambda p: os.path.relpath(p, REPO)


# ---------------------------------------------------------------- maps on web tiles

def merc(lat, lon):
    lat = np.clip(np.asarray(lat, float), -85, 85)
    return RM * np.radians(np.asarray(lon, float)), RM * np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


def tile(style, z, x, y):
    p = common.DATA / "tiles" / style / f"{z}_{x}_{y}"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        url = TILES[style][0].format(z=z, x=x, y=y)
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read())
    return np.asarray(Image.open(io.BytesIO(p.read_bytes())).convert("RGB"), float) / 255.0


def tile_y(lat, n):
    la = math.radians(lat)
    return int((1 - math.log(math.tan(la) + 1 / math.cos(la)) / math.pi) / 2 * n)


def basemap(ax, lat0, lat1, lon0, lon1, style="light", max_tiles=40):
    """Web-map tiles covering the box, drawn in Web Mercator metres; the axes are set to the box."""
    z = 19
    while z > 1:
        n = 2 ** z
        tx0, tx1 = int((lon0 + 180) / 360 * n), int((lon1 + 180) / 360 * n)
        ty0, ty1 = tile_y(lat1, n), tile_y(lat0, n)
        if (tx1 - tx0 + 1) * (ty1 - ty0 + 1) <= max_tiles:
            break
        z -= 1
    img = np.concatenate([np.concatenate([tile(style, z, x, y) for x in range(tx0, tx1 + 1)], axis=1)
                          for y in range(ty0, ty1 + 1)], axis=0)
    lonw, lone = tx0 / n * 360 - 180, (tx1 + 1) / n * 360 - 180
    latn = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * ty0 / n))))
    lats = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty1 + 1) / n))))
    xw, xe = merc([0, 0], [lonw, lone])[0]
    ys, yn = merc([lats, latn], [0, 0])[1]
    ax.imshow(img, extent=[xw, xe, ys, yn], interpolation="bilinear", zorder=0)
    x0, x1 = merc([0, 0], [lon0, lon1])[0]
    y0, y1 = merc([lat0, lat1], [0, 0])[1]
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.text(0.995, 0.005, TILES[style][1], transform=ax.transAxes, ha="right", va="bottom", fontsize=6,
            color="white" if style == "sat" else "#333")
    return z


def scalebar(ax, lat, km, style):
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    m = km * 1000 / math.cos(math.radians(lat))          # Mercator metres per ground metre grow as 1/cos(lat)
    xs, ys = x1 - 0.04 * (x1 - x0) - m, y0 + 0.06 * (y1 - y0)          # bottom right, above the credit line
    col = "white" if style == "sat" else "black"
    ax.plot([xs, xs + m], [ys, ys], "-", color=col, lw=3, zorder=6)
    ax.text(xs + m / 2, ys + 0.015 * (y1 - y0), f"{km:g} km", color=col, ha="center", fontsize=8, weight="bold",
            zorder=6)


def map_fig(path, title, box, layers=(), lines=(), style="light", km=None):
    """layers: dicts of lat, lon and scatter options; lines: (lat, lon, colour, label)."""
    fig, ax = plt.subplots(figsize=(9.6, 6.0) if box == CONUS_BOX else (8.0, 6.0))
    basemap(ax, *box, style=style)
    for la, lo, col, lab in lines:
        x, y = merc(la, lo)
        ax.plot(x, y, "-", color=col, lw=1.8, label=lab, zorder=2)
    for lay in layers:
        lay = dict(lay)
        x, y = merc(lay.pop("lat"), lay.pop("lon"))
        lay.setdefault("s", 4)
        lay.setdefault("linewidths", 0)
        ax.scatter(x, y, zorder=lay.pop("zorder", 3), rasterized=True, **lay)
    if km:
        scalebar(ax, (box[0] + box[1]) / 2, km, style)
    ax.set_title(title)
    if any(lay.get("label") for lay in layers) or any(ln[3] for ln in lines):
        leg = ax.legend(loc="lower left", fontsize=7, framealpha=.9)
        for h in leg.legend_handles:                      # same size in the legend whatever the size on the map
            if hasattr(h, "set_sizes"):
                h.set_sizes([30])
    fig.savefig(path)
    plt.close(fig)


def fig_detections(view, boxes, verdicts, events, hold, out):
    """The steady-tone view with every detection box: green kept as a fly-over, dotted grey dropped."""
    fig, ax = plt.subplots(figsize=(9.6, 5.4))
    tr.spec_crop(ax, view, 0, float(view["duration"]), 40, 420)
    for b in boxes:
        keep = verdicts.get((round(b["core_t0"]), round(b["core_t1"])), "").startswith("KEEP")
        ax.add_patch(plt.Rectangle((b["core_t0"], b["fmin"]), b["core_t1"] - b["core_t0"], b["fmax"] - b["fmin"],
                                   fill=False, lw=1.1 if keep else 0.6, ls="-" if keep else ":",
                                   ec="#7cf2a7" if keep else "#bbbbbb"))
    for k, e in enumerate(events, 1):
        ax.annotate(f"E{k}", (e["fit"]["t_cpa_rx"], 405), color="#fb8761", ha="center", fontsize=10, weight="bold")
    for k, h in enumerate(hold, 1):
        ax.annotate(f"H{k}", (h, 390), color="#5ee0ff", ha="center", fontsize=9, weight="bold")
    ax.set_title("detections on the steady-tone view: green kept as fly-overs, dotted grey dropped")
    fig.savefig(out)
    plt.close(fig)


def box_around(lat, lon, half_km, aspect=1.33):
    dlat = half_km / 111.32
    dlon = half_km * aspect / (111.32 * math.cos(math.radians(lat)))
    return lat - dlat, lat + dlat, lon - dlon, lon + dlon


# ---------------------------------------------------------------- every position of the day, thinned

def _read_exact(fh, n):
    parts, got = [], 0
    while got < n:
        b = fh.read(n - got)
        if not b:
            break
        parts.append(b)
        got += len(b)
    return b"".join(parts)


def us_sample(n_keep=400_000):
    """Every n-th ADS-B position of the day over the US, with its aircraft's class. Streamed from the cache's
    pts array (it is GBs once loaded) and saved, so each date is read once."""
    out = common.DATA / "us" / f"usmap_{common.DATE}.npz"
    if out.exists():
        with np.load(out) as f:
            return {k: f[k] for k in f.files}
    from flyloc import adsb
    path = adsb.cache_path(common.DATE, common.CONUS)
    with np.load(path, allow_pickle=False) as f:
        start, typ, cat = f["start"], f["type"], f["cat"]
    table = adsb.type_table()
    cls_air = np.array([CLASSES.index(adsb.classify(str(t), str(c), table)) for t, c in zip(typ, cat)], np.int8)
    lat, lon, row = [], [], []
    with zipfile.ZipFile(path) as zf, zf.open("pts.npy") as fh:
        major, _ = np.lib.format.read_magic(fh)
        shape, fortran, dtype = (np.lib.format.read_array_header_1_0 if major == 1
                                 else np.lib.format.read_array_header_2_0)(fh)
        assert not fortran
        n, ncol = shape
        step = max(1, n // n_keep)
        chunk = max(step, 1_000_000 // step * step)
        i = 0
        while i < n:
            m = min(chunk, n - i)
            a = np.frombuffer(_read_exact(fh, m * ncol * dtype.itemsize), dtype).reshape(m, ncol)
            sel = np.arange(0, m, step)
            lat.append(a[sel, 1].astype(np.float32))
            lon.append(a[sel, 2].astype(np.float32))
            row.append(i + sel)
            i += m
    row = np.concatenate(row)
    air = np.searchsorted(start, row, side="right") - 1
    d = {"lat": np.concatenate(lat), "lon": np.concatenate(lon), "cls": cls_air[air], "n_pts": np.int64(n),
         "n_air": np.int64(start.size), "air_by_class": np.bincount(cls_air, minlength=4)}
    np.savez(out, **d)
    return d


# ---------------------------------------------------------------- Google Earth file

def kml(path, ans, finals, R, label):
    def pm(name, lat, lon, desc="", style="fin"):
        return (f"<Placemark><name>{html.escape(name)}</name><description>{html.escape(desc)}</description>"
                f"<styleUrl>#{style}</styleUrl><Point><coordinates>{lon:.6f},{lat:.6f},0</coordinates></Point></Placemark>")
    parts = []
    # KML colours are aabbggrr: orange for E1, blue for E2
    planes = ((ans["fid1"], ans["t1_cpa"], "ff6187fb"), (ans["fid2"], ans["t2_cpa"], "ffdb6f2a"))
    for k, (fid, tc, col) in enumerate(planes):
        a, b = R.flight_slice(fid, tc - 600, tc + 600)
        coords = " ".join(f"{lo:.6f},{la:.6f},{h:.0f}" for la, lo, h in zip(R.lat[a:b:5], R.lon[a:b:5], R.h[a:b:5]))
        parts.append(f"<Placemark><name>E{k + 1}: {html.escape(ans[f'flight{k + 1}'])}</name>"
                     f"<Style><LineStyle><color>{col}</color><width>3</width></LineStyle></Style>"
                     f"<LineString><extrude>1</extrude><altitudeMode>absolute</altitudeMode>"
                     f"<coordinates>{coords}</coordinates></LineString></Placemark>")
    fins = "".join(pm(f"#{i + 1}", r["lat"], r["lon"],
                      f"{r['flight1']} + {r['flight2']}, audio score {r['total']:.2f}, "
                      f"hold-out evidence {r.get('holdout_evidence', 0):.1f}") for i, r in enumerate(finals))
    start = np.datetime64(int(round(ans["rec_start_utc"])), "s")
    doc = ('<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
           f"<name>{html.escape(CFG['name'])}</name>"
           '<Style id="ans"><IconStyle><color>ff6187fb</color><scale>1.4</scale></IconStyle></Style>'
           '<Style id="fin"><IconStyle><color>ff5c1f7a</color><scale>0.8</scale></IconStyle></Style>'
           + pm(label, ans["lat"], ans["lon"], f"recording start {start} UTC", "ans")
           + f"<Folder><name>both planes, 10 min either side of closest approach</name>{''.join(parts)}</Folder>"
           + f"<Folder><name>the {len(finals)} finalists</name>{fins}</Folder></Document></kml>")
    Path(path).write_text(doc)


# ---------------------------------------------------------------- the deck

def S(title, figure=None, text=(), eqs=(), nums=(), reads=(), writes=(), code=(), note=None, stack=False,
      hand=False):
    """One slide. stack=True puts a wide figure above the text instead of beside it; hand=True marks a slide that
    works one step through with this run's numbers."""
    return dict(title=title, figure=figure, text=[t for t in text if t], eqs=list(eqs), nums=list(nums),
                reads=list(reads), writes=list(writes), code=list(code), note=note, stack=stack, hand=hand)


def H_(title, worked, reads=(), code=()):
    """A "by hand" slide from one of by_hand's results: full width, no figure (the slide before it has one)."""
    return S(title, None, worked["text"], worked["eqs"], worked["rows"], reads=reads, code=code, hand=True)


def quiet_by_hand(cross, ans, evs):
    """The recording's clock from the crossing, the quiet stretches on it, and this pair's count of planes that
    should have been heard."""
    t0 = cross["t0"]
    quiet = common.quiet_intervals(evs)
    rows = [(f"quiet {a:.0f}-{b:.0f} s", f"UTC {by_hand.clock(t0 + a)} to {by_hand.clock(t0 + b)}") for a, b in quiet]
    checked = WORK / "pairs_checked.npz"
    if checked.exists():
        Z = np.load(checked)
        near = ((np.abs(Z["t_a"] - ans["t1_cpa"]) < 30) & (np.abs(Z["t_b"] - ans["t2_cpa"]) < 30)
                & (common.dist_m(Z["lat"], Z["lon"], ans["lat"], ans["lon"]) < 3000))
        if near.any():
            j = int(np.flatnonzero(near)[0])
            off = common.dist_m(Z["lat"][j], Z["lon"][j], ans["lat"], ans["lon"])
            rows.append(("this pair in step 3", f"{int(Z['quiet_violations'][j])} planes inside 3 km while quiet "
                                                f"(its step-2 spot is {off:.0f} m from the answer)"))
    eqs = [by_hand.T(r"T_0=t_A+\frac{d_A}{c}-t_\mathrm{E1}=\text{«t0» UTC},"
                     r"\qquad t_\mathrm{UTC}=T_0+t_\mathrm{rec}", t0=by_hand.clock(t0)),
           r"\text{out if, for any other propeller plane, } \lVert\mathbf p(t)-\mathbf m\rVert\le 3\ \mathrm{km}"
           r"\text{ at a } t_\mathrm{UTC} \text{ inside a quiet stretch}"]
    text = ["The pair fixes the clock: plane A's closest approach is heard at E1's moment, so the recording started "
            "at T0. Each quiet stretch of the recording is then a window of real time, and every other propeller "
            "plane's position in that window is checked against the spot."]
    return S("7 · The quiet check on this pair's clock", None, text, eqs, rows, reads=[D(checked)],
             code=[tr.func_src(US / "common.py", "quiet_intervals")], hand=True)


def standalone(page, out):
    """The deck as one file to download and double-click: every figure inlined as a data URI and MathJax inlined,
    so it needs no folder beside it and no network (only the web fonts fall back)."""
    def inline(m):
        return 'src="data:image/png;base64,' + base64.b64encode((out / m.group(1)).read_bytes()).decode() + '"'
    page = re.sub(r'src="(fig/[^"]+\.png)"', inline, page)
    mj = out / "mathjax.js"
    if mj.exists():
        page = page.replace('<script src="mathjax.js"></script>',
                            "<script>" + mj.read_text().replace("</script", "<\\/script") + "</script>")
    return page


def render(title, subtitle, slides):
    out, idx = [], []
    for i, s in enumerate(slides):
        fig = ""
        if s["figure"]:
            fig = f'<div class="fig"><img src="fig/{s["figure"]}" alt="{html.escape(s["title"])}"></div>'
        side = ("".join(f"<p>{t}</p>" for t in s["text"])
                + "".join(f'<div class="eq">\\[{html.escape(e, quote=False)}\\]</div>' for e in s["eqs"])
                + (("<table>" + "".join(f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>"
                                        for k, v in s["nums"]) + "</table>") if s["nums"] else "")
                + (f'<div class="note">{s["note"]}</div>' if s["note"] else ""))
        trace = ""
        if s["reads"] or s["writes"] or s["code"]:
            io_ = []
            if s["reads"]:
                io_.append("<b>reads</b> " + ", ".join(f"<code>{html.escape(x)}</code>" for x in s["reads"]))
            if s["writes"]:
                io_.append("<b>writes</b> " + ", ".join(f"<code>{html.escape(x)}</code>" for x in s["writes"]))
            code = ""
            if s["code"]:
                src = "".join(f'<h4><code>{html.escape(p)}:{ln}</code></h4><pre><code>{html.escape(t)}</code></pre>'
                              for p, ln, t in s["code"])
                code = (f'<details class="code"><summary>code ({len(s["code"])})</summary><div class="src">{src}</div>'
                        "</details>")
            trace = f'<footer><div class="io">{" · ".join(io_)}</div>{code}</footer>'
        cls = "body" + ("" if s["figure"] else " solo") + (" stack" if s["stack"] else "")
        tag = '<span class="hand">by hand</span>' if s["hand"] else ""
        out.append(f'<section class="slide{" worked" if s["hand"] else ""}" id="s{i + 1}"><header>'
                   f'<h2>{tag}{html.escape(s["title"])}</h2>'
                   f'<span class="no">{i + 1} / {len(slides)}</span></header>'
                   f'<div class="{cls}">{fig}<div class="side">{side}</div></div>{trace}</section>')
        idx.append(f'<option value="{i}">{i + 1}. {html.escape(s["title"])}</option>')
    return (DECK.replace("{{TITLE}}", html.escape(title)).replace("{{SUB}}", html.escape(subtitle))
            .replace("{{SLIDES}}", "\n".join(out)).replace("{{INDEX}}", "".join(idx)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True)
    ap.add_argument("--key")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pdf", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "fig").mkdir(parents=True, exist_ok=True)
    F = lambda name: out / "fig" / name
    L = tr.logs(a.logs)
    key = common.read_json(a.key) if a.key else None
    show_truth = key is not None and not key.get("private")
    spec = audio.load_spec(REPO / CFG["spec"])
    view = audio.steady_view(spec, 20.0)
    evs, _, _ = common.events()
    ev_full = [tr.load_event(p) for p in CFG["events"]]
    hol_full = [tr.load_event(h["fit"]) for h in CFG.get("holdouts", []) if h.get("fit")]
    boxes_path = REPO / "work" / f"{CFG['name']}.boxes.json"
    boxes = common.read_json(boxes_path)
    picks = re.findall(r"\s+c\d+ box (\d+)-(\d+) s.*?heard closest ([\d.]+) s, (\d+) m/s, (\d+) m, f0 ([\d.]+) Hz, "
                       r"residual ([\d.]+) Hz -> (.*)", L["pick"])
    verdicts = {(int(p[0]), int(p[1])): p[7] for p in picks}
    P, Q = dict(np.load(WORK / "pairs.npz")), dict(np.load(WORK / "pairs_quiet.npz"))
    Cz = dict(np.load(WORK / "coarse.npz"))
    H = common.read_json(WORK / "holdout.json")
    finals = H["candidates"]
    fin_idx = H.get("finalists", [])
    located = H["verdict"].startswith("located")
    ans = finals[fin_idx[0]] if fin_idx else finals[0]
    if located:
        ans_short = ans_name = "answer"
    elif fin_idx:                         # several finalists tied on hold-out evidence: show the first, say so
        ans_short = f"finalist #{fin_idx[0] + 1}"
        ans_name = f"{ans_short} (tied with {len(fin_idx) - 1} more, not confirmed)"
    else:
        ans_short, ans_name = "best by audio", "best by audio (not confirmed)"
    ans_v, ans_v_name = ans, ans_name                     # the verdict's answer
    if ans.get("search_dir"):
        # v3: the answer came from another search (another pair of fly-overs). The deck walks through the primary
        # search's steps, so its worked examples follow the primary search's best finalist; the verdict shows both.
        prim = [r for r in finals if not r.get("search_dir")]
        ans = max(prim, key=lambda r: (r.get("holdout_evidence", 0.0), r["total"]))
        ans_short = "primary search's best finalist"
        ans_name = (f"{ans_short} (the verdict's {ans_v_name} came from search "
                    f"{'+'.join(ans_v['search_events'])})")
    # v4: step 6 (the traffic check) gives the verdict. Its answer is a hypothesis of one search's ranked.json; the
    # deck's worked examples follow it when it came from the primary search, else the primary's best finalist.
    T, tb = tr.traffic()
    verdict = T["verdict"] if T is not None else H["verdict"]
    if tb is not None:
        located = verdict.startswith("located")
        sdir = (CFG.get("searches") or [{"dir": ""}])[tb["search"]]["dir"]
        ranked = common.read_json(WORK / sdir / "ranked.json" if sdir else WORK / "ranked.json")
        hyp = next((r for r in ranked if (r["hex1"], r["hex2"]) == (tb["hex1"], tb["hex2"])
                    and abs(r["lat"] - tb["lat"]) < 1e-9 and abs(r["lon"] - tb["lon"]) < 1e-9), None)
        if hyp is None:                   # v4.1: a candidate from further down the coarse ranking (not in ranked.json)
            hyp = {k: tb[k] for k in ("lat", "lon", "elev", "rec_start_utc", "fid1", "fid2", "t1_cpa", "t2_cpa",
                                      "scales", "events", "flight1", "flight2", "hex1", "hex2")}
            hyp["total"] = tb["audio_score"]
            if "delta" in tb:             # an older traffic.json has no "delta": by_hand.curve then derives it
                hyp["delta"] = tb["delta"]
        ans_v = dict(hyp, search_dir=sdir, search_events=tb["search_events"])
        ans_v_name = ("answer" if located else "best candidate (flagged: could be luck)" if T["answers"]
                      else "best candidate (not confirmed)")
        if not sdir:
            ans, ans_name = ans_v, ans_v_name
            ans_short = "answer" if located else "best candidate"
        else:
            prim = [r for r in finals if not r.get("search_dir")]
            ans = max(prim, key=lambda r: (r.get("holdout_evidence", 0.0), r["total"]))
            ans_short = "primary search's best finalist"
            ans_name = f"{ans_short} (the verdict's {ans_v_name} came from search {'+'.join(tb['search_events'])})"
    # the reported spot and start: step 6's final fit when there is one
    final = (tb or {}).get("answer") or {"lat": ans_v["lat"], "lon": ans_v["lon"],
                                         "rec_start_utc": (tb or ans_v).get("rec_start_refined_utc",
                                                                           ans_v["rec_start_utc"])}
    R = Resampled(Flights(WORK / "tracks_pairs.npz"), dt=1.0)
    Rv = R if not ans_v.get("search_dir") else Resampled(Flights(WORK / ans_v["search_dir"] / "tracks_pairs.npz"),
                                                         dt=1.0)
    utc_ms = lambda s: str(np.datetime64(int(round(s * 1000)), "ms")).replace("T", " ") + " UTC"
    score_spec = audio.steady_view(spec, float(CFG.get("score_steady", 0.0)))     # what step 4 scored on
    rec_files = [Rp(REC / "config.json")] + [Rp(REC / p) for p in CFG["events"]]
    utc = lambda s: str(np.datetime64(int(round(s)), "s")).replace("T", " ") + " UTC"
    g_km = (lambda r: common.dist_m(key["lat"], key["lon"], r["lat"], r["lon"]) / 1000) if key else None
    short = lambda r: f"{r['flight1'].split('/')[2]} + {r['flight2'].split('/')[2]}"
    n_pieces = tr.num(r"(\d+) propeller/unknown flight pieces", L["pairs"], int)
    fast = re.search(r"fast enough: (\d+) samples \((\d+) pieces\) for E1, (\d+) \((\d+)\) for E2", L["pairs"])
    n_spots = tr.num(r"(\d+) spots", L["score"], int)
    n_near = tr.num(r"(\d+) nearby sample pairs", L["pairs"], int, 0)
    adsb_cache = D(common.DATA / "adsb") + "/…/region_*.npz"
    us = None
    try:
        us = us_sample()
    except Exception as e:                                # no cache for the day: the deck still works
        print(f"no US positions sample: {e}")
    deck = []

    # ---- the query and the result
    head = [("audio", f"{CFG['name']} ({CFG['rec_len'] / 60:.0f} min)"),
            ("UTC date (the only other input)", CFG["date"]), ("verdict", verdict)]
    if tb is not None:
        head += [(ans_v_name, f"{final['lat']:.5f}, {final['lon']:.5f}"),
                 ("recording started", utc_ms(final["rec_start_utc"])),
                 (f"planes heard as {' and '.join(tb['search_events'])}", f"{tb['flight1']} and {tb['flight2']}"),
                 ("other aircraft found in the recording there",
                  f"{sum(q['confirmed'] for q in tb['passes'])} of {tb['n_tests']} predicted passes")]
    else:
        head += [(ans_name, f"{ans['lat']:.5f}, {ans['lon']:.5f}"), ("recording started", utc(ans["rec_start_utc"])),
                 ("plane heard as E1", ans["flight1"]), ("plane heard as E2", ans["flight2"])]
    if key:
        head.append(("graded against the answer key", f"{g_km(final):.2f} km from the truth"))
    deck.append(S(f"Where was this recorded? {CFG['name']}", None, [
        "Input: a recording and the UTC date it was made. Nothing else: no region, no time of day.",
        "Method: a plane's engine tone slides down in pitch as it flies past (Doppler). The shape of each slide fixes "
        "the plane's speed and closest distance, and its moment fixes when. Every flight over the US that day is "
        "tested against that, until one spot is left.",
        "Each slide is one step: what goes in, what comes out, the maths, and (click <b>code</b> at the bottom) the "
        "code that did it."], nums=head))

    # ---- what ran, in order
    steps = [("spectrogram", "afg_cli.py spectrogram", "the audio file", Rp(REPO / CFG["spec"]),
              f"{spec['t'].size:,} slices × {spec['f'].size:,} pitches"),
             ("find fly-overs", "pick_events.py", Rp(REPO / CFG["spec"]), Rp(REC / "config.json") + ", E*/H*.json",
              f"{len(boxes)} detections, {sum(v.startswith('KEEP') for v in verdicts.values())} kept"),
             ("flights", "step1_extract.py", f"adsb.lol, {common.DATE}", adsb_cache,
              f"{int(us['n_air']):,} aircraft" if us else "-"),
             ("pairs", "step2_pairs.py", "fly-overs + flights", D(WORK / "pairs.npz"), f"{len(P['lat']):,} pairs"),
             ("quiet check", "step3_quiet.py", "pairs + flights", D(WORK / "pairs_quiet.npz"),
              f"{len(Q['lat']):,} pairs"),
             ("score on audio", "step4_score.py", "quiet pairs + spectrogram", D(WORK / "ranked.json"),
              f"{n_spots or 0:,} spots → {len(finals)} finalists"),
             ("hold-out check", "step5_holdout.py", "finalists + hold-outs", D(WORK / "holdout.json"),
              H["verdict"] + (" (cross-check only)" if T is not None else ""))]
    if len(CFG.get("searches") or []) > 1:
        steps.insert(6, ("other searches", "steps 2-4 again", "other pairs of fly-overs",
                         D(WORK) + "/S*/ranked.json",
                         "; ".join("+".join(x["events"]) for x in CFG["searches"][1:])))
    if T is not None:
        steps.append(("traffic check", "step6_traffic.py", "all searches' candidates + flights + spectrogram",
                      D(WORK / "traffic.json"), T["verdict"]))
    logs = D(a.logs) if str(Path(a.logs).resolve()).startswith(str(common.DATA)) else a.logs
    deck.append(S("What ran, in order", None, [
        "<table class='steps'><tr><th>step</th><th>script</th><th>reads</th><th>writes</th><th>result</th></tr>"
        + "".join(f"<tr><td>{html.escape(s1)}</td><td><code>{html.escape(s2)}</code></td><td>{html.escape(s3)}</td>"
                  f"<td><code>{html.escape(s4)}</code></td><td>{html.escape(s5)}</td></tr>"
                  for s1, s2, s3, s4, s5 in steps)
        + "</table>",
        f"Logs of this run: <code>{html.escape(logs)}.*.log</code>. Scripts are in "
        "<code>walkthrough/oyster_bay/us/</code>; afg's functions in <code>audio-flyover-geolocation/…/afg/</code>."]))

    # ---- the funnel
    counts = [(f"aircraft over the US on {common.DATE}", int(us["n_air"]) if us else None),
              ("propeller/unknown flight pieces", n_pieces),
              ("flight pairs that fit both fly-overs", len(P["lat"])),
              ("pairs passing the quiet check", len(Q["lat"])),
              ("best pairs refined on the audio", min(common.TOP_PAIRS, len(Q["lat"]))),
              ("finalists given the hold-out check", len(finals)),
              ("candidates of all searches given the traffic check", len(T["candidates"]) if T is not None else None),
              ("answer", 1 if located else None)]
    counts = [(k, v) for k, v in counts if v]
    fig, ax = plt.subplots(figsize=(9.6, 5.0))
    y = np.arange(len(counts))[::-1]
    ax.barh(y, [v for _, v in counts], color="#fb8761")
    ax.set_xscale("log")
    ax.set_yticks(y, [k for k, _ in counts])
    for yy, (_, v) in zip(y, counts):
        ax.text(v * 1.2, yy, f"{v:,}", va="center", fontsize=9)
    ax.set_xlim(0.8, max(v for _, v in counts) * 8)
    ax.set_xlabel("how many are left (log scale)")
    ax.set_title("from every flight to one spot")
    fig.savefig(F("funnel.png"))
    plt.close(fig)
    deck.append(S("The funnel", "funnel.png", [
        "Each step throws out the plane pairs and places that cannot have made this recording.",
        "Geometry and timing do most of the work. The audio decides at the end: first by how bright the predicted "
        "curves are, then " + ("by whether the other aircraft the archive predicts at each candidate are in the "
                               "recording (step 6)." if T is not None else "by fly-overs the search never saw."),
        "" if located else ("<b>No confirmed answer:</b> the traffic check could not single out one candidate."
                            if T is not None else
                            "<b>No answer:</b> the hold-out check could not single out one finalist.")]))

    # ---- 1 spectrogram
    tr.fig_overview(spec, view, boxes, verdicts, [e for e, _ in ev_full], common.HOLDOUT_S, F("overview.png"))
    deck.append(S("1 · The recording as a picture (spectrogram)", "overview.png", [
        "The audio is cut into 1 s slices every 0.2 s; a Fourier transform measures each slice's strength at every "
        "pitch, 0.24 Hz apart.",
        "Every pitch row has its usual level subtracted, so brightness means dB above normal.",
        "Bottom: tones holding one pitch for more than ~10 s (engines, pumps) are removed too; a plane's sweep "
        "survives."],
        [r"X_m[k]=\sum_n x[mH+n]\,w[n]\,e^{-2\pi i kn/N_\mathrm{FFT}}",
         r"W_m[k]=10\log_{10}|X_m[k]|^2-\operatorname{med}_{120\,\mathrm s}(\cdot)-\operatorname{med}_k(\cdot)",
         r"S_m[k]=W_m[k]-\max\big(0,\operatorname{med}_{\pm10\,\mathrm s}W[k]\big)"],
        [("slices", f"{spec['t'].size:,}"), ("pitch rows", f"{spec['f'].size:,}"),
         ("length", f"{float(spec['duration']):.0f} s")],
        reads=["the audio file"], writes=[Rp(REPO / CFG["spec"])],
        code=[tr.func_src(AFG / "audio.py", n) for n in ("stft_power", "whiten", "remove_steady")], stack=True))
    deck.append(H_("1 · The picture's grid and one pixel", by_hand.spectrogram(spec, ev_full[0][0]["fit"]),
                   reads=[Rp(REPO / CFG["spec"])], code=[tr.func_src(US / "by_hand.py", "spectrogram")]))

    # ---- 2 detections and picks
    fig_detections(view, boxes, verdicts, [e for e, _ in ev_full], common.HOLDOUT_S, F("detections.png"))
    rows = [(f"{float(p[2]):.0f} s", f"{p[3]} m/s, {p[4]} m → {p[7].split(' (')[0]}") for p in picks[:8]]
    deck.append(S("2 · Finding the fly-overs", "detections.png", [
        f"The detector finds {len(boxes)} falling tones (boxes). The strongest {len(picks)} are traced and fitted with "
        "a straight, steady pass; a fit is kept if it looks like a plane.",
        f"Search pair: E1 at {evs[0]['t_rec']:.0f} s and E2 at {evs[1]['t_rec']:.0f} s. "
        f"Hold-outs, kept back to check the answer: {', '.join(f'{t:.0f}' for t in common.HOLDOUT_S)} s."],
        [r"\text{keep if rms}\le1\%\,f_0,\ \ 30\le v\le160\ \mathrm{m/s},\ \ 150\le d\le15000\ \mathrm m"],
        rows, reads=[Rp(REPO / CFG["spec"])], writes=[Rp(boxes_path)] + rec_files,
        code=[tr.block_src(US / "pick_events.py", r"    def measure\(b\):", r"if len\(kept\) < 2", 90),
              tr.block_src(US / "pick_events.py", r"# v2: the strongest fly-over", r"for k, e in enumerate\(search")]))

    # ---- 3 the two search fly-overs
    for k, (e, trc) in enumerate(ev_full, 1):
        f = e["fit"]
        tr.fig_event(spec, e, trc, f"E{k}: traced ridge and straight-pass fit", F(f"E{k}.png"))
        deck.append(S(f"3 · Measuring fly-over E{k}", f"E{k}.png", [
            "Green: the ridge traced through the picture. White: the best straight, steady pass through it.",
            "The flat ends give the speed. The steepness at the middle gives speed² ÷ distance. The middle is the "
            "moment of closest approach."],
            [r"f(t)=\frac{f_0}{1+\dot R/c},\qquad \dot R=\frac{v^2\tau}{\sqrt{d^2+v^2\tau^2}}",
             r"\frac{f_\mathrm{hi}}{f_\mathrm{lo}}\approx\frac{c+v}{c-v},"
             r"\qquad \left.\frac{df}{dt}\right|_\mathrm{CPA}=-\frac{f_0}{c}\,\frac{v^2}{d}"],
            [("heard closest", f"{f['t_cpa_rx']:.1f} s"), ("engine pitch f0", f"{f['f0']:.1f} Hz"),
             ("speed v", f"{f['v']:.0f} m/s"), ("closest distance d", f"{f['d']:.0f} m"),
             ("k = v²/d", f"{f['v'] ** 2 / f['d']:.2f} m/s²")],
            reads=[Rp(REPO / CFG["spec"])], writes=[Rp(REC / CFG["events"][k - 1])],
            code=[tr.func_src(AFG / "audio.py", "track_ridge"), tr.func_src(AFG / "physics.py", "fit_linear"),
                  tr.func_src(AFG / "physics.py", "search_constraints")]))
        deck.append(H_(f"3 · E{k}: speed, pitch and distance", by_hand.fit(e, trc),
                       reads=[Rp(REC / CFG["events"][k - 1]), Rp(REC / e["trace_csv"])],
                       code=[tr.func_src(US / "by_hand.py", "fit"), tr.func_src(AFG / "physics.py", "doppler_linear")]))

    # ---- 4 every flight over the US
    if us is not None:
        c = us["cls"]
        nb = us["air_by_class"]
        map_fig(F("flights.png"),
                f"every aircraft position over the US on {common.DATE} (1 in {int(us['n_pts']) // len(c):,} drawn)",
                CONUS_BOX, [dict(lat=us["lat"][c == 0], lon=us["lon"][c == 0], s=0.15, c="#8a8a8a", alpha=.35,
                                 label=f"jets ({nb[0]:,} aircraft)"),
                            dict(lat=us["lat"][c != 0], lon=us["lon"][c != 0], s=0.25, c="#2a6fdb", alpha=.5,
                                 label=f"propeller, rotor, unknown ({nb[1] + nb[2] + nb[3]:,})")])
        deck.append(S("4 · Every flight that day", "flights.png", [
            f"adsb.lol's record of the whole day: {int(us['n_air']):,} aircraft, {int(us['n_pts']):,} positions over "
            "the continental US.",
            "Jets (grey) are set aside: the recording's tones are propeller planes. The rest (blue) is resampled every "
            "4 s, and only pieces fast enough for E1 or E2 go on."],
            nums=[(n, f"{nb[i]:,} aircraft") for i, n in enumerate(CLASSES)]
            + ([("pieces fast enough for E1", f"{int(fast.group(2)):,}"),
                ("pieces fast enough for E2", f"{int(fast.group(4)):,}")] if fast else []),
            reads=[f"adsb.lol globe_history, {common.DATE}"], writes=[adsb_cache],
            code=[tr.func_src(US / "common.py", "resample")]))

    # ---- 5 pairing geometry
    tr.fig_geometry(R, ans, F("geometry.png"))
    strip = P.get("strip", np.zeros(len(P["lat"])))
    e1, e2 = re.search(r"E1: (.*)", L["pairs"]), re.search(r"E2: (.*)", L["pairs"])
    deck.append(S("5 · Pairing flights: the geometry", "geometry.png", [
        "At closest approach a plane is level with the microphone: the microphone lies on the line at right angles to "
        "its path (dotted).",
        f"Two planes heard {evs[1]['t_rec'] - evs[0]['t_rec']:.1f} s apart: where their two lines cross is the only "
        "possible spot. Nearly parallel paths give a strip instead.",
        f"Shown: the {ans_short}'s two planes."],
        [r"\mathbf m=\mathbf p_A+s\,\mathbf n_A,"
         r"\qquad s=\frac{(\mathbf p_B-\mathbf p_A)\cdot\mathbf u_B}{\mathbf n_A\cdot\mathbf u_B}",
         r"k=\frac{v^2}{d}\in[k_\min,k_\max],"
         r"\quad \Big|\big(t_B+\tfrac{d_B}{c}\big)-\big(t_A+\tfrac{d_A}{c}\big)-\Delta t\Big|\lt 12\,\mathrm s"],
        [("E1 must have", e1.group(1).split(", ", 1)[1] if e1 else "-"),
         ("E2 must have", e2.group(1).split(", ", 1)[1] if e2 else "-"),
         ("heard gap Δt", f"{evs[1]['t_rec'] - evs[0]['t_rec']:.1f} s")],
        reads=rec_files[:1] + [adsb_cache], writes=[D(WORK / "pairs.npz")],
        code=[tr.block_src(US / "step2_pairs.py", r"# \(1\) tracks that cross", r"if not ok.any\(\)", 70)]))
    cross = by_hand.crossing(R, ans, evs)
    deck.append(H_(f"5 · Where the {ans_short}'s two abeam lines cross", cross,
                   reads=[D(WORK / "tracks_pairs.npz")], code=[tr.func_src(US / "by_hand.py", "crossing")]))

    # ---- 6 all pairs on the map
    map_fig(F("pairs.png"), f"step 2: {len(P['lat']):,} flight pairs that could make E1 and E2", CONUS_BOX,
            [dict(lat=P["lat"][strip == 0], lon=P["lon"][strip == 0], s=5, c="#444",
                  label=f"crossing paths ({int((strip == 0).sum()):,})"),
             dict(lat=P["lat"][strip > 0], lon=P["lon"][strip > 0], s=5, c="#2a6fdb",
                  label=f"near-parallel strips ({int((strip > 0).sum()):,})")])
    deck.append(S("6 · Every pair that fits both fly-overs", "pairs.png", [
        f"{len(P['lat']):,} plane pairs have the right speeds, steepness and timing. Each dot is where its microphone "
        "would have to be.",
        "They cluster where light aircraft fly. The audio has not been looked at yet, only the two fitted curves."],
        nums=[("nearby sample pairs checked", f"{n_near:,}"),
              ("pairs kept", f"{len(P['lat']):,}"), ("of which near-parallel strips", f"{int((strip > 0).sum()):,}")],
        reads=[adsb_cache], writes=[D(WORK / "pairs.npz")]))

    # ---- v3.1: the given clock (only when the config has one)
    clk = CFG.get("clock")
    if clk:
        kept = re.search(r"(\d+) of (\d+) consistent hypotheses start within ([\d.]+) s of the given clock",
                         L["holdout"])
        pad = clk["tol_s"] + common.CLOCK_SLACK
        deck.append(S("6b · The recording's start time is given", None, [
            f"This run was told when the recording started: the given start T<sub>0</sub>, ± {clk['tol_s']:g} s. "
            "Without it, every flight pair implies its own clock and the search covers the whole day.",
            "Step 2: a plane can only be fly-over E<sub>k</sub> if it is heard closest at T<sub>0</sub> + "
            "t<sub>k</sub>, so only track samples near that moment are paired, and a pair is kept only if the clock it "
            "implies is the given one (the fit's timing tolerance and 4 s ADS-B spacing added).",
            f"Step 5: a finalist is kept only if its refined start is within {pad:g} s of T<sub>0</sub> "
            f"(the tolerance + {common.CLOCK_SLACK:g} s for afg's clock refinement)."],
            [r"\Big|\,t_\mathrm{plane}+\frac{d}{c}-t_{E_k}-T_0\Big|\ \le\ "
             r"\tau+t_{\mathrm{tol},k}+4\ \mathrm s\qquad\text{(step 2, both planes)}",
             r"\big|\,T_{0,\mathrm{finalist}}-T_0\big|\ \le\ \tau+4\ \mathrm s\qquad\text{(step 5)}"],
            [("start time", f"given, ± {clk['tol_s']:g} s (τ)"),
             ("step 2: nearby sample pairs checked", f"{n_near:,}" if n_near else "-"),
             ("step 2: flight pairs kept", f"{len(P['lat']):,}"),
             ("step 5: consistent hypotheses within the clock window",
              f"{kept.group(1)} of {kept.group(2)}" if kept else "-"),
             ("step 5: finalists checked", f"{len(finals)}")],
            reads=[Rp(REC / "config.json") + " (clock)", D(WORK / "pairs.npz"), D(WORK / "ranked.json")],
            code=[tr.block_src(US / "step2_pairs.py", r"if CLOCK:  ", r"idx = np.flatnonzero\(m\)", 12),
                  tr.block_src(US / "step5_holdout.py", r"if CLOCK:  ", r"seen, n0 = set\(\), len\(hyps\)", 12)]))

    # ---- 7 quiet check
    tr.fig_quiet(evs, common.quiet_intervals(evs), F("quiet.png"))
    checked = WORK / "pairs_checked.npz"
    out_q = (np.load(checked)["quiet_violations"] > 0) if checked.exists() else np.zeros(len(P["lat"]), bool)
    map_fig(F("quietmap.png"), f"step 3: {len(Q['lat']):,} of {len(P['lat']):,} pairs pass the quiet check", CONUS_BOX,
            [dict(lat=Q["lat"], lon=Q["lon"], s=6, c="#2a9d5c", label=f"pass ({len(Q['lat']):,})"),
             dict(lat=P["lat"][out_q], lon=P["lon"][out_q], s=9, c="#c0392b", marker="x", linewidths=0.8,
                  label=f"out: a plane should have been heard ({int(out_q.sum()):,})")])
    qs = re.search(r"quiet stretches \(recording s\): (.*)", L["quiet"])
    deck.append(S("7 · The quiet check", "quietmap.png", [
        "Between E1 and E2 the recording hears no other plane, except where something was detected (timeline).",
        "So on each pair's own clock, no propeller plane may pass within 3 km of its spot during those quiet "
        "stretches. A pair that needs a plane nobody heard is out."],
        [r"t_\mathrm{rec}=t+\frac{r(t)}{c}-T_0,"
         r"\qquad \text{out if } t_\mathrm{rec}\in\text{quiet and } r\le 3\ \mathrm{km}"],
        [("quiet stretches (s)", qs.group(1) if qs else "-"), ("pairs passing", f"{len(Q['lat']):,}")],
        reads=[D(WORK / "pairs.npz"), adsb_cache], writes=[D(WORK / "pairs_quiet.npz")],
        code=[tr.func_src(US / "common.py", "quiet_intervals"),
              tr.block_src(US / "step3_quiet.py", r"# the tree is asked for a block of pairs",
                           r"keep = viol == 0")],
        note='<img class="strip" src="fig/quiet.png" alt="timeline of the quiet stretches">'))
    deck.append(quiet_by_hand(cross, ans, evs))

    # ---- 8 scoring
    order = Cz["order"][:common.TOP_PAIRS]
    map_fig(F("topmap.png"), "step 4: scored against the audio", CONUS_BOX,
            [dict(lat=Q["lat"], lon=Q["lon"], s=3, c="#c3c3c3", label=f"scored ({len(Q['lat']):,} pairs)"),
             dict(lat=Q["lat"][order], lon=Q["lon"][order], s=16, c="#fb8761", label=f"best {len(order)} by audio"),
             dict(lat=[r["lat"] for r in finals], lon=[r["lon"] for r in finals], s=70, marker="s", facecolors="none",
                  edgecolors="#7a1f5c", linewidths=1.4, label=f"{len(finals)} finalists")])
    deck.append(S("8 · Scoring every spot against the audio", "topmap.png", [
        "Around every pair's spot, a grid of microphone positions on the real ground. At each, both planes' real ADS-B "
        "paths give the exact pitch the microphone would hear, second by second, turns and climbs included.",
        "The score is how bright the spectrogram is along both predicted curves, with one shared clock."],
        [r"\frac{f_r}{f_0}=\frac{1}{1+\dot R(\tau)/c},\qquad t_r=\tau+\frac{R(\tau)}{c}",
         r"E=\frac{1}{2N}\sum_{i}\sum_{h=1,2}\operatorname{clip}\big(W(t_{r,i},\,h\,\sigma f_0 f_{r,i}/f_0),0,30\big)"],
        [("spots scored", f"{n_spots or 0:,}"), ("best pairs refined to 25 m", len(order)),
         ("pitch freedom σ", f"±{common.F_REL * 100:.0f} %"), ("clock freedom", "±5 s")],
        reads=[D(WORK / "pairs_quiet.npz"), Rp(REPO / CFG["spec"])],
        writes=[D(WORK / "coarse.npz"), D(WORK / "ranked.json")],
        code=[tr.func_src(AFG / "physics.py", "doppler_from_track"), tr.func_src(AFG / "scoring.py", "_event_scores"),
              tr.func_src(AFG / "scoring.py", "score_point")]))
    tp = None
    if key and key.get("pair"):
        tp = next((r.get("coarse") for r in finals if (r["hex1"], r["hex2"]) == tuple(key["pair"])), None)
    tr.fig_scores(Cz, finals, tp, F("scores.png"))
    rows = [(f"#{i + 1}  {short(r)}", f"{r['total']:.2f}" + (f" · {g_km(r):.1f} km off" if key else ""))
            for i, r in enumerate(finals)]
    deck.append(S("9 · The finalists", "scores.png", [
        "The best pairs are refined (finer grid, hill-climb to 25 m), and each winner's curve must follow the traced "
        "ridge points. The best distinct pairs become finalists.",
        f"Audio lead of #1 over #2: {H['margin'] * 100:.1f} %. The audio alone rarely decides."], [], rows,
        reads=[D(WORK / "coarse.npz")], writes=[D(WORK / "ranked.json")],
        code=[tr.func_src(AFG / "scoring.py", "trace_check")]))

    # ---- 10 the answer's curves
    for k, (e, trc) in enumerate(ev_full):
        mt, mf = tr.model_curve(R, ans, k, evs[k])
        tr.fig_event(spec, e, trc, f"E{k + 1} at the {ans_short}: the real flight path's curve", F(f"ans_E{k + 1}.png"),
                     (mt, mf, f"{ans[f'flight{k + 1}']}: real-path curve"))
        tc = (ans.get("trace_check") or {}).get("events") or [{}, {}]
        deck.append(S(f"10 · The {ans_short}'s curve on E{k + 1}", f"ans_E{k + 1}.png", [
            "Cyan dashes: what the microphone hears from the real plane at that spot, computed from its ADS-B path, "
            "not fitted to the audio.",
            "It has to sit on the bright ridge (green points) for the spot to be right."],
            [r"\mathrm{robust\ rms}\big(f_\mathrm{model}(t_i)-f_i\big)"
             r"\le\max(4\,r_\mathrm{fit},\ r_\mathrm{fit}+1\ \mathrm{Hz})"],
            [("plane", ans[f"flight{k + 1}"]), ("pitch scale", f"{ans['scales'][k]:.3f}"),
             ("brightness under the curve", f"{ans['events'][k]:.2f} dB"),
             ("miss from the traced ridge", f"{tc[k].get('rms_hz', float('nan')):.2f} Hz")],
            reads=[D(WORK / "ranked.json"), D(WORK / "tracks_pairs.npz")]))
        deck.append(H_(f"10 · E{k + 1}'s predicted curve, read off the picture",
                       by_hand.curve(R, score_spec, ans, evs, k),
                       reads=[D(WORK / "tracks_pairs.npz"), Rp(REPO / CFG["spec"])],
                       code=[tr.func_src(US / "by_hand.py", "curve"),
                             tr.func_src(AFG / "physics.py", "doppler_from_track"),
                             tr.func_src(AFG / "scoring.py", "_event_scores")]))

    # ---- 11 hold-out check
    q = H.get("luck", {}).get("per_holdout", [])
    qf = H.get("luck", {}).get("per_flyover", {})        # v3: every fly-over some search held out
    tt_fly = {f["name"]: f["t"] for f in H.get("flyovers", [])}
    hits = tr.fig_holdout_hits(spec, ans, hol_full, out / "fig")
    deck.append(S("11 · Checking with fly-overs the search never saw", None, [
        "Each finalist implies a spot and a clock. At every hold-out's moment, on that clock, a real plane must pass "
        "within 10 km, and its real curve at the spot must run along the hold-out's traced ridge.",
        "Luck is measured, not assumed: every hold-out is checked again at 20 wrong times. A confirmation counts "
        "ln(1/luck rate): a flat trace any distant plane can match counts little, a sharp sweep a lot."],
        [r"q_j=\frac{\text{matches at wrong times}+1}{\text{tries}+1},"
         r"\qquad \mathrm{evidence}_i=\sum_{j\ \mathrm{confirmed}}\ln\frac1{q_j}",
         (r"\mathbb E[\text{other answers as unlikely by luck}]=\sum_{g\ne g^*}P(p_{\mathrm{luck},g}\le p^*)\lt 0.5"
          if qf else r"\mathbb E[\text{other finalists reaching it by luck}]"
          r"=(N-1)\,P\big(\textstyle\sum\ln\tfrac1{q_j}\ge E^*\big)\lt 0.5")],
        ([(f"{n} at {tt_fly.get(n, 0):.0f} s", f"luck rate {qq:.4f}, worth {math.log(1 / qq):.1f}")
          for n, qq in qf.items()] if qf else
         [(f"H{j + 1} at {t:.0f} s", f"luck rate {q[j]:.4f}, worth {math.log(1 / q[j]):.1f}")
          for j, t in enumerate(common.HOLDOUT_S) if j < len(q)])
        + [(f"#{i + 1} {short(r)}",
            f"{r.get('holdout_confirmed', 0)} confirmed, evidence {r.get('holdout_evidence', 0):.1f}")
           for i, r in enumerate(finals) if r.get("holdout_evidence", 0) > 0 or i < 3],
        reads=[D(WORK / "ranked.json"), Rp(REC / "config.json") + " (hold-outs)"], writes=[D(WORK / "holdout.json")],
        code=[tr.func_src(US / "step5_holdout.py", "curve_fits"),
              tr.block_src(US / "step5_holdout.py", r"# luck per hold-out", r"# v3: finalists of different", 40)]))
    deck.append(H_("11 · Luck rates, evidence and the verdict", by_hand.luck(H, finals),
                   reads=[D(WORK / "holdout.json")], code=[tr.func_src(US / "by_hand.py", "luck")]))
    for name, _, hit in hits:
        j = hit["holdout"]
        lab = hit.get("name", f"H{j + 1}")
        qj = qf.get(lab) if qf else (q[j] if 0 <= j < len(q) else None)
        fit_path = hit.get("fit") or CFG["holdouts"][j]["fit"]
        deck.append(S(f"12 · Hold-out {lab} confirms the {ans_short}", name, [
            f"{html.escape(hit['plane'])} passes {hit['dist_m'] / 1000:.1f} km from the spot at {utc(hit['utc'])}, and "
            f"is heard exactly when {lab} is.",
            f"Its real curve misses {lab}'s traced ridge by {hit['rms_hz']:.2f} Hz (robust rms)"
            + (f", with the engine pitch stepping {hit['pitch_step'] * 100:+.0f} % at closest approach (a power "
               f"change, allowed because ADS-B shows one)." if hit.get("pitch_step") else "."),
            f"At wrong times a match like this turned up with probability {qj:.4f}." if qj is not None else ""],
            reads=[D(WORK / "tracks_holdout.npz"), Rp(REC / fit_path)]))

    # ---- v3.1: the answer came from another search (another pair of fly-overs)
    if ans_v.get("search_dir") and T is None:
        names = {f["name"]: f["t"] for f in H.get("flyovers", [])}
        grp = [r for r in finals if r.get("answer_group") == ans_v.get("answer_group")]
        hits = [h for r in grp for h in r.get("holdout_hits", [])]
        deck.append(S("12b · The answer came from another search", None, [
            f"This recording has {len(names)} usable fly-overs, so several pairs of them were searched, each holding "
            "out all the others. The answer was found by a search other than the primary pair that steps 2-10 "
            "walk through.",
            f"That search used fly-overs {' and '.join(ans_v['search_events'])} as its pair and held out "
            f"{', '.join(ans_v.get('holdout_names', [])) or 'none'}.",
            ("Hold-outs that confirmed it: " + "; ".join(
                f"{html.escape(h.get('name', 'H' + str(h['holdout'] + 1)))} by {html.escape(h['plane'])} "
                f"({h['dist_m'] / 1000:.1f} km, {h['rms_hz']:.2f} Hz"
                + (f", pitch step {h['pitch_step'] * 100:+.0f} %" if h.get("pitch_step") else "") + ")"
                for h in hits) + ".") if hits else "No hold-out confirmed it."],
            [r"p_\mathrm{luck}=P\big(\text{luck alone gives this evidence over its own hold-outs}\big)"],
            [("searches that found this answer", ", ".join(
                "+".join(r["search_events"]) for r in grp)),
             ("fly-overs it explains", ", ".join(ans_v.get("explains", []))),
             ("p_luck", f"{ans_v.get('answer_p_luck', 1.0):.4f}"),
             ("fly-over times (s)", ", ".join(f"{n} {t:.0f}" for n, t in names.items()))],
            reads=[D(WORK / ans_v["search_dir"] / "ranked.json"), D(WORK / "holdout.json"),
                   Rp(REC / ans_v["search_dir"] / "config.json")]))

    # ---- v4: the other searches and step 6, the traffic check
    if T is not None and len(CFG.get("searches") or []) > 1:
        fl = {f["name"]: f for f in CFG.get("flyovers", [])}
        rows = []
        for si, sx in enumerate(CFG["searches"]):
            cs = [c for c in T["candidates"] if c["search"] == si]
            best = max(cs, key=lambda c: c["Z"]) if cs else None
            times = ", ".join(f"{fl[n]['t']:.0f} s" for n in sx["events"] if n in fl)
            rows.append((f"search {si + 1}: {' + '.join(sx['events'])} ({times})",
                         f"{len(cs)} candidates" + (f", best Z {best['Z']:.1f}" if best else "")))
        n_more = len(CFG["searches"]) - 1
        deck.append(S("12b · More than one pair of fly-overs is searched", None, [
            f"The picker kept {len(fl)} fly-overs. Slides 2-12 walked through the primary pair. The same steps run for "
            + ("one more pair" if n_more == 1 else
               f"{('two', 'three', 'four', 'five')[n_more - 2] if n_more <= 5 else n_more} more pairs")
            + " of the best-ranked fly-overs, so one "
            "mismeasured or untracked fly-over cannot sink the run: "
            "any pair of two real, tracked fly-overs leads to the true spot.",
            "Every search hands its candidates (spot, clock and two planes) to step 6. Step 6 scores them all the "
            "same way, but tests them as two separate families: the pairs step 4 refined, and the further pairs "
            f"down its coarse ranking, to rank {T.get('settings', {}).get('K_DEEP', 1000):,}, which step 6 refines "
            "itself."],
            nums=rows + [(f"{n} at {f['t']:.0f} s", f"grade {f.get('grade', 'A')}, detection strength {f['z']:.0f}")
                         for n, f in fl.items()],
            reads=[Rp(REC / "config.json")], writes=[D(WORK) + "/S*/ranked.json"],
            code=[tr.block_src(US / "pick_events.py", r"# v4: the next pairs in order of rank", r"flyovers = \[",
                               30)]))
    if tb is not None:
        nl = T["null"]
        found = [q for q in tb["passes"] if q["confirmed"]]
        eq1, eq2 = (q.split(r",\qquad ") for q in tr.TRAFFIC_EQS[:2])
        deck.append(S("13 · Step 6: are the other aircraft in the recording?", None, [
            "A candidate is a spot and a clock, and that predicts much more than two fly-overs: the flight archive "
            "says which other propeller planes and helicopters passed within 10 km during the recording, when, and "
            "what curve each would draw there. Step 6 looks for every one of those curves in the spectrogram. It "
            "does not use the picker's traces, so a pass the picker missed or mismeasured still counts.",
            "For each predicted pass the engine pitch is unknown, so every pitch from 40 to 400 Hz is tried: S is the "
            "best one's mean brightness along the curve and its second harmonic (H = 2; 1 where the harmonic is above "
            "the spectrogram), capped at the recording's own 99th percentile so that a ridge has to run along the "
            "curve rather than be loud on a piece of it.",
            "The same curve laid at every other time of the recording, more than 60 s from the predicted one, shows "
            "how bright it gets by luck: that turns S into a p-value. The two fly-overs that produced the candidate "
            "are not new evidence: their ridges are blanked first, and "
            + tr.OWN_RULE[tr.overlap_rule(T)]
            + " A candidate's passes are combined into "
            "one number Z, the best within 4 s of its own clock"
            + (", counting at each shift only the passes that can be heard there" if tr.overlap_rule(T) == "mask"
               else "")
            + "; Z2, the same without its single best pass, tells whether the answer rests on one aircraft."],
            [r",\qquad ".join(q) for q in (eq1[:2], eq2[:2], eq2[2:])],         # H is defined in the text
            [("candidates checked (all searches)",
              f"{len(T['candidates'])}, forming {T['n_answers']} distinct answers"),
             (f"{ans_v_name}: predicted passes", f"{tb['n_tests']}, of which {len(found)} found"
              + (f" ({tb['n_overlap']} of its nearest predicted passes overlap its own two fly-overs and are read "
                 f"on their clear part; {tb.get('n_own_plane_skipped', 0)} passes of its own two planes not "
                 "tested, usually those two fly-overs among them)" if "n_overlap" in tb else
                 f" ({tb['n_overlap_skipped']} more left out: they overlap its own two fly-overs, those two "
                 "usually among them)" if "n_overlap_skipped" in tb else "")),
             ("their combined evidence",
              f"Z = {tb['Z']:.1f} (without its best pass: Z2 = {tb['Z2']:.1f})")],
            reads=[D(WORK) + "/ranked.json, coarse.npz, pairs_quiet.npz, tracks_pairs.npz (every search)",
                   adsb_cache,
                   Rp(REPO / CFG["spec"].replace(".spec.npz", ".local.spec.npz")) + " (the traffic search)",
                   Rp(REPO / CFG["spec"]) + " (the second family's refinement and the final fit; the traffic "
                   "search too if the first is missing)",
                   Rp(REC) + "/ (the search fly-overs' fits and traces)"],
            writes=[D(WORK / "traffic.json")],
            code=[tr.func_src(US / "step6_traffic.py", "profile"), tr.func_src(US / "step6_traffic.py", "tail_p"),
                  tr.func_src(US / "step6_traffic.py", "check")]))
        fp = tr.fig_traffic_passes(view, tb, out / "fig")
        deck.append(S(f"13 · The aircraft found at the {ans_v_name.split(' (')[0]}", fp, [
            "Each panel is a stretch of the recording around one predicted pass. Cyan dashes: the curve that "
            "plane's real path draws at the spot, on the candidate's clock, at the pitch the check found."
            if fp else "No predicted pass was found in the recording at this candidate.",
            "p is the share of other placements of the same curve that are at least as bright."],
            nums=[(f"{q['plane']} at {q['heard_s']:.0f} s",
                   f"{q['dist_m'] / 1000:.1f} km, pitch {q['f0']:.0f} Hz, p {q['p']:.1e}"
                   f"{' (found)' if q['confirmed'] else ''}") for q in tb["passes"][:14]],
            reads=[D(WORK / "tracks_traffic.npz"), D(WORK / "traffic.json")], stack=bool(fp)))
        fn = tr.fig_traffic_null(T, out / "fig")
        n_fam = len(T.get("families", [1]))
        # the count of blocks that reach the best Z, from the best family's own p (p_family is capped at 1)
        fam_b = next((f for f in T.get("families", []) if f.get("name") == T.get("family_of_best")), None)
        p_b = fam_b["p"] if fam_b else T["p_family"] / n_fam
        k_reach = max(int(round(p_b * (nl["blocks"] + 1))) - 1, 0)
        sc = tr.self_check(T)
        tiles = tr.null_rule(T) == "tiles"
        fam_txt = " (" + html.escape(T["family_of_best"]) + ")" if T.get("family_of_best") else ""
        deck.append(S("13 · One test for the whole run", fn, [
            "Many candidates were tried, so the best of them has to beat what the best of them would reach by luck. "
            "Every candidate's whole set of predicted passes is moved together to every other time of the recording. "
            "A wrong candidate's traffic has nothing to do with this recording, so for it the true clock is just one "
            "more shift.",
            ("The shifts go round the recording in tiles 8.8 s wide, laid edge to edge, and the candidates' own "
             "clock window is one of them. A tile counts only if it is the highest within "
             f"{nl.get('suppress_tiles', 7)} tiles (about 60 s) either side, by the same rule at every tile, so a "
             "broad ridge counts once and, for a wrong candidate, the own tile is just one more tile. "
             f"Grey: the best Z of any candidate of the same family{fam_txt} in each of the {nl['blocks']} other "
             f"tiles that count ({nl.get('kept', '?')} of them; the rest count as 0). Orange: that family's best Z "
             "in the candidates' own tile. "
             + ("Its own tile is not the highest within about 60 s, so it counts as 0 and p = 1."
                if (fam_b or {}).get("observed_suppressed") else f"{k_reach} tiles reach it.") if tiles else
             f"Grey: the best Z of any candidate of the same family{fam_txt} in "
             f"each of {nl['blocks']} other blocks of shifts. Orange: that family's best Z at the candidates' own "
             f"clocks. {k_reach} blocks reach it.")],
            tr.FAMILY_EQ[tr.null_rule(T)].split(r",\qquad "),
            [("observed best Z", f"{T['Z_best']:.1f} ({T.get('family_of_best', '')})"),
             (f"null: tiles that count, {100 - 1.0 / n_fam:g} %, max",
              f"{nl.get('kept', '?')} of {nl['blocks']}, {nl['q_alpha']:.1f}, {nl['max']:.1f}") if tiles else
             (f"null: median, {100 - 1.0 / n_fam:g} %, max",
              f"{nl['median']:.1f}, {nl['q_alpha']:.1f}, {nl['max']:.1f}"),
             ("family-wise p", (f"min(1, {n_fam} x {1 + k_reach} / {nl['blocks'] + 1})" if n_fam > 1 else
                                f"{1 + k_reach} / {nl['blocks'] + 1}") + f" = {T['p_family']:.4f}"),
             ("without each candidate's best pass", f"Z2 {T['Z2_best']:.1f}, p "
                                                    f"{T['p_family_without_best_pass']:.4f}")]
            + ([("self-check: other answers lucky at their own clock", sc[2])] if sc else []),
            reads=[D(WORK / "traffic.json")],
            code=[tr.func_src(US / "step6_traffic.py", "tpm_z"),
                  tr.block_src(US / "step6_traffic.py", r"# ---- one scale for every candidate", r"def echo", 80)]
            + ([tr.func_src(US / "step6_traffic.py", "suppress"), tr.func_src(US / "step6_traffic.py", "tile_p")]
               if tiles else [])))
        if tb.get("refit"):
            rf = tb["refit"]
            deck.append(S("13 · The final spot and start time", None, [
                "Two fly-overs leave one direction in which a spot error and a clock error cancel. With the found "
                "passes there are more curves at other headings, so the spot and the recording's start are fitted "
                "once more on all of them together, on one shared clock.",
                "The start time is then set by every curve fitted together, the two loud search fly-overs carrying most of the weight."],
                [r"(\hat{\mathbf m},\hat T_0)=\arg\max_{\mathbf m,\,T_0}\ \sum_{j=1}^{N}"
                 r"\overline{W}\big(t,\ f_{0j}\,\rho_j(t+T_0;\mathbf m)\big),\qquad"
                 r"\lVert\hat{\mathbf m}-\mathbf m_\text{step 4}\rVert\le 400\ \mathrm m"],
                [("curves fitted together", rf["curves"]),
                 ("step 4 (two fly-overs)", f"{tb['lat']:.5f}, {tb['lon']:.5f}, start {utc_ms(tb['rec_start_utc'])}"),
                 ("final fit", f"{rf['lat']:.5f}, {rf['lon']:.5f}, start {utc_ms(rf['rec_start_utc'])}"),
                 ("moved", f"{rf['moved_m']:.0f} m, {rf['rec_start_utc'] - tb['rec_start_utc']:+.2f} s")],
                reads=[D(WORK / "traffic.json")], code=[tr.func_src(US / "step6_traffic.py", "refit")]))

    # ---- verdict
    if T is not None:
        nf = len(T.get("families", [1]))
        lvl = f"{100 - 1.0 / nf:g}"
        fam = ("The candidates form two families, each tested on its own: the pairs step 4 refined, and the further "
               f"pairs down its coarse ranking, to rank {T.get('settings', {}).get('K_DEEP', 1000):,}. "
               if nf > 1 else "")
        sc = tr.self_check(T)
        deck.append(S("Verdict", None, [
            f"<b class='big'>{html.escape(verdict)}</b>",
            (f"{ans_v_name}: {final['lat']:.5f}, {final['lon']:.5f}; recording started "
             f"{utc_ms(final['rec_start_utc'])}; found by search {'+'.join(tb['search_events'])}."
             if tb is not None else "No candidate reached step 6."),
            "Rule (v4): " + fam + {
                "mask": "A candidate's Z reads its predicted passes only on audio that its own two fly-overs do "
                        "not fill, at its own clock and at every shifted one alike, and does not test the passes "
                        "of its own two aircraft. ",
                "skip": "A candidate's Z counts only the predicted passes that do not overlap its own two "
                        "fly-overs (the older step 6 that wrote this run's traffic.json). ",
                "8s": "A candidate's Z leaves out the passes heard within 8 s of its own two fly-overs (the older "
                      "step 6 that wrote this run's traffic.json). "}[tr.overlap_rule(T)]
            + ("The clock shifts go round the recording in tiles 8.8 s wide, the candidates' own window one of them, "
               "and a tile counts only if it is the highest within about 60 s, the same rule at every tile. For a "
               "family, p = (1 + the other tiles in which one of its candidates reaches the family's best Z in the "
               "candidates' own tile) / tiles. Located only if " if tr.null_rule(T) == "tiles" else
               "For a family, p = (1 + the blocks of clock shifts in which one of its candidates reaches the "
               "family's best Z at the candidates' own clocks) / (1 + blocks). Located only if ")
            + (f"{nf} x the smaller p" if nf > 1 else "p") + " is at most 0.01, no other answer has a candidate "
            f"above the {lvl} % level of its own family's null (answers within 20 km of the best, on the same clock "
            "once the sound's travel time is allowed for, hear the same traffic and are not counted), the null "
            "passes its self-check and the recording gives at least 200 "
            + ("other tiles" if tr.null_rule(T) == "tiles" else "blocks")
            + ". Otherwise, if that number is at most 0.10, the result is ambiguous and the best candidate is "
            "reported.",
            (("Self-check: every answer away from the best is taken as wrong, so its own p (its own tile among the "
              "tiles that step 3's quiet check would also have let through) should be 0.05 or less, or at its "
              "floor, only as often as its exact chance under a random clock allows. "
              if tr.null_rule(T) == "tiles" else
              "Self-check: every answer away from the best is taken as wrong, so it should beat 95 % of its own "
              "shifted clocks only by chance. ") + sc[1]) if sc and sc[1] else "",
            f"Cross-check, step 5's hold-out rule (v3.1): {html.escape(H['verdict'])}."],
            nums=([("family-wise p", f"{T['p_family']:.4f}"), ("best Z", f"{T['Z_best']:.1f}"),
                   (f"{lvl} % level of this family's null", f"{T['null']['q_alpha']:.1f}")]
                  + ([("self-check of the null", sc[0])] if sc else []) if tb is not None else []),
            reads=[D(WORK / "traffic.json"), D(WORK / "holdout.json")]))
    else:
        deck.append(S("Verdict", None, [
        f"<b class='big'>{html.escape(H['verdict'])}</b>",
        f"{ans_v_name}: {ans_v['lat']:.5f}, {ans_v['lon']:.5f}; recording started {utc(ans_v['rec_start_utc'])}"
        + (f"; found by search {'+'.join(ans_v['search_events'])}, explains {', '.join(ans_v.get('explains', []))}."
           if ans_v.get("search_events") else "."),
        f"Audio lead of #1 over #2: {H['margin'] * 100:.1f} %. Other finalists expected to match the best hold-out "
        f"evidence by luck: {H.get('expected_chance_others', 0):.2f} (located needs less than 0.5).",
        ("Rule (v3.1): located only if one answer has the smallest p_luck (the chance of its hold-out evidence by "
         "luck), alone, and fewer than 0.5 other answers are expected to do as well by luck."
         if H.get("luck", {}).get("per_flyover") else
         "Rule: located only if one finalist has the most hold-out evidence, alone, and luck would give that much to "
         "another finalist less than half the time.")], reads=[D(WORK / "holdout.json")]))
    if T is not None:                 # the zoom maps show the verdict's answer: its spot and its own two planes
        ans, R, ans_short = dict(ans_v, lat=final["lat"], lon=final["lon"]), Rv, ans_v_name.split(" (")[0]

    # ---- zoom on the answer (13-15, or 14-16 after step 6)
    lines = []
    planes = ((ans["fid1"], ans["t1_cpa"], "#fb8761"), (ans["fid2"], ans["t2_cpa"], "#2a6fdb"))
    for k, (fid, tc0, col) in enumerate(planes):
        a0, b0 = R.flight_slice(fid, tc0 - 900, tc0 + 900)
        lines.append((R.lat[a0:b0], R.lon[a0:b0], col, f"E{k + 1}: {ans[f'flight{k + 1}'].split('/')[2]}"))
    star = dict(lat=[ans["lat"]], lon=[ans["lon"]], s=220, marker="*", c="#fb8761", edgecolors="black",
                linewidths=.7, label=ans_short, zorder=8)
    truth = [dict(lat=[key["lat"]], lon=[key["lon"]], s=90, marker="x", c="#c0392b", linewidths=2.2,
                  label="truth (answer key)", zorder=9)] if show_truth else []
    others = [dict(lat=[r["lat"] for r in finals], lon=[r["lon"] for r in finals], s=40, marker="s",
                   facecolors="none", edgecolors="#7a1f5c", linewidths=1.2, label="finalists")]
    kml(out / "run.kml", ans, finals, R, ans_name)
    for name, half, style, km, title, extra in (
            ("region", 60, "streets", 20, "the spot and both planes' real paths (±15 min)", others),
            ("local", 4, "streets", 1, "closer: the paths near the spot", []),
            ("sat", 0.35, "sat", 0.1, "satellite view of the spot", [])):
        map_fig(F(f"zoom_{name}.png"), title, box_around(ans["lat"], ans["lon"], half), extra + [star] + truth, lines,
                style=style, km=km)
    gk = (f" The truth (red ×) is {g_km(ans) * 1000:,.0f} m from the star." if show_truth else
          (" The truth is not drawn: this answer key is private." if key else ""))
    z0 = 14 if T is not None else 13                  # step 6's slides are 13
    deck.append(S(f"{z0} · Zoom: the region", "zoom_region.png", [
        "Orange: the E1 plane's path; blue: the E2 plane's, from their ADS-B records. The star is where both are heard "
        "exactly as recorded." + gk,
        "<code>run.kml</code>, saved next to this deck, opens both paths in Google Earth in 3-D, at their real "
        "heights, with the answer and every finalist."],
        reads=[D(WORK / "tracks_pairs.npz")], writes=["run.kml"]))
    deck.append(S(f"{z0 + 1} · Zoom: local streets", "zoom_local.png", [
        "1 km scale bar. The two paths pass on either side; where both are heard as recorded is the spot."]))
    deck.append(S(f"{z0 + 2} · Zoom: satellite close-up", "zoom_sat.png", [
        "100 m scale bar. The search refines to 25 m; the real error also includes the ADS-B position and timing error."
        + gk]))

    # ---- grading
    if key:
        m = re.search(r"true pair .*?: (step 2 .*?)\n", L["score"])
        cr = re.search(r"coarse rank (\d+) of (\d+)", L["score"])
        deck.append(S("Grading (only after the verdict)", None, [
            "The answer key is opened only now. Where was the true pair at each step, and how far is each finalist?"],
            nums=([("true pair", m.group(1))] if m else [])
            + ([("true pair's audio rank", f"{cr.group(1)} of {cr.group(2)}")] if cr else [])
            + [(f"#{i + 1} {short(r)}", f"{g_km(r):.2f} km from the truth") for i, r in enumerate(finals)],
            reads=["answer key"]))
        if show_truth:
            hv = by_hand.haversine(ans["lat"], ans["lon"], key["lat"], key["lon"])
            deck.append(H_("Grading: the distance to the truth", hv,
                           code=[tr.func_src(US / "by_hand.py", "haversine")]))

    subtitle = f"{CFG['name']} · {CFG['date']} · {verdict}"
    page = render(f"{CFG['name']} run deck", subtitle, deck).replace("{{MATHJAX}}", tr.local_mathjax(out))
    (out / "index.html").write_text(page)
    print(out / "index.html", f"({len(deck)} slides)")
    single = out / f"{CFG['name']}-slides.html"
    single.write_text(standalone(page, out))
    print(single, f"({single.stat().st_size / 1e6:.1f} MB, one file)")
    if a.pdf:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 1280, "height": 720})
            pg.goto((out / "index.html").resolve().as_uri())
            pg.wait_for_function("window.MathJax && MathJax.startup && MathJax.startup.promise", timeout=60000)
            pg.evaluate("MathJax.startup.promise")
            pg.pdf(path=str(out / "slides.pdf"), width="1280px", height="720px", print_background=True)
            b.close()
        print(out / "slides.pdf")


DECK = r"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono&display=swap">
<style>
/* One 16:9 slide at a time on screen; one slide per page when printed. Figures are white-background PNGs. */
:root { --bg: #f3f2f6; --slide: #ffffff; --fg: #1d1b25; --muted: #5f5b70; --accent: #b4401f; --rule: #e2e0e9;
  --code: #f6f5f9;
  --font: "IBM Plex Sans", "Helvetica Neue", Arial, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, monospace; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg: #111017; --slide: #1b1a22; --fg: #ece9f3;
  --muted: #a7a3b7; --accent: #fb8761; --rule: #2e2c38; --code: #15141b; color-scheme: dark; } }
:root[data-theme="dark"] { --bg: #111017; --slide: #1b1a22; --fg: #ece9f3; --muted: #a7a3b7; --accent: #fb8761;
  --rule: #2e2c38; --code: #15141b; color-scheme: dark; }
* { box-sizing: border-box; }
body { background: var(--bg); color: var(--fg); font-family: var(--font); margin: 0; }
.top { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center; justify-content: space-between;
  padding: 12px max(16px, env(safe-area-inset-right, 0px)) 0 max(16px, env(safe-area-inset-left, 0px));
  max-width: 1312px; margin: 0 auto; }
.top h1 { font-size: 15px; font-weight: 600; margin: 0; } .top .sub { color: var(--muted); font-size: 13px; }
.nav { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; min-width: 0; }
.nav button, .nav select { font: inherit; font-size: 14px; color: var(--fg); background: var(--slide);
  border: 1px solid var(--rule);
  border-radius: 6px; padding: 6px 12px; cursor: pointer; max-width: min(70vw, 460px); }
.nav button:focus-visible, .nav select:focus-visible, summary:focus-visible { outline: 2px solid var(--accent);
  outline-offset: 2px; }
.deck { padding: 12px max(16px, env(safe-area-inset-right, 0px)) 24px max(16px, env(safe-area-inset-left, 0px));
  display: grid; justify-items: center; }
.slide { position: relative; width: min(1280px, 100%); aspect-ratio: 16 / 9; background: var(--slide);
  border: 1px solid var(--rule);
  border-radius: 8px; padding: 1.8% 2.6% 1.2%; display: flex; flex-direction: column; overflow: hidden; }
.slide header { display: flex; justify-content: space-between; align-items: baseline; gap: 12px;
  border-bottom: 2px solid var(--accent); }
.slide h2 { margin: 0 0 .35em; font-size: clamp(14px, 2.2vw, 28px); font-weight: 600; text-wrap: balance; }
.hand { display: inline-block; margin-right: .6em; padding: .1em .5em; border-radius: 4px; font-size: .5em;
  vertical-align: .35em; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--slide);
  background: var(--accent); }
.no { color: var(--muted); font-family: var(--mono); font-size: clamp(10px, 1vw, 13px); white-space: nowrap; }
.body { flex: 1; min-height: 0; display: grid; grid-template-columns: 1.5fr 1fr; gap: 2.4%; padding-top: 1.2%; }
.body.solo { grid-template-columns: 1fr; }
.body.stack { grid-template-columns: 1fr; grid-template-rows: minmax(0, 1.35fr) minmax(0, 1fr); }
.body.stack .side { columns: 2; column-gap: 3%; } .body.stack .side > * { break-inside: avoid; }
.fig { min-height: 0; min-width: 0; display: flex; align-items: center; justify-content: center; }
.fig img { max-width: 100%; max-height: 100%; object-fit: contain; border-radius: 4px; background: #fff; }
.side { min-width: 0; min-height: 0; overflow: auto; font-size: clamp(10px, 1.25vw, 16px); line-height: 1.45; }
.side p { margin: 0 0 .55em; } .side .big { font-size: 1.6em; color: var(--accent); }
.slide.worked .side { font-size: clamp(10px, 1.15vw, 15px); }
.side table { border-collapse: collapse; font-size: .86em; margin: .3em 0 .5em; width: 100%; }
.side td, .side th { padding: .22em .7em .22em 0; border-bottom: 1px solid var(--rule); text-align: left;
  vertical-align: top; }
.side td + td { font-family: var(--mono); font-size: .95em; }
.side table.steps td + td { font-family: inherit; } .side code { font-family: var(--mono); font-size: .88em; }
.side a { color: var(--accent); }
.eq { overflow-x: auto; overflow-y: hidden; font-size: .92em; margin: .2em 0; }
.note img.strip { width: 100%; background: #fff; border-radius: 4px; margin-top: .3em; }
footer { display: flex; gap: 12px; align-items: baseline; justify-content: space-between;
  border-top: 1px solid var(--rule);
  margin-top: .6%; padding-top: .5%; font-size: clamp(9px, .9vw, 12px); color: var(--muted); }
footer .io { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
footer code { font-family: var(--mono); color: var(--fg); }
details.code summary { cursor: pointer; color: var(--accent); font-weight: 600; white-space: nowrap; }
details.code .src { position: absolute; inset: 9% 2.6% 7% 2.6%; overflow: auto; background: var(--code);
  border: 1px solid var(--rule);
  border-radius: 6px; padding: 10px 14px; z-index: 5; color: var(--fg); }
.src h4 { margin: .6em 0 .2em; font-weight: 500; } .src pre { margin: 0 0 .8em; font: 12px/1.45 var(--mono);
  white-space: pre; }
.slide:not(.on) { display: none; }
@media (max-width: 700px) { .slide { aspect-ratio: auto; min-height: 80vh; } .body { grid-template-columns: 1fr; }
  footer .io { white-space: normal; } }
@media print { @page { size: 1280px 720px; margin: 0; } body { background: #fff; color: #1d1b25; }
  .top { display: none; }
  .deck { padding: 0; } .slide, .slide:not(.on) { display: flex; width: 1280px; height: 720px; border: 0;
  border-radius: 0;
  break-after: page; } details.code { display: none; } }
</style>
<div class="top"><div><h1>{{TITLE}}</h1><div class="sub">{{SUB}}</div></div>
<div class="nav"><button type="button" id="prev" aria-label="previous slide">←</button>
<select id="jump" aria-label="go to slide">{{INDEX}}</select>
<button type="button" id="next" aria-label="next slide">→</button></div></div>
<div class="deck">
{{SLIDES}}
</div>
<script>
window.MathJax = { tex: { inlineMath: [["\\(", "\\)"]] }, svg: { fontCache: "global" } };
(() => {
  const s = [...document.querySelectorAll(".slide")], jump = document.getElementById("jump");
  let i = 0;
  const show = (k) => {
    i = Math.max(0, Math.min(s.length - 1, k));
    s.forEach((x, j) => x.classList.toggle("on", j === i));
    jump.value = String(i);
    try { history.replaceState(null, "", "#" + (i + 1)); } catch (e) {}
  };
  document.getElementById("prev").addEventListener("click", () => show(i - 1));
  document.getElementById("next").addEventListener("click", () => show(i + 1));
  jump.addEventListener("change", () => show(+jump.value));
  document.addEventListener("keydown", (e) => {
    if (e.target.closest && e.target.closest("select")) return;
    if (e.key === "ArrowRight" || e.key === "PageDown") show(i + 1);
    if (e.key === "ArrowLeft" || e.key === "PageUp") show(i - 1);
    if (e.key === "Escape") document.querySelectorAll("details[open]").forEach((d) => d.removeAttribute("open"));
  });
  const h = parseInt((location.hash || "").slice(1), 10);
  show(Number.isFinite(h) ? h - 1 : 0);
})();
</script>
<script src="{{MATHJAX}}"></script>
"""

if __name__ == "__main__":
    main()
