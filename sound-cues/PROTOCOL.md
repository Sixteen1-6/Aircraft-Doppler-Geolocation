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

The fourth condition was **not met**. With hums that were wrong on purpose, 1 of the 11 clips was "located" at a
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

| 11 clips | Without the hum | With the hum |
| --- | --- | --- |
| "Located", at the right place | 2 | 5 |
| "Located", at a wrong place | 0 | 0 |
| "Ambiguous", with the right place named | 0 | 1 |
| "Ambiguous", without it | 2 | 0 |
| "Not located" | 7 | 5 |
| Best guess right | 4 | 6 |

| Condition | Result |
| --- | --- |
| 1. no more wrong "located" | met: none in either |
| 2. as many right "located" and right best guesses, no right clip turned wrong | met: 5 for 2, and 6 for 4 |
| 3. less time in the middle | met: 77 s for 96 s. The total is longer: 20.5 min for 18.5 |
| 4. with a wrong hum, no wrong "located", and rightly "located" places still named | **not met**: 1 of 11 wrongly "located"; both places still named |

The second test: 1 of 198 wrong hums gave a wrong "located", 16 "ambiguous", 181 "not located". That is within the
7 fixed for it, so step 3 stays.

How the times were taken: each whole search was run once, and its time counts in both columns where the hum's run
needed it. The first run, without the hum, includes some of the time in which the search compiles itself, once per
installation. All runs shared one process; started one by one as a person would, one clip took 97 s without and 64 s
with the hum. For the one clip that the hum clock can't date, the wrong start was counted from a random one. The runs
were made before one change to the command: it now shows the whole search's best guess beside an "ambiguous" answer
too, as step 4 says. That changes no verdict.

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
| 4. with a wrong hum, no wrong "located", and rightly "located" places still named | **not met**, as before: 1 of 11 wrongly "located", with luck now put at 1 in 230; both places still named |

Of the 198 wrong hums, 1 gave a wrong "located", 22 "ambiguous" and 175 "not located"; before, it was 1, 16 and 181.
That is within the 7 fixed for it, so step 3 stays.

This time a short search ran first, so that the search had compiled itself before the first timed run. Both columns are
faster than before, so compare times only within one commit.

**Why there are no results clip by clip.** The recordings, the search and this page are public, and most recorders stood
at volunteers' homes. A line that says which recording's best guess is right would give a home away. So this page has
totals only.

## Added on 2026-12-24: the hum and the birds as options of ./locate, before building or measuring it

What had been measured before, and so shaped this: the hum on TS21 to TS44 (it dates 16 of 24) and in the search on the
11 build clips (2 located without it, 5 with it; a wrong hum led to a wrong "located" once in 11 and once in 198); the
birds on TS21 to TS44 (the true place in the 90 % region 24 of 24 times). The birds were never used in the search.

### The options

`./locate AUDIO DATE --hum`, `--birds`, or both; `"hum": true` and `"birds": true` in INPUT.json. Off unless asked for.
Without them nothing changes.

- **Hum:** `sound-cues/soundcues/hum.py` as it is. "Dated" gives a start and a power grid. "Not dated": the run goes on
  without it.
- **Birds:** `bird-locate` v0.1 as it is, with the eBird checklists (`--range gbif`). Verdict "region" gives the 90 %
  region. "No usable bird cue", or a sound file with fewer than 16,000 samples a second: the run goes on without them.
- **What the birds hear** (*added 15:57 UTC, before anything was measured*): every file is brought to one form first,
  whatever its rate and channels: one channel, the mean of all (`ffmpeg -ac 1`), at 48,000 samples a second. The search,
  the hum clock and bird-locate's 14 cases, seven of them with two channels, were always mixed that way. So it is not a new
  choice, and nothing in the results tells one recorder from another.
- If a cue can't be made (no network, a package missing), the run goes on without it and says so.

### How they are used

One run listens once, and asks up to two questions of the same search:

1. **The plain question:** the starts and the state or area that the person gave, or the whole day and the whole
   country.
2. **The hum's question,** if it is dated: only starts within 15 s of the hum's, in the box of its grid. These are the
   numbers of pull request 51. New: the plain question is always asked too, also if this one says "located". It costs
   less now that nothing is heard twice, and it shows when a wrong hum and the planes contradict each other.

**The birds' region** is an area in both questions, by the rule of the state field: luck counts by the region's share,
(n + 1) / (N + 1), and the whole country is searched all the same. The one difference: a region is right 9 times in 10
by its own claim, and not certain like a state. So the 1 in 50 that luck is allowed is divided in the same way: 9 parts
of 10 for places inside, 1 for places outside.

    inside:   luck * share / 0.9          outside:   luck * (1 - share) / 0.1          "located" at 0.02 or less, as always

*Added 15:31 UTC, before anything was measured, after an audit of the rule:* the shares are counted on each
side with its own places and one more, `(n + 1) / (N + 1)` inside and `(N - n + 1) / (N + 1)` outside. So neither side
ever counts as nothing, and that formula is the one that holds.

The search itself does this, in its own points: a place inside gets ln(0.9 / share) points, one outside ln(0.1 / (1 -
share)). Then the usual verdict is made on one list, with the lead and the luck measured on the same points. A place
outside that is good enough even so is "located" against the birds. One that would be "located" without the birds, but
isn't the answer with them, leaves the answer at "ambiguous" and is named. What a person says (state, area) stays
certain; the birds only count within it.

**The 0.9** is what the region claims. It is checked on recordings that nothing was adjusted on, before the search sees
any region. If fewer than 90 in 100 of those regions hold the true place, the measured number is used instead. If more
do, it stays at 0.9.

**The two questions together** (as in pull request 51):

- both name the same place, within 2 km, and starts at most 30 s apart (*the starts were added 15:31 UTC, before
  anything was measured*): the surer of the two verdicts. The same place at another time of the day is another answer;
- the plain question is "located" elsewhere: "ambiguous", both places named;
- otherwise: what the hum's question says, with the other's best guess beside it.

If the hum's start lies outside the starts that the person gave, one of the two is wrong, and the program can't tell
which. Then the plain question answers. If the hum's question is "located" elsewhere, the answer is "ambiguous" and both
places are named.

*Added 15:21 UTC, still before anything was measured:* the same holds if the hum's grid lies wholly outside the state or
area that the person gave. If no part of the birds' region lies in that state or area, the birds are left out and the
answer says so, because what the person says is certain and the birds then tell nothing about where in it.

No other number is new: 15 s, the boxes, 2 km, 0.02 and 3 points are as they were, and 9 in 10 is what the region says
of itself.

### What I expect

Little from one cue alone. On the 13 recordings set aside for version 4, the audit worked out from right hints: 3
located by the date alone, 3 with the start, 3 with a region of 12 %, 5 with both. On the 11 build clips the hum took 2
to 5. So:

| | Expected change in right "located" |
| --- | --- |
| hum | 0 to +3 in 24 recordings |
| birds | 0 to +1 in 24; *corrected 15:31 UTC, before anything was measured:* 0, or 1 fewer |
| both | +2 to +5 in 24 |

### The test before the sealed recordings

Real recordings only: the 35 that count as build recordings (Oyster Bay, TS01 to TS10, TS21 to TS44), the date alone.
For the birds the same minutes at 16 kHz or more, where they exist.

| Set | Questions |
| --- | --- |
| A | every recording: no option, hum, birds, both |
| B | a wrong hum: 18 for each recording, 1 to 6 hours off, 6 on each grid (drawn as above) |
| C | wrong birds: the regions of 10 other recordings, drawn at random; those that hold the true place are left out when counting |
| D | a right hum with the wrong birds of C, and the wrong hums of B with the right birds |
| E | both wrong at once: 10 wrong hums of B, each with one of the wrong regions of C (*added 16:16 UTC on the audit's advice*) |

*Changed 15:57 UTC, before the first answer:* C and D first asked for the regions of all 33 others. That would have
taken five hours; 10 of them, drawn at random, are enough to see 1 in 50. Of the answers, only one had been seen when
this and set E were written: a trial run of one recording with both options, to check that the program works.

Passed if all of this holds:

1. Without the options every answer is the same as before, to the last digit.
2. A: with the hum, with the birds and with both, no right "located" is lost, and at most 1 of 35 is "located" at a
   wrong place.
3. B, C, D and E: at most 1 in 50 is "located" at a wrong place, in each set. A place that is rightly "located" without the
   options is still named in every answer.
4. A run with both options stays under 25 minutes and 8 GB on 4 cores, once the day's grid logs and the bird models are
   there.

If an option fails, it isn't offered, and the numbers are reported. If one passes but adds nothing, that is reported
too, and the person decides whether to keep it. Nothing in the rule is changed because of the results; a repair would be
a new rule with new recordings.

After that: TS11 to TS20, counted by someone who holds their answers, then the one joint blind run on the 67 sealed
ones. Both options stay off by default until then.

### What came of it, 2026-12-24

**Three runs, because the likely areas had two faults.** The first run, all 2,292 questions, ended at 18:57 UTC. At
19:13 the thread that wrote the likely areas (in `flyby/`) found that they counted luck wrongly for places outside a
region, far more strictly than the rule says. Some places that are "located" without the birds had come out as "not
located" with the birds of another recording, which the rule forbids. So all answers with a region were void. The birds
alone were asked again with the corrected code from 19:46 UTC. At 20:57 the same thread found that a region was also
taken wrongly beside a certain area, such as the hum's grid. A place in the region is now at most as many times likelier
than one outside it as in the whole country, and within a grid the region is never trusted more than 9 in 10. And the
region isn't used if the whole grid lies on one side of its edge ([rules of the likely
areas](../test-suite/V4_RULES.md)). So the hum and the birds together were asked again from 21:14 UTC. In all, the birds
alone (A, C) were asked twice, and both together (A, D, E) three times. The questions, the wrong hums, the regions and
the marks stayed the same, but by then I had seen the totals of the first run. Every number below is from the last code.
In it the share of a region is s = (n + 1) / (N + 2) for places inside and 1 - s for places outside, instead of the two
shares given above.

The audit thread counted TS01 to TS10 with its own key; I never saw the places. I counted the other 25. It counted those
again and got the same numbers. It also asked 444 of the questions on another computer, from its own listening, and all
came out the same.

| A: the date alone | neither | hum | birds | both |
| --- | --- | --- | --- | --- |
| right "located" | 15 | 19 | 15 | 19 |
| wrong "located" | 0 | 0 | 0 | 0 |
| right best guess | 18 | 24 | 18 | 25 |
| right "located" lost | | 0 | 0 | 0 |

| Set | Asked | Wrong "located" | Right "located" without the options | of those no longer "located" | the right place named nowhere |
| --- | --- | --- | --- | --- | --- |
| B: a wrong hum | 630 | 2 | 270 | 270 | 0 |
| C: wrong birds (144 left out) | 206 | 4 | 87 | 24 | 0 |
| D: right hum, wrong birds (97 left out) | 113 | 0 | 39 | 0 | 0 |
| D: wrong hum, right birds | 612 | 2 | 252 | 252 | 0 |
| E: both wrong (144 left out) | 206 | 0 | 87 | 87 | 0 |

| Condition | |
| --- | --- |
| 1. without the options the same answers as before | met: all 35 are the same to the last digit as those of version 4.1 |
| 2. no right "located" lost, at most 1 of 35 wrong | met: none lost, none wrong |
| 3. at most 1 in 50 wrong in each set, a right place still named | met, but only just for wrong birds (C): 4 of 206 are wrong, and more than 4 would have failed. Right places were named every time |
| 4. under 25 minutes and 8 GB | met: 4.6 minutes and 3.1 GB for an hour of sound, with nothing else running |

**The hum does what was hoped, the birds don't.** Right "located" rose by 4 with the hum (expected: 0 to 3), by 0 with
the birds (0, or 1 fewer) and by 4 with both (2 to 5). So all of the gain is the hum's. The birds added 1 right best
guess on top of it, and nothing by themselves. By the rule above the birds pass and add nothing, so the person decides
whether to keep them. The four that the hum adds are all among TS21 to TS44, on which the hum clock was built. Of the
other 11, the date alone had already located nearly all.

**What a wrong hum costs:** the 2 wrong answers in B and in D are the same two questions. It never hid the right place,
but each of the 270 right answers turned from "located" to "ambiguous". The rule wants that, because the program can't
know whether the hum or the planes are wrong. How often it happens depends on how often the hum clock is wrong: of the
21 starts it gave on these recordings, 20 were within 5 s and one was 7 s off, all on the right grid.

**What wrong birds cost:** the 4 wrong answers are 2 chance places in 2 recordings, one of them found with three
regions. And 24 of 87 right answers turned from "located" to "ambiguous". The birds are rarely wrong: 32 of the 34
regions hold the true place, checked before the search saw any of them, and with the 14 older cases of bird-locate 46 of
48. That is more than 9 in 10, so the trust stays at 0.9.

**Ten older blind recordings, TS11 to TS20,** were asked afterwards, once, with the finished code and only the date. One
thread holds their places and counted, and I saw nothing but these totals. "Located" at the right place: 6 with neither,
7 with the hum, 6 with the birds, 7 with both. None were "located" at a wrong place, and no right one was lost. Right
best guesses: 7, 9, 8 and 9. The hum gave a start for 4 of the 10, the birds a region for 9. Ten are too few to say how
often an option helps or misleads, and they are not the sealed recordings.

### What came of the blind run, 2026-12-25

The 67 sealed recordings were asked once, with version 4.3 (commit `3f71e10`), by a session that had written none of this.
Another one counted, and an auditor checked the count. The rules had been written down by the auditor on 2026-12-24,
before anything was run. I know only the totals. "Located" at the right place: 23 with neither, 29 with the hum, 24 with the
birds, 30 with both. None was at a wrong place, and no right one was lost. Among the 40 recordings that were not made like
the clips above it was 16, 17, 16 and 17.

Four of the five rules were kept, so both stay as options. **The fifth was not:** to be switched on for everybody, the two
had to add at least 5, and at least 2 of them among those 40. They added 7, but only 1 there. The rules, the wrong hums and
the wrong birds are in [`docs/ACCURACY.md`](../docs/ACCURACY.md#the-same-67-with-the-state-the-hum-and-the-birds).

**The clock by itself** gave a start for 35 of the 67: 31 within 5 s, 32 within 10 s, 33 within 15 s, and two less than a
minute off, at least one of them by its own fault. So the command now gives a tolerance of 15 s, as the search does, and a
chance of 0.06 (2 of 35) that the start is farther off. Before, it gave 10 s and a chance of at least 1 in 1,000, which came
from logs that can't match and was far too good. How the clock finds a start, and when it gives one, has not changed.

### The hum is on from the start, 2026-12-25

The fifth rule was not kept, by the hum alone neither: 6 more, but 1 where 2 were needed. After hearing this result the
owner of the project decided that the hum is used all the same unless `--no-hum` turns it off, and the birds only with
`--birds`. This is a choice, not the outcome of a rule, and no recordings are left on which it could be tested. How the
hum and the birds are used has not changed. New is only when the hum isn't asked by itself: if the start is given to
within 15 s, which is all that it could tell, and with several files. And each of them has a time limit now, 12 minutes
for the log of the day and 20 for the birds, after which the search goes on without it. The logs are made as before,
with two changes. More stations than the known ones are looked for only if these cover less than half of the day.
Before, that was done below 95 % or three stations, which on most days meant to listen to 200 more in Texas. On 16 days,
3 of them days of practice recordings, that brought neither more of the day nor more stations that agree. The other
change is what happens when a data centre fails: until now a failed download counted as "no sound there" for good, and
so could spoil the log of a day. Now it is tried again the next time, unless the log is good without it (95 % of the
day, by three stations or more). A centre that fails 12 times in a row, or says that the day's allowance is used up,
isn't asked any more. None of the logs that the results above rest on was built again.

### The packed days, and how often the clock names a time on a wrong day, 2026-12-26

The logs of 721 days, 1 January 2025 to 22 December 2026, were built once and stored
([`hum-data/`](../hum-data/README.md)). They are made by the same rule as before, with one addition. If no two stations
agree over the whole day with r of 0.7 or more, those that agreed on other days may do so with 0.5. Every ten minutes
still have to agree with 0.75, three times in a row. This changed 28 days, all in Texas in 2025, whose log had been
empty. It was tried with 30 pairs of tracks that don't belong together: the highest r is 0.08, and no second of such a
pair is let through.

With so many days an auditor could measure what the estimate of 1 in 600 for a lead of 1.5 is worth. 107 practice
recordings were compared with days on which they were not made, 4,494 searches in all. **The clock named a time 57
times, which is 1 in 80.** 51 of the 57 lead by less than 2, the other 6 by less than 2.5. It makes no difference how
long the recording is, or how much of the day the log of Texas covers.

On their own days it named the right time for 16 of 45 practice recordings from 2025 and 2026, one of them with a lead
under 2, and a wrong one for one, with a lead of 1.6. Of the 24 development clips it dates 16, all rightly, again one
with a lead under 2. So right starts with such a lead are rare, 2 in 69 recordings, and luck names one in about 1 of 90
searches. That makes roughly 2 to 3 in 10 starts with such a lead wrong. The command now says 0.3 there, the careful
end, and 0.06 from 2 on, as before. **The mark for "dated" stays at 1.5.** The search doesn't rely on the hum alone, so
a wrong start seldom does harm, and a mark of 2 would lose right ones: 1 of 16 on the development clips, 3 of 22 in
pieces of 20 minutes, 4 of 13 in pieces of 15.
