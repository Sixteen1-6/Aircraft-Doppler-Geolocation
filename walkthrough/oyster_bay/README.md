# Oyster Bay walkthrough

A step-by-step run of the method on the reference recording: colsto's one-hour clip from
Oyster Bay, NY, made on 2026-09-08. The only input about the recording is its date. The search
covers the whole continental US.

**What is real here and what is a stand-in.** The flight data is real: the adsb.lol archive for
the day, 3.9 GB. The audio is not: YouTube cannot be reached from the cloud sessions. Instead, each
fly-over is represented by the straight-line curve that dopplertrack fitted to the real recording.
Those files are in `inputs/`, copied from
[mjshiggins/dopplertrack](https://github.com/mjshiggins/dopplertrack) `docs/results/` (MIT).
That stand-in turns out to be the weak link (see Results).

## Run it

```bash
export WALK_DATA=/path/with/10GB/free
```
```bash
python -m flyloc fetch 2026-09-08
```
(run from `flyover-locate/` with `FLYLOC_DATA=$WALK_DATA`; or download the two release assets of
`adsblol/globe_history_2026` tag `v2026.09.08-planes-readsb-prod-0` into
`$WALK_DATA/adsb/v2026.09.08-planes-readsb-prod-0/`)
```bash
python step1_extract.py && python step2_pairs.py && python step3_fit.py && python step4_checks.py
```
Needs numpy, scipy and matplotlib, and network access to the AWS terrain tiles in step 3. About
15 minutes on 4 cores, most of it in steps 1 and 3.

## The steps

| Step | What it does | Oyster Bay numbers | Time |
|---|---|---|---|
| 1 `step1_extract.py` | Keeps every aircraft position over the US from the day's world archive | 79,049 aircraft in the world, 46,314 seen over the US | 4 min |
| 2 `step2_pairs.py` | Flight-first search: pairs an event-1 plane with an event-2 plane heard 918 s later, and puts the microphone where the two perpendicular lines cross | 112,373 non-jet track pieces → 9,060 / 8,638 fast enough → 1,795 flight pairs | 37 s |
| 3 `step3_fit.py` | Exact physics: moves the microphone (kept on the real ground) and the start time until each pair's real flight paths reproduce both curves | 1,640 pairs fitted | 4.5 min |
| 4 `step4_checks.py` | Quiet check (no plane within 3 km while the recording is quiet), then the hold-out check with the third fly-over at 1,409 s | see below | 1 min |

## Results

**Step 3 cannot pick the right pair from the stand-in curves.** The true pair (N22NY, a Pilatus PC-12,
and N93CQ, a King Air 350) ranks **249th of 1,640**. Its curve mismatch is 2.9 Hz, against 0.6 Hz for
the best wrong pair. The reason: dopplertrack's straight-line fit of fly-over 2 says 141 m/s at
5.9 km, while the real King Air flew at 104 m/s and passed 3.6 km away. The stand-in curve is wrong
near its ends, and the true plane is penalised for not matching it. Scoring against the real
spectrogram does not have this problem: dopplertrack's own regional search ranks the true pair first.

Letting the fit choose the ground height was a loophole: wrong pairs fitted by putting the "ground"
up to 1.6 km in the air. Step 3 now keeps the microphone on the real terrain, ±40 m.

**Step 4.** Of the 909 candidates that fit within what the stand-in can resolve (10.8 Hz, the
disagreement between dopplertrack's two fits of fly-over 2):

| Check | Candidates passing |
|---|---|
| Quiet check | 578 |
| Hold-out check (third fly-over) | 36 |
| Both | **16** |

The true spot is among the 16: 1.1 km from the answer, with the recording start at 20:17:31 UTC
against the true 20:17:30. The other 15 are spread from California to Ontario. **Verdict:
ambiguous.** An honest pipeline would say "not located" here.

**Why 16 survive.** Each candidate has a few-percent chance of having some non-jet within 10 km at
the held-out moment by coincidence: 3.4 % at the true spot, which is near busy New York airspace.
909 candidates × ~3 % ≈ 20-30 lucky passes expected, and that is what we see. One held-out fly-over
divides the field by roughly 30. To get to one survivor you need fewer candidates going in (real-audio
scoring) or more held-out fly-overs (each divides by ~30 again).

**The held-out curve's distance is not trustworthy.** At the true spot the third fly-over is N7681Y, a
Piper Twin Comanche 8.2 km away at 71 m/s. Its sound arrives at 1,406.6 s, 2 s from the measured
1,408.8 s. The faint curve's fit said about 750 m and 41 m/s. The first version of step 4 used that
fit (within 2.5 km, 20-90 m/s), and the true spot failed the check. The rule was then changed to
timing only, after looking at the answer key. That is fine for a walkthrough but not for a test:
**fix the rules before running a blind recording.**

## What this says to build next

1. Score against the audio itself (spectrogram or traced ridge points), not a straight-line summary.
2. Make the hold-out check use timing, and require more than one held-out fly-over when many
   candidates go in. Report the expected number of chance survivors (candidates × chance rate).
3. Keep the flight-first search (step 2): it covers the whole US in under a minute.
4. Keep the microphone on real terrain.
5. Freeze settings before each blind test, and record them with the result.
