"""Detections + range scores -> posterior over cells (and weeks), regions, best cell, verdict.

Pure NumPy on arrays and a species table: no file access, no models. The formulas are stated in README.md
("Method"); the constants are in config.py.
"""
from __future__ import annotations

import math

import numpy as np

# ---------------------------------------------------------------------------------------------------------------
# small formulas


def trust(e, e0, cfg):
    """q = q_max * E / (E + E0): how far a detection is believed."""
    return cfg.q_max * e / (e + e0)


def alpha_for(q, ruled_out, cfg):
    """(alpha, S_q): the exponent on the likelihood, from the trust-weighted count of species that discriminate.

    Each species counts q / q_max times the share of the search area it rules out (1 - mean rt). A species that
    is in range everywhere has log L = 0 everywhere, so it counts nothing and cannot flatten the map.
    """
    weights = np.asarray(q, dtype=np.float64) / cfg.q_max * np.asarray(ruled_out, dtype=np.float64)
    s_q = max(1.0, float(np.sum(weights)))
    return 1.0 / (1.0 + cfg.rho * (s_q - 1.0)), s_q


def soft_mask(r, cfg):
    """rt = min(1, gain * r): the range score used as a soft in-range / out-of-range mask."""
    return np.minimum(1.0, cfg.range_gain * np.asarray(r, dtype=np.float64))


def likelihood(q, rt):
    """L = (1 - q) + q * rt. The flat term is the chance that the identification is wrong."""
    return (1.0 - q) + q * np.asarray(rt, dtype=np.float64)


def mean_range(r, area):
    """Area-weighted mean of the raw range score over the search area (and over weeks): one value per species."""
    w = area / area.sum()
    return np.einsum("wcs,c->s", r.astype(np.float64), w) / r.shape[0]


# ---------------------------------------------------------------------------------------------------------------
# which species count


def candidates(species, joined, cfg):
    """Labels whose range column has to be computed: scored group, has a column, and enough evidence to matter.

    A class with E below accept_fraction * e0_floor can neither be accepted nor raise E0, so its range is not needed.
    """
    floor = cfg.accept_fraction * cfg.e0_floor
    return [s["label"] for s in species
            if s["taxon_group"] in cfg.scored_groups and joined[s["label"]][0] is not None and s["E"] >= floor]


def classify(species, joined, rbar, cfg):
    """Give every detected class a status and a trust. Returns (rows, e0, e_ctrl).

    rbar: {label: mean range over the search area} for the candidates.
    Statuses: used | rejected | no_range_data | not_expected_in_search_area | not_scored.
    """
    controls = [s["E"] for s in species if s["label"] in rbar and rbar[s["label"]] < cfg.rbar_min]
    e_ctrl = max(controls, default=0.0)
    e0 = max(cfg.e0_floor, e_ctrl)
    rows = []
    for s in species:
        row = dict(s)
        col, how = joined[s["label"]]
        row["range_join"] = how
        row["rbar"] = None
        row["q"] = None
        if s["taxon_group"] not in cfg.scored_groups:
            row["status"], row["reason"] = "not_scored", "not a bird class"
        elif col is None:
            row["status"], row["reason"] = "no_range_data", "the range model has no column for this class"
        elif s["label"] not in rbar:
            row["status"], row["reason"] = "rejected", f"E {s['E']:.2f} below {cfg.accept_fraction:g} x E0"
        else:
            row["rbar"] = float(rbar[s["label"]])
            row["q"] = float(trust(s["E"], e0, cfg))
            if row["rbar"] < cfg.rbar_min:
                row["status"] = "not_expected_in_search_area"
                row["reason"] = "mean range below the floor: likely a misidentification"
            elif s["E"] < cfg.accept_fraction * e0:
                row["status"], row["reason"] = "rejected", f"E {s['E']:.2f} below {cfg.accept_fraction:g} x E0"
            else:
                row["status"], row["reason"] = "used", ""
        rows.append(row)
    return rows, e0, e_ctrl


# ---------------------------------------------------------------------------------------------------------------
# regions and ranks, with ties taken whole


def tie_keys(p, area, cfg):
    """log density rounded, so that cells on a plateau fall in one tie group."""
    return np.round(np.log(p / area), cfg.tie_decimals)


def _groups(p, area, cfg):
    keys, inv = np.unique(tie_keys(p, area, cfg), return_inverse=True)
    order = np.arange(keys.size)[::-1]                      # densest group first
    rank = np.empty(keys.size, dtype=np.int64)
    rank[order] = np.arange(keys.size)
    cell_rank = rank[inv]                                   # 0 = densest group
    mass = np.bincount(cell_rank, weights=p, minlength=keys.size)
    area_g = np.bincount(cell_rank, weights=area, minlength=keys.size)
    return cell_rank, mass, area_g


def region(p, area, level, cfg):
    """The leading tie groups, taken whole, until their mass reaches `level`. Returns (mask, mass, area)."""
    cell_rank, mass, area_g = _groups(p, area, cfg)
    cum = np.cumsum(mass)
    k = int(np.searchsorted(cum, level - 1e-12, side="left"))
    k = min(k, mass.size - 1)
    return cell_rank <= k, float(cum[k]), float(area_g[: k + 1].sum())


def rank_stats(p, area, cell, cfg):
    """Where one cell stands in a map: mass and area strictly denser, and tied with it.

    u = M_denser + M_tied / 2 (calibration level); a = (A_denser + A_tied / 2) / A_total (area rank, 0 = best).
    The cell is inside the level-p region if and only if M_denser < p.
    """
    cell_rank, mass, area_g = _groups(p, area, cfg)
    k = int(cell_rank[cell])
    m_denser, a_denser = float(mass[:k].sum()), float(area_g[:k].sum())
    m_tied, a_tied = float(mass[k]), float(area_g[k])
    return {
        "m_denser": m_denser, "m_tied": m_tied, "a_denser": a_denser, "a_tied": a_tied,
        "u": m_denser + 0.5 * m_tied,
        "a": (a_denser + 0.5 * a_tied) / float(area.sum()),
        "n_cells_denser": int((cell_rank < k).sum()),
        "n_cells_tied": int((cell_rank == k).sum()),
    }


# ---------------------------------------------------------------------------------------------------------------
# point estimate


def _unit(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=1)


def expected_distance_km(p, lat, lon, rows, cfg, chunk=128):
    """For each cell in `rows`: sum_y p(y) * great-circle distance to y, in km.

    Distances come from the chord between unit vectors (2 * asin(chord / 2)), which stays exact for nearby and
    identical points where acos of a dot product does not.
    """
    u = _unit(np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64))
    rows = np.asarray(rows)
    out = np.empty(rows.size, dtype=np.float64)
    for a in range(0, rows.size, chunk):
        diff = u[rows[a:a + chunk], None, :] - u[None, :, :]
        chord = np.sqrt(np.einsum("xyk,xyk->xy", diff, diff))
        out[a:a + chunk] = (2.0 * np.arcsin(np.minimum(1.0, chord / 2.0))) @ p
    return out * cfg.earth_radius_km


def point_estimate(p, lat, lon, inside, cfg):
    """(cell, expected_error_km): the cell of `inside` with the smallest expected distance to the truth under p.

    Lowest cell number on ties (costs are compared after rounding to 1e-6 km, so float noise cannot pick).
    """
    rows = np.flatnonzero(inside)
    cost = np.round(expected_distance_km(p, lat, lon, rows, cfg), 6)
    k = int(np.argmin(cost))
    return int(rows[k]), float(cost[k])


# ---------------------------------------------------------------------------------------------------------------
# verdict pieces


def conflict(out_of_range_count, q, cfg):
    """(m, bound, flagged). m = the smallest number of used species that are out of range at any one place
    (and week); flagged when m exceeds what wrong identifications alone would explain."""
    q = np.asarray(q, dtype=np.float64)
    m = int(np.min(out_of_range_count)) if q.size else 0
    bound = float(np.sum(1.0 - q) + cfg.conflict_sigmas * math.sqrt(float(np.sum(q * (1.0 - q)))))
    return m, bound, m > bound


def circular_week_distance(a, b, n_weeks):
    d = np.abs(np.asarray(a) - np.asarray(b))
    return np.minimum(d, n_weeks - d)


def week_summary(pw, cfg):
    """Time of year from the week marginal: best week (smallest expected circular error), 90 % week set
    (ties taken whole), the month distribution, and whether there is a usable date cue at all."""
    n = cfg.n_weeks
    weeks = np.arange(1, n + 1)
    cost = np.round((circular_week_distance(weeks[:, None], weeks[None, :], n) * pw[None, :]).sum(axis=1), 9)
    best = int(weeks[int(np.argmin(cost))])
    mask, mass, _ = region(pw, np.ones(n), 0.9, cfg)
    usable = int(mask.sum()) <= cfg.max_week_set
    months = pw.reshape(12, n // 12).sum(axis=1)
    return {
        "verdict": "weeks" if usable else "no_usable_date_cue",
        "best_week": best if usable else None,
        "expected_error_weeks": float(cost.min()) if usable else None,
        "set90_weeks": [int(w) for w in weeks[mask]],
        "set90_mass": mass,
        "posterior": pw,
        "months": months,
    }


# ---------------------------------------------------------------------------------------------------------------
# the whole thing


def posterior(r_used, q, area, cfg, alpha=None):
    """(P, alpha, s_q, out_of_range_count). P has shape (weeks, cells) and sums to 1 over both.

    log P(x, w) = log area(x) + alpha * sum_s log L_s(x, w); the prior over weeks is uniform. alpha comes from
    alpha_for unless it is given.
    """
    n_weeks, n_cells = r_used.shape[0], r_used.shape[1]
    q = np.asarray(q, dtype=np.float64)
    w_area = area / area.sum()
    total = np.zeros((n_weeks, n_cells), dtype=np.float64)
    out_count = np.zeros((n_weeks, n_cells), dtype=np.int32)
    ruled_out = np.zeros(q.size, dtype=np.float64)
    for k in range(q.size):
        rt = soft_mask(r_used[:, :, k], cfg)
        total += np.log(likelihood(q[k], rt))
        out_count += rt < cfg.in_range
        ruled_out[k] = 1.0 - float((rt @ w_area).mean())
    a, s_q = alpha_for(q, ruled_out, cfg)
    if alpha is not None:
        a = float(alpha)
    logp = np.log(area)[None, :] + a * total
    logp -= logp.max()
    p = np.exp(logp)
    p /= p.sum()
    return p, a, s_q, out_count


def score(species, joined, cand_labels, r, area, lat, lon, cfg, date_known):
    """Score one recording.

    species      rows from identify.summarise
    joined       {label: (range column or None, how)} for every row
    cand_labels  the labels whose range was computed, in the order of r's last axis
    r            float32 (weeks, cells, len(cand_labels)): raw range scores; weeks = 1 when the date is known
    area, lat, lon   per cell
    """
    area = np.asarray(area, dtype=np.float64)
    rbar = dict(zip(cand_labels, mean_range(r, area).tolist())) if cand_labels else {}
    rows, e0, e_ctrl = classify(species, joined, rbar, cfg)
    used = [row for row in rows if row["status"] == "used"]
    pos = {lab: k for k, lab in enumerate(cand_labels)}
    idx = [pos[row["label"]] for row in used]
    q = np.array([row["q"] for row in used], dtype=np.float64)
    r_used = r[:, :, idx] if idx else np.zeros((r.shape[0], area.size, 0), dtype=np.float32)
    p, a, s_q, out_count = posterior(r_used, q, area, cfg)
    return _finish(rows, used, r_used, q, p, a, s_q, out_count, e0, e_ctrl, area, lat, lon, cfg, date_known)


def _finish(rows, used, r_used, q, p, a, s_q, out_count, e0, e_ctrl, area, lat, lon, cfg, date_known):
    """From a posterior to the result: regions, best cell, conflict check, verdict. Shared by both range sources."""
    total_area = float(area.sum())
    px = p.sum(axis=0)

    regions = {}
    for level in cfg.region_levels:
        mask, mass, reg_area = region(px, area, level, cfg)
        regions[f"{round(level * 100)}"] = {
            "mask": mask, "mass": mass, "area_km2": reg_area, "share_of_conus": reg_area / total_area,
            "n_cells": int(mask.sum()),
        }
    first = regions[f"{round(cfg.region_levels[0] * 100)}"]
    best_cell, expected_km = point_estimate(px, lat, lon, first["mask"], cfg)

    m, bound, flagged = conflict(out_count, q, cfg)
    widest = regions[f"{round(cfg.region_levels[-1] * 100)}"]
    reasons = []
    if len(used) < cfg.min_species:
        reasons.append(f"{len(used)} species carry range information; at least {cfg.min_species} are needed")
    if widest["share_of_conus"] > cfg.max_region_share:
        reasons.append(f"the {round(cfg.region_levels[-1] * 100)} % region covers "
                       f"{100 * widest['share_of_conus']:.0f} % of CONUS, more than "
                       f"{100 * cfg.max_region_share:.0f} %")
    if flagged:
        reasons.append(f"species do not fit one place: at the best-fitting place {m} used species are out of "
                       f"range, more than the {bound:.2f} that wrong identifications would explain")
    weeks = None if date_known else week_summary(p.sum(axis=1), cfg)
    return {
        "species": rows,
        "used_labels": [row["label"] for row in used],
        "r_used": r_used,
        "e0": e0, "e_ctrl": e_ctrl, "alpha": a, "s_q": s_q,
        "p_cells": px,
        "regions": regions,
        "best": {"cell_index": best_cell, "p_cell": float(px[best_cell]), "expected_error_km": expected_km},
        "conflict": {"min_out_of_range": m, "bound": bound, "flagged": bool(flagged)},
        "verdict": "no_usable_bird_cue" if reasons else "region",
        "verdict_reason": "; ".join(reasons) if reasons else
                          f"{len(used)} species used; the 90 % region covers "
                          f"{100 * widest['share_of_conus']:.0f} % of CONUS",
        "weeks": weeks,
    }


# ---------------------------------------------------------------------------------------------------------------
# the second range source: checklist frequency instead of a range mask (gbif.py fetches the counts)


def frequency_candidates(species, cfg):
    """Labels whose checklist frequency has to be fetched: scored group, and enough evidence to matter."""
    floor = cfg.accept_fraction * cfg.e0_floor
    return [s["label"] for s in species if s["taxon_group"] in cfg.scored_groups and s["E"] >= floor]


def mean_frequency(f, area):
    """b: the area-weighted mean of the frequency over the search area, one value per species."""
    return (area / area.sum()) @ np.asarray(f, dtype=np.float64)


def frequency_likelihood(q, f, b):
    """L = (1 - q) + q * f / b, i.e. (q * f + (1 - q) * b) / b: the flat term is a wrong identification, which
    says nothing about the place. Its area-weighted mean over the search area is 1 whatever q is."""
    return (1.0 - q) + q * np.asarray(f, dtype=np.float64) / b


def classify_frequency(species, info, b, cfg, gcfg):
    """Status and trust of every detected class under the frequency source. Returns (rows, e0, e_ctrl).

    info: {label: {"how", "fbar", ...}} for the candidates (gbif.frequencies); b: {label: mean frequency}.
    The control classes that set E0 are the birds the dataset knows but (almost) never reports in the search
    area in that month: fbar below gcfg.fbar_min.
    """
    known = {lab: e for lab, e in info.items() if e["how"] != "none"}
    controls = [s["E"] for s in species if s["label"] in known and known[s["label"]]["fbar"] < gcfg.fbar_min]
    e_ctrl = max(controls, default=0.0)
    e0 = max(cfg.e0_floor, e_ctrl)
    rows = []
    for s in species:
        row = dict(s)
        entry = info.get(s["label"])
        row["range_join"] = entry["how"] if entry else "none"
        row["rbar"] = None
        row["q"] = None
        if s["taxon_group"] not in cfg.scored_groups:
            row["status"], row["reason"] = "not_scored", "not a bird class"
        elif entry is None:
            row["status"], row["reason"] = "rejected", f"E {s['E']:.2f} below {cfg.accept_fraction:g} x E0"
        elif entry["how"] == "none":
            row["status"], row["reason"] = "no_range_data", "the checklist dataset does not know this name"
        else:
            row["rbar"] = float(b[s["label"]])
            row["q"] = float(trust(s["E"], e0, cfg))
            if entry["fbar"] < gcfg.fbar_min:
                row["status"] = "not_expected_in_search_area"
                row["reason"] = (f"on {entry['fbar']:.1e} of the search area's checklists that month, below "
                                 f"{gcfg.fbar_min:g}: likely a misidentification")
            elif s["E"] < cfg.accept_fraction * e0:
                row["status"], row["reason"] = "rejected", f"E {s['E']:.2f} below {cfg.accept_fraction:g} x E0"
            else:
                row["status"], row["reason"] = "used", ""
        rows.append(row)
    return rows, e0, e_ctrl


def frequency_posterior(f_used, q, b_used, area, gcfg):
    """(P, out_of_range_count). P has shape (1, cells) and sums to 1.

    log P(x) = log area(x) + tau * sum_s log L_s(x). A species is out of range at x when f < in_range_freq.
    """
    q = np.asarray(q, dtype=np.float64)
    total = np.zeros(area.size, dtype=np.float64)
    out_count = np.zeros(area.size, dtype=np.int32)
    for k in range(q.size):
        total += np.log(frequency_likelihood(q[k], f_used[:, k], b_used[k]))
        out_count += f_used[:, k] < gcfg.in_range_freq
    logp = np.log(area) + gcfg.tau * total
    logp -= logp.max()
    p = np.exp(logp)
    p /= p.sum()
    return p[None, :], out_count[None, :]


def score_frequency(species, info, labels, f, area, lat, lon, cfg, gcfg):
    """Score one recording with checklist frequencies. Date known only: one month, so one time slice.

    species  rows from identify.summarise
    info     {label: {"how", "fbar", ...}} for the labels whose frequency was fetched
    labels   those labels, in the order of f's last axis
    f        float64 (cells, len(labels)): smoothed checklist frequency on the search grid
    Returns the same dict as score().
    """
    area = np.asarray(area, dtype=np.float64)
    f = np.asarray(f, dtype=np.float64)
    b_all = mean_frequency(f, area) if labels else np.zeros(0)
    b = dict(zip(labels, b_all.tolist()))
    rows, e0, e_ctrl = classify_frequency(species, info, b, cfg, gcfg)
    used = [row for row in rows if row["status"] == "used"]
    pos = {lab: k for k, lab in enumerate(labels)}
    idx = [pos[row["label"]] for row in used]
    q = np.array([row["q"] for row in used], dtype=np.float64)
    f_used = f[:, idx] if idx else np.zeros((area.size, 0), dtype=np.float64)
    p, out_count = frequency_posterior(f_used, q, b_all[idx] if idx else np.zeros(0), area, gcfg)
    return _finish(rows, used, f_used[None, :, :], q, p, gcfg.tau, None, out_count, e0, e_ctrl, area, lat, lon,
                   cfg, True)
