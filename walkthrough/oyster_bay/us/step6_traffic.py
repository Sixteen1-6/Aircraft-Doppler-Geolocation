"""Step 6 (v4): the traffic check. Does the recording contain the OTHER aircraft that flew past each candidate?

Steps 2-5 work from the few fly-overs the picker managed to trace. A candidate is a spot and a recording clock,
and that is a much stronger prediction than those fly-overs test: the flight archive says exactly which other
propeller planes and helicopters passed that spot during the recording, when, and what Doppler curve each
would draw there. This step looks for every one of those curves in the spectrogram itself. The search for the
other aircraft uses none of the picker's traces, so a pass the picker missed, dropped or misfitted still counts.
The picker's traces and fits of the candidate's own two fly-overs are used only to blank their ridges and, for
their traced half-spans, to mask their stretches of audio (5 below), to filter the second set of candidates, and
in the final fit.

Candidates, from every search:
- step 4's hypotheses that reproduce the traced curves (ranked.json): all the spots it kept for each of its best
  N_PER_SEARCH flight pairs (a pair has up to three: both sides of a track, points of a strip);
- and (v4.1) the next pairs down step 4's coarse ranking, to K_DEEP per search. Step 4 refines only its best 100
  pairs, but brightness under two curves cannot order many thousands of pairs that finely: on a development
  clip (TS02) the true pair lay several hundred places down the coarse ranking. Each of these pairs' best
  coarse spot is refined here by a short hill-climb with step 4's own scorer (to 50 m), and kept if its curves
  follow the traced ridges (afg's trace_check, as in step 4). Only a pair that already has a candidate from
  step 4 is skipped (the same two aircraft at other times are another pair). So a pair among step 4's best 100
  whose every refined spot failed that check there is tried again here, with this coarser fit, and joins the
  second set if the fit passes.
The traffic check scores all of them the same way, but the verdict tests the two sets as separate families (see
Verdict): each family's best candidate is compared with the best of that family at other clock shifts, and the
families share the error rate (Bonferroni). So the second set costs step 4's candidates a factor of two in p,
not a higher null; the larger family's own null is higher. That is the price of not trusting the audio ranking.

For one candidate (lat, lon, clock) and one predicted pass:
  1. From the plane's real track (1 s samples), the exact curve shape a microphone there would hear:
     ratio(t) = received pitch / engine pitch (afg.physics.doppler_from_track), within +-h of closest approach,
     h = sqrt(3) x distance / speed kept between 30 and 120 s: there the plane is within twice its closest
     distance (6 dB by spreading).
  2. The engine pitch f0 is unknown, so every f0 in the propeller band is tried: on a log-frequency
     spectrogram the curve f0 x ratio(t) is the same shape moved up or down. S = the best f0's mean brightness
     (dB above the local background, steady tones removed, clipped to 0 .. the spectrogram's own 99th
     percentile, so a ridge must run along the curve rather than be loud on a piece of it) along the curve and
     its second harmonic. If ADS-B shows the plane's energy rate (climb rate + speed change) changing across the
     pass by >= STEP_GATE_VZ, a power change, the two halves may take pitches up to STEP_MAX apart.
  3. The same shape is laid at every other time of the recording. That is the null: how bright this shape gets
     when it is NOT where a plane is predicted. p = share of the placements more than GUARD_S away that are at
     least as bright; beyond the brightest of them, an exponential tail fitted to the top 1 % carries on. The
     same rule gives a p at every placement, so the predicted one gets no special treatment.
  4. Passes heard within SAME_DT of each other count once (the best, Bonferroni-corrected): duplicate tracks
     of one aircraft and planes flying together would otherwise count one sound twice.
  5. Evidence must come from audio that did not choose the candidate, and every rule about that must be the
     same at shift 0 as at every other shift. The two fly-overs that produced the candidate are not new
     evidence, and neither is anything else heard along with them. So, for each candidate:
     - Its own stretches are masked. The stretch of each of its own two search fly-overs (the time the candidate
       hears that plane closest, +- the fly-over's traced half-span, half_span_s in its fit file, 60 s if
       absent) counts as unusable audio, and the ridges of the two fly-overs (the traced points and the
       candidate's own model curves for its two planes, with their harmonic relatives m/n up to 4, out to
       MASK_HALF) are blanked. The mask is fixed in recording time, so a pass laid there, at shift 0 or at any
       other shift, is read on its clear part only; with less than COVER of its curve clear it has no
       brightness there (p = 1, and the placement is left out of every null, as in 3). No pass is left out
       because of where it lies against the own stretches; the passes among the nearest MAX_PASSES whose
       stretch overlaps an own stretch are only counted per candidate (n_overlap: tested on their clear part).
     - Only live passes are counted. A cluster of passes (4) is live at a shift when one of its members can be
       read there. Z at each shift is taken with that shift's own number of live clusters, n(tau), so a
       candidate is not charged for passes it cannot hear, and the rule is the same at every shift. n_tests is
       n(tau) at the candidate's best shift.
     - Its own two planes are not tested. Their tracks and the clock were fitted together to the two traced
       fly-overs, so any other pass of those two aircraft sits where that same fit put it, tied to shift 0. Every
       pass of an aircraft that is the candidate's hex1 or hex2 is left out before the nearest MAX_PASSES are
       taken (n_own_plane_skipped per candidate, usually with the two fly-overs themselves among them).

Combining the passes of a candidate (truncated product, Zaykin et al. 2002): T = sum of ln(1/p) over the live
passes with p <= TRUNC; Z = -ln P(T or more | N live passes, luck) puts candidates with few and many passes on
one scale. All passes share one clock, so T, N and Z are computed for the whole set of passes moved together by
every shift tau of the recording. The shifts go round the recording's own length (circular), so at every
shift, as at shift 0, each pass has its closest approach inside the recording and never in the silence that is
padded on after the end. The candidate's value is the best Z within +-CLOCK_TOL of its own clock.
Z2, the same without the candidate's single best pass at each shift (and with N - 1), is reported beside it: it
says whether the answer rests on one aircraft. (Z2 was tried as the verdict's statistic and dropped: on the
development clips a true site with one clearly heard extra aircraft lost to wrong candidates with two faint
chance matches.)

Verdict (trying many candidates is paid for). Candidates that agree (within MERGE_KM and MERGE_S) are one
answer. The candidates form two families: step 4's best pairs, and the pairs further down its coarse ranking.
The null is built from tiles of clock shifts:
- The circle of the recording's nr shifts is cut into K = nr // W tiles of W = 2w + 1 shifts (w = CLOCK_TOL /
  HOP), laid edge to edge. Tile k0 is shifts -w..+w, the candidate's own clock window; the fewer than W shifts
  left over sit opposite it, in no tile. A tile's value is the best Z in it, so tile k0's is the candidate's Z.
- Suppression: a tile keeps its value only if it is the highest within +-gk tiles round the circle (gk = GUARD_S
  / (W x HOP), 7 tiles), else it counts as 0. A ridge in Z(tau) many shifts wide then counts once, wherever it
  lies, and a true candidate's own flanks do not compete with it.
- Every rule is the same at every tile, tile k0 included. A wrong candidate's traffic has nothing to do with this
  recording, so under a random clock tile k0 is just one more of the K tiles.
Why tiles: the null used to be blocks of W shifts laid edge to edge from GUARD_S after shift 0's window round to
GUARD_S before it. That left about 55 s on each side of the window in no block. Z(tau) has raised stretches tens
of shifts wide: when shift 0's window sat in one, the rest of the stretch lay in the empty shifts and competed
with nothing, while a null block in such a stretch competed with its neighbours. On the development runs that
made shift 0's window beat every null block about 2.5 times as often as chance allows (71 answers against 28.2
expected in the self-check after the third round of changes; 70 and 67 against about 27.5 in two earlier code
versions).
For each family, M(k) = the best tile value of any of its candidates in tile k, then suppressed the same way:
  p = (1 + tiles k != k0 whose suppressed M reaches tile k0's) / K       (p = 1 if tile k0 is suppressed)
  p_fw = number of families x the smallest of their p (Bonferroni)
The best candidate is the one with the highest Z in the family with the smallest p: the candidate that test
was about. Every candidate is judged against the null of its OWN family (the suppressed M of the K - 1 tiles
other than k0, the zeros included): it stands out if its Z is above the 1 - ALPHA / families quantile of that
null. An echo of the best candidate is a candidate within ECHO_KM of it whose clock differs by at most MERGE_S +
the sound's travel time between the two spots (the same traffic heard from a nearby spot). A rival is another
answer with a candidate that stands out and is not an echo. The spread is the farthest from the best candidate
of the candidates that stand out and are echoes or belong to its answer.
  located      p_fw <= ALPHA; no rival; the null passes its self-check (below); and the recording gives at
               least MIN_BLOCKS null tiles (K - 1). A spread over MERGE_KM is reported with it, as a region.
  ambiguous    p_fw <= ALPHA_WEAK but not located (p_fw > ALPHA, or one of the conditions above fails). The
               best candidate is reported, flagged. If p_fw <= ALPHA and there are rivals, one candidate of
               each rival answer (its best that stands out and is not an echo) is reported with it.
  not located  p_fw > ALPHA_WEAK, or there is nothing to test (no candidate, no predicted pass, or a recording
               too short for two tiles)
A verdict whose best candidate has Z2 = 0 is marked "the evidence is one aircraft". When the self-check fails,
every verdict that reports a candidate says so.
Each candidate's own-shift p, and step 3's veto (B1). Step 3 dropped every pair with a non-jet aircraft heard
within QUIET_R of the pair's point in a quiet stretch. A candidate that reached this step survived that veto at
its own clock; at other clocks its traffic would often have been vetoed, and a null that ignores this favours
shift 0. So for each candidate step 3's veto is applied again at the centre of every tile: step 3's own samples
at its pair's nominal point and clock (rec0, from the search's pairs_quiet.npz), the pair's two aircraft left
out, r <= QUIET_R of the class, heard inside the recording's circle [0, nr x HOP), the clock moved by the tile's
centre shift (round the circle), and the search's own quiet stretches (step3_selection). At shift 0 this is the
very event that kept the pair, so tile k0 is always kept. Suppression is taken over all tiles first; then
  p_own = (1 + kept tiles k != k0 whose suppressed value reaches tile k0's) / kept tiles   (1 if tile k0 is 0)
Under a random clock the candidate exists only where the veto lets it, so tile k0 is one of its kept tiles,
chosen at random. A candidate of the second set keeps its pairs_quiet row; one of step 4's is matched to its
pair by (t1_cpa, t2_cpa) = (t_a, t_b) within 1e-3 s, the nearest nominal point when several match (ranked.json
keeps no pair index). A candidate with no match gets no veto (every tile kept), and so does one vetoed at its own
shift 0 (the match was wrong: counted and warned about in the log). traffic.json: step3_veto (the counts),
per candidate veto_applied, tiles_kept and pair. The family test does not apply the veto (known limits, B2).
Self-check: every answer away from the best is wrong, so its own-shift p should be small only by chance. The
chance is known exactly for each answer i under a random clock (ties, suppression and its veto included):
  rate_i = (1 / K_i) x (its kept tiles k whose own p, with tile k taken as the observed one, the same
           suppression and the same kept set, is <= 0.05),     K_i = its number of kept tiles
and the expected count of answers with p_own <= 0.05 is the sum of rate_i (a candidate with few raised stretches
has fewer than 5 % of its tiles that can be lucky, so a flat 5 % would overstate it and blunt the alarm). A
second count looks at the far tail, where the verdict acts: the answers whose p_own is at its floor (tile k0 the
strict top of its kept tiles), against the sum over answers of (kept tiles that would be the strict top) / K_i.
One candidate is counted per answer: the first in the candidate list, a choice that does not look at the
traffic, if it has a predicted pass at all (a test that does not look at shift 0 either). The best candidate's
own answer and its echoes are not counted. The null is leaking (something ties wrong candidates to shift 0), and
"located" is withheld, if any alarm fires; the two counts share the 1 % (Bonferroni, 0.5 % each):
- pooled: either count is above its 99.5 % binomial bound at the mean of the answers' chances;
- per search: in any one search, either count is above its own binomial bound at 1 - 0.005 / S, S being the
  number of searches with an answer counted. A leak that hangs on one search's geometry can be cancelled in the
  pooled count by a deficit in another search (traffic.json self_check: per_search, each with "allowed" and
  "floor_allowed" at that level and its own "leak"; the pooled floor count in "floor").
It is a coarse alarm, not a proof:
- the binomial bound takes the answers as independent, and answers that share traffic are not (dependence
  widens the spread of the count, which makes the alarm fire more often, not less);
- the floor count looks at single candidates' far tail; the verdict acts on a family maximum, whose tail no
  count checks directly, so a self-check that passes does not certify the family test;
- with few other answers it sees little. traffic.json says whether the check was "informative": whether twice
  the mean rate would trip the pooled 5 % alarm at least half the time. No minimum number of answers is asked
  for "located".
The recording start and spot of an answer come from a final fit over its two search fly-overs and every clearly
found pass together (refit); without three curves, the clock is moved by the shift at which the found passes
line up.

What the test does not cover (known limits):
- Step 3's selection in the family test (B2 is not done). The own-shift p and the self-check are conditioned on
  step 3's veto (B1), but the family test is not: its null takes every candidate of the family in every tile,
  though in a tile where a candidate's traffic would have been vetoed step 3 would have dropped that candidate.
  So the family test still carries step 3's selection, of a size not measured in the far tail. For one wrong
  candidate it raises the chance of any match at shift 0 by at most 1 / (1 - v_i), v_i being the share of its
  tiles that the veto removes, and evidence that needs k such passes by at most that to the power k; the bound
  is reached only if chance matches never fall where the veto acts. This per-candidate bound replaces the one
  stated here before, 1 / (1 - the quiet share of the recording) (1.01 to 1.40 on the development clips), which
  ignored that a close pass's stretch inside QUIET_R is about +-60 s long and that a candidate has several close
  passes; on the development runs v_i reached about 0.7 at a search's 90th percentile. Each run stores v per
  search (step3_selection: veto_share, bound_per_candidate). The exact fix lies outside this step: step 3 flags
  pairs instead of dropping them, step 4 scores them all, and step 6 counts a candidate in a family's tile only
  where it is not vetoed. Measured on the development runs before this round: about 25 answers of the
  self-check's excess at the 5 % level, mostly where a loud third fly-over sits between quiet stretches (TS02
  H1+E2, TS06 E1+H1).
- Step 4's candidates are matched to their step 3 pair by their two closest-approach times and, where several
  rows match (both sides of a track, points along a strip), the nearest nominal point, because ranked.json keeps
  no pair index. A wrong nearest choice is caught only if it vetoes shift 0; otherwise that candidate's veto is
  the wrong row's. Step 4 should write the pair index into ranked.json.
- The tiles. The fewer than W shifts left over sit opposite tile k0 in no tile; the two tiles beside them then
  see no competitor there, an advantage that goes to them and not to tile k0 (an error on the safe side). The
  veto is read at a tile's centre only, as shift 0 is the centre of tile k0. A true answer loses (p = 1) when a
  chance tile within +-gk tiles beats its own, or when its peak lies beyond +-CLOCK_TOL. The floor of p is 1 / K
  (1 / K_i for the own-shift p of a candidate whose veto removes tiles).
- The mask (5) assumes that other traffic is placed independently of the own fly-over times. That was measured
  on the development clips (other traffic's density there, 0.97 to 1.09 times its even spread) but cannot be
  enforced. Partners or duplicate tracks of the own planes sit at the own times; they make shift 0 weaker (an
  error on the safe side).
- The mask uses the traced half-span of each own fly-over. The fly-over can be audible beyond it, and step 4's
  brightness score reads 60 s either side of each fly-over whatever the traced span (on the development clips
  the search fly-overs' traced half-spans run from about 25 s to 150 s). That audio stays readable at every
  shift alike, so it does not favour shift 0, but a real pass there can be dimmed where the own ridges are
  blanked (the harmonic relatives m/n up to 4, out to MASK_HALF). The masked audio is lost as evidence even
  for a true candidate (a cost in power).
- The candidate's own two planes are not tested (5). At a site where a plane circles or flies a pattern, its
  other laps are real evidence for the true spot, and they are lost.
- The self-check's two counts test the 5 % level and single candidates' floor; the verdict acts on a family
  maximum in the far tail. A leak can be much larger in the tail than the 5 % count shows (the third round's
  diagnosis found the old rule 5's advantage per pass growing from about 1.15 at p <= 0.05 to about 1.35 at
  p <= 1e-4), and a self-check that passes does not certify the family test.
- An echo is told by distance and clock only, not by shared aircraft. A wrong spot that keeps one true plane
  lies along that plane's track with its clock moved by distance / plane speed. At 50 m/s that is outside the
  echo rule beyond about 590 m, so such a spot counts as a different answer: it can turn "located" into
  "ambiguous", and it is counted in the self-check. The other way round, an answer within 20 km whose clock
  differs by up to 68 s counts as an echo even if it shares no aircraft with the best.
- "Located" says the traffic around the spot is in the recording. A wrong spot near the true one that shares
  its traffic is an echo, not a rival; the spread of echoes is reported, but only spots that are candidates
  can show up in it.
- A candidate of the second set is modelled at the ground height of its pair's nominal point (step 3's), not
  at the height of its own spot, which can lie 1.6 km or more from that point (farther along a strip). On
  sloping ground its microphone height is off by the difference; how large that gets has not been measured.
  Step 4's candidates use the height at their own spot.
- The final fit is not part of the test and cannot change the verdict; it moves the spot by at most REFIT_MAX
  and the clock by about CLOCK_TOL at most. It is dominated by the two loud search fly-overs (the scorer adds
  each curve's brightness, on the raw scoring spectrogram), it searches the clock around step 4's clock and not
  around the shift the traffic check found, and its result replaces the tested spot and clock in the answer
  without a check that the two agree. traffic.json keeps the tested spot and clock beside the fitted ones.

How the settings came about. Step 6 was written with TS01's answer known and after the graded TS02-TS06 runs of
v3.1 (see BLIND.md); TS01-TS03 were used to debug it and to choose between variants (the saturation, the tail,
counting every pass or leaving out the best one, the second family of candidates). One setting, K_DEEP, was
chosen from a development answer (TS02), and the verdict statistic was chosen from another (TS03); the rest
were not swept. TS01-TS06 are development data for this step and only clips outside them measure it.
After a second code review, three rules were changed on validity grounds: which passes are left out because
they overlap the candidate's own fly-overs (rule 5), judging every candidate against its own family's null
(the best candidate, rivals and spread), and the exact rate in the self-check with one candidate per answer
chosen without its traffic. In the same round the clock shifts were made to go round the recording's own
length instead of the padded one (before, at any shift but 0 a pass had about a 5 % chance, on a 40 minute
clip, of landing in the padding, where it cannot match), and the second set no longer skips a pair made of the
same two aircraft as a step 4 candidate at other times. These were chosen before re-running and were not swept.
On the four development runs recorded before the change, the self-check rates were 6.3 %, 7.6 %, 6.6 % and
7.6 % against a nominal 4.8 %, and the alarm (then set at 5 %) fired on two of the four.
A third round of changes came from a diagnosis of the self-check on the four development runs TS01-TS04 after
that round, whose lucky rates were 7.5 %, 6.4 %, 6.9 % and 9.3 %. These runs are development data for the
changes. The old rule 5 left out, at shift 0 only, the passes whose stretch overlapped an own fly-over's
stretch, so at shift 0 the passes avoided the dark, blanked own stretches while at every other shift they were
moved into them. It became the mask at every placement with the live count (5); the own planes are no longer
tested (5); and the self-check got its per-search alarm. These rules were chosen on exchangeability grounds
(every rule the same at shift 0 and at every other shift), not swept, and no constant was changed.
A fourth round came from a diagnosis of the self-check on the five development runs TS01-TS04 and TS06 after the
third round (their traffic.json files only; these runs are development data for the changes). It found two
causes: the block layout, which left about 55 s on each side of shift 0's window in no block (Verdict above),
and step 3's selection. The null became the tiles with suppression (the same rule for the family test, for Z2
and for each candidate's own-shift p); the own-shift p and the self-check became conditioned on step 3's veto at
every tile's centre (B1); the self-check takes each answer's exact chance instead of one rate for all, and
gained the count at the floor, the two counts sharing the 1 %. The fix of step 3's selection in the family test
(B2) needs step 3 and step 4 changed and was not made. These rules were chosen on exchangeability grounds, not
swept, and no constant was changed: GUARD_S is reused as the reach of the suppression (gk tiles), and
MIN_BLOCKS keeps its meaning against the K - 1 null tiles. How the changed null behaves has not been measured
yet: only re-runs, and in the end clips outside TS01-TS06, can show it.
  TR_R = HOLD_R (10 km)        the reach step 5 uses for a hold-out fly-over
  TR_V 15-160 m/s              step 5's slow end, the picker's fast end (step 5 stops at 120 m/s)
  F0 band 40-400 Hz            afg detect's default band, the one the picker searches
  CLOCK_TOL 4 s                afg's default clock shift (delta_max); step 4 may search a little wider
  SAME_DT 8 s                  the picker's same-pass rule; used only to count passes heard together once (4)
  STEP_MAX, STEP_GATE_VZ       step 5's power-change limits; its climb-rate threshold is reused for an energy rate
  GATE_S 60 s                  step 5's stretch of ADS-B either side of closest approach for that gate
  STEADY_S 20 s                the picker's detection view
  MERGE_KM, MERGE_S            step 5's rule for candidates that are one answer
  REFIT_MAX 400 m              step 4's grid spacing
  N_PER_SEARCH 100             step 4's fine pass (TOP_PAIRS)
  K_DEEP 1000                  chosen after TS02 (dev): its true pair was several hundred places down the coarse
                               score; a round number above that, limited by run time (about 1 s per candidate)
  TRUNC 0.05, ALPHA 0.01, ALPHA_WEAK 0.10   conventional levels, fixed before the first run
  HOP 0.8 s                    four spectrogram frames; with CLOCK_TOL it sets the width of a tile of shifts
  LOG_STEP 0.4 %               finer than the 1 s analysis window resolves
  HALF, GUARD_S (also the tiles' suppression reach), COVER, SAT_Q, TAIL, MASK_*, PASS_GAP, MAX_PASSES,
  MIN_BLOCKS, ECHO_KM, REFIT_STEP/DT/F, N_SAMPLE, F_TOP, DEEP_STEP
                               chosen while writing the step, from the geometry or as round numbers; not swept
Output: $WALK_DATA/us/<name>/traffic.json
"""
import subprocess
import sys
import time
from math import comb
from multiprocessing import get_context

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import find_peaks
from scipy.spatial import cKDTree
from scipy.stats import binom, gamma

from common import (
    CFG,
    CLOCK,
    CLOCK_SLACK,
    F_REL,
    HOLD_R,
    QUIET_R,
    REC,
    REC_LEN,
    REPO,
    SPEC,
    STEP_GATE_VZ,
    STEP_MAX,
    WORK,
    C,
    afg_tracks,
    dist_m,
    load_cache,
    read_json,
    read_trace,
    resample,
    write_json,
)

from afg import audio
from afg.geo import geodetic_to_ecef, offset_latlon
from afg.physics import doppler_from_track
from afg.scoring import CurveModel, effective_delta_max, make_cfg, score_point, trace_check
from afg.tracks import Flights, Resampled
from flyloc import geo

TR_R = HOLD_R                  # m, slant: farthest predicted pass that is tested
TR_V = (15.0, 160.0)           # m/s, ground speed of a tested pass: a helicopter's slow end to the picker's top
PASS_GAP = 60.0                # s, closest approaches of one track at least this far apart are separate passes
MIN_BLOCKS = 200               # fewer null tiles than this cannot certify ALPHA (a recording under ~30 min)
RATIO = (1.0 / (1.0 + TR_V[1] / 343.0), 1.0 / (1.0 - TR_V[1] / 343.0))    # pitch ratios a TR_V[1] m/s plane can reach
HALF = (30.0, 120.0)           # s, limits of the curve's half-length sqrt(3) x d / v
N_SAMPLE = 41                  # points read along a curve
MAX_PASSES = 40                # per candidate, the nearest ones
F0_BAND = (40.0, 400.0)        # Hz, engine/propeller pitch tried (afg detect's band)
F_TOP = 600.0                  # Hz, top of the spectrogram
LOG_STEP = 0.004               # pitch grid: 0.4 % steps (0.3 Hz at 80 Hz; the 1 s window resolves ~1 Hz)
HOP = 0.8                      # s, time grid of the search (four frames; the analysis window is 1 s long)
STEADY_S = 20.0                # steady tones removed, as the picker's detector does
GUARD_S = 60.0                 # placements closer than this to the predicted one are not part of the null; also
                               # the reach of the tiles' suppression in the shift test (main(), suppress)
COVER = 0.6                    # share of a curve's points that must lie on usable frames
CLOCK_TOL = 4.0                # s, how far the candidate's clock may be off (afg's delta_max in step 4)
SAME_DT = 8.0                  # s, passes heard this close together count once (the picker's same-pass rule)
GATE_S = 60.0                  # s of ADS-B before and after closest approach for the power-change gate (step 5)
MASK_HZ, MASK_REL = 2.0, 0.01  # blanked around the candidate's own search ridges: the 1 s window's main lobe + 1 %
MASK_HALF = 120.0              # s either side of each search fly-over that its ridge is blanked
FAMILY = sorted({m / n for m in range(1, 5) for n in range(1, 5)})   # harmonic relatives of a traced tone
SAT_Q = 0.99                   # brightness saturates at this quantile of the spectrogram's own values, so S
                               # measures how much of a curve carries a ridge, not how loud a piece of it is
TAIL = 0.01                    # the null's top share that the exponential tail is fitted to
P_FLOOR = 1e-12
TRUNC = 0.05                   # a pass adds evidence only if its p is at most this
ALPHA, ALPHA_WEAK = 0.01, 0.10
MERGE_KM, MERGE_S = 2.0, 10.0  # candidates this close in space and clock are the same answer (as step 5)
ECHO_KM = 2 * TR_R / 1000      # two spots can share an audible pass only inside this distance
REFIT_MAX = 400.0              # m, farthest the final fit may move the spot (NODE_STEP: step 4's grid spacing)
REFIT_STEP = (100.0, 6.25)     # m, first and last step of the final fit's hill-climb
REFIT_DT, REFIT_F = 0.05, 0.01 # s, clock grid of the final fit; pitch freedom around each pass's found pitch
K_DEEP = 1000                  # pairs per search, down the coarse ranking, that reach the traffic check (v4.1)
DEEP_STEP = (200.0, 50.0)      # m, first and last step of their quick refinement
TIERS = ("step 4's best pairs", "pairs further down the coarse ranking")     # the two families of candidates
N_PER_SEARCH = 100             # distinct pairs per search carried into the check (= TOP_PAIRS of the fine pass)

G = {}


def log_spectrogram():
    """The detection spectrogram (local background, steady tones removed) on a log-frequency grid and a HOP
    time grid, clipped to 0 .. its SAT_Q quantile. Rows above the spectrogram's top are zero (a harmonic there
    adds nothing)."""
    local = REPO / CFG["spec"].replace(".spec.npz", ".local.spec.npz")
    path = local if local.exists() else SPEC
    spec = audio.steady_view(audio.load_spec(path), STEADY_S)
    f, t, W = spec["f"], spec["t"], spec["W"]
    band = (f >= F0_BAND[0] * RATIO[0]) & (f <= F_TOP)
    sat = float(np.percentile(W[band][:, ::7], 100 * SAT_Q))     # the recording's own top
    W = np.clip(W, 0.0, sat)
    hop = float(t[1] - t[0])
    dec = max(1, int(round(HOP / hop)))
    nt = W.shape[1] // dec
    W = W[:, :nt * dec].reshape(W.shape[0], nt, dec).mean(axis=2)
    gated = np.asarray(spec.get("gated", np.zeros(t.size, bool)), bool)
    usable = ~gated[:nt * dec].reshape(nt, dec).any(axis=1)
    # silence after the end, as long as the longest curve: a curve near the recording's start or end then runs
    # into frames that count as unusable instead of wrapping round onto the other end. No pass is ever placed
    # with its closest approach in this padding: the clock shifts go round the recording's own columns (check())
    pad = int(np.ceil(HALF[1] / (hop * dec)))
    W = np.concatenate([W, np.zeros((W.shape[0], pad), W.dtype)], axis=1)
    usable = np.concatenate([usable, np.zeros(pad, bool)])
    nt += pad
    lnr = np.log1p(LOG_STEP)
    f_lo = F0_BAND[0] * RATIO[0] * 0.99                    # room for the receding side of the fastest pass
    n_real = int(np.floor(np.log(min(F_TOP, f[-1]) / f_lo) / lnr)) + 1
    n_rows = int(np.ceil(np.log(F0_BAND[1] * RATIO[1] * 2 / f_lo) / lnr)) + 3    # up to the 2nd harmonic's top
    fl = f_lo * np.exp(lnr * np.arange(n_real))
    x = (fl - f[0]) / (f[1] - f[0])
    i0 = np.clip(np.floor(x).astype(int), 0, len(f) - 2)
    w = (x - i0)[:, None].astype(np.float32)
    WL = np.zeros((n_rows, nt), np.float32)
    WL[:n_real] = W[i0] * (1 - w) + W[i0 + 1] * w
    WL[:, ~usable] = 0.0
    return {"WL": WL, "usable": usable, "lnr": lnr, "f_lo": f_lo, "n_real": n_real, "hop": hop * dec, "sat": sat,
            "t0": float(t[0]) + hop * (dec - 1) / 2, "path": str(path), "pad": pad}


def blank_own(WL, curves):
    """A copy of WL with the candidate's own search ridges blanked: around f(t) x m/n for small m, n."""
    lnr, f_lo, hop, t0 = G["lnr"], G["f_lo"], G["hop"], G["t0"]
    out = WL.copy()
    nt = WL.shape[1]
    for t_rec, f in curves:                               # recording time (s), modelled pitch (Hz)
        j = np.round((t_rec - t0) / hop).astype(int)
        ok = (j >= 0) & (j < nt) & np.isfinite(f) & (f > 0)
        for jj, ff in zip(j[ok], f[ok]):
            for q in FAMILY:
                fq = ff * q
                if not f_lo <= fq <= F_TOP * 1.02:
                    continue
                r = np.log(fq / f_lo) / lnr
                hw = np.log1p(MASK_HZ / fq + MASK_REL) / lnr
                out[max(0, int(np.floor(r - hw))): int(np.ceil(r + hw)) + 1, jj] = 0.0
    return out


def profile(WL2, usable2, ratio, ck, split):
    """Best-f0 mean brightness of one curve shape with closest approach at every time column (circular).
    WL2: the spectrogram laid twice side by side, so that a rolled range of columns is a plain slice.
    usable2: this candidate's usable frames (its own search stretches masked, 5 in the header), laid twice too.
    ratio: the curve at the sample offsets ck (columns; negative = before closest approach).
    Returns (S per column, NaN where too few points fall on usable frames; best f0 row per column)."""
    lnr, n_real = G["lnr"], G["n_real"]
    b0, n0 = G["b0"], G["n0"]
    nt = WL2.shape[1] // 2
    r2 = int(round(np.log(2.0) / lnr))
    rk = np.clip(np.round(np.log(ratio) / lnr).astype(int), -b0, WL2.shape[0] - b0 - n0 - r2)
    acc = np.zeros((2, n0, nt), np.float32)                # before / after closest approach
    cnt = np.zeros((2, nt), np.float32)                    # usable points of each half at every placement
    nb2 = int(np.clip(n_real - b0 - rk.max() - r2, 0, n0))  # rows whose 2nd harmonic stays inside the spectrogram
    for r, c in zip(rk, ck):
        h, cc = (0 if c < 0 else 1), int(c) % nt
        # column j of the result reads spectrogram column j + c (placements go round the padded recording)
        acc[h] += WL2[b0 + r: b0 + r + n0, cc: cc + nt]
        acc[h][:nb2] += WL2[b0 + r + r2: b0 + r + r2 + nb2, cc: cc + nt]
        cnt[h] += usable2[cc: cc + nt]
    terms = np.ones((n0, 1), np.float32)
    terms[:nb2] = 2.0
    mean = [acc[h] / (terms * np.maximum(cnt[h], 1.0)[None, :]) for h in (0, 1)]       # each half's own mean
    tot = np.maximum(cnt[0] + cnt[1], 1.0)[None, :]
    S = (cnt[0][None, :] * mean[0] + cnt[1][None, :] * mean[1]) / tot
    if split:                                              # a pitch step at closest approach, up to STEP_MAX
        k = int(round(np.log1p(STEP_MAX) / lnr))
        after = maximum_filter1d(mean[1], 2 * k + 1, axis=0, mode="nearest")
        S = np.maximum(S, (cnt[0][None, :] * mean[0] + cnt[1][None, :] * after) / tot)
    row = S.argmax(axis=0)
    best = S.max(axis=0)
    best[(cnt[0] + cnt[1]) < COVER * len(ck)] = np.nan
    return best, row


def power_change(tt, vel, up, te):
    """Did the engine power change across closest approach? The specific energy rate dh/dt + (V/g) dV/dt (what
    the engine adds, per unit weight) differs by >= STEP_GATE_VZ between the GATE_S before and after: step 5's
    climb-rate rule, which also sees a plane that slows down or speeds up in level flight."""
    bef, aft = (tt >= te - GATE_S) & (tt < te), (tt > te) & (tt <= te + GATE_S)
    if bef.sum() < 5 or aft.sum() < 5:
        return False
    vz, sp = vel @ up, np.linalg.norm(vel, axis=1)

    def rate(m):
        return float(np.median(vz[m]) + np.median(sp[m]) / 9.81 * np.polyfit(tt[m] - te, sp[m], 1)[0])
    return bool(abs(rate(aft) - rate(bef)) >= STEP_GATE_VZ)


def tail_p(S):
    """p of the brightness at every placement j: (1 + placements at least as bright) / (placements + 1), counting
    only placements more than GUARD_S from j (a ridge is as wide as its curve, so neighbours are not independent
    tries). When nothing outside the guard is as bright, an exponential tail fitted to the top TAIL share of the
    placements away from the brightest one carries on. Every placement is treated alike, the predicted one
    included: that is what makes the predicted placement of a wrong candidate just one more draw."""
    g = int(round(GUARD_S / G["hop"]))
    Sf = np.where(np.isfinite(S), S, -np.inf)
    srt = np.sort(Sf[np.isfinite(Sf)])
    n = srt.size
    if n < 200 + 2 * g:
        return None
    win = np.lib.stride_tricks.sliding_window_view(np.concatenate([Sf[-g:], Sf, Sf[:g]]), 2 * g + 1)
    ge = (n - np.searchsorted(srt, Sf, side="left")) - (win >= Sf[:, None]).sum(axis=1)
    tries = n - np.isfinite(win).sum(axis=1)
    p = (1.0 + np.maximum(ge, 0)) / (tries + 1.0)
    # the tail is fitted away from the brightest placement, whose own neighbourhood would otherwise be the tail
    d = np.abs(np.arange(Sf.size) - int(np.argmax(Sf)))
    rest = np.sort(Sf[(np.minimum(d, Sf.size - d) > g) & np.isfinite(Sf)])
    k = max(10, int(round(TAIL * rest.size)))
    u = rest[rest.size - k]
    beta = max(float(np.mean(rest[rest.size - k:] - u)), 1e-3)
    over = (ge <= 0) & (Sf > u)
    p[over] = np.minimum(p[over], (k / (rest.size + 1.0)) * np.exp(-(Sf[over] - u) / beta))
    p[~np.isfinite(S)] = 1.0
    return np.clip(p, P_FLOOR, 1.0)


def tpm_z(T, n):
    """-ln P(T' >= T) for T' = sum of ln(1/p) over the p <= TRUNC among n independent uniform p."""
    T = np.asarray(T, float)
    out = np.zeros(T.shape)
    m = T > 0
    if n <= 0 or not m.any():
        return out
    a = np.log(1.0 / TRUNC)
    P = np.zeros(int(m.sum()))
    for k in range(1, n + 1):
        P += comb(n, k) * TRUNC ** k * (1 - TRUNC) ** (n - k) * gamma.sf(np.maximum(T[m] - k * a, 0.0), k)
    out[m] = -np.log(np.clip(P, 1e-300, 1.0))
    return out


def tpm_z_shifts(T, n):
    """tpm_z at every shift with that shift's own number of tests: Z[tau] = tpm_z(T[tau], n[tau]). One call per
    distinct n."""
    T, n = np.asarray(T, float), np.asarray(n, int)
    out = np.zeros(T.shape)
    for k in np.unique(n):
        m = n == k
        out[m] = tpm_z(T[m], max(int(k), 0))
    return out


def check(i):
    """The traffic check for candidate i: Z and Z2 at every rigid shift (each with that shift's own number of live
    clusters), and its passes at the best shift."""
    r, passes = G["hyps"][i], G["passes"][i]
    R, hop, t0 = G["R"], G["hop"], G["t0"]
    obs = geodetic_to_ecef(r["lat"], r["lon"], r["elev"] + 2.0)
    up = obs / np.linalg.norm(obs)
    rec0 = r["rec_start_utc"]
    # the candidate's own two search ridges, as its model draws them
    own = []
    for fid, te, f0 in G["own"][i]:
        a, b = R.flight_slice(fid, te - MASK_HALF - 30, te + MASK_HALF + 30)
        if b - a < 5:
            continue
        t_rx, ratio, _ = doppler_from_track(R.t[a:b], R.ecef[a:b], R.vel[a:b], obs, 1.0, C)
        tg = np.arange(t_rx[0], t_rx[-1], hop)
        own.append((tg - rec0, f0 * np.interp(tg, t_rx, ratio)))
    for tr in r["own_traces"]:                               # and the traced ridges themselves: step 4 lets the
        own.append((tr[:, 0], tr[:, 1]))                     # model sit a few Hz off them
    WL = blank_own(G["WL"], own)
    nt = WL.shape[1]
    # and the stretches of audio of its own two search fly-overs (the time it hears each plane closest, +- that
    # fly-over's traced half-span) are unusable for this candidate: the same frames at every placement, so a pass
    # laid there at any shift, 0 included, is read on its clear part only, or not at all (S = NaN, p = 1)
    us = G["usable"].copy()
    tj = t0 + hop * np.arange(nt)                            # time of each column
    for t_rx, hs in zip(r["t_cpa_rx"], G["own_half"][r["search"]]):
        own_t = float(t_rx) - rec0
        us[(tj >= own_t - hs) & (tj <= own_t + hs)] = False
    WL[:, ~us] = 0.0
    usable2 = np.concatenate([us, us]).astype(np.float32)
    nr = nt - G["pad"]                                       # the recording's own columns: the clock shifts go round
    WL2 = np.concatenate([WL, WL], axis=1)                   # these, so no shift puts a pass in the padding
    out = []
    for fid, te, label, icao, cls_ in passes:
        a, b = R.flight_slice(fid, te - HALF[1] - 60, te + HALF[1] + 60)
        if b - a < 10:
            continue
        t_rx, ratio, rng = doppler_from_track(R.t[a:b], R.ecef[a:b], R.vel[a:b], obs, 1.0, C)
        lo, hi = np.searchsorted(R.t[a:b], [te - 30, te + 30])
        if hi - lo < 3:
            continue
        k = lo + int(np.argmin(rng[lo:hi]))
        if k == 0 or k == len(rng) - 1 or rng[k] > TR_R:
            continue                                         # no closest approach inside the track piece
        v = float(np.linalg.norm(R.vel[a + k]))
        half = float(np.clip(np.sqrt(3.0) * rng[k] / max(v, 1.0), *HALF))
        heard = float(t_rx[k] - rec0)                        # recording time of closest approach
        j0 = int(round((heard - t0) / hop))
        if not 0 <= j0 < nr:
            continue
        ck = np.unique(np.round(np.linspace(-half, half, N_SAMPLE) / hop).astype(int))
        rr = np.interp(t_rx[k] + ck * hop, t_rx, ratio, left=np.nan, right=np.nan)
        ok = np.isfinite(rr)
        if ok.mean() < 0.8:
            continue                                         # the track does not cover the curve
        split = power_change(R.t[a:b], R.vel[a:b], up, te)
        S, row = profile(WL2, usable2, rr[ok], ck[ok], split)   # (unusable audio at a placement: p = 1 there, as
        p = tail_p(S)                                      # at any other; the pass is not live there, see below)
        if p is None:
            continue
        out.append({"label": label, "icao": icao, "cls": cls_, "heard_s": heard, "dist_m": float(rng[k]), "gs": v,
                    "fid": int(fid), "te": float(R.t[a + k]),
                    "half_s": half, "split": split, "j0": j0, "p": p, "S": S, "row": row})
    res = {"i": i, "n_passes": len(out), "n_clusters": 0, "n_tests": 0, "passes": [], "T": None, "T2": None}
    if not out:
        return res
    out.sort(key=lambda x: x["heard_s"])
    clusters, cur = [], [out[0]]
    for x in out[1:]:
        if x["heard_s"] - cur[-1]["heard_s"] <= SAME_DT:
            cur.append(x)
        else:
            clusters.append(cur)
            cur = [x]
    clusters.append(cur)
    # evidence of each cluster at every rigid shift tau: column tau = all passes moved tau x hop later, circular
    # over the recording's own nr columns. (Round the padded length, a pass would sit in the padding, with p = 1,
    # at pad / nt of the shifts but never at shift 0, where the pass list keeps every pass inside the recording.)
    # A cluster is live at shift tau when one of its members can be read there (finite S at column j0 + tau): a
    # pass laid on audio it cannot be heard on (the masked own stretches, gated frames) is not a test at that shift.
    # n(tau) = live clusters, the same rule at every shift, and Z(tau) is taken with that shift's own n(tau).
    E = np.zeros((len(clusters), nr), np.float32)
    live = np.zeros((len(clusters), nr), bool)
    for c, cl in enumerate(clusters):
        pc = np.minimum(np.min([np.roll(x["p"][:nr], -x["j0"]) for x in cl], axis=0) * len(cl), 1.0)
        live[c] = np.any([np.roll(np.isfinite(x["S"][:nr]), -x["j0"]) for x in cl], axis=0)
        E[c] = np.where(live[c] & (pc <= TRUNC), -np.log(pc), 0.0)
    n_live = live.sum(axis=0)
    T = E.sum(axis=0)                                        # live clusters only (E is 0 where a cluster is not live)
    T2 = T - E.max(axis=0)                                   # without that shift's best live cluster
    Z = tpm_z_shifts(T, n_live)
    Z2 = tpm_z_shifts(T2, n_live - 1)
    w = int(round(CLOCK_TOL / hop))
    win = np.r_[np.arange(0, w + 1), np.arange(nr - w, nr)]              # shifts within +-CLOCK_TOL
    tau = int(win[np.argmax(Z[win])])                        # the shift that gives the candidate's value (main())
    shift = tau if tau <= w else tau - nr
    # sub-step clock: brightness of the confirmed passes around the best shift, parabola through three points. Only
    # the members that can be read at all three shifts are summed: a member that drops out at one of them (masked or
    # gated audio) would otherwise bend the parabola by its whole brightness
    conf = [c for c in range(len(clusters)) if E[c, tau] > 0]
    fine = 0.0
    ys = np.array([[x["S"][(x["j0"] + q) % nr] for q in (tau - 1, tau, tau + 1)] for c in conf for x in clusters[c]])
    ys = ys[np.isfinite(ys).all(axis=1)] if ys.size else ys
    if ys.size:
        y0, y1, y2 = ys.sum(axis=0)
        den = y0 - 2 * y1 + y2
        fine = float(np.clip(0.5 * (y0 - y2) / den, -0.5, 0.5)) if den < 0 else 0.0
    plist = []
    for c, cl in enumerate(clusters):
        x = min(cl, key=lambda x: x["p"][(x["j0"] + tau) % nr])
        col = (x["j0"] + tau) % nr
        f0 = G["f_lo"] * np.exp(G["lnr"] * (G["b0"] + int(x["row"][col])))
        plist.append({"plane": x["label"], "icao": x["icao"], "cls": x["cls"], "heard_s": round(x["heard_s"], 1),
                      "dist_m": round(x["dist_m"]), "gs": round(x["gs"], 1), "half_s": round(x["half_s"], 1),
                      "f0": round(float(f0), 1), "brightness": round(float(np.nan_to_num(x["S"][col])), 2),
                      "p": float(min(1.0, x["p"][col] * len(cl))), "pitch_step_allowed": x["split"],
                      "fid": x["fid"], "te": x["te"], "live": bool(live[c, tau]),
                      "tracks_merged": len(cl), "confirmed": bool(E[c, tau] > 0)})
    # Zs, Z2s (every shift) are read and dropped by main(); float32 as T was, to keep the parent's memory
    res.update(n_clusters=len(clusters), n_tests=int(n_live[tau]), T=float(T[tau]), T2=float(T2[win].max()),
               Zs=Z.astype(np.float32), Z2s=Z2.astype(np.float32), tau=tau, shift_s=float((shift + fine) * hop),
               passes=plist)
    return res


def refit(r, x, own, R):
    """After the verdict, for an answer: the spot and the recording clock from every found pass and the two search
    fly-overs together. Two fly-overs leave one direction in which a spot error and a clock error cancel; more
    passes at other headings remove it. afg's locked scorer (score_point: every curve from the real track, one
    shared clock, brightness under all of them on the scoring spectrogram), hill-climbed over the spot from
    REFIT_STEP[0] down to REFIT_STEP[1], never farther than REFIT_MAX from step 4's spot. Passes that were allowed
    a pitch step are left out (their timing is the least certain). Returns None with fewer than 3 curves.
    Limits (see the header): the scorer adds each curve's brightness in dB on the raw scoring spectrogram, so the
    two loud search fly-overs weigh most and faint found passes steer the fit little; the clock is searched
    around step 4's clock, not around the shift the traffic check found, and the two are not compared; any gain
    in brightness moves the spot, and the result replaces the tested spot and clock in the answer."""
    events, fids, tcs = [], [], []
    for (fid, te, f0), t_rx in zip(own, r["t_cpa_rx"]):
        events.append({"t_rec": float(t_rx) - r["rec_start_utc"], "f0": float(f0)})
        fids.append(fid)
        tcs.append(te)
    if len(events) < 2:
        return None
    for p in x["passes"]:                                   # a pass found by luck would steer the fit: ask for more
        if p["confirmed"] and not p["pitch_step_allowed"] and p["p"] <= ALPHA / max(x["n_tests"], 1):
            events.append({"t_rec": p["heard_s"] + x["shift_s"], "f0": p["f0"]})
            fids.append(p["fid"])
            tcs.append(p["te"])
    if len(events) < 3:
        return None
    spec = audio.load_spec(SPEC)
    cfg = make_cfg(True, 60.0, CLOCK_TOL, REFIT_F, (1, 2))
    cfg["deltas"] = np.arange(-CLOCK_TOL, CLOCK_TOL + 1e-9, REFIT_DT)
    model = CurveModel(R, C)
    seen = {}

    def score(q):
        if q not in seen:
            la, lo = offset_latlon(r["lat"], r["lon"], q[0], q[1])
            sc = score_point(model, spec, events, geodetic_to_ecef(float(la), float(lo), r["elev"] + 2.0), fids, tcs,
                             cfg)
            seen[q] = (sc["total"] if sc else -np.inf, sc, float(la), float(lo))
        return seen[q]

    pos, step = (0.0, 0.0), REFIT_STEP[0]
    start = score(pos)
    if start[1] is None:
        return None
    while step >= REFIT_STEP[1]:
        near = [(pos[0] + a * step, pos[1] + b * step) for a in (-1, 0, 1) for b in (-1, 0, 1)]
        best = max((q for q in near if np.hypot(*q) <= REFIT_MAX), key=lambda q: score(q)[0])
        if score(best)[0] > score(pos)[0] + 1e-9:
            pos = best
        else:
            step /= 2.0
    tot, sc, la, lo = score(pos)
    return {"lat": la, "lon": lo, "rec_start_utc": float(sc["rec_start_utc"]), "moved_m": float(np.hypot(*pos)),
            "curves": len(events), "brightness": float(tot), "brightness_at_step4_spot": float(start[0]),
            "rec_start_at_step4_spot_utc": float(start[1]["rec_start_utc"])}


def candidates():
    """Every search's hypotheses that reproduce the traced curves: all spots of its best N_PER_SEARCH distinct
    pairs (a pair has up to three: both sides of a track, points along a strip)."""
    searches = CFG.get("searches") or [{"dir": "", "events": [p.rsplit(".", 1)[0] for p in CFG["events"]]}]
    hyps = []
    for si, s in enumerate(searches):
        path = WORK / s["dir"] / "ranked.json" if s["dir"] else WORK / "ranked.json"
        if not path.exists():
            print(f"  search {si + 1} ({' + '.join(s['events'])}): no ranked.json, skipped")
            continue
        f0s = [float(read_json(REC / f"{n}.json")["constraints"]["f0"]) for n in s["events"]]
        traces = [read_trace(REC / f"{n}.csv") for n in s["events"]]      # the ridges that chose these candidates
        rank, n0 = {}, len(hyps)
        for r in read_json(path):
            key = (r["hex1"], r["hex2"])
            if r["trace_check"]["consistent"] is False:
                continue
            if CLOCK and abs(r["rec_start_utc"] - CLOCK["rec_start_utc"]) > CLOCK["tol_s"] + CLOCK_SLACK:
                continue                                   # v3.1 option: the start time was given
            if key not in rank:
                if len(rank) >= N_PER_SEARCH:
                    continue
                rank[key] = len(rank) + 1
            r.update(search=si, search_dir=s["dir"], search_events=list(s["events"]), audio_rank=rank[key],
                     source="fine", own_f0=[f0s[0] * r["scales"][0], f0s[1] * r["scales"][1]], own_traces=traces)
            hyps.append(r)
        print(f"  search {si + 1} ({' + '.join(s['events'])}): {len(hyps) - n0} candidates from {len(rank)} pairs")
    return hyps


def events_of(names):
    """A search's two fly-overs as step 4 reads them: constraints, traced points, straight-line fits."""
    evs, traces, fits = [], [], []
    for n in names:
        e = read_json(REC / f"{n}.json")
        c = dict(e["constraints"])
        c["half_span_s"], c["name"] = e.get("half_span_s", 60.0), n
        evs.append(c)
        t, f = read_trace(REC / f"{n}.csv").T
        traces.append((t, f))
        fits.append(e["fit"])
    return evs, traces, fits


def step3_selection(searches):
    """Per search, step 3's quiet stretches (recording s) and the share of the recording they cover. Step 3 ran
    each search with that search's own config (its own hold-outs), so common.quiet_intervals is asked with the
    same config here. Returns (the per-search report, {search index: quiet intervals}); the intervals are what
    step 3's veto is re-applied with (tile_veto). "bound", 1 / (1 - quiet share), is the old, too small bound on
    step 3's selection, kept for the readers of older runs; the per-candidate bound is added by main()."""
    import common
    keep = common.HOLDOUT_S, common.DETECTIONS
    out, intervals = [], {}
    try:
        for si, s in enumerate(searches):
            path = REC / s["dir"] / "config.json" if s["dir"] else REC / "config.json"
            if not path.exists():
                continue
            cfg = read_json(path)
            common.HOLDOUT_S = [float(h["t"]) for h in
                                cfg.get("holdouts") or [{"t": x} for x in cfg.get("holdout_s", [])]]
            common.DETECTIONS = [tuple(map(float, d)) for d in cfg.get("detections", [])]
            iv = [(float(a), float(b)) for a, b in common.quiet_intervals(events_of(s["events"])[0])]
            intervals[si] = iv
            quiet = sum(max(0.0, min(b, REC_LEN) - max(a, 0.0)) for a, b in iv)
            share = quiet / REC_LEN
            out.append({"search": "+".join(s["events"]), "quiet_share": float(share),
                        "bound": float(1.0 / max(1.0 - share, 1e-9)),
                        "quiet_s": [[round(a, 1), round(b, 1)] for a, b in iv]})
    finally:
        common.HOLDOUT_S, common.DETECTIONS = keep
    return out, intervals


def _quick(job):
    """Refine one pair's best coarse spot: a shrinking 3 x 3 hill-climb with step 4's scorer (afg score_point)."""
    lat0, lon0, elev, fids, tcs = job
    model, spec, evs, cfg = D["model"], D["spec"], D["evs"], D["cfg"]
    seen = {}

    def score(q):
        if q not in seen:
            la, lo = offset_latlon(lat0, lon0, q[0], q[1])
            sc = score_point(model, spec, evs, geodetic_to_ecef(float(la), float(lo), elev + 2.0), fids, tcs, cfg)
            seen[q] = (sc["total"] if sc else -np.inf, sc, float(la), float(lo))
        return seen[q]

    pos, step = (0.0, 0.0), DEEP_STEP[0]
    while step >= DEEP_STEP[1]:
        best = max(((pos[0] + a * step, pos[1] + b * step) for a in (-1, 0, 1) for b in (-1, 0, 1)),
                   key=lambda q: score(q)[0])
        if score(best)[0] > score(pos)[0] + 1e-9:
            pos = best
        else:
            step /= 2.0
    _tot, sc, la, lo = score(pos)
    return None if sc is None else dict(sc, lat=la, lon=lo, elev=float(elev))


D = {}


def deep_candidates(z, searches, fine):
    """v4.1: the pairs that have no candidate from step 4's fine pass, down to K_DEEP of its coarse ranking, each
    refined quickly at its best coarse spot and kept if its curves follow the traced ridges. That takes in the
    pairs below the fine pass, and also a pair of the fine pass whose every refined spot failed the ridge check
    there: it is refitted here on a coarser grid and kept if this fit passes. The ground height is the one step 3
    sampled at the pair's nominal point, not at the spot (coarse.npz does not keep the spot's own). Each keeps
    "pair", its row in the search's pairs_quiet.npz, for step 3's veto (tile_veto).
    fine: {search index: {(hex1, hex2): [(t1_cpa, t2_cpa) of each candidate already in]}}."""
    out = []
    score_steady = float(CFG.get("score_steady", 0.0))
    spec = audio.steady_view(audio.load_spec(SPEC), score_steady)      # what step 4 scored on
    for si, s in enumerate(searches):
        d = WORK / s["dir"] if s["dir"] else WORK
        if not all((d / f).exists() for f in ("pairs_quiet.npz", "coarse.npz", "tracks_pairs.npz")):
            continue
        Q, Cz = np.load(d / "pairs_quiet.npz"), np.load(d / "coarse.npz")
        order = Cz["order"][np.isfinite(Cz["pair_score"][Cz["order"]])][:K_DEEP]
        fl = Flights(d / "tracks_pairs.npz")
        first = np.full(fl.nflights, np.inf)
        last = np.full(fl.nflights, -np.inf)
        np.minimum.at(first, fl.fid, fl.t)
        np.maximum.at(last, fl.fid, fl.t)
        by_hex = {}
        for f in range(fl.nflights):
            by_hex.setdefault(str(fl.hex[f]), []).append(f)

        def fid_of(row, t, by_hex=by_hex, first=first, last=last):
            return next((f for f in by_hex.get(str(z["icao"][row]), []) if first[f] - 5 <= t <= last[f] + 5), None)

        sp = np.flatnonzero(np.isin(Cz["pair"], order))                # the spots of those pairs
        sp = sp[np.lexsort((-Cz["score"][sp], Cz["pair"][sp]))]
        best_spot = dict(zip(Cz["pair"][sp][::-1].tolist(), sp[::-1].tolist()))   # per pair, its brightest spot
        jobs, meta = [], []
        for rank, i in enumerate(order.tolist(), 1):
            fa, fb = fid_of(Q["row_a"][i], Q["t_a"][i]), fid_of(Q["row_b"][i], Q["t_b"][i])
            if fa is None or fb is None or i not in best_spot:
                continue
            key, ta, tb = (str(fl.hex[fa]), str(fl.hex[fb])), float(Q["t_a"][i]), float(Q["t_b"][i])
            if any(abs(ta - a) <= PASS_GAP and abs(tb - b) <= PASS_GAP for a, b in fine.get(si, {}).get(key, ())):
                continue                                   # step 4's fine pass already gave this pair's spots (the
            j = best_spot[i]                               # same two aircraft at other times are another pair)
            jobs.append((float(Cz["lat"][j]), float(Cz["lon"][j]), float(Q["elev"][i]), [fa, fb],
                         [float(Q["t_a"][i]), float(Q["t_b"][i])]))
            meta.append((rank, fa, fb, float(Cz["pair_score"][i]), int(i)))
        if not jobs:
            continue
        evs, traces, fits = events_of(s["events"])
        R = Resampled(fl, dt=1.0, fids={f for m in meta for f in m[1:3]})
        dmax = effective_delta_max(evs, CLOCK_TOL)
        cfg = dict(make_cfg(False, 60.0, dmax, F_REL, (1, 2)), deltas=np.arange(-dmax, dmax + 1e-9, 0.5),
                   scales=1 + np.linspace(-F_REL, F_REL, 13), harmonics=[1, 2])
        D.update(model=CurveModel(R, C), spec=spec, evs=evs, cfg=cfg)
        with get_context("fork").Pool(4) as pool:
            got = pool.map(_quick, jobs, chunksize=8)
        hyps = []
        for r, job, (rank, fa, fb, cs, qi) in zip(got, jobs, meta):
            if r is None:
                continue
            r.update(fid1=int(fa), fid2=int(fb), t1_cpa=job[4][0], t2_cpa=job[4][1], coarse=cs, pair=qi,
                     flight1=fl.label(fa), flight2=fl.label(fb), hex1=str(fl.hex[fa]), hex2=str(fl.hex[fb]))
            hyps.append((r, rank))
        trace_check(R, [h[0] for h in hyps], evs, traces, fits, C, 2.0, 60.0, F_REL)
        f0s = [float(e["f0"]) for e in evs]
        tr_arrays = [np.column_stack(t) for t in traces]
        n0 = len(out)
        for r, rank in hyps:
            if r["trace_check"]["consistent"] is False:
                continue
            if CLOCK and abs(r["rec_start_utc"] - CLOCK["rec_start_utc"]) > CLOCK["tol_s"] + CLOCK_SLACK:
                continue
            r.update(search=si, search_dir=s["dir"], search_events=list(s["events"]), audio_rank=rank, source="coarse",
                     own_f0=[f0s[0] * r["scales"][0], f0s[1] * r["scales"][1]], own_traces=tr_arrays)
            out.append(r)
        print(f"  search {si + 1} ({' + '.join(s['events'])}): {len(out) - n0} more candidates from the coarse "
              f"ranking ({len(jobs)} pairs refined, to rank {len(order)})")
        del R, fl
    D.clear()
    return out


def tile_layout(nr, hop):
    """The circle of nr clock shifts cut into K = nr // W tiles of W = 2w + 1 shifts, w = CLOCK_TOL / hop, laid
    edge to edge. Tile k0 is shifts -w..+w, the candidate's own clock window; the nr - K W shifts left over sit
    opposite it, in no tile. cols[k] are tile k's columns of Z (shift mod nr), centres[k] its centre shift's
    column, and gk = GUARD_S / (W hop) tiles is the suppression reach (GUARD_S again, no new constant)."""
    w = int(round(CLOCK_TOL / hop))
    W = 2 * w + 1
    K = nr // W
    ks = np.arange(-(K // 2), K - K // 2)
    return {"w": w, "W": W, "K": K, "k0": K // 2, "gk": int(round(GUARD_S / (W * hop))),
            "cols": (ks[:, None] * W + np.arange(-w, w + 1)[None, :]) % nr, "centres": (ks * W) % nr}


def suppress(Mt, gk):
    """A tile keeps its maximum only if it is the highest within +-gk tiles round the circle, else 0. The rule is
    the same at every tile, the observed one included, so it does not single out tile k0: under a random clock
    tile k0 is one more of the K tiles. A ridge many shifts wide then counts once, wherever it lies."""
    K = Mt.size
    near = (np.arange(K)[:, None] + np.arange(-gk, gk + 1)[None, :]) % K
    return np.where(Mt >= Mt[near].max(axis=1) - 1e-9, Mt, 0.0)


def tile_p(Ms, keep):
    """p of every tile k as if k were the observed one, ranked among the kept tiles (keep[k], step 3's veto at the
    tile's centre; all True for no veto): (1 + kept tiles j != k with Ms[j] >= Ms[k]) / (kept tiles), 1.0 where
    Ms[k] = 0. Also returns, per tile, whether it is the strict top of the kept tiles (its p is at the floor), and
    the number of kept tiles. The observed tile's p is p[k0]; for a kept tile the formula does not depend on
    which tile is the observed one, so the share of kept tiles with p <= x is the exact chance of p[k0] <= x under
    a random clock (ties and suppression included)."""
    srt = np.sort(Ms[keep])
    n = srt.size
    ge = n - np.searchsorted(srt, Ms - 1e-9, side="left")    # kept tiles at least as high, k itself if kept
    p = np.where(Ms > 0, ge / max(n, 1), 1.0)
    top = keep & (Ms > 0) & (ge == 1)
    return p, top, n


def match_pairs(Q, hyps, si):
    """The pairs_quiet.npz row (Q) of each step 4 candidate of search si: the rows whose (t_a, t_b) equal its
    (t1_cpa, t2_cpa) within 1e-3 s, the nearest nominal point when there are several (both sides of a track,
    points along a strip). Returns {candidate index: row}, the number that needed the nearest choice and the
    number that found no row. ranked.json keeps no pair index; step 4 should write one."""
    got, nearest, missing = {}, 0, 0
    for i, r in enumerate(hyps):
        if r["search"] != si or r.get("source", "fine") != "fine":
            continue
        m = np.flatnonzero((np.abs(Q["t_a"] - r["t1_cpa"]) <= 1e-3) & (np.abs(Q["t_b"] - r["t2_cpa"]) <= 1e-3))
        if m.size == 0:
            missing += 1
            continue
        if m.size > 1:
            nearest += 1
            m = m[np.argsort([dist_m(r["lat"], r["lon"], Q["lat"][k], Q["lon"][k]) for k in m], kind="stable")]
        got[i] = int(m[0])
    return got, nearest, missing


def tile_veto(mic, rec0, rows, quiet, S, X, tree, thr, centres, hop, L):
    """Step 3's quiet check (step3_quiet.py) at every tile's centre: is a non-jet sample, not of the pair's own two
    aircraft (rows), within QUIET_R of its class of the pair's nominal point (mic) and heard in a quiet stretch,
    with the clock moved by that tile's centre shift? Step 3's own samples, point, clock (rec0) and intervals, so
    at shift 0 this is the event that kept the pair, and must be False. The shifts go round the circle of the
    recording's own L = nr x hop seconds as the passes do in check(): samples heard outside [0, L) are dropped
    (outside the circular world), and a shifted time is taken mod L. Returns a boolean per tile."""
    veto = np.zeros(centres.size, bool)
    idx = np.asarray(tree.query_ball_point(mic, max(QUIET_R.values())), np.int64)
    if idx.size == 0 or not quiet:
        return veto
    src = S["src"][S["fid"][idx]]
    idx = idx[(src != rows[0]) & (src != rows[1])]           # the event planes themselves
    if idx.size == 0:
        return veto
    r = np.linalg.norm(X[idx] - mic, axis=1)
    near = r <= thr[S["fid"][idx]]
    heard = S["t"][idx][near] + r[near] / C - rec0           # step 3's arithmetic, so shift 0 matches it exactly
    hs = np.sort(heard[(heard >= 0.0) & (heard < L)])
    if hs.size == 0:
        return veto
    cen_t = centres * hop
    for a, b in quiet:
        a, b = max(a, 0.0), min(b, np.nextafter(L, 0.0))     # the part of the stretch inside the circular world
        if a > b:
            continue
        lo, hi = np.mod(a - cen_t, L), np.mod(b - cen_t, L)  # a sample at h is in [a, b] after the shift iff h is
        n = np.where(lo <= hi,                               # in [lo, hi] round the circle
                     np.searchsorted(hs, hi, "right") - np.searchsorted(hs, lo, "left"),
                     np.searchsorted(hs, hi, "right") + hs.size - np.searchsorted(hs, lo, "left"))
        veto |= n > 0
    return veto


def step3_veto(hyps, searches, quiet, S, X, tree, cls, lay, nr, hop):
    """Step 3's veto at every tile's centre for every candidate (tile_veto), from step 3's own samples at its
    pair's nominal point and clock (the pairs_quiet.npz of the candidate's search). Returns per candidate a
    boolean array of the K tiles that survive the veto (None: no veto applied, every tile kept) and the counts
    of how the candidates were matched to their pairs. A candidate vetoed at its own shift 0 was matched to the
    wrong pair (step 3 kept it): it is counted, warned about and left unvetoed."""
    keep = [None] * len(hyps)
    info = {"fine_matched": 0, "fine_nearest": 0, "fine_unmatched": 0, "coarse_matched": 0, "coarse_unmatched": 0,
            "no_pairs_file": 0, "vetoed_at_shift_0": 0}
    if lay["K"] < 2:
        return keep, info
    pc = cls[np.asarray(S["src"])]                           # each piece's class, as step 3 reads it
    thr = np.zeros(pc.size)
    for c, v in QUIET_R.items():
        thr[pc == c] = v
    L = nr * hop
    for si, s in enumerate(searches):
        mine = [i for i, r in enumerate(hyps) if r["search"] == si]
        path = (WORK / s["dir"] if s["dir"] else WORK) / "pairs_quiet.npz"
        if not mine:
            continue
        if not path.exists() or si not in quiet:
            info["no_pairs_file"] += len(mine)
            continue
        with np.load(path) as f:
            Q = {k: f[k] for k in ("lat", "lon", "elev", "rec0", "row_a", "row_b", "t_a", "t_b")}
        pair, nearest, missing = match_pairs(Q, hyps, si)
        info["fine_matched"] += len(pair)
        info["fine_nearest"] += nearest
        info["fine_unmatched"] += missing
        for i in mine:
            if hyps[i].get("source", "fine") == "coarse":
                if hyps[i].get("pair") is None:
                    info["coarse_unmatched"] += 1
                else:
                    pair[i] = int(hyps[i]["pair"])
                    info["coarse_matched"] += 1
        mic = geo.ecef(Q["lat"], Q["lon"], Q["elev"] - 30.0 + 2.0)       # as step 3: sea level -> ellipsoid, + mic
        for i, k in pair.items():
            hyps[i]["pair"] = k
            v = tile_veto(mic[k], float(Q["rec0"][k]), (int(Q["row_a"][k]), int(Q["row_b"][k])), quiet[si], S, X,
                          tree, thr, lay["centres"], hop, L)
            if v[lay["k0"]]:
                info["vetoed_at_shift_0"] += 1               # step 3 kept this pair: the match is wrong
                continue
            keep[i] = ~v
    return keep, info


def code_version():
    """The commit this step ran from, and whether the folder had uncommitted changes."""
    try:
        here = str(REPO)
        head = subprocess.run(["git", "-C", here, "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "--no-optional-locks", "-C", here, "status", "--porcelain", "--untracked-files=no"],
                                    capture_output=True, text=True, check=True).stdout.strip())
        return head + ("+uncommitted" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main():
    t_start = time.time()
    hyps = candidates()
    L = log_spectrogram()
    WL, hop = L["WL"], L["hop"]
    nt = WL.shape[1]
    print(f"{len(hyps)} candidates; spectrogram {L['path'].rsplit('/', 1)[-1]}, {WL.shape[0]} pitch rows x {nt} "
          f"columns of {hop:.1f} s ({int((~L['usable']).sum())} unusable, the padding included), brightness "
          f"saturates at {L['sat']:.1f} dB")
    z, cls = load_cache()
    searches = CFG.get("searches") or [{"dir": "", "events": [p.rsplit(".", 1)[0] for p in CFG["events"]]}]
    selection, quiet_iv = step3_selection(searches)        # read now: step 3's veto (below), and the report
    fine = {}
    for r in hyps:
        fine.setdefault(r["search"], {}).setdefault((r["hex1"], r["hex2"]), []).append((r["t1_cpa"], r["t2_cpa"]))
    hyps += deep_candidates(z, searches, fine)
    G["hyps"] = hyps
    print(f"{len(hyps)} candidates in all ({time.time() - t_start:.0f} s)")
    if not hyps:
        print("VERDICT: not located: no candidate reproduces the traced curves")
        write_json(WORK / "traffic.json", {"verdict": "not located: no candidate reproduces the traced curves",
                                           "answers": [], "candidates": [], "code": code_version()})
        return
    row_of = {str(h): k for k, h in enumerate(z["icao"])}
    S = resample(z, cls, tuple(QUIET_R))
    X = geo.ecef(S["lat"], S["lon"], S["h"])
    tree = cKDTree(X)
    win, raw, own_raw, n_overlap, n_own_plane, own_half = {}, [], [], [], [], {}

    def want(row, t):
        a, b = win.get(row, (np.inf, -np.inf))
        win[row] = (min(a, t - 400), max(b, t + 400))

    for r in hyps:
        o = geo.ecef(r["lat"], r["lon"], r["elev"] - 30.0 + 2.0)
        own_t = [float(t) - r["rec_start_utc"] for t in r["t_cpa_rx"]]
        if r["search"] not in own_half:                    # traced half-spans of the search's two fly-overs
            own_half[r["search"]] = [float(read_json(REC / f"{n}.json").get("half_span_s", 60.0))
                                     for n in r["search_events"]]
        own_plane = 0
        mine_own = []
        for hx, te, f0 in zip((r["hex1"], r["hex2"]), (r["t1_cpa"], r["t2_cpa"]), r["own_f0"]):
            if hx in row_of:
                want(row_of[hx], te)
                mine_own.append((row_of[hx], float(te), float(f0)))
        own_raw.append(mine_own)
        idx = np.asarray(tree.query_ball_point(o, TR_R), np.int64)
        mine = []
        if idx.size:
            idx = idx[np.lexsort((S["t"][idx], S["fid"][idx]))]
            rng = np.linalg.norm(X[idx] - o, axis=1)
            # one pass = one closest approach: every local minimum of range (at least PASS_GAP apart) in a run of
            # consecutive 4 s samples inside TR_R. A plane that circles, or comes back later, gives several.
            brk = np.flatnonzero((np.diff(S["fid"][idx]) != 0) | (np.diff(S["t"][idx]) > 8.5)) + 1
            mins = []
            for run in np.split(np.arange(idx.size), brk):
                if run.size < 3:
                    continue
                pk, _ = find_peaks(-rng[run], distance=max(1, int(PASS_GAP / 4.0)))
                mins += [run[j] for j in pk]
            for k in mins:
                s_ = idx[k]
                if not TR_V[0] <= S["gs"][s_] <= TR_V[1]:
                    continue
                heard = S["t"][s_] + rng[k] / C - r["rec_start_utc"]
                if not 0.0 <= heard <= REC_LEN:
                    continue
                row = int(S["src"][S["fid"][s_]])
                icao = str(z["icao"][row])
                # The candidate's own two planes are not tested at all (5 in the header): their tracks and the
                # clock were fitted together, so any other pass of theirs sits where that fit put it.
                if icao in (r["hex1"], r["hex2"]):
                    own_plane += 1
                    continue
                # Evidence must come from audio that did not choose the candidate. That is now a mask in check(),
                # the same at every shift: the own stretches are unusable audio. No pass is left out for where it
                # lies; the ones whose stretch (+-half, here from the 4 s samples) overlaps an own stretch are only
                # counted, for the report (they are tested on their clear part).
                half = float(np.clip(np.sqrt(3.0) * rng[k] / max(float(S["gs"][s_]), 1.0), *HALF))
                overlap = any(abs(heard - t) <= half + h for t, h in zip(own_t, own_half[r["search"]]))
                label = f"{z['reg'][row] or icao} {z['type'][row]}".strip()
                mine.append((float(rng[k]), row, float(S["t"][s_]), label, icao, str(cls[row]), overlap))
        mine.sort()
        for _d, row, t, *_ in mine[:MAX_PASSES]:
            want(row, t)
        raw.append(mine[:MAX_PASSES])
        n_overlap.append(sum(1 for m in mine[:MAX_PASSES] if m[6]))
        n_own_plane.append(own_plane)
    n_raw = sum(len(m) for m in raw)
    print(f"{n_raw} predicted passes within {TR_R / 1000:.0f} km of the candidates during the recording "
          f"({time.time() - t_start:.0f} s); {sum(n_overlap)} of them overlap one of the candidate's own two search "
          f"stretches and are tested on their clear part")
    print(f"{sum(n_own_plane)} passes of the candidates' own two planes were not tested (those two fly-overs too)")
    # step 3's veto at the centre of every tile of clock shifts (B1 in the header), while its samples are here
    nr = nt - L["pad"]                                       # the shifts go round the recording's own columns
    lay = tile_layout(nr, hop)
    t_v = time.time()
    keep_tiles, veto_info = step3_veto(hyps, searches, quiet_iv, S, X, tree, cls, lay, nr, hop)
    vi = veto_info
    print(f"step 3's veto at the centre of each of {lay['K']} tiles of clock shifts ({time.time() - t_v:.0f} s): "
          f"{vi['fine_matched']} of step 4's candidates matched to their pair ({vi['fine_nearest']} by the nearest "
          f"nominal point), {vi['fine_unmatched']} with no matching pair; {vi['coarse_matched']} of the second "
          f"set ({vi['coarse_unmatched']} without a pair); {vi['no_pairs_file']} in searches without "
          f"pairs_quiet.npz or quiet stretches. Candidates with no match get no veto (every tile kept)")
    if vi["vetoed_at_shift_0"]:
        print(f"WARNING: {vi['vetoed_at_shift_0']} candidates are vetoed at their own shift 0, which step 3 did not "
              f"do: their pair match is wrong, and they are treated as unvetoed (every tile kept)")
    owner = afg_tracks(z, cls, win, WORK / "tracks_traffic.npz")
    R = Resampled(Flights(WORK / "tracks_traffic.npz"), dt=1.0)
    by_row = {}
    for f, (rw, a, b) in owner.items():
        by_row.setdefault(rw, []).append((f, a, b))
    fid_at = lambda row, te: next((f for f, a, b in by_row.get(row, []) if a - 5 <= te <= b + 5), None)
    passes = [[(fid_at(row, te), te, label, icao, c_) for _d, row, te, label, icao, c_, _ov in mine
               if fid_at(row, te) is not None] for mine in raw]
    own = [[(fid_at(row, te), te, f0) for row, te, f0 in mine if fid_at(row, te) is not None] for mine in own_raw]
    del z, cls, S, X, tree
    lnr = L["lnr"]
    G.update(WL=WL, usable=np.asarray(L["usable"], bool), own_half=own_half, lnr=lnr, n_real=L["n_real"],
             f_lo=L["f_lo"], hop=hop, t0=L["t0"], pad=L["pad"], hyps=hyps, passes=passes, own=own, R=R,
             b0=int(round(np.log(F0_BAND[0] / L["f_lo"]) / lnr)),
             n0=int(round(np.log(F0_BAND[1] / F0_BAND[0]) / lnr)) + 1)
    with get_context("fork").Pool(4) as pool:              # the workers read G as it is now
        res = pool.map(check, range(len(hyps)), chunksize=1)
    print(f"traffic check done ({time.time() - t_start:.0f} s)")

    # ---- one scale for every candidate, then one test for the whole run
    # The circle of clock shifts is cut into K tiles of 2w + 1 shifts, edge to edge, and tile k0 is the candidate's
    # own window (-w..+w). A tile keeps its maximum only if it is the highest within +-gk tiles (suppress), the
    # same rule at every tile. A p ranks tile k0 among the other tiles by the same formula at every tile (tile_p).
    K, k0, gk, cols = lay["K"], lay["k0"], lay["gk"], lay["cols"]
    nb = K - 1                                               # null tiles: every tile but the candidate's own
    if nb < 1:
        verdict = "not located: the recording is too short for the traffic check"
        print(f"VERDICT: {verdict}")
        write_json(WORK / "traffic.json", {"verdict": verdict, "answers": [], "candidates": [], "code": code_version()})
        return
    Zobs, Z1obs = np.zeros(len(hyps)), np.zeros(len(hyps))    # all passes (the verdict's) and without the best one
    Zt, Z1t = np.zeros((len(hyps), K)), np.zeros((len(hyps), K))     # raw tile maxima
    every = np.ones(K, bool)
    for i, x in enumerate(res):
        x["veto_applied"] = keep_tiles[i] is not None
        if x["T"] is None:
            continue
        for Z, obs_, til_ in ((x.pop("Zs"), Zobs, Zt), (x.pop("Z2s"), Z1obs, Z1t)):      # per shift, each with
            til_[i] = Z.astype(float)[cols].max(axis=1)                                   # its own n (check())
            obs_[i] = til_[i][k0]                            # = the best Z within +-CLOCK_TOL: the candidate's value
        # own-shift p: suppressed over all tiles, then tile k0 ranked among the tiles that survive step 3's veto
        # at their centre (B1); and, for the self-check, the exact chance of p <= 0.05 and of p at its floor under
        # a random clock: the share of kept tiles that would give it if they were the observed one
        kp = every if keep_tiles[i] is None else keep_tiles[i]
        p, top, n = tile_p(suppress(Zt[i], gk), kp)
        x.update({"p_own_shifts": float(p[k0]), "p_own_at_floor": bool(top[k0]), "tiles_kept": int(n),
                  "chance_p_own_le_0.05": float((p[kp] <= 0.05).sum() / n),
                  "chance_p_own_at_floor": float(top.sum() / n)})
    # candidates that agree (within MERGE_KM and MERGE_S) are one answer: connected groups
    group = list(range(len(hyps)))

    def root(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    xyz = np.array([geo.ecef(h["lat"], h["lon"], 0.0) for h in hyps]).reshape(-1, 3)
    t0s = np.array([h["rec_start_utc"] for h in hyps])
    for i, k in sorted(cKDTree(xyz).query_pairs(MERGE_KM * 1000)):
        if abs(t0s[i] - t0s[k]) <= MERGE_S:
            group[max(root(i), root(k))] = min(root(i), root(k))
    group = [root(i) for i in range(len(hyps))]
    groups = sorted(set(group))
    best_of = {q: max((i for i in range(len(hyps)) if group[i] == q), key=lambda i: (Zobs[i], Z1obs[i], -i))
               for q in groups}
    order = sorted(groups, key=lambda q: (-Zobs[best_of[q]], -Z1obs[best_of[q]], best_of[q]))
    # Two families, tested separately and paid for together (Bonferroni): step 4's best pairs, and the pairs further
    # down its coarse ranking. The second is often the larger (up to K_DEEP pairs per search, less those that already
    # have a step 4 candidate, one spot each), and its null (the best of all its candidates) is then higher; kept
    # apart, it cannot hide an answer that step 4 already ranked near the top.
    tier_of = np.array([0 if h.get("source", "fine") == "fine" else 1 for h in hyps])
    tiers = [t for t in (0, 1) if (tier_of == t).any()]
    alpha_t = ALPHA / len(tiers)
    stat = {}
    for t in tiers:
        # the family's tile maxima (the best of its candidates' raw tile maxima), suppressed the same way, and tile
        # k0 ranked among all K tiles. Step 3's veto is not applied here (B2 in the header is not done)
        m = np.flatnonzero(tier_of == t)
        Ms, Ms1 = suppress(Zt[m].max(axis=0), gk), suppress(Z1t[m].max(axis=0), gk)
        blk = np.delete(Ms, k0)                              # the null: the other K - 1 tiles
        ms, ms1 = float(Zobs[m].max()), float(Z1obs[m].max())
        stat[t] = {"name": TIERS[t], "candidates": int(m.size), "Z_best": ms, "blk": blk,
                   "p": float(tile_p(Ms, every)[0][k0]),
                   # the family's best tile k0 is not the highest within +-gk tiles: p = 1
                   "observed_suppressed": bool(ms > 0 and Ms[k0] <= 0),
                   "theta": float(np.quantile(blk, 1 - alpha_t)), "best": int(m[np.argmax(Zobs[m])]),
                   # the same without each candidate's best pass (Z2)
                   "Z2_best": ms1, "best_by_Z2": int(m[np.argmax(Z1obs[m])]),
                   "p_without_best_pass": float(tile_p(Ms1, every)[0][k0])}
    t_best = min(tiers, key=lambda t: (stat[t]["p"], -stat[t]["Z_best"], t))
    b = stat[t_best]["best"]                                 # the candidate the test was about, not a neighbour of
    Mblk, m_star = stat[t_best]["blk"], stat[t_best]["Z_best"]            # the other family in the same answer
    p_fw = min(1.0, len(tiers) * stat[t_best]["p"])           # family-wise over both families
    t1 = min(tiers, key=lambda t: (stat[t]["p_without_best_pass"], t))    # the same test on Z2
    m1_star, p_fw1 = stat[t1]["Z2_best"], min(1.0, len(tiers) * stat[t1]["p_without_best_pass"])
    theta = stat[t_best]["theta"]
    theta_weak = float(np.quantile(Mblk, 1 - ALPHA_WEAK / len(tiers)))

    def echo(i):                                             # the same traffic seen from a nearby spot
        d = dist_m(hyps[i]["lat"], hyps[i]["lon"], hyps[b]["lat"], hyps[b]["lon"])
        return d <= ECHO_KM * 1000 and abs(hyps[i]["rec_start_utc"] - hyps[b]["rec_start_utc"]) <= MERGE_S + d / C

    # every candidate against its OWN family's null, not only each answer's best member (which can belong to the
    # other family and hide a neighbour that beats its own, lower bar)
    over = [i for i in range(len(hyps)) if i != b and Zobs[i] > stat[int(tier_of[i])]["theta"]]
    rival_of = {}                                            # per other answer: its best member that beats its
    for i in sorted(over, key=lambda i: (-Zobs[i], -Z1obs[i], i)):       # family's null and is not an echo of b
        if group[i] != group[b] and not echo(i):
            rival_of.setdefault(group[i], i)
    rivals = [rival_of[q] for q in order if q in rival_of]
    # the answer's spread: how far from b its own answer's members and its echoes that beat their null reach
    spread = max([dist_m(hyps[i]["lat"], hyps[i]["lon"], hyps[b]["lat"], hyps[b]["lon"]) / 1000
                  for i in over if group[i] == group[b] or echo(i)], default=0.0)
    for i, x in enumerate(res):
        r = hyps[i]
        x.update(answer_group=groups.index(group[i]), lat=r["lat"], lon=r["lon"], elev=r["elev"],
                 rec_start_utc=r["rec_start_utc"], rec_start_refined_utc=r["rec_start_utc"] - x.get("shift_s", 0.0),
                 flight1=r["flight1"], flight2=r["flight2"], hex1=r["hex1"], hex2=r["hex2"],
                 search=r["search"], search_events=r["search_events"], audio_rank=r["audio_rank"],
                 source=r.get("source", "fine"), fid1=r["fid1"], fid2=r["fid2"], t1_cpa=r["t1_cpa"],
                 t2_cpa=r["t2_cpa"], scales=r["scales"], events=r.get("events"),
                 audio_score=r["total"], Z=float(Zobs[i]), Z2=float(Z1obs[i]), T=x["T"] or 0.0, T2=x["T2"] or 0.0,
                 n_overlap=int(n_overlap[i]),                # passes whose stretch overlaps an own stretch: tested
                 n_own_plane_skipped=int(n_own_plane[i]))    # on its clear part; passes of its own two planes
        if r.get("delta") is not None:
            x["delta"] = float(r["delta"])                   # step 4's clock shift for this candidate
        x.setdefault("p_own_shifts", 1.0)
        x.setdefault("p_own_at_floor", False)
        x.setdefault("tiles_kept", int(K if keep_tiles[i] is None else keep_tiles[i].sum()))
        x.setdefault("chance_p_own_le_0.05", 0.0)              # no predicted pass: Z = 0 at every shift, p = 1
        x.setdefault("chance_p_own_at_floor", 0.0)
        if r.get("pair") is not None:
            x["pair"] = int(r["pair"])                       # its row in the search's pairs_quiet.npz (step 3)
    for rank, q in enumerate(order[:12]):
        i = best_of[q]
        x, r = res[i], hyps[i]
        conf = [p for p in x["passes"] if p["confirmed"]]
        txt = "; ".join(f"{p['plane']} at {p['heard_s']:.0f} s, {p['dist_m'] / 1000:.1f} km, {p['f0']:.0f} Hz, "
                        f"p {p['p']:.1e}" for p in conf)
        print(f"  {rank + 1:2d}. #{i + 1} [{'+'.join(r['search_events'])} #{r['audio_rank']}] "
              f"{r['flight1']} + {r['flight2']}: {len(conf)} of {x['n_tests']} predicted passes found, "
              f"Z {x['Z']:.1f} (Z2 {x['Z2']:.1f})" + (f" ({txt})" if txt else ""))
    tested = sum(1 for q in groups if res[best_of[q]]["n_clusters"] > 0)
    # the null checks itself: wrong answers' own-shift p must look uniform. One candidate is counted per answer, the
    # first in the list: that choice does not look at the traffic (the best member is picked by its shift-0 value).
    # It is counted if it has a predicted pass at all (n_clusters), not by how many are live at shift 0, which
    # would look at shift 0 alone.
    first_of = {}
    for i in range(len(hyps)):
        first_of.setdefault(group[i], i)
    away = [first_of[q] for q in groups
            if q != group[b] and not echo(first_of[q]) and res[first_of[q]]["n_clusters"] > 0]
    lucky = sum(1 for i in away if res[i]["p_own_shifts"] <= 0.05)
    at_floor = sum(1 for i in away if res[i]["p_own_at_floor"])
    print(f"\n{len(hyps)} candidates form {len(groups)} distinct answers; {tested} have a predicted pass to test")
    for t in tiers:
        st = stat[t]
        print(f"{st['name']}: {st['candidates']} candidates, best Z {st['Z_best']:.1f}; null (best Z of any of them "
              f"in each of the {nb} other tiles of {lay['W']} shifts, kept if the highest within +-{gk} tiles, else "
              f"0; {int((st['blk'] > 0).sum())} kept) {100 * (1 - alpha_t):.1f} % {st['theta']:.1f}, max "
              f"{st['blk'].max():.1f}; p {st['p']:.4f}"
              + (" (its own tile is not the highest near it)" if st["observed_suppressed"] else ""))
    print(f"observed best Z {m_star:.1f} ({TIERS[t_best]}); family-wise p {p_fw:.4f} (over {len(tiers)} "
          f"families); rivals above their family's null: {len(rivals)}")
    print(f"without each candidate's best pass: best Z2 {m1_star:.1f}, family-wise p {p_fw1:.4f}")
    # Two counts, each against its exact expectation under a random clock (ties, suppression and step 3's veto
    # included): own-shift p <= 0.05, and own-shift p at its floor (tile k0 the strict top of the kept tiles; the
    # verdict acts in the far tail). Each answer's own chances (check loop above) are summed; the binomial bound
    # is taken at their mean (conservative: a sum of unequal chances spreads less than a binomial at the mean).
    # The two counts share the 1 % (Bonferroni): each is bounded at 99.5 % pooled, and at 1 - 0.005 / S in each
    # of the S searches with an answer counted.
    def allowed_at(level, n, expected):
        return int(binom.ppf(level, n, min(1.0, expected / n))) if n else 0

    LEVEL = 1.0 - 0.005
    expected = float(sum(res[i]["chance_p_own_le_0.05"] for i in away))
    floor_expected = float(sum(res[i]["chance_p_own_at_floor"] for i in away))
    rate = expected / len(away) if away else 0.0
    lucky_max = allowed_at(LEVEL, len(away), expected)
    floor_max = allowed_at(LEVEL, len(away), floor_expected)
    leak_pooled = lucky > lucky_max
    leak_floor = at_floor > floor_max
    # would the pooled alarm catch twice that rate at least half the time? (binomial: answers taken as independent)
    informative = bool(away) and bool(binom.sf(lucky_max, len(away), min(1.0, 2 * rate)) >= 0.5)
    # the same counts for each search, with their own alarms: a leak that hangs on one search's geometry can be
    # cancelled in the pooled count by a deficit in another
    by_search = sorted({hyps[i]["search"] for i in away})
    level = 1.0 - 0.005 / max(len(by_search), 1)
    per_search = []
    for si in by_search:
        sub = [i for i in away if hyps[i]["search"] == si]
        exp_s = float(sum(res[i]["chance_p_own_le_0.05"] for i in sub))
        fexp_s = float(sum(res[i]["chance_p_own_at_floor"] for i in sub))
        lucky_s = sum(1 for i in sub if res[i]["p_own_shifts"] <= 0.05)
        floor_s = sum(1 for i in sub if res[i]["p_own_at_floor"])
        allowed_s, fallowed_s = allowed_at(level, len(sub), exp_s), allowed_at(level, len(sub), fexp_s)
        per_search.append({"search": "+".join(hyps[sub[0]]["search_events"]), "n": len(sub), "lucky": lucky_s,
                           "expected": exp_s, "allowed": allowed_s, "floor_count": floor_s,
                           "floor_expected": fexp_s, "floor_allowed": fallowed_s,
                           "leak": bool(lucky_s > allowed_s or floor_s > fallowed_s)})
    leak = leak_pooled or leak_floor or any(s["leak"] for s in per_search)
    print(f"self-check: answers away from the best whose own-shift p is <= 0.05: {lucky} of {len(away)} "
          f"(their exact chances add up to {expected:.1f}, {100 * rate:.2f} % each on average; {lucky_max} allowed "
          f"at {100 * LEVEL:.1f} %){' -> the null is leaking' if leak_pooled else ''}"
          + ("" if informative else "; too few other answers for this check to catch a rate twice as high"))
    print(f"  at the floor (own tile the strict top of its kept tiles): {at_floor} of {len(away)} "
          f"({floor_expected:.1f} expected, {floor_max} allowed at {100 * LEVEL:.1f} %)"
          + (" -> the null is leaking" if leak_floor else ""))
    if per_search:
        print(f"  by search (first candidate of each answer; bounds at {100 * level:.2f} % each): "
              + "; ".join(f"{s['search']} {s['lucky']} of {s['n']} ({s['allowed']} allowed), at the floor "
                          f"{s['floor_count']} ({s['floor_allowed']} allowed)"
                          + (" -> leaking" if s["leak"] else "") for s in per_search))
    # step 3's selection: per candidate, the share v of the tiles its veto removes. The own-shift p and the
    # self-check are conditioned on it; the family test is not (B2), and for it 1 / (1 - v) bounds how much the
    # selection can raise a wrong candidate's chance of a match at shift 0, per pass step 3 tested
    for q in selection:
        v = np.array([1.0 - res[i]["tiles_kept"] / K for i in range(len(hyps))
                      if res[i]["veto_applied"] and "+".join(hyps[i]["search_events"]) == q["search"]])
        if v.size:
            q["veto_share"] = {"candidates": int(v.size), "median": float(np.median(v)),
                               "p90": float(np.quantile(v, 0.9)), "max": float(v.max())}
            q["bound_per_candidate"] = {k: float(1.0 / max(1.0 - q["veto_share"][k], 1e-9))
                                        for k in ("median", "p90", "max")}
    print("step 3's veto removes, per candidate, a share v of the tiles (median, 90 %, max by search; the own-shift "
          "p is conditioned on it, the family test is not and can be favoured by up to 1 / (1 - v) per tested pass): "
          + "; ".join(f"{q['search']} {q['veto_share']['median']:.2f}, {q['veto_share']['p90']:.2f}, "
                      f"{q['veto_share']['max']:.2f} (quiet {100 * q['quiet_share']:.0f} % of the recording)"
                      if "veto_share" in q else f"{q['search']} not applied" for q in selection))
    if not tested or m_star <= 0:
        verdict, fin = "not located: no candidate has a predicted pass in the recording", []
    elif p_fw > ALPHA_WEAK:
        verdict, fin = f"not located: no answer stands out from luck (family-wise p {p_fw:.2f})", []
    elif p_fw <= ALPHA and not rivals and not leak and nb >= MIN_BLOCKS:
        verdict = "located" if spread <= MERGE_KM else \
            f"located (region: echoes of the answer up to {spread:.1f} km away)"
        fin = [b]
    elif p_fw <= ALPHA and not rivals:
        why = "the null fails its self-check" if leak else f"only {nb} null tiles"
        verdict, fin = f"ambiguous: the best answer stands out (family-wise p {p_fw:.4f}) but {why}", [b]
    elif p_fw <= ALPHA and rivals:
        verdict, fin = f"ambiguous: {len(rivals) + 1} different answers stand out from luck", [b] + rivals
    else:
        verdict, fin = f"ambiguous: the best answer could be luck (family-wise p {p_fw:.3f})", [b]
    if fin and leak and "self-check" not in verdict:         # every verdict that reports a candidate says so
        verdict += "; the null fails its self-check"
    if fin and Z1obs[b] <= 0:
        verdict += " (the evidence is one aircraft)" if ":" in verdict else ": the evidence is one aircraft"
    print(f"VERDICT: {verdict}")
    for i in fin:
        x = res[i]
        x["answer"] = {"lat": x["lat"], "lon": x["lon"], "rec_start_utc": x["rec_start_refined_utc"]}
        fit = refit(hyps[i], x, own[i], R)
        if fit:
            x["refit"] = fit
            x["answer"] = {k: fit[k] for k in ("lat", "lon", "rec_start_utc")}
        a = x["answer"]
        print(f"  answer (#{i + 1}): {a['lat']:.5f}, {a['lon']:.5f}, recording start "
              f"{np.datetime64(int(round(a['rec_start_utc'] * 1000)), 'ms')} UTC, {x['flight1']} + {x['flight2']}")
        print(f"    step 4 (two fly-overs): {x['lat']:.5f}, {x['lon']:.5f}, start "
              f"{np.datetime64(int(round(x['rec_start_utc'] * 1000)), 'ms')}; "
              + (f"final fit over {fit['curves']} curves moved the spot {fit['moved_m']:.0f} m and the clock "
                 f"{fit['rec_start_utc'] - x['rec_start_utc']:+.2f} s" if fit else
                 f"too few found passes for a final fit; clock moved {-x['shift_s']:+.2f} s by the found passes"))
    write_json(WORK / "traffic.json",
               {"verdict": verdict, "answers": fin, "best": b, "p_family": p_fw, "Z_best": m_star,
                "p_family_without_best_pass": p_fw1, "Z2_best": m1_star, "n_answers": len(groups),
                "rests_on_one_aircraft": bool(Z1obs[b] <= 0),
                "code": code_version(), "clock_given": bool(CLOCK),
                # the best family's null: its suppressed maximum in each of the K - 1 tiles other than its own (0
                # where a tile is not the highest within +-gk tiles); "blocks" is their number (K - 1), the name
                # older readers know; "tiles", "tile_shifts" and "suppress_tiles" mark this tiled null
                "null": {"blocks": int(nb), "tiles": int(K), "tile_shifts": int(lay["W"]), "suppress_tiles": int(gk),
                         "kept": int((Mblk > 0).sum()), "median": float(np.median(Mblk)), "q_weak": theta_weak,
                         "q_alpha": theta, "max": float(Mblk.max()), "values": [round(float(v), 2) for v in Mblk]},
                "families": [{k: v for k, v in stat[t].items() if k != "blk"} for t in tiers],
                "family_of_best": TIERS[t_best],
                "self_check": {"answers_away_from_best": len(away), "with_own_shift_p_le_0.05": lucky,
                               "allowed": lucky_max, "leak": bool(leak), "leak_pooled": bool(leak_pooled),
                               "rate": rate, "expected": expected, "informative": informative, "level": LEVEL,
                               "floor": {"count": at_floor, "expected": floor_expected, "allowed": floor_max,
                                         "leak": bool(leak_floor)},
                               "per_search_level": level, "per_search": per_search},
                "step3_selection": selection, "step3_veto": veto_info,
                "settings": {"TR_R": TR_R, "HALF": HALF, "F0_BAND": F0_BAND, "LOG_STEP": LOG_STEP, "HOP": hop,
                             "GUARD_S": GUARD_S, "CLOCK_TOL": CLOCK_TOL, "SAME_DT": SAME_DT, "TRUNC": TRUNC,
                             "TR_V": TR_V, "SAT_Q": SAT_Q, "MAX_PASSES": MAX_PASSES, "N_PER_SEARCH": N_PER_SEARCH,
                             "K_DEEP": K_DEEP, "DEEP_STEP": DEEP_STEP, "MIN_BLOCKS": MIN_BLOCKS,
                             "MERGE_KM": MERGE_KM, "MERGE_S": MERGE_S, "ECHO_KM": ECHO_KM,
                             "ALPHA": ALPHA, "ALPHA_WEAK": ALPHA_WEAK, "spectrogram": L["path"].rsplit("/", 1)[-1]},
                "candidates": res}, indent=1, default=float)


if __name__ == "__main__":
    sys.exit(main())
