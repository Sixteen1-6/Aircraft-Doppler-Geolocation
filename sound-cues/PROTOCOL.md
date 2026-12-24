# How the cues are judged

Written on 2026-12-23, before any cue was compared with an answer. Only the first step, how clear the mains hum is in
each clip, had been looked at (it needs no answer).

**Clips:** the 24 development clips (TS21 to TS44). Never the sealed ones (TS45 to TS71), nor TS11 to TS20.

**The trap.** All 24 come from one project, recorded in a few states in one week of April. A cue could look good only
because it learned that. So:

- no cue is trained or tuned on these clips; every rule below was fixed elsewhere or is fixed here;
- every cue is compared with outside data (a power-grid log, checklists of birds, weather radar, maps), never with the
  other clips;
- a cue is measured against a baseline that already knows what is common in the country that day;
- a place cue must also pass the swap test: does a clip's map suit its own place better than the other clips' places?

| Cue | Rule | Fixed where | Counted as right | Baseline |
| --- | --- | --- | --- | --- |
| Mains hum | hum in at least 80 % of seconds on one harmonic; best correlation at least 0.5, and 0.2 ahead of every other start and of the other grids; the whole UTC day is searched on three grids | `step0_enf.py`, branch `research/seismic-enf-step0-mains-hum-dating` | start within 5 s, right grid | the same clips against another day's log: how often does the rule "date" them? |
| Birds | bird-locate v0.1, both range sources, constants unchanged; run on the full-rate original and on the 4 kHz clip | branch `dev/bird-audio-geolocation` | bits: log2 of the probability at the true place over the baseline's | where birders are (its no-audio map), and the swap test |
| Rain, thunder | what a general sound tagger hears, against radar and lightning maps at that place and minute | here, below | bits | places that had rain at a random time that day |
| Trains, bells, sirens, ships | what the tagger hears, against the share of candidate places near such a thing | here, below | bits | the same share at random places near people |

**Rules for the tagged sounds.** A sound counts as heard when the tagger gives its class at least 0.5 in one 10-second
window, or at least 0.3 in three windows. Nothing is concluded from a sound that is *not* heard, except rain.

**How a cue may be used.** As a likelihood ratio with a floor: a wrong bird or a wrong tag may cost the true place only
so much (each cue names its floor). The one cue that can stand alone is the hum clock, because it shows by itself
whether it worked.

**What these clips can't show.** One recorder model, one season, daylight only, few regions. A result here is a reason
to run the sealed clips once, not a success rate.

## Added on 2026-12-23, after the Texas log, before the log of any other grid was used

A second hum matcher (`soundcues/humclock.py`) adds up faint hum over 12 harmonics. It was written while looking at the
clips on the Texas grid, so those clips only show that it can work. Its rule, fixed now:

- **dated** when the best start is at least 1.5 standard deviations ahead of the best start more than 60 seconds away,
  on this grid and on every other grid; otherwise **not dated**.

Why 1.5: among some 80,000 starts, the best of pure noise sits about 4.3 deviations up, and there the chance that it
leads the next one by x falls as exp(-4.3 x). That is 1 in 600 for x = 1.5. Checked on 12 clips against the log of a
grid they are not on: the leads were 0.10 to 0.56.

## Added on 2026-12-23, after all results

The limit for a right date stays 5 s, as in the table above. The write-up first counted within 10 s, which was looser
than this page allows; an audit caught it, and it was corrected. By this page's limit 15 of the 16 dated clips are
right, and one is 7 s off on the right grid. The command reports a tolerance of 10 s. It was chosen after seeing these
results, so only clips that nobody has worked with, such as the sealed ones, can test it.
