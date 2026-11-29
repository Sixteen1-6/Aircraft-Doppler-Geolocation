"""The pipeline's frozen settings, in one place (v3.2 PR-3). Change them only between tests, never during one.

This module does no I/O: it reads no config, no environment and no file, and creates nothing, so any script may
import it (the picker, common.py, dev/golden.py and dev/regress.py, which cannot import common.py because common.py
reads a recording's config when it is imported). common.py re-exports every name here, so `from common import X`
keeps working. The quiet check's experiment settings (QUIET_*, HEARD_*, EVENT_EXEMPT_S) are read from the
environment by common._env; their defaults are QUIET_DEFAULTS below, and the values a run uses are common's.

Moving a setting here changes no value: each is the number the step had before, with its comment and source.
"""

PIPELINE_VERSION = "v3.1"                # written to WORK/VERSION; a step refuses a WORK made by another version.
                                         # Bumped by the PR that changes a result (v3.1.1 for PLAN_v3.2's PR-4x)
LEGACY_VERSION = "v3.1"                  # what made a WORK that has outputs but no VERSION: VERSION is new in v3.2
                                         # PR-3, so only v3.1 (or an earlier version) can have made it. A label, not
                                         # a setting: it stays "v3.1" when PIPELINE_VERSION is bumped

# ---- physics and the map ------------------------------------------------------------------------------------
C = 343.0                                # m/s, speed of sound (afg's default)
CONUS = (24.0, -125.0, 50.0, -66.0)      # lat_min, lon_min, lat_max, lon_max
GEOID_N = -30.0                          # geoid height, m (CONUS -8..-50): ADS-B GNSS heights are ellipsoidal
V_MAX = 150.0                            # m/s, fastest usable fly-over: afg physics.plausibility's v_max default, so a
                                         # faster fit is flagged implausible and the picker drops it

# ---- the picker (pick_events.py) ----------------------------------------------------------------------------
MAX_TRY = 25                             # every falling detection up to this many: faint real passes rank low
PARTNER_GAP = 1200.0                     # s, v2: the second search fly-over is the strongest within this of the first
MERGE_GAP = 5.0                          # s, v3: touching boxes are also tried as one
SAME_DT, SAME_DV = 8.0, 0.25             # v3: same pass = heard closest within 8 s, speeds within 25 %
MAX_SEARCHES = 6                         # v3: pairs of fly-overs searched
MIN_FLY_MULTI = 5                        # v3.1: extra searches only with >= 5 kept fly-overs (each then keeps >= 3
                                         # hold-outs); with fewer, one hold-out per search is too weak
KEEP_REL_RMS = 0.01                      # a kept fit's residual is at most 1 % of its pitch (doppler-locate: real
                                         # passes <= 0.5 %, junk >= 1.2 %)
V_MIN = 30.0                             # m/s, slowest kept fly-over (choice, as in v1-v3.1; the fastest is V_MAX)
D_MIN = 150.0                            # m, nearest kept fly-over (choice, as in v1-v3.1)
MIN_POINTS = 25                          # traced points a kept fit needs (choice, as in v1-v3.1)

# ---- step 2: pairs of flights -------------------------------------------------------------------------------
PAIR_CLASSES = ("prop", "unknown")       # the two fly-overs are propeller tones
GAP_TOL = 12.0                           # s, time between the two fly-overs (fit error + 4 s sampling)
R_MAX = 9500.0                           # m, horizontal reach of a fly-over
MIN_CROSS_DEG = 15.0                     # tracks crossing at less than this give a strip, not a point
ALIGN_TOL = 400.0                        # m, near-parallel pairs: B within this of abeam on A's line (4 s samples)

# ---- step 3: the quiet check --------------------------------------------------------------------------------
QUIET_R = {"prop": 3000.0, "unknown": 3000.0, "rotor": 2500.0}   # afg's thresholds; jets make no
GUARD = 25.0                             # prop tone and are not counted (as in dopplertrack and doppler-locate)
HOLD_HALF = 100.0                        # s, audible half-span assumed around a hold-out fly-over
DET_PAD = 30.0                           # s, around every detection box: something tonal was heard there
UNKNOWN_JET_GS = V_MAX * 1.24            # m/s: heard mode leaves out "unknown" aircraft whose median ground speed is
                                         # above this (jets with no type code). V_MAX = afg's plausibility v_max (the
                                         # fastest fit the picker keeps), 1.24 = afg's search-window floor (20 % +
                                         # 4 %): PLAN_v3.2.md 4b's bound, reused, not fitted to any clip
# Defaults of the heard check's experiment settings (QUIET.md); common.py reads each from the environment with
# these defaults (common._env), and a blind run refuses any override.
QUIET_DEFAULTS = {
    "QUIET_MODE": "v2",                  # "v2" is the frozen baseline: time masks only; "heard" asks each aircraft
    "HEARD_Z": 5.0,                      # "heard" = this many null sigmas above the wrong-time median
    "HEARD_INJECT_DB": 8.0,              # dB of the test tone: the faintest firm heard passes were 6-9 dB
                                         # (measured on dev clips, so not a blind setting yet: QUIET.md)
    "HEARD_TONE": "whole",               # test tone over the whole pass; "halves" is stricter, "whole-z" looser
    "HEARD_MIN_S": 20.0,                 # s of usable curve needed: less is a glimpse, not a pass
    "HEARD_STEADY_S": 20.0,              # s, steady tones removed first (afg's curve-matching view); 0 = keep
    "HEARD_SITE_OFFSETS": "0:1,500:8,1000:8",   # radius_m:points; a pair's spot is 0.4-1.6 km off
    "HEARD_MASK_BOXES": False,           # True also masks hold-outs and boxes as v2 does (comparison only)
    "EVENT_EXEMPT_S": 180.0,             # an event aircraft is excused only this near its event: a return counts
                                         # (unsourced choice: QUIET.md, "Where the numbers come from")
    "QUIET_KEEP_V2": True,               # heard mode also applies the v2 rule: it never passes a pair v2 rejects
    "QUIET_MIN_UNHEARD": 1,              # unheard airframes that reject a spot (1 = v2's hard veto)
    "QUIET_MIN_ELEV_DEG": 0.0,           # skip aircraft this low above the horizon (0 = off: unproven)
}

# ---- step 4: scoring ----------------------------------------------------------------------------------------
NODE_STEP = 400.0                        # m, scoring grid around each pair's crossing point
NODE_HALF = 4                            # +-4 steps = +-1.6 km (9 x 9 nodes)
F_REL = 0.08                             # pitch sweep: straight-line fits miss f0 by up to ~6 % (doppler-locate)
TOP_PAIRS = 100                          # pairs refined by afg's fine pass (v3: 40 -> 100; TS01's true pair was
                                         # coarse rank 37, inside v2's cut by 3)

# ---- step 5: hold-outs and the verdict ----------------------------------------------------------------------
HOLD_TOL, HOLD_R, HOLD_V = 15.0, 10000.0, (15.0, 120.0)   # s, m, m/s: a hold-out's match (time, range, speed)
D_MAX = HOLD_R                           # m, v3: farthest usable fly-over (= step 5's match radius; v1-v2: 15 km)
N_CHECK = 25                             # top distinct pairs per search given the hold-out check (v3: 15 -> 25)
CLOCK_SLACK = 4.0                        # s, ADS-B samples are 4 s apart (step 2) / afg's clock refinement
STEP_MAX = 0.25                          # v3: largest engine-pitch step allowed at closest approach (power change)
STEP_GATE_VZ, STEP_GATE_V = 1.5, 1.25    # v3: ...allowed only if ADS-B climb rate changes >= 1.5 m/s across the
                                         # pass, or the fly-over's fitted speed is >= 1.25 x the plane's speed
