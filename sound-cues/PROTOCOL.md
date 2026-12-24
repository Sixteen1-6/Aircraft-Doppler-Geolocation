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

## Added on 2026-12-24: the hum clock in the search, before measuring it there

The new search (`flyby/`) can be told which starts and which area to try. `soundcues/locate.py` tells it what the hum
says. The hum is right far more often than not, but not always, so its word must make the search faster and surer without
ever hiding the true place.

**How hard the cut is.**

1. The hum clock answers "not dated": the search runs as if there were no hum.
2. It answers "dated": the search tries only starts within **15 s** of the hum's, and only the box around the area that
   grid serves. 15 s, not the 10 s the command reports: it is twice the largest error seen, and the tolerance that the
   search's own rules (`test-suite/V4_RULES.md`) already use for a start that is known.
3. That search says "located": this is the answer. A wrong hum would have to meet a lucky place here, at most 1 in 100
   times 1 in 50.
4. It says anything else: the **whole search** runs too, all day and all of the country. Then
   - both name the same place (within 2 km): the surer of the two verdicts;
   - the whole search says "located" somewhere else: the planes and the hum contradict each other. The answer is
     "ambiguous" and names both places, never "located";
   - otherwise: what the search with the hum says, with the other's best guess beside it.

**What is measured**, on the 11 build clips of the new search (TS21 TS23 TS25 TS27 TS29 TS32 TS34 TS36 TS39 TS41 TS44),
given the sound and the date only, with commit 2ff73d7 of the search on one 4-core computer, one run at a time:

- without and with the hum: right "located", wrong "located", right best guess (within 2 km), and the time of each run.
  The time to rebuild a day's grid logs, needed once per date, is told separately.
- with a **wrong hum**: each clip once more with a start that is wrong by 1 to 6 hours and a grid drawn at random (seed:
  the clip's name).

**It is worth keeping only if**, compared with the search without the hum,

1. "located" for a wrong place comes no more often;
2. "located" for the right place, and a right best guess, come at least as often, and no clip that was right becomes
   wrong;
3. the runs take less time in the middle (median);
4. with a wrong hum, no wrong place is called "located", and every place that was rightly "located" without the hum is
   still named.

**What this can't show.** The search was built on these 11 clips, and the hum clock was tried on them too. So this shows
whether the two work together as meant, not how often they are right on other recordings.

### Added after seeing those results, 2026-12-24

The fourth condition was **not met**. With hums that were wrong on purpose, 1 of the 11 clips (TS32) was "located" at a
wrong place: two fly-overs happened to fit planes on the wrong grid at the wrong hour, with luck put at 1 in 92. The rule
above allows for this (step 3: luck of up to 1 in 50 when the hum is wrong), the fourth condition did not. They
contradicted each other from the start, and one draw per clip can't tell bad luck from a rule that is too loose.

So one more measurement, with nothing in the rule changed: **18 wrong hums for each of the 11 clips**, 6 on each grid,
drawn the same way (1 to 6 hours off, seed: the clip's name and the number), 198 in all. Counted: how many call a wrong
place "located".

- At most 1 in 50 is what the search promises. If the count fits that (7 or fewer of 198; 8 or more would come up by
  chance less than once in 20 times), step 3 stays as it is, and the page says that a wrong hum can lead to a wrong
  "located" and how often.
- If there are more, step 3 is too loose: the hum may then guide the search only together with a whole search, and must
  not be used alone.

This second test was thought of after the first one failed. Whoever reads the result should know that.

### What came of it, 2026-12-24

Distances are from the best guess to the true place.

| Clip | Without the hum | | With the hum | |
| --- | --- | --- | --- | --- |
| TS21 | not located, 0.2 km | 138 s | located, 0.2 km | 62 s |
| TS23 | located, 0.1 km | 125 s | located, 0.1 km | 77 s |
| TS25 | not located, 1,645 km | 129 s | ambiguous, 0.6 km | 209 s |
| TS27 | not located, 1,161 km | 96 s | located, 0.2 km | 59 s |
| TS29 | not located, 693 km | 100 s | not located, 580 km | 162 s |
| TS32 | not located, 0.2 km | 95 s | located, 0.2 km | 71 s |
| TS34 | located, 0.2 km | 89 s | located, 0.2 km | 54 s |
| TS36 | not located, 511 km | 52 s | not located (hum not dated), 511 km | 64 s |
| TS39 | ambiguous, 425 km | 95 s | not located, 356 km | 159 s |
| TS41 | not located, 234 km | 120 s | not located, 313 km | 188 s |
| TS44 | ambiguous, 1,237 km | 69 s | not located, 729 km | 127 s |

| Condition | Result |
| --- | --- |
| 1. no more wrong "located" | met: none in either |
| 2. as many right "located" and right best guesses, no right clip turned wrong | met: 5 for 2, and 6 for 4 |
| 3. less time in the middle | met: 77 s for 96 s. The total is longer: 20.5 min for 18.5 |
| 4. with a wrong hum, no wrong "located", and rightly "located" places still named | **not met**: 1 of 11 wrongly "located"; both places still named |

The second test: 1 of 198 wrong hums gave a wrong "located", 16 "ambiguous", 181 "not located". That is within the
7 fixed for it, so step 3 stays.

How the times were taken: each whole search was run once, and its time counts in both columns where the hum's run needed
it. The first run, TS21 without the hum, includes some of the time in which the search compiles itself, once per
installation. All runs shared one process; started one by one as a person would, TS27 took 97 s without and 64 s with
the hum. For TS36, which the hum clock can't date, the wrong start was counted from a random one. The runs were made
before one change to the command: it now shows the whole search's best guess beside an "ambiguous" answer too, as step 4
says. That changes no verdict.

### To be repeated on the finished search, written on 2026-12-24 before any run of it

All of the above was measured with commit 2ff73d7 of the search. Two audits have changed it since: "located" now needs two
different planes, luck is measured with five times as many random planes, and a question about a few minutes or a part of
the country is judged by the hours and the country around it too. The hum asks just that kind of question, so **these
numbers don't describe the search that this command will be merged with.**

All three measurements are repeated once, when the search's commit has been named and its one run on the set-aside clips
is over: the 11 clips without and with the hum, the 11 wrong hums, and the 198 wrong hums. Same clips, same seeds, same
kind of computer, one timed run at a time. The new numbers go beside the old ones. The rule for the hum (15 s, the grid's
area, the whole search as fallback) and the four conditions stay as they are, whatever comes out. A rule changed after
seeing these results would need new clips to test it.

### What came of the repeat, 2026-12-24

With commit bb07702, the finished search, after its run on the set-aside clips. Nothing about the hum was changed.
Distances are from the best guess to the true place.

| Clip | Without the hum | | With the hum | |
| --- | --- | --- | --- | --- |
| TS21 | not located, 0.2 km | 110 s | located, 0.2 km | 64 s |
| TS23 | located, 0.1 km | 100 s | located, 0.1 km | 71 s |
| TS25 | not located, 1,645 km | 130 s | ambiguous, 0.6 km | 217 s |
| TS27 | not located, 1,161 km | 81 s | located, 0.2 km | 55 s |
| TS29 | not located, 693 km | 85 s | not located, 580 km | 150 s |
| TS32 | not located, 0.2 km | 78 s | located, 0.2 km | 61 s |
| TS34 | located, 0.1 km | 64 s | located, 0.1 km | 45 s |
| TS36 | not located, 0.2 km | 43 s | not located, 0.2 km | 52 s |
| TS39 | ambiguous, 425 km | 80 s | not located, 927 km | 142 s |
| TS41 | not located, 234 km | 90 s | not located, 313 km | 159 s |
| TS44 | ambiguous, 1,237 km | 57 s | not located, 426 km | 106 s |

| 11 clips | 2ff73d7 without | 2ff73d7 with | bb07702 without | bb07702 with |
| --- | --- | --- | --- | --- |
| right "located" | 2 | 5 | 2 | 5 |
| wrong "located" | 0 | 0 | 0 | 0 |
| right best guess | 4 | 6 | 5 | 7 |
| median time | 96 s | 77 s | 81 s | 71 s |
| time for all | 18.5 min | 20.5 min | 15.3 min | 18.7 min |

| Condition | bb07702 |
| --- | --- |
| 1. no more wrong "located" | met: none in either |
| 2. as many right "located" and right best guesses, no right clip turned wrong | met: 5 for 2, and 7 for 5 |
| 3. less time in the middle | met: 71 s for 81 s. The total is longer again: 18.7 min for 15.3 |
| 4. with a wrong hum, no wrong "located", and rightly "located" places still named | **not met**, as before: TS32 is wrongly "located" at the same place, with luck now put at 1 in 230; both places still named |

Of the 198 wrong hums, 1 gave a wrong "located", 22 "ambiguous" and 175 "not located"; before, it was 1, 16 and 181.
That is within the 7 fixed for it, so step 3 stays.

This time a short search ran first, so that the search had compiled itself before the first timed run. Both columns are
faster than before, so compare times only within one commit.
