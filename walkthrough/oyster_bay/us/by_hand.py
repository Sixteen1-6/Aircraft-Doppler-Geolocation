"""Worked arithmetic for the slides: each step of one run with that run's own numbers put into the equations, so
every result can be checked with a calculator.

Each function returns {"text": [...], "eqs": [...], "rows": [...]}: plain sentences, LaTeX equations with the numbers
filled in, and a table. Only the run's saved outputs are read; where a value comes from a long sum (a median over
600 frames, a mean over 482 samples), the table shows a few of its terms and the slide says so.
"""
import itertools
import math

import numpy as np

import common
from common import C

from afg.audio import sample_spec
from afg.geo import geodetic_to_ecef
from afg.scoring import CurveModel, _event_scores

R_EARTH = 6371008.8                      # m, mean Earth radius (the haversine distance uses it too)


def T(template, **values):
    """Fill the «name» slots of a LaTeX template with already formatted numbers."""
    for k, v in values.items():
        template = template.replace(f"«{k}»", str(v))
    return template


def clock(utc):
    """UTC seconds as hh:mm:ss.s."""
    s = float(utc) % 86400
    return f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{s % 60:04.1f}"


# ---------------------------------------------------------------- 1 spectrogram

def spectrogram(spec, fit):
    """Grid sizes of the picture, and one pixel: the first fly-over's closest approach."""
    fs, win, hop = int(spec["fs"]), float(spec["win_s"]), float(spec["hop_s"])
    t, f = spec["t"], spec["f"]
    df = float(f[1] - f[0])
    nfft = round(fs / df)
    n_win, n_hop = round(win * fs), round(hop * fs)
    n_samples = round(float(spec["duration"]) * fs)
    frames = (n_samples - n_win) // n_hop + 1
    ti = int(np.argmin(np.abs(t - fit["t_cpa_rx"])))
    fi = int(np.argmin(np.abs(f - fit["f0"])))
    p_db, w_db = float(spec["Pdb"][fi, ti]), float(spec["W"][fi, ti])
    eqs = [T(r"\Delta f=\frac{f_s}{N_\mathrm{FFT}}=\frac{«fs»}{«nfft»}=«df»\ \mathrm{Hz},\qquad "
             r"N=«win»\ \mathrm s\times«fs»=«nw»,\quad H=«hop»\ \mathrm s\times«fs»=«nh»",
             fs=fs, nfft=nfft, df=f"{df:.4f}", win=f"{win:g}", nw=n_win, hop=f"{hop:g}", nh=n_hop),
           T(r"M=\Big\lfloor\frac{L-N}{H}\Big\rfloor+1=\Big\lfloor\frac{«L»-«nw»}{«nh»}\Big\rfloor+1=«M»",
             L=f"{n_samples:,}".replace(",", r"\,"), nw=n_win, nh=n_hop, M=f"{frames:,}".replace(",", r"\,")),
           T(r"W=P_\mathrm{dB}-\text{usual level}=«p»-(«u»)=«w»\ \mathrm{dB}",
             p=f"{p_db:.1f}", u=f"{p_db - w_db:.1f}", w=f"{w_db:.1f}")]
    rows = [("sample rate fs", f"{fs} Hz"), ("window N", f"{win:g} s = {n_win} samples"),
            ("hop H", f"{hop:g} s = {n_hop} samples"), ("FFT length", f"{nfft} (zero-padded)"),
            ("columns M", f"{frames:,} (stored: {t.size:,})"), ("rows 18-600 Hz", f"{f.size:,}"),
            ("pixel", f"t = {t[ti]:.1f} s, f = {f[fi]:.2f} Hz"), ("raw power P_dB", f"{p_db:.1f} dB"),
            ("whitened W", f"{w_db:.1f} dB above the row's usual level")]
    text = ["The usual level of a pixel is its row's median over 120 s around that moment (600 columns), plus the "
            "median of its column after that (2,385 rows). Medians of that many numbers are not hand work, so the "
            "slide gives the level itself."]
    return {"text": text, "eqs": eqs, "rows": rows}


# ---------------------------------------------------------------- 2 straight-pass fit

def fit(e, trace):
    """Speed, engine pitch and distance from the fitted end pitches and centre slope; then five points of the
    fitted curve, computed forwards, next to the traced ridge."""
    f = e["fit"]
    c = float(f.get("c", C))
    fh, fl, slope = f["f_hi_asym"], f["f_lo_asym"], f["cpa_slope_hz_s"]
    v = c * (fh - fl) / (fh + fl)
    f0 = 2 * fh * fl / (fh + fl)
    d = f0 * v ** 2 / (c * abs(slope))
    eqs = [T(r"v=c\,\frac{f_\mathrm{hi}-f_\mathrm{lo}}{f_\mathrm{hi}+f_\mathrm{lo}}"
             r"=«c»\cdot\frac{«fh»-«fl»}{«fh»+«fl»}=«v»\ \mathrm{m/s}",
             c=f"{c:g}", fh=f"{fh:.2f}", fl=f"{fl:.2f}", v=f"{v:.1f}"),
           T(r"f_0=\frac{2f_\mathrm{hi}f_\mathrm{lo}}{f_\mathrm{hi}+f_\mathrm{lo}}"
             r"=\frac{2\cdot«fh»\cdot«fl»}{«fh»+«fl»}=«f0»\ \mathrm{Hz}",
             fh=f"{fh:.2f}", fl=f"{fl:.2f}", f0=f"{f0:.2f}"),
           T(r"d=\frac{f_0\,v^2}{c\,|\dot f_\mathrm{CPA}|}=\frac{«f0»\cdot«v»^2}{«c»\cdot«s»}=«d»\ \mathrm m,"
             r"\qquad k=\frac{v^2}{d}=«k»\ \mathrm{m/s^2}",
             f0=f"{f0:.2f}", v=f"{v:.1f}", c=f"{c:g}", s=f"{abs(slope):.4f}", d=f"{d:,.0f}".replace(",", r"\,"),
             k=f"{v ** 2 / d:.3f}")]
    rows = []
    for tau in (-60, -30, 0, 30, 60):
        r = math.sqrt(d ** 2 + (v * tau) ** 2)
        rdot = v ** 2 * tau / r
        fr = f0 / (1 + rdot / c)
        tr = f["t_cpa_rx"] + tau + (r - d) / c
        near = np.abs(trace[:, 0] - tr)
        traced = f"{trace[np.argmin(near), 1]:.2f} Hz" if near.min() <= 0.6 else "-"
        rows.append((f"τ = {tau:+d} s", f"R {r:,.0f} m, Ṙ {rdot:+.1f} m/s, f {fr:.2f} Hz at t {tr:.1f} s; "
                                        f"traced {traced}"))
    text = ["The fit finds f_hi, f_lo and the slope from all the traced points at once; these lines rebuild speed, "
            "pitch and distance from them. The table then runs the model forwards: pick τ (seconds of flight from "
            "closest approach), get the distance R, its rate Ṙ, the pitch heard and when it arrives."]
    eqs.append(T(r"R=\sqrt{d^2+v^2\tau^2},\quad \dot R=\frac{v^2\tau}{R},\quad f=\frac{f_0}{1+\dot R/c},"
                 r"\quad t=t_\mathrm{CPA}+\tau+\frac{R-d}{c},\quad t_\mathrm{CPA}=«t»\ \mathrm s",
                 t=f"{f['t_cpa_rx']:.1f}"))
    return {"text": text, "eqs": eqs, "rows": rows}


# ---------------------------------------------------------------- 3 crossing of the two abeam lines

def _state(R, fid, t, lat0, lon0):
    a, b = R.flight_slice(fid, t - 2, t + 2)
    i = a + int(np.argmin(np.abs(R.t[a:b] - t)))
    east = R_EARTH * math.cos(math.radians(lat0)) * math.radians(R.lon[i] - lon0)
    north = R_EARTH * math.radians(R.lat[i] - lat0)
    gs = math.hypot(R.ve[i], R.vn[i])
    return {"t": float(R.t[i]), "e": east, "n": north, "h": float(R.h[i]), "gs": gs,
            "u": (R.ve[i] / gs, R.vn[i] / gs), "hdg": math.degrees(math.atan2(R.ve[i], R.vn[i])) % 360}


def crossing(R, ans, evs):
    """Both planes at their closest approach in east/north metres from the answer; where their abeam lines cross;
    the slant distances, k and heard times there, checked against the two fly-overs' windows."""
    lat0, lon0 = ans["lat"], ans["lon"]
    A = _state(R, ans["fid1"], ans["t1_cpa"], lat0, lon0)
    B = _state(R, ans["fid2"], ans["t2_cpa"], lat0, lon0)
    na = (-A["u"][1], A["u"][0])                               # A's heading turned 90° left
    nb = (-B["u"][1], B["u"][0])
    g = (B["e"] - A["e"], B["n"] - A["n"])
    num = g[0] * B["u"][0] + g[1] * B["u"][1]
    den = na[0] * B["u"][0] + na[1] * B["u"][1]
    s = num / den
    m = (A["e"] + s * na[0], A["n"] + s * na[1])
    h_mic = ans["elev"] + 2.0
    r_a = abs(s)
    r_b = abs((m[0] - B["e"]) * nb[0] + (m[1] - B["n"]) * nb[1])
    d_a = math.hypot(r_a, A["h"] - h_mic)
    d_b = math.hypot(r_b, B["h"] - h_mic)
    heard_a, heard_b = A["t"] + d_a / C, B["t"] + d_b / C
    gap, dt = heard_b - heard_a, evs[1]["t_rec"] - evs[0]["t_rec"]
    t0 = heard_a - evs[0]["t_rec"]
    eqs = [T(r"\mathbf p_A=(«ae»,\ «an»),\ \mathbf u_A=(«aue»,\ «aun»),\ \mathbf n_A=(«nae»,\ «nan»)",
             ae=f"{A['e']:.0f}", an=f"{A['n']:.0f}", aue=f"{A['u'][0]:.3f}", aun=f"{A['u'][1]:.3f}",
             nae=f"{na[0]:.3f}", nan=f"{na[1]:.3f}"),
           T(r"\mathbf p_B=(«be»,\ «bn»),\ \mathbf u_B=(«bue»,\ «bun»)",
             be=f"{B['e']:.0f}", bn=f"{B['n']:.0f}", bue=f"{B['u'][0]:.3f}", bun=f"{B['u'][1]:.3f}"),
           T(r"s=\frac{(\mathbf p_B-\mathbf p_A)\cdot\mathbf u_B}{\mathbf n_A\cdot\mathbf u_B}"
             r"=\frac{«num»}{«den»}=«s»\ \mathrm m,\qquad \mathbf m=\mathbf p_A+s\,\mathbf n_A=(«me»,\ «mn»)",
             num=f"{num:.0f}", den=f"{den:.3f}", s=f"{s:.0f}", me=f"{m[0]:.0f}", mn=f"{m[1]:.0f}"),
           T(r"d_A=\sqrt{«ra»^2+«ha»^2}=«da»\ \mathrm m,\quad d_B=\sqrt{«rb»^2+«hb»^2}=«db»\ \mathrm m",
             ra=f"{r_a:.0f}", ha=f"{A['h'] - h_mic:.0f}", da=f"{d_a:.0f}",
             rb=f"{r_b:.0f}", hb=f"{B['h'] - h_mic:.0f}", db=f"{d_b:.0f}"),
           T(r"\Big(t_B+\frac{d_B}{c}\Big)-\Big(t_A+\frac{d_A}{c}\Big)=«gap»\ \mathrm s"
             r"\quad\text{vs heard}\quad \Delta t=«dt»\ \mathrm s\quad(\pm12)",
             gap=f"{gap:.1f}", dt=f"{dt:.1f}")]
    e1, e2 = evs
    ok = lambda x, lo, hi: "inside" if lo <= x <= hi else "OUTSIDE"
    rows = [("plane A (E1)", f"{ans['flight1']}, {A['gs']:.0f} m/s heading {A['hdg']:.0f}°, "
                             f"{A['h'] - h_mic:.0f} m above the microphone at {clock(A['t'])} UTC"),
            ("plane B (E2)", f"{ans['flight2']}, {B['gs']:.0f} m/s heading {B['hdg']:.0f}°, "
                             f"{B['h'] - h_mic:.0f} m above the microphone at {clock(B['t'])} UTC"),
            ("crossing m", f"{math.hypot(*m):.0f} m from the final answer (refined later on the curved paths)"),
            ("A: speed, k, distance", f"{A['gs']:.0f} m/s {ok(A['gs'], e1['v_min'], e1['v_max'])} "
                                      f"[{e1['v_min']:.0f}, {e1['v_max']:.0f}]; k {A['gs'] ** 2 / d_a:.2f} "
                                      f"{ok(A['gs'] ** 2 / d_a, e1['k_min'], e1['k_max'])} "
                                      f"[{e1['k_min']:.2f}, {e1['k_max']:.2f}]"),
            ("B: speed, k, distance", f"{B['gs']:.0f} m/s {ok(B['gs'], e2['v_min'], e2['v_max'])} "
                                      f"[{e2['v_min']:.0f}, {e2['v_max']:.0f}]; k {B['gs'] ** 2 / d_b:.2f} "
                                      f"{ok(B['gs'] ** 2 / d_b, e2['k_min'], e2['k_max'])} "
                                      f"[{e2['k_min']:.2f}, {e2['k_max']:.2f}]"),
            ("heard gap", f"{gap:.1f} s vs {dt:.1f} s: off by {abs(gap - dt):.1f} s (allowed {common.GAP_TOL:g})"),
            ("recording started", f"T0 = t_A + d_A/c - t_E1 = {clock(t0)} UTC "
                                  f"(final answer: {clock(ans['rec_start_utc'])})")]
    text = ["East/north are metres from the final answer: east = R·cos(lat)·Δlon, north = R·Δlat, R = 6,371 km. "
            "u is each plane's direction of travel, n points 90° to its left. The microphone is on A's abeam line "
            "(p_A + s·n_A) and on B's ((m - p_B)·u_B = 0); solving both gives s."]
    return {"text": text, "eqs": eqs, "rows": rows, "t0": t0}


# ---------------------------------------------------------------- 4 the predicted curve on the picture

def curve(R, scale_spec, ans, evs, k):
    """Five samples of the curve the scorer draws for event k at the answer, read off the picture, and the full
    mean that is the event's score."""
    obs = geodetic_to_ecef(ans["lat"], ans["lon"], ans["elev"] + 2.0)
    model = CurveModel(R, C)
    cu0 = model.curve(int(ans["fid1"]), obs, float(ans["t1_cpa"]), 80.0)
    cu = cu0 if k == 0 else model.curve(int(ans["fid2"]), obs, float(ans["t2_cpa"]), 80.0)
    off0 = cu0["t_cpa_rx"] - evs[0]["t_rec"]
    # A candidate read from an older traffic.json has no "delta". The scorer sets rec_start_utc = off0 + delta,
    # so delta follows from the clock.
    delta = float(ans["delta"]) if "delta" in ans else float(ans["rec_start_utc"]) - float(off0)
    sigma, f0 = float(ans["scales"][k]), float(evs[k]["f0"])
    t0 = off0 + delta
    centre = evs[0]["t_rec"] if k == 0 else cu["t_cpa_rx"] - off0
    full = float(_event_scores(scale_spec, cu, off0, centre, f0, 60.0, 0.5, np.array([delta]), np.array([sigma]),
                               [1, 2])[0, 0])
    rows = []
    for dtr in (-60, -30, 0, 30, 60):
        rec = centre + dtr
        utc = rec + t0
        ratio = float(np.interp(utc, cu["t_rx"], cu["ratio"]))
        rng = float(np.interp(utc, cu["t_rx"], cu["rng"]))
        rdot = C * (1 / ratio - 1)
        f1 = sigma * f0 * ratio
        w1, w2 = (float(sample_spec(scale_spec, np.array([rec]), np.array([h * f1]))[0]) for h in (1, 2))
        rows.append((f"t = {rec:.1f} s ({clock(utc)})", f"R {rng:,.0f} m, Ṙ {rdot:+.1f} m/s, ratio {ratio:.4f}, "
                                                         f"f {f1:.2f} Hz: W {w1:.1f}, 2f: W {w2:.1f}"))
    eqs = [T(r"f=\sigma f_0\,\frac{1}{1+\dot R/c},\quad \sigma=«sg»,\ f_0=«f0»\ \mathrm{Hz},\quad "
             r"t_\mathrm{rec}=t_\mathrm{UTC}-T_0,\ T_0=\text{«t0» UTC}",
             sg=f"{sigma:.4f}", f0=f"{f0:.2f}", t0=clock(t0)),
           T(r"E_«k»=\frac{1}{2\cdot241}\sum_{i=1}^{241}\sum_{h=1}^{2}\operatorname{clip}\big(W(t_i,h f_i),0,30\big)"
             r"=«e»\ \mathrm{dB}\quad(\text{scorer: }«s»)",
             k=k + 1, e=f"{full:.2f}", s=f"{ans['events'][k]:.2f}")]
    text = ["R is the distance from the microphone to the plane's real ADS-B position when the sound left it, Ṙ how "
            "fast that distance changes. The 241 times run every 0.5 s across ±60 s around the fly-over; the table "
            "shows 5. W is read off the picture between pixels (bilinear), at the pitch and at twice the pitch."]
    return {"text": text, "eqs": eqs, "rows": rows}


# ---------------------------------------------------------------- 5 luck and evidence

def luck(H, finals):
    """How each luck rate is counted, what a confirmation is worth, and the exact chance that luck gives another
    finalist as much evidence as the best one."""
    if H["luck"].get("per_flyover"):
        return luck_v3(H, finals)
    q = np.asarray(H["luck"]["per_holdout"], float)
    tries = len(finals) * int(H["luck"]["shifts"])
    w = np.log(1 / q)
    best = max(r.get("holdout_evidence", 0.0) for r in finals)
    rows = [(f"H{j + 1}", f"{round(qj * (tries + 1) - 1)} lucky matches in {tries} tries: "
                          f"q = ({round(qj * (tries + 1) - 1)}+1)/({tries}+1) = {qj:.4f}, worth ln(1/q) = {wj:.2f}")
            for j, (qj, wj) in enumerate(zip(q, w))]
    terms = []
    for n in range(1, len(q) + 1):
        for sub in itertools.combinations(range(len(q)), n):
            if w[list(sub)].sum() >= best - 1e-9:
                p = float(np.prod([q[j] if j in sub else 1 - q[j] for j in range(len(q))]))
                terms.append((sub, w[list(sub)].sum(), p))
    p_null = sum(t[2] for t in terms)
    shown = sorted(terms, key=lambda t: -t[2])[:6]
    rows += [("subset " + "+".join(f"H{j + 1}" for j in sub), f"worth {ws:.2f} ≥ {best:.2f}; chance "
             + " · ".join(f"{q[j]:.4f}" if j in sub else f"(1-{q[j]:.4f})" for j in range(len(q))) + f" = {p:.5f}")
             for sub, ws, p in shown]
    if len(terms) > len(shown):
        rest = sum(t[2] for t in terms) - sum(t[2] for t in shown)
        rows.append((f"{len(terms) - len(shown)} more subsets", f"adding {rest:.5f}"))
    verdict = r"\ \lt\ 0.5\ \Rightarrow\ \text{located}" if (len(finals) - 1) * p_null < 0.5 else \
        r"\ \ge\ 0.5\ \Rightarrow\ \text{not located}"
    eqs = [T(r"P_\mathrm{luck}=\sum_{S:\ \sum_{j\in S}\ln(1/q_j)\ \ge\ «b»}\ \prod_{j\in S}q_j\prod_{j\notin S}(1-q_j)"
             r"=«p»", b=f"{best:.2f}", p=f"{p_null:.5f}"),
           T(r"\mathbb E[\text{others}]=(N-1)\,P_\mathrm{luck}=«n»\cdot«p»=«e»" + verdict,
             n=len(finals) - 1, p=f"{p_null:.5f}", e=f"{(len(finals) - 1) * p_null:.3f}")]
    text = [f"Each hold-out was checked again at {H['luck']['shifts']} wrong times at all {len(finals)} finalists: "
            f"{tries} tries. A subset S of hold-outs is a way luck could confirm; it counts if it is worth at least "
            f"the best finalist's evidence ({best:.2f})."]
    return {"text": text, "eqs": eqs, "rows": rows}


def luck_v3(H, finals):
    """v3.1 (several searches): each fly-over's luck rate is counted over the finalists that held it out. An answer's
    p_luck is the chance that luck alone confirms, over its own hold-outs, at least its evidence; answers are ranked
    by p_luck, and E[others] sums, over every other answer, the chance that luck gives it a p_luck as small."""
    L = H["luck"]
    q, n = L["per_flyover"], L["tries_per_flyover"]
    w = {k: math.log(1 / v) for k, v in q.items()}
    rows = [(k, f"{round(q[k] * (n[k] + 1) - 1)} lucky matches in {n[k]} tries: q = ({round(q[k] * (n[k] + 1) - 1)}"
                f"+1)/({n[k]}+1) = {q[k]:.4f}, worth ln(1/q) = {w[k]:.2f}") for k in q]

    def p_luck(js, e_min):
        if e_min <= 0:
            return 1.0
        return sum(float(np.prod([q[k] if k in sub else 1 - q[k] for k in js]))
                   for m in range(1, len(js) + 1) for sub in itertools.combinations(js, m)
                   if sum(w[k] for k in sub) >= e_min - 1e-9)

    answers = {}
    for r in finals:
        if "answer_group" in r and not r.get("left_out"):
            answers.setdefault(r["answer_group"], r)
    fin = H.get("finalists", [])
    first = finals[fin[0]]["answer_group"] if fin else None
    p_star = H.get("best_p_luck", 1.0)
    terms = []
    for g, r in sorted(answers.items()):
        if g == first:
            continue
        js = r.get("answer_holdouts", r.get("holdout_names", []))      # v3 outputs lack answer_holdouts
        p = sum(float(np.prod([q[k] if k in sub else 1 - q[k] for k in js]))
                for m in range(1, len(js) + 1) for sub in itertools.combinations(js, m)
                if p_luck(js, sum(w[k] for k in sub)) <= p_star + 1e-12)
        terms.append((g, finals.index(r), js, p))
    others = sum(t[3] for t in terms)
    shown = sorted(terms, key=lambda t: -t[3])[:6]
    rows += [(f"answer {g + 1} (#{i + 1})",
              f"hold-outs {'+'.join(js)}: chance luck gives p_luck ≤ {p_star:.4f} = {p:.5f}") for g, i, js, p in shown]
    if len(terms) > len(shown):
        rows.append((f"{len(terms) - len(shown)} more answers", f"adding {others - sum(t[3] for t in shown):.5f}"))
    verdict = r"\ \lt\ 0.5" if others < 0.5 else r"\ \ge\ 0.5"
    eqs = [T(r"p_\mathrm{luck}(E;H)=\sum_{S\subseteq H:\ \sum_{j\in S}\ln(1/q_j)\ \ge\ E}\ "
             r"\prod_{j\in S}q_j\prod_{j\in H\setminus S}(1-q_j),\qquad p^*=«p»", p=f"{p_star:.4f}"),
           T(r"\mathbb E[\text{others}]=\sum_{g\ne g^*}P\big(p_\mathrm{luck,g}\le p^*\big)=«e»" + verdict,
             e=f"{others:.3f}")]
    text = [f"{len(finals)} finalists from {len({r['search'] for r in finals})} searches form {len(answers)} "
            f"answers (finalists of searches built on a suspect fly-over left out). Each fly-over was checked again at "
            f"up to {L['shifts']} wrong times at every finalist that held it out. H is an answer's set of hold-outs."]
    return {"text": text, "eqs": eqs, "rows": rows, "others": others}

# ---------------------------------------------------------------- 6 grading distance

def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    d = 2 * R_EARTH * math.asin(math.sqrt(a))
    eqs = [T(r"a=\sin^2\frac{\Delta\varphi}{2}+\cos\varphi_1\cos\varphi_2\sin^2\frac{\Delta\lambda}{2}=«a»,\qquad "
             r"d=2R\arcsin\sqrt a=2\cdot6\,371\,009\cdot\arcsin\sqrt{«a»}=«d»\ \mathrm m",
             a=f"{a:.4e}".replace("e-0", r"\times10^{-").replace("e-", r"\times10^{-") + "}", d=f"{d:,.0f}")]
    return {"text": [], "eqs": eqs, "rows": [("Δφ, Δλ", f"{math.degrees(dp):.5f}°, {math.degrees(dl):.5f}°")],
            "d": d}
