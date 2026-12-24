"""The scoring formulas. Two kinds of test:

- arithmetic of a formula on a few hand-checkable numbers (trust, likelihood, tempering, the tie rule, the
  point estimate, the conflict bound): the expected values are worked out in the comments;
- behaviour on the frozen real tables of the Oyster Bay recording (tests/data/PROVENANCE.md), including the
  regression test on the whole hour.
"""
from __future__ import annotations

import dataclasses
import itertools

import numpy as np
import pytest
from conftest import OYSTER_BAY

from birdloc import score
from birdloc.config import DEFAULT
from birdloc.grid import haversine_km

CFG = DEFAULT


# ---------------------------------------------------------------------------------------------------------------
# arithmetic


def test_trust_saturates_slowly_and_scales_with_the_control():
    assert score.trust(1.0, 1.0, CFG) == pytest.approx(0.475)
    assert score.trust(9.0, 1.0, CFG) == pytest.approx(0.855)
    assert score.trust(2.0, 2.0, CFG) == pytest.approx(0.475)       # same evidence as a known-false class
    assert score.trust(1e9, 1.0, CFG) < 0.95
    # the acceptance threshold E = 0.5 * E0 is q = 0.95 / 3
    assert score.trust(0.5, 1.0, CFG) == pytest.approx(0.95 / 3)
    assert score.trust(1.0, 2.0, CFG) == pytest.approx(0.95 / 3)


def test_likelihood_has_a_constant_floor():
    assert score.likelihood(0.8, np.array([1.0, 0.5, 0.0])).tolist() == pytest.approx([1.0, 0.6, 0.2])
    for q in (0.317, 0.6, 0.9, 0.95):
        like = score.likelihood(q, np.linspace(0, 1, 11))
        assert like.max() / like.min() == pytest.approx(1 / (1 - q))


def test_soft_mask():
    assert score.soft_mask(np.array([0.5, 0.999, 0.25, 0.0]), CFG).tolist() == [1.0, 1.0, 0.5, 0.0]


def test_alpha_from_the_weighted_species_count():
    def alpha(n):       # n fully trusted species that each rule out the whole search area: S_q = n
        return score.alpha_for([CFG.q_max] * n, [1.0] * n, CFG)

    assert alpha(1) == (1.0, 1.0)
    assert alpha(11)[0] == pytest.approx(0.5)
    assert alpha(21)[0] == pytest.approx(1 / 3)
    weight = [alpha(n)[0] * n for n in range(1, 200)]
    assert all(b > a for a, b in itertools.pairwise(weight)) and weight[-1] < 10
    # a species with no trust, or one that is in range everywhere, does not change alpha
    base = score.alpha_for([0.9, 0.8, 0.7], [0.9, 0.5, 0.8], CFG)
    assert score.alpha_for([0.9, 0.8, 0.7, 0.0], [0.9, 0.5, 0.8, 1.0], CFG) == base
    assert score.alpha_for([0.9, 0.8, 0.7, 0.95], [0.9, 0.5, 0.8, 0.0], CFG) == base
    # fewer than one species-equivalent is never amplified
    assert score.alpha_for([0.5], [0.2], CFG) == (1.0, 1.0)
    # duplicating every species less than doubles the total weight alpha * S_q
    a1, s1 = score.alpha_for([0.9] * 6, [0.7] * 6, CFG)
    a2, s2 = score.alpha_for([0.9] * 12, [0.7] * 12, CFG)
    assert a1 * s1 < a2 * s2 < 2 * a1 * s1


def test_tie_rule_on_four_cells():
    p = np.array([0.4, 0.2, 0.2, 0.2])
    area = np.ones(4)
    mask, mass, reg_area = score.region(p, area, 0.5, CFG)
    assert mask.all() and mass == pytest.approx(1.0) and reg_area == 4.0      # the tied group is taken whole
    st = score.rank_stats(p, area, 1, CFG)
    assert st["m_denser"] == pytest.approx(0.4) and st["m_denser"] < 0.5      # so the cell is inside R_50
    assert st["u"] == pytest.approx(0.7)                                       # 0.4 + 0.6 / 2
    assert st["a"] == pytest.approx(0.625)                                     # (1 + 3 / 2) / 4
    top = score.rank_stats(p, area, 0, CFG)
    assert (top["u"], top["a"]) == pytest.approx((0.2, 0.125))
    mask, mass, _ = score.region(p, area, 0.4, CFG)
    assert mask.tolist() == [True, False, False, False] and mass == pytest.approx(0.4)


def test_ties_do_not_depend_on_float_noise_or_order():
    area = np.array([1.0, 2.0, 3.0, 4.0])
    p = area / area.sum() * (1 + np.array([0.0, 1e-9, -1e-9, 2e-9]))            # one plateau, with noise
    for cell in range(4):
        st = score.rank_stats(p / p.sum(), area, cell, CFG)
        assert st["u"] == pytest.approx(0.5) and st["a"] == pytest.approx(0.5)
    order = np.array([2, 0, 3, 1])
    assert score.region(p[order], area[order], 0.5, CFG)[0].all()


def test_point_estimate_minimises_expected_distance():
    lat = np.array([40.0, 40.0, 40.0])
    lon = np.array([-100.0, -90.0, -80.0])
    p = np.array([0.35, 0.35, 0.30])
    inside = score.region(p, np.ones(3), 0.5, CFG)[0]
    assert inside.tolist() == [True, True, False]
    cell, err = score.point_estimate(p, lat, lon, inside, CFG)
    d = float(haversine_km(40, -100, 40, -90))
    assert cell == 1 and err == pytest.approx(0.65 * d, rel=1e-6)                # the west cell would cost more
    west = score.expected_distance_km(p, lat, lon, [0], CFG)[0]
    assert west == pytest.approx(0.35 * d + 0.30 * float(haversine_km(40, -100, 40, -80)), rel=1e-6)
    order = np.array([2, 0, 1])                                                 # the same cells in another order
    cell2, err2 = score.point_estimate(p[order], lat[order], lon[order], inside[order], CFG)
    assert lon[order][cell2] == -90.0 and err2 == pytest.approx(err)
    # an exact tie goes to the lowest cell number
    tie, _ = score.point_estimate(np.array([0.5, 0.5]), lat[:2], lon[:2], np.array([True, True]), CFG)
    assert tie == 0


def test_conflict_bound():
    # three species at q = 0.9 that never share a place: at best 2 are out of range.
    # bound = 3 * 0.1 + 2 * sqrt(3 * 0.09) = 1.339
    out_count = 3 - np.eye(3, dtype=int).sum(axis=0)
    m, bound, flagged = score.conflict(out_count, [0.9, 0.9, 0.9], CFG)
    assert (m, flagged) == (2, True) and bound == pytest.approx(1.339, abs=1e-3)
    # two at q = 0.6: at best 1 out of range; bound = 0.8 + 2 * sqrt(0.48) = 2.186
    m, bound, flagged = score.conflict(np.array([1, 1]), [0.6, 0.6], CFG)
    assert (m, flagged) == (1, False) and bound == pytest.approx(2.186, abs=1e-3)
    assert score.conflict(np.zeros(5, dtype=int), [], CFG) == (0, 0.0, False)


def test_week_summary_without_a_cue():
    wk = score.week_summary(np.full(48, 1 / 48), CFG)
    assert wk["verdict"] == "no_usable_date_cue" and wk["best_week"] is None
    assert len(wk["set90_weeks"]) == 48 and wk["months"].tolist() == pytest.approx([1 / 12] * 12)
    assert score.circular_week_distance(47, 2, 48) == 3 and score.circular_week_distance(1, 25, 48) == 24
    # the mean circular distance to a uniformly drawn week is 12
    assert float(np.mean(score.circular_week_distance(1, np.arange(1, 49), 48))) == 12.0


# ---------------------------------------------------------------------------------------------------------------
# the frozen Oyster Bay hour (1 degree grid, week 34)


def test_oyster_bay_regression(frozen):
    """Whole hour of real detections against the real week-34 range slice. Values pinned from the run that
    built the tables; they change only if the method changes."""
    res = frozen.score()
    status = {r["common_name"]: r["status"] for r in res["species"]}
    counts = {s: sum(v == s for v in status.values()) for s in set(status.values())}
    assert counts == {"used": 33, "rejected": 95, "not_scored": 14, "not_expected_in_search_area": 3,
                      "no_range_data": 2}
    for name in ("Fish Crow", "Common Tern", "American Herring Gull", "Osprey", "Song Sparrow", "Laughing Gull"):
        assert status[name] == "used", name
    for name in ("Yellow-legged Gull", "Black Woodpecker", "Swainson's Flycatcher"):      # wrong continent
        assert status[name] == "not_expected_in_search_area", name
    assert status["Winter Wren"] == "no_range_data"
    assert status["Fall Field Cricket"] == "not_scored"           # 88 windows, but not a bird class
    # the control class with the most evidence sets the scale: Yellow-legged Gull, E = 1.2476
    assert res["e_ctrl"] == pytest.approx(1.2476) and res["e0"] == pytest.approx(1.2476)
    assert res["s_q"] == pytest.approx(7.677, abs=2e-3) and res["alpha"] == pytest.approx(0.5996, abs=2e-4)

    assert res["verdict"] == "region" and not res["conflict"]["flagged"]
    assert res["regions"]["50"]["share_of_conus"] == pytest.approx(0.0271, abs=5e-4)
    assert res["regions"]["90"]["share_of_conus"] == pytest.approx(0.2384, abs=5e-4)
    assert res["p_cells"].sum() == pytest.approx(1.0)

    assert frozen.snap_km == 0.0
    st = score.rank_stats(res["p_cells"], frozen.grid.area_km2, frozen.true_cell, frozen.cfg)
    assert st["n_cells_denser"] == 0                              # the true cell is the densest of 908
    assert st["m_denser"] < 0.5 and st["a"] < 0.001
    best = res["best"]["cell_index"]
    err = float(haversine_km(*OYSTER_BAY, frozen.grid.lat[best], frozen.grid.lon[best]))
    assert best == 469 and err == pytest.approx(295.05, abs=0.1)  # the estimate is a region's middle, not a point
    assert res["regions"]["50"]["mask"][best]


def test_acceptance_is_one_monotone_rule_on_real_table(frozen):
    res = frozen.score()
    threshold = frozen.cfg.accept_fraction * res["e0"]
    for r in res["species"]:
        if r["taxon_group"] != "Aves":
            assert r["status"] == "not_scored" and r["q"] is None
        elif r["status"] == "used":
            assert r["E"] >= threshold and r["rbar"] >= frozen.cfg.rbar_min and r["q"] >= 0.95 / 3 - 1e-9
        elif r["status"] == "rejected":
            assert r["E"] < threshold
        elif r["status"] == "not_expected_in_search_area":
            assert r["rbar"] < frozen.cfg.rbar_min
    used = [r for r in res["species"] if r["status"] == "used"]
    assert [r["q"] for r in used] == sorted((r["q"] for r in used), reverse=True)     # q is monotone in E
    # a recording-specific scale: with the floor alone (E0 = 1) more low-evidence classes would pass
    assert res["e0"] > frozen.cfg.e0_floor


def test_likelihood_ratio_is_bounded_for_every_real_species(frozen):
    res = frozen.score()
    for r, col in zip([x for x in res["species"] if x["status"] == "used"], res["r_used"][0].T):
        like = score.likelihood(r["q"], score.soft_mask(col, frozen.cfg))
        assert like.max() / like.min() <= 1 / (1 - r["q"]) + 1e-9
        # shrinking the range does not raise the bound: the floor does not depend on how rare the species is
        narrow = score.likelihood(r["q"], score.soft_mask(col / 100, frozen.cfg))
        assert narrow.max() / narrow.min() <= 1 / (1 - r["q"]) + 1e-9


def test_true_species_are_in_range_at_the_true_cell(frozen):
    res = frozen.score()
    rt = dict(zip(res["used_labels"], score.soft_mask(res["r_used"][0, frozen.true_cell], frozen.cfg)))
    for label in ("Pandion haliaetus_Osprey", "Larus delawarensis_Ring-billed Gull", "Sterna hirundo_Common Tern",
                  "Larus smithsonianus_American Herring Gull", "Zenaida macroura_Mourning Dove"):
        assert rt[label] == 1.0, label


def test_a_species_without_trust_changes_nothing(frozen):
    res = frozen.score()
    q = np.array([r["q"] for r in res["species"] if r["status"] == "used"])
    area = frozen.grid.area_km2
    p0, a0, s0, _ = score.posterior(res["r_used"], q, area, frozen.cfg)
    extra = np.concatenate([res["r_used"], res["r_used"][:, :, :1]], axis=2)       # a real column again, q = 0
    p1, a1, s1, _ = score.posterior(extra, np.append(q, 0.0), area, frozen.cfg)
    assert (a1, s1) == (a0, s0) and np.allclose(p1, p0, rtol=1e-12)
    assert np.allclose(p0.sum(axis=0), res["p_cells"])


def test_duplicating_every_species_less_than_doubles_the_contrast(frozen):
    res = frozen.score()
    q = np.array([r["q"] for r in res["species"] if r["status"] == "used"])
    area = frozen.grid.area_km2
    p1, a1, _, _ = score.posterior(res["r_used"], q, area, frozen.cfg)
    twice = np.concatenate([res["r_used"], res["r_used"]], axis=2)
    p2, a2, _, _ = score.posterior(twice, np.concatenate([q, q]), area, frozen.cfg)
    contrast = lambda p: float(np.ptp(np.log(p[0] / area)))
    assert a2 < a1 and contrast(p1) < contrast(p2) < 2 * contrast(p1)


def test_no_species_gives_the_prior_and_no_cue(frozen):
    quiet = [s for s in frozen.species if s["taxon_group"] != "Aves"]            # the real non-bird classes only
    res = score.score(quiet, frozen.joined, [], np.zeros((1, frozen.grid.n_cells, 0), dtype=np.float32),
                      frozen.grid.area_km2, frozen.grid.lat, frozen.grid.lon, frozen.cfg, date_known=True)
    assert np.allclose(res["p_cells"], frozen.grid.prior)
    assert res["verdict"] == "no_usable_bird_cue" and "0 species" in res["verdict_reason"]
    assert res["regions"]["50"]["share_of_conus"] == pytest.approx(1.0)        # one plateau, taken whole
    st = score.rank_stats(res["p_cells"], frozen.grid.area_km2, frozen.true_cell, frozen.cfg)
    assert st["u"] == pytest.approx(0.5) and st["a"] == pytest.approx(0.5)
    assert all(r["status"] == "not_scored" for r in res["species"])


def test_one_strong_species_alone_is_not_a_usable_cue(frozen):
    """A stated limit of the method: one species, however well detected, cannot give a region."""
    crow = [s for s in frozen.species if s["common_name"] == "Fish Crow"]
    k = frozen.cand.index(crow[0]["label"])
    res = score.score(crow, frozen.joined, [crow[0]["label"]], frozen.r[:, :, [k]], frozen.grid.area_km2,
                      frozen.grid.lat, frozen.grid.lon, frozen.cfg, date_known=True)
    assert res["used_labels"] == [crow[0]["label"]] and res["alpha"] == 1.0
    assert res["verdict"] == "no_usable_bird_cue"


def _pair(frozen, labels):
    """Score the real recording with only these classes' range columns computed (the rest are then rejected)."""
    k = [frozen.cand.index(lab) for lab in labels]
    return score.score(frozen.species, frozen.joined, labels, frozen.r[:, :, k], frozen.grid.area_km2,
                       frozen.grid.lat, frozen.grid.lon, frozen.cfg, date_known=True)


def test_a_region_wider_than_half_of_conus_is_no_usable_cue(frozen):
    """Two widespread birds give a 90 % region over half of CONUS; two coastal ones do not. Real columns."""
    wide = _pair(frozen, ["Melospiza melodia_Song Sparrow", "Zenaida macroura_Mourning Dove"])
    share = wide["regions"]["90"]["share_of_conus"]
    assert len(wide["used_labels"]) == 2 and share > frozen.cfg.max_region_share
    assert wide["verdict"] == "no_usable_bird_cue" and "of CONUS, more than 50 %" in wide["verdict_reason"]
    assert not wide["conflict"]["flagged"]                         # the size rule alone made it abstain
    coast = _pair(frozen, ["Corvus ossifragus_Fish Crow", "Leucophaeus atricilla_Laughing Gull"])
    assert len(coast["used_labels"]) == 2 and coast["regions"]["90"]["share_of_conus"] <= frozen.cfg.max_region_share
    assert coast["verdict"] == "region" and not coast["conflict"]["flagged"]


def test_species_that_fit_no_one_place_are_no_usable_cue(frozen):
    """The three wrong-continent classes of the real recording, forced in at trust 0.9 next to two used species:
    at every place at least three used species are out of range, more than wrong identifications explain."""
    res = frozen.score()
    controls = [r["label"] for r in res["species"] if r["status"] == "not_expected_in_search_area"]
    pair = ["Corvus ossifragus_Fish Crow", "Leucophaeus atricilla_Laughing Gull"]
    q_pair = [r["q"] for r in _pair(frozen, pair)["species"] if r["label"] in pair]
    labels = pair + controls
    r_used = frozen.r[:, :, [frozen.cand.index(lab) for lab in labels]]
    q = np.array(q_pair + [0.9] * len(controls))
    area = frozen.grid.area_km2
    p, a, s_q, out_count = score.posterior(r_used, q, area, frozen.cfg)
    assert (score.soft_mask(r_used[:, :, 2:], frozen.cfg) < frozen.cfg.in_range).all()   # out of range everywhere
    used = [{"label": lab} for lab in labels]
    res2 = score._finish([], used, r_used, q, p, a, s_q, out_count, 1.0, 0.0, area, frozen.grid.lat,
                         frozen.grid.lon, frozen.cfg, True)
    m, bound = res2["conflict"]["min_out_of_range"], res2["conflict"]["bound"]
    assert m >= 3 and m > bound == pytest.approx(float(np.sum(1 - q) + 2 * np.sqrt(np.sum(q * (1 - q)))))
    assert res2["conflict"]["flagged"] and res2["verdict"] == "no_usable_bird_cue"
    assert "do not fit one place" in res2["verdict_reason"]


def test_tempering_is_on_the_likelihood_only(frozen):
    res = frozen.score()
    q = np.array([r["q"] for r in res["species"] if r["status"] == "used"])
    area = frozen.grid.area_km2
    flat, _, _, _ = score.posterior(res["r_used"], q, area, frozen.cfg, alpha=0.0)
    assert np.allclose(flat[0], frozen.grid.prior)                  # alpha = 0 leaves the area prior untouched


# ---------------------------------------------------------------------------------------------------------------
# date unknown (six used species, all 48 weeks, 3 degree grid)


def _score48(f, date_known=False, weeks=None):
    r = f["r"] if weeks is None else f["r"][[w - 1 for w in weeks]]
    return score.score(f["species"], f["joined"], f["labels"], r, f["grid"].area_km2, f["grid"].lat,
                       f["grid"].lon, f["cfg"], date_known=date_known)


def test_joint_posterior_sliced_at_a_week_is_the_date_known_posterior(frozen48):
    f = frozen48
    res = _score48(f)
    q = np.array([r["q"] for r in res["species"] if r["status"] == "used"])
    assert len(q) == 6
    area = f["grid"].area_km2
    joint, alpha, _, _ = score.posterior(res["r_used"], q, area, f["cfg"])
    assert joint.shape == (48, f["grid"].n_cells) and joint.sum() == pytest.approx(1.0)
    for week in (1, 20, 34):
        single, _, _, _ = score.posterior(res["r_used"][[week - 1]], q, area, f["cfg"], alpha=alpha)
        assert np.allclose(joint[week - 1] / joint[week - 1].sum(), single[0], rtol=1e-10)
    assert np.allclose(res["p_cells"], joint.sum(axis=0))
    assert np.allclose(res["weeks"]["posterior"], joint.sum(axis=1))


def test_week_marginal_and_months(frozen48):
    res = _score48(frozen48)
    wk = res["weeks"]
    assert wk["posterior"].sum() == pytest.approx(1.0) and wk["months"].sum() == pytest.approx(1.0)
    assert wk["months"][8] == pytest.approx(wk["posterior"][32:36].sum())          # September = weeks 33 to 36
    if wk["verdict"] == "no_usable_date_cue":
        assert wk["best_week"] is None and len(wk["set90_weeks"]) > frozen48["cfg"].max_week_set
    else:
        assert 1 <= wk["best_week"] <= 48 and len(wk["set90_weeks"]) <= frozen48["cfg"].max_week_set
    # the date-known call reports no weeks at all
    assert _score48(frozen48, date_known=True, weeks=[34])["weeks"] is None


def test_week_tie_rule_takes_plateaus_whole(frozen48):
    cfg = dataclasses.replace(frozen48["cfg"], max_week_set=48)
    pw = _score48(frozen48)["weeks"]["posterior"]
    wk = score.week_summary(pw, cfg)
    assert wk["verdict"] == "weeks" and wk["set90_mass"] >= 0.9 - 1e-9
    # best week: the smallest expected circular distance to the true week, summed here by hand
    cost = [sum(min(abs(b - w), 48 - abs(b - w)) * float(pw[w - 1]) for w in range(1, 49)) for b in range(1, 49)]
    assert wk["best_week"] == 1 + int(np.argmin(cost)) == 26        # (argmax of the cost: week 2)
    assert wk["expected_error_weeks"] == pytest.approx(min(cost), abs=1e-8)
    assert score.week_summary(np.full(48, 1 / 48), cfg)["best_week"] == 1         # exact tie: lowest week
