# How often is it right?

**In short.** When version 4 was finished, it was run once on 67 sealed recordings that it had never heard, with nothing
but the sound and its date. It named a place for 23 of them, and all 23 are right, within 750 m. For the other 44 it said
that it wasn't sure. Of the 67, 20 are ordinary hours, drawn without looking at the flights. It located 3 of these: that is
the nearest there is to a number for an ordinary recording, and it is a rough one.

That was from the planes alone. The hum of the power grid, which `./locate` now uses unless it is turned off, raised it to 29
of the same 67, still none at a wrong place, but of the 20 ordinary hours it was again 3
([the whole result](#the-same-67-with-the-state-the-hum-and-the-birds)).

What decides is how many small planes pass near by. With four or more fly-overs that a plane explains the date alone is
usually enough: it located 21 of 27 such recordings in the blind test. With two or fewer it never was: 0 of 35 in the blind
test, 0 of 10 that were set aside, 0 of 8 that it was built on.

It was also run once on 13 recordings that had been set aside while it was built. It said "located" for 3 of them, always
at the right place, whatever was known about the start. With the start known to 15 seconds, the first place it offered was
right for 8 of the 13 (one of the 8 lies exactly on the limit of 2 km); version 3.3 had 1. On the ten recordings on which
version 3.3 was tested blind, version 4 located 6 from the date alone, none wrong; version 3.3 had 1 right and 1 wrong. On
the 22 recordings it was built on it said "located" to 39 of 66 questions, all at the right place, which is no test.

## How it was tested

A program that is tuned on a few recordings learns those recordings. It then does well on them and badly on the next one.
To find out whether that has happened here, the rules were written down before version 4 was measured:

- **Real recordings only.** Every clip is 25 minutes to 3 hours of outdoor sound with a known place and start time. No
  number on this page comes from a simulated recording.
- **Groups that are never added together.** 22 clips were for building: looked at, taken apart, used to measure how sound
  behaves. 13 others were set aside for one check of the finished program. 67 more were sealed: 27 made like the build
  clips, and 40 from other recorders, places and years. Only those are a blind test, because the author of version 4 had
  the answers to the other two groups and had seen lists with a few facts about the 13 clips.
- **Separate sessions.** Version 4 was written by Claude, an AI. The two auditors, the run on the sealed clips and the count
  were separate sessions of it. The one that ran the sealed clips had no answers, and the one that counted got them after
  the records were closed. They are the same model, though, so they can share the same blind spots.
- **Three questions for each clip:** the date alone; the start known to half an hour; the start known to 15 seconds. The
  start handed over is wrong by a random amount within that, as a real one would be. The sealed clips got only the first
  and hardest one.
- **Right means within 2 km** of the microphone.
- **A bar to pass**, and for the blind test a list of what would count as bad (below). Version 4 replaces version 3.3 only
  if, on the 13 clips that were set aside,
  1. it says "located" for a wrong place no more often than version 3.3 does, and at most once in all three questions
     together;
  2. it says "located" for the right place at least as often on each question, and more often in total;
  3. it names the right place first, whatever the verdict, at least as often on each question, and more often in total;
  4. every run stays under 25 minutes and 8 GB on a 4-core computer.

[`test-suite/V4_RULES.md`](../test-suite/V4_RULES.md) has the rules word for word, which clip is in which group, and what
happened since that a reader should know.

**The results are those of version 4.0,** commit `bb07702`. Version 4.1 is the same search, made faster. Asked the 198
questions about the build recordings again, it gave the same verdict and the same first place every time. 108 answers were
the same to the last digit. In the others places far down the list had moved, and with them the number for luck, by at most
7 in 100 of itself. Both versions differ about as much from one kind of processor to another. An independent check asked
both 49 more questions, about TS11 to TS20 and the 13 set aside: again the same verdict and the same first place every
time. Version 4.2 [can be told the state](#if-the-state-is-known). As long as it isn't, all 198 answers are those of 4.1
to the last digit. The 67 sealed recordings were run once more, with version 4.3, to test
[the state, the hum and the birds](#the-same-67-with-the-state-the-hum-and-the-birds). From the date alone it gave the same
answer as version 4.0 for all 67. **Version 4.8 is the first with other answers,** because it also asks [whether it sounds
like that aircraft](#does-it-sound-like-that-aircraft). Nobody has asked it about the 67. An earlier version of that check
was asked and later thrown away: from the date alone one more of the 67 was right than before, with the hum as many as
before, and none was wrong.

**What this can't tell.** None of these clips is known to come from a phone or from winter, and hardly any comes from the
West. Phones in crowds [were tried later](#phones-among-many-people), and only two of those 43 recordings could be
located. All clips but Oyster Bay and the 40 sealed ones from elsewhere come from volunteers of one project, [Eclipse
Soundscapes](https://eclipsesoundscapes.org/), who recorded with one model of recorder, by day, in one week of April 2024,
mostly in quiet places. And every group is small: one recording more or less can change its picture.

**Most ordinary recordings are harder.** A clip with planes was only kept when its planes can be heard. By the flight data
of those days, only 5 to 20 of 100 ordinary stretches of 40 minutes by day have as many small planes near by as the richer
clips here. With two or three planes the date alone is rarely enough. The blind test says the same: of 20 ordinary hours it
located 3. So most recordings can't be located from their date alone, and the answer to expect is "not located".

## The blind test: 67 sealed recordings

A session of its own had collected them and locked the answers away. When version 4 was finished, another one, without the
passphrase, ran it once on all 67, with nothing but the sound and the date. No run ended with an error, and none was
repeated. Then the records were closed, and a third session counted. The author of version 4 knows only the totals on this
page.

| Sealed recordings | Number | Located, right | Located, wrong | Ambiguous or not located | First guess right among those |
| --- | --- | --- | --- | --- | --- |
| **made like the build recordings** (TS45 to TS71) | **27** | **7** | **0** | **20** | 6 |
| two or more fly-overs that can be used | 22 | 7 | 0 | 15 | 6 |
| fewer | 5 | 0 | 0 | 5 | 0 |
| **from other recorders, places and years** | **40** | **16** | **0** | **24** | 1 |
| ordinary hours, drawn without looking at the flights | 20 | 3 | 0 | 17 | 0 |
| quiet places | 7 | 7 | 0 | 0 | |
| by a street | 7 | 1 | 0 | 6 | 1 |
| a city park, the coast, the mountains (2 of each) | 6 | 5 | 0 | 1 | 0 |

The farthest of the 23 places is 744 m from the microphone. Of the other 44 answers 5 are "ambiguous" and 39 "not located".

What would count as bad was written down before the first sealed recording was run:

| What would count as bad | What it would mean | Found |
| --- | --- | --- |
| 5 or more of the 67 "located" at a wrong place | "at most 1 in 50 by luck" can't be true | **0** |
| 0 or 1 of the 22 richer ones made like the build recordings located (about 5 were expected) | it does better on the recordings it was built on than on new ones | **7** |
| fewer than half located of those where a plane explains four or more fly-overs at the true place | the points it gives don't hold for new recordings | **21 of 27** |

None of the three came. What the last one counts says best when the program works. So here it is for all three groups, from
the date alone. All that were located are right:

| Fly-overs that a plane explains at the true place | Sealed | Located | Set aside | Located | Built on | Located |
| --- | --- | --- | --- | --- | --- | --- |
| 4 or more | 27 | **21** | 3 | **3** | 12 | **11** |
| 3 | 5 | **2** | 0 | | 2 | **1** |
| 2 or fewer | 35 | **0** | 10 | **0** | 8 | **0** |

How to read this:

- **There is no sign that it learned its own recordings by heart.** Of those made and picked the same way it located 7 of 22
  new ones, and 2 of the 9 it was built on. Both numbers are small.
  [Two other ways to look at it](#did-it-learn-its-own-recordings-by-heart) say the same.
- **For "how often will it work" take the 3 of 20 ordinary hours, not the 23 of 67.** Most of the others were picked because
  enough planes passed. And the 3 of 20 rest on very little: some of these recorders ran at the same time, so the 20 are 18
  separate stretches of time, and the 3 come from two of them, both on the same day.
- **None wrong fits what the program promises, but doesn't prove it.** If it were wrong in exactly 1 of 50, none wrong in 67
  would still happen 1 time in 4. What the test rules out is more than about 1 in 16.
- **Few ordinary hours have enough planes.** Of the 20, 4 have four or more such fly-overs, and it located 3 of these.
- **By a street it located 1 of 7, in quiet places all 7.** That need not be the noise: the seven by a street come from one
  area and one year, the quiet ones from other places and another year.
- **Eight of the 40 are three hours long,** and 6 of the 23 come from them. The other 17 are an hour long or less.
- **Two of the 22 hold the same sound,** 37 minutes of it, because one recorder had been taken for two. Neither was located.
  Without the copy it is 7 of 21.
- **Two of the 40 run past midnight UTC,** where version 4.0 can't match planes. Neither was located. Version 4.4
  [can](#past-midnight-utc), but it was not run on them.
- **Version 3.3 was not run on these 67,** so they say nothing about how much better version 4 is. The 13 below do.

### The same 67, with the state, the hum and the birds

Since versions 4.2 and 4.3 the search can be told [the state](#if-the-state-is-known), and it can use
[the hum of the power grid and the birds](../sound-cues/#the-hum-and-the-birds-in-locate) in a recording. On 2026-12-25
version 4.3 (commit `3f71e10`) was asked about the 67 sealed recordings again. The rules were
[written down the day before](../test-suite/V4_RULES.md#the-second-run-on-the-sealed-recordings). A session that had written
none of the program ran it, another one counted, and an auditor checked the count. The authors know only the totals on this
page. Nobody told the run a state: it asked about all 48 states and DC, and only the session that counted knew which was
right. Whether a recording holds a hum or birds, and what they say, the program had to find out by itself.

"Located", all at the right place:

| Recordings | Number | The date alone | Hum | Birds | **Hum and birds** | Right state | All three |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **all** | **67** | **23** | **29** | **24** | **30** | **26** | **32** |
| ordinary hours, drawn without looking at the flights | 20 | 3 | 3 | 3 | 3 | 3 | 3 |
| quiet places | 7 | 7 | 7 | 7 | 7 | 7 | 7 |
| by a street | 7 | 1 | 2 | 1 | 2 | 2 | 3 |
| a city park, the coast, the mountains (2 of each) | 6 | 5 | 5 | 5 | 5 | 5 | 5 |
| **these four together: from other recorders, places and years** | **40** | **16** | **17** | **16** | **17** | **17** | **18** |
| **made like the build recordings** (TS45 to TS71) | **27** | **7** | **12** | **8** | **13** | **9** | **14** |

No recording that the date alone located was lost, and none was "located" at a wrong place. What was asked for before the
run, and what came:

| Rule | Needed | Found |
| --- | --- | --- |
| 1. It is the same program | from the date alone, the answers of the first run | 67 of 67 |
| 2. A right clue does no harm | at most 1 of the 67 "located" at a wrong place, with each clue | 0 with each |
| 3. Nothing is hidden | every place that the date alone rightly names is still named | 23 of 23, with each |
| 4. A wrong clue does no harm | at most 1 in 50 "located" at a wrong place, for each clue | kept, see below |
| 5. The hum and the birds are worth switching on for everybody | at least 5 more located, and at least 2 of them among the 40 from other recorders, places and years | **not kept:** 7 more, but only 1 of them among the 40 |

By themselves neither would have passed rule 5 either: the hum added 6, 1 of them among the 40, and the birds 1, none among
the 40. So by the rule both would be off unless a person asks for them.

**The hum is on all the same.** The owner of this project decided that on the day of the test, knowing this result:
`./locate` uses the hum unless `--no-hum` turns it off, and the birds only with `--birds`. What speaks for it is that
the hum cost no right answer and led to no wrong place in 67 recordings. What speaks against it is that outside of
recordings like those it was developed on it gained 1 of 40. It also costs something. For a date that isn't
[packed](../hum-data/README.md) it takes a download of about 1.2 GB and up to 10 minutes. And for every date, a hum that
is read wrongly turns a right "located" into "ambiguous". No new test stands behind this choice. If a start is given to
within 15 s the hum isn't asked, because it can't tell more, and with several files it can't be.

How to read this:

- **Expect little gain on a recording of another kind.** 6 of the 7 that the hum and the birds added were made like the
  recordings on which both had been developed: the same project, the same kind of recorder, the same week. Of the 40 others
  they added 1, and of the 20 ordinary hours none. These numbers can't tell why. The hum gave a start for 17 of the 27 and
  for 18 of the 40.
- **It is nearly all the hum.** It gave a start for 35 of the 67, on the right power grid each time. The birds gave a region
  for 48, and all 48 hold the place. But a region seldom makes the difference.
- **The hum helps where planes are few.** From the date alone none of the 35 recordings with two or fewer explained
  fly-overs was located. With the hum it was 4 of them.
- **The hum's start isn't always right.** Of the 35 starts 31 were within 5 s of the true one, 32 within 10 s and 33 within
  15 s, which is what the search allows for. The other two were less than a minute off, and in at least one of them the
  hum was wrong, not the recorder's clock. It cost no answer here.
- **Two of the 67 hold the same sound,** and the hum added both. Without the copy the row "all" reads 23, 28, 24, 29, 26 and
  31 of 66.
- **None wrong says the same as in the first run,** for each clue: more than about 1 wrong in 16 is ruled out, and nothing
  below that.
- **What was expected beforehand:** 3 to 8 more with the hum and the birds, 0 to 4 with the hum, none or 1 to 2 fewer with
  the birds, 0 to 3 with the right state, 7 to 15 with all three. The hum (6) and the birds (1) did better than that.

**Wrong clues, on purpose.** The other 48 states of each recording were asked about as well, 6 made-up starts of the hum, and
the birds of 6 other recordings:

| Clue | Asked | "Located" at a wrong place | Right "located" without it | of those no longer "located" | the right place named nowhere |
| --- | --- | --- | --- | --- | --- |
| a wrong state | 3,204 | 6 | 1,099 | 1,096 | 0 |
| a wrong state, with the hum and the birds | 3,204 | 6 | 1,099 | 1,095 | 0 |
| a wrong hum | 402 | 0 | 138 | 138 | 0 |
| wrong birds | 154 | 0 | 45 | 4 | 0 |

12 of the wrong states are left out, because the area searched for them holds the place too. So are 248 of 402 regions of
other birds. A wrong clue hardly ever leads to a wrong place, about 1 time in 500 for the state. But it costs: with a wrong
state nearly every sure answer becomes "not located" or "ambiguous", with a wrong hum every one becomes "ambiguous". The
right place is still named.

These 67 are now used up for the state, the hum and the birds. Nothing is changed because of this result and then tried on
them again: a better version needs new recordings.

## The check: 13 recordings that were set aside

Run once, after version 4 was finished. Both versions got the same 39 questions and were graded by a program that an
auditor had read beforehand. The auditor then counted again with a program of its own, with the same numbers, and
repeated all 39 runs of version 4 on another machine, with the same answers.

| Version | Known besides the date | Located, right | Located, wrong | Ambiguous (right place first) | Not located (best guess right) | Right place first, all verdicts |
| --- | --- | --- | --- | --- | --- | --- |
| version 4 | nothing | 3 | 0 | 2 (0) | 8 (0) | 3 |
|  | the start, to half an hour | 3 | 0 | 0 | 10 (1) | 4 |
|  | the start, to 15 seconds | 3 | 0 | 5 (4) | 5 (1) | 8 |
| version 3.3 | nothing | 0 | 0 | 3 (0) | 10 (0) | 0 |
|  | the start, to half an hour | 0 | 0 | 6 (0) | 7 (0) | 0 |
|  | the start, to 15 seconds | 1 | 0 | 4 (0) | 8 (0) | 1 |

**Version 4 clears the bar on all four points, so it replaces version 3.3:** no wrong "located" from either; 9 right
"located" answers against 1; the right place first 15 times against 1; and on no question fewer. The slowest run took 2.3
minutes, and none needed more than 1.02 GB.

How to read this:

- **It found 3 of the 13 recordings,** the same three whatever was known about the start, 29 to 239 m from the microphone.
  From the date alone that is no worse than on the newer recordings it was built on (2 of 11). With the start known to 15
  seconds it is worse (3 of 13 against 5 of 11), though so few recordings can't tell that from chance.
- **What it clearly does better than version 3.3 is the first place it offers.** With the start known to 15 seconds that
  is right for 8 recordings against 1, and the one is among the 8. By chance that happens 1 time in 64. For "located"
  alone, 3 recordings against none or 1, thirteen are too few to prove anything.
- **One of the 8 lies exactly on the limit:** 1,999 m from the microphone if the Earth is a ball, 2,000.1 m if it is
  flattened as it really is. So it is 7 or 8. The bar is cleared either way.
- **No wrong "located" fits what the program promises, but doesn't prove it.** After 13 recordings, up to 1 wrong in 5
  can't be ruled out. The 67 sealed ones [narrow that down](#the-blind-test-67-sealed-recordings).

## Did it learn its own recordings by heart?

Then it would do worse on others that are just as hard. Three ways to look at that:

- **Recordings made and picked the same way.** From the date alone it located 7 of 22 sealed ones, and 2 of the 9 it was
  built on.
- **Recordings with as many fly-overs that a plane explains,** also from the date alone
  ([the table is above](#the-blind-test-67-sealed-recordings)). With four or more it located 21 of 27 sealed ones and all 3
  that were set aside, against 11 of 12 of its own. 21 of 27 is a little less. That was to be expected, because the numbers
  in the program were measured on its own recordings, and it can be chance (p = 0.4).
- **How many planes it recognises.** The count above comes from the program itself, and a program that knew its recordings by
  heart would explain more of the fly-overs on them. So here is a count that doesn't depend on it: how many small planes
  passed within 6 km, by the flight data.

| Recordings | Small planes that passed within 6 km | Fly-overs the program explains at the true place |
| --- | --- | --- |
| the 11 newer build recordings | 33 | 22 |
| the 13 set aside | 41 | 30 |
| the 27 sealed ones made the same way (TS45 to TS71) | 122 | 79 |

These are sums, not matched plane by plane. The program also explains planes that aren't in the middle column, so the
shares are no hit rates. But they are alike, 67, 73 and 65 in 100: it recognises the planes on new recordings as well as on
its own.

All three rows come from the same project and the same week of April. What there is to say about other recorders and places
is in the blind test: of 40 such recordings it located 16, none wrong.

## The ten recordings of version 3.3's blind test

Version 3.3 was tested blind on ten recordings (TS11 to TS20) with nothing but their date: it found the right place for
1 of the 10. It said "located" twice, and one of the two was wrong.

**Version 4 on the same ten.** After version 4 was finished, an auditor who doesn't have the answers asked it once about
these recordings, also with nothing but their date. Then someone who has them counted. The author of version 4 has never
had them.

| From the date alone | Located, right | Located, wrong | Right place first, all verdicts |
| --- | --- | --- | --- |
| version 4, TS11 to TS20 | 6 of 10 | 0 | 7 |
| version 3.3, the same ten | 1 | 1 | |
| to compare: version 4 on TS01 to TS10, which it was built on | 9 of 10 | 0 | 9 |

All twenty come from the same day and the same kind of recorder, so this compares like with like, too. It does better on
its own: 9 against 6. The planes explain that, as far as ten recordings can show. TS01 to TS10 all have four or more
fly-overs that a plane explains at the true place. Of these ten, 3 have, and it located all 3; of the others it located all
3 with exactly three, and none of the 4 with two or fewer. Ten are few: by chance alone, 6 of 10 can stand for anything
from 26 to 88 in 100.

It was not a blind test, because the design of version 4 started from how version 3.3 had done on these ten, and it is no
part of the rule above.

## The recordings it was built on

These numbers show that it works as meant. They are no test, because the program was measured and corrected on these very
recordings.

| Recordings | Known besides the date | Located, right | Located, wrong | Ambiguous (right place first) | Not located (best guess right) | Right place first, all verdicts |
| --- | --- | --- | --- | --- | --- | --- |
| 11 older ones | nothing | 10 | 0 | 0 | 1 (0) | 10 |
|  | the start, to half an hour | 10 | 0 | 0 | 1 (1) | 11 |
|  | the start, to 15 seconds | 10 | 0 | 1 (1) | 0 | 11 |
| 11 newer ones | nothing | 2 | 0 | 2 (0) | 7 (3) | 5 |
|  | the start, to half an hour | 2 | 0 | 2 (2) | 7 (2) | 6 |
|  | the start, to 15 seconds | 5 | 0 | 2 (2) | 4 (0) | 7 |

That makes 39 right "located" answers to 66 questions. A difference of one or two says nothing: with two other draws of
random planes it was 39 and 37, none of them wrong.

When it said "located", the place was 40 to 330 m from the microphone, half of the time less than 115 m.

**What decides is how many planes pass near by.** The same results, sorted by how many of the planes that passed the
microphone can be matched with a line in the recording:

| Planes that fit at the true place | Recordings | Located from the date alone | Start known to half an hour | Start known to 15 seconds |
| --- | --- | --- | --- | --- |
| 5 or more | 7 | 7 | 7 | 7 |
| 4 | 5 | 4 | 4 | 4 |
| 3 | 2 | 1 | 1 | 2 |
| 2 | 6 | 0 | 0 | 2 |
| 1 or none | 2 | 0 | 0 | 0 |

The points show why. A plane that fits is worth about 10 of them. The best wrong place usually gets to 17 points when the
start is known to 15 seconds, to 22 when it is known to half an hour, and to 24 from the date alone, because luck has more
tries. Two planes can stand out from the first of these, hardly from the others; four stand out from all of them.

The older recordings (Oyster Bay and TS01 to TS10) all have four planes or more, because they were picked for that. Of
the 11 newer ones only one has. That is reason enough for the older ones to do so much better. Whether the program also
suits them better, because it was built on them first, can't be read off this table; the next section looks at that.

## Would other recordings have given other numbers?

Some numbers in the program were measured on the build recordings (last section). Two checks show how much hangs on them.
They are measurements: no number was changed because of them.

**Measured on some, tried on others.** All of these numbers were measured again on a part of the recordings, by a fixed
recipe and nothing by hand, and the search was run again on the others, which come from other microphones.

| Measured on | Tried on | Questions | Located, right: before | after | Located, wrong: before | after | Located although no answer was right |
| --- | --- | --- | --- | --- | --- | --- | --- |
| the 11 older recordings | the 11 newer ones | 33 | 9 | 8 | 0 | 1 | 0 of 66 |
| the 11 newer ones | the 11 older ones | 33 | 30 | 24 | 0 | 0 | 1 of 55 |
| 12, every second microphone | the other 10 | 30 | 19 | 18 | 0 | 0 | 0 of 50 |
| the other 10 | those 12 | 36 | 20 | 21 | 0 | 0 | 0 of 60 |

"Before" is the program as it is, with numbers from all 22 recordings; "after" uses the first group only.

Recordings that had no part in the numbers do as well: the two mixed halves together gave 39 right answers of 66 before
and 39 after, from the date alone 12 of 22 both times, and none was wrong. Only the newer recordings are too few to
measure from. They hold 19 planes that can be matched with a line, the older ones 49, and with numbers from those 19 the
older recordings lose 6 of their 30 right answers. Even then they do far better than the newer ones. So the older
recordings are easier because of their planes, not because the numbers were measured on them.

Both wrong answers have one cause. The recipe also picks anew how luck is estimated, and what it picks leans on the 10 to 15
best wrong places, where the program takes 50 and lets theory have a say. From so few places, a gap of a few points already
looks very rare. With the program's own rule for luck, all four trials are free of wrong answers, and they give 7, 23, 18
and 19 right ones. But that rule was picked with all 22 recordings in view, so the table is the fairer measure.

This tests the numbers, not the design. What is measured and how it is put together was decided with all 22 recordings in
view; only recordings that nobody looked at can test that.

**Moved up and down.** 21 numbers that were measured or set by hand were made smaller and larger, one at a time, most of
them to 0.7 and 1.4 times their value. After each change the best 400 places of every question were worked out and judged
again, on the code as it was before the last changes (with 20,000 random planes). As it was, 38 of 66 answers were right
and "located", none was wrong.

| What was moved | Answers with another verdict | Located, right | Located, wrong |
| --- | --- | --- | --- |
| how well a plane has to fit, and gaps in its data: 5 numbers | 35 of 660 | 35 to 39 | 0 |
| which of the planes that pass are heard: 4 numbers | 16 of 528 | 37 to 39 | 0 |
| which lines are planes near by, and engine notes: 3 numbers | 14 of 396 | 37 to 39 | 0 |
| which lines are found, and how many are compared: 5 numbers | 30 of 660 | 35 to 39 | 1 |
| how luck is judged, and the bars for "located": 4 numbers | 13 of 528 | 36 to 39 | 0 |
| the random planes: 3 other draws | 7 of 198 | 36 to 38 | 1 |
| engine notes left out | 4 of 66 | 38 | 0 |
| all measured tables fitted again by a fixed recipe | 1 of 66 | 39 | 0 |
| all measured tables replaced by round guesses, at once | 16 of 66 | 31 | 0 |

So no single number carries the result. 4 answers in 100 got another verdict, nearly always the one next to it. Two wrong
places came out as "located": one with other random planes, which is a reason why a run now uses five times as many, and
one when lines were followed further into the noise. In that code this question stood just short of the bar: luck of 1 in
39 where 1 in 50 is asked for. In the finished program it is 1 in 26, and the lead is 2.3 points where 3 are asked for. Of
5,852 answers to questions without a right one, 10 came out as "located", 9 of them to one question: luck of 1 in 27 in
that code, 1 in 15 in the finished program.

What hurts most is to replace all four measured tables by round guesses at once. Even then 31 right answers are left, and
none is wrong.

Some numbers decide which lines and spots get into the search at all, and the best 400 places can't show what that does. So
the whole country was searched again with four of them made smaller and larger, for the 11 newer recordings: how far a line
is followed into the noise, how clearly a harmonic must stand out, how far away a plane is still looked for, and how many
spots are worked out exactly (the last two aren't among the 21). 9 of 177 answers got another verdict, and one right
"located" became "ambiguous". The only wrong place was the one described above, and of 220 answers to questions without a
right one none was "located".

Not moved were the settings of the search that finds a falling line in the first place, the limits for how slow and how
much out of tune a line may be, and the numbers for narrow questions.

## Does it stay quiet when every answer is wrong?

The surest way to test the word "located" is to ask questions that have no right answer: give the program a start time
that is wrong by more than an hour, or the flights of another day. Every place it then finds is wrong.

| Question without a right answer | Runs | Located | Ambiguous | Not located |
| --- | --- | --- | --- | --- |
| a start wrong by more than an hour, said to be right to 15 seconds | 88 | 0 | 13 | 75 |
| the same, said to be right to half an hour | 22 | 0 | 2 | 20 |
| the flights of another day, start not known | 22 | 0 | 1 | 21 |

These runs also show whether the number for luck means what it says. If it did exactly, the luck stated would be this
small in so many of the 132 runs:

| Luck stated at most | Expected | Seen |
| --- | --- | --- |
| 0.02 (the bar for "located") | 2.6 | 0 |
| 0.05 | 6.4 | 0 |
| 0.1 | 12.6 | 4 |
| 0.2 (the bar for "ambiguous") | 23.9 | 16 |
| 1 | 83.4 | 70 |

So the number errs on the careful side: luck does as well less often than stated. That comes from the 110 runs with a start
given. From the date alone it does so about as often as stated, as the next check shows too.

One number for luck is good to a factor of about 1.3, because it rests on random planes: with other planes, "1 in 100" may
come out as 1 in 80 or 1 in 130. Between two draws the same question differed by up to a factor of 3.

**On days that were never used.** All these questions are about the recordings, and some about the very days, that the rule
for luck was picked on. So an auditor asked 32 recordings about two days each that had no part in anything, with nothing
but the date. 20 of the 64 questions are about TS11 to TS20, on which version 4 wasn't built at all:

| Luck stated at most | All 64: expected | Seen | The 20 about TS11 to TS20: expected | Seen |
| --- | --- | --- | --- | --- |
| 0.02 (the bar for "located") | 1.3 | 1 | 0.4 | 0 |
| 0.05 | 3.1 | 3 | 1.0 | 1 |
| 0.1 | 6.1 | 4 | 1.9 | 2 |
| 0.2 (the bar for "ambiguous") | 11.6 | 6 | 3.6 | 4 |
| 1 | 40.5 | 39 | 12.6 | 13 |

So the number for luck does what it says where nothing was adjusted, as far as so few questions can tell. The one that
came out as "located" is wrong, as 1 in 50 of them may be.

**One in 50 of what?** Of the recordings without a right answer, not of the answers. Suppose 17 of 100 recordings can be
located, and luck "locates" 1 in 50 of the others. That makes 1 or 2 wrong places beside 17 right ones: about 1 in 10 of
the answers that say "located" are then wrong.

## If the state is known

Since version 4.2 the state can be given (`--state NY`), or a smaller area as before. Then only
[the state's share of the luck](../flyby/README.md#if-the-state-is-known) counts. Until then a place in the state was
judged as if the whole country had been searched for it, and two auditors had found that too careful.

The rule for this change was written down before anything was measured. The right state must not lose an answer and must
bring at least 5 more. And because people can be mistaken, the same recordings were asked about each of the 48 other
states as well, and with a wrong start or a wrong day: there at most 1 in 50 may come out as "located".

| | Asked | "Located" without a state | With it |
| --- | --- | --- | --- |
| **The 22 recordings it was built on** | | | |
| the right state, nothing else known | 22 | 12, all right | 12, all right |
| the right state, start known to half an hour | 22 | 12, all right | 17, all right |
| the right state, start known to 15 seconds | 22 | 15, all right | 18, all right |
| a wrong state | 3,168 | | 8 wrong, 3 right |
| the right state, but a wrong start or day | 132 | none | 1 wrong |
| a wrong state and a wrong start or day | 6,336 | | 40 wrong |
| **The 13 that were set aside for version 4.0** | | | |
| the right state, nothing else known | 13 | 3, all right | 3, all right |
| the right state, start known to half an hour | 13 | 3, all right | 3 right, 1 wrong |
| the right state, start known to 15 seconds | 13 | 3, all right | 5, all right |
| a wrong state | 1,872 | | 10 wrong, 3 right |

The program was built on the 22, and the 13 are no blind test any more, because the program was changed after their run.
They were asked once, when everything else was finished. So all this doesn't say how often the program is right. It is a
check that the change works, and it shows where a state helps: when the start is known roughly or well. With the date
alone it brought the right place to the top five times more, 3 in the 22 and 2 in the 13, but never made it sure enough.

**A state can also make a wrong place look sure enough.** In the 22 it added 8 right answers and no wrong one. In the 13 it
added only 2 right ones, both with the start known to 15 seconds, and 1 wrong one, which was "not located" without the
state. That must be expected now and then: "located" means that luck does as well in up to 1 of 50 recordings.

**A wrong state** is found out if the right place stands out in the whole country. That was so for 1,872 of the 3,168. In
1,869 of them the answer was "not located" or "ambiguous", and the program named the right place outside. In the other 3 it
said "located" for the right place itself, which lies within 5 km of the state that was given. If the right place doesn't
stand out, the program can't know that the state is wrong. It then answered "not located" as a rule, and "located" for a
wrong place in 8 of 1,296, about 1 in 160. For the 13 it was the same: the right place named in 429 of 432, and a wrong
one "located" in 10 of 1,440, about 1 in 140.

**In a blind test,** with the date alone, the right state raised the number located from 23 to 26 of 67, none at a wrong
place ([the result](#the-same-67-with-the-state-the-hum-and-the-birds)).

### If an area is only likely

Since version 4.3 a program can hand over [a region with a trust](../flyby/README.md#if-an-area-is-only-likely), such as
the one the birds in the recording point to. `./locate --birds` does that, and [what it
brings](../sound-cues/#what-they-change) was measured with real birds. Before that, the region itself was tested by a
rule of its own, again written down before measuring, on all 35 recordings that the program was built on or has been
changed after. The regions were circles drawn at random, with a trust of 9 in 10 unless the table says something else.
Each recording was asked with the date alone, with the start known to half an hour, and with the start known to 15
seconds.

| Region | Questions | "Located" at the right place | At a wrong one |
| --- | --- | --- | --- |
| none | 105 | 48 | 0 |
| a circle with a radius of 200 km that holds the true place | 105 | 62 | 1 |
| one of 500 km that holds it | 105 | 55 | 1 |
| one of 1,000 km that holds it | 105 | 53 | 0 |
| any of these sizes, missing the place by 1 to 40 km | 315 (144 of them "located" without it) | 115 | 1 |
| any of these sizes, somewhere else | 315 (144 of them "located" without it) | 114 | 0 |
| any, with a wrong start or day, trusted 5 in 10, 9 in 10 or 99 in 100 | 3,780 | | 48 |

- **A region that holds the place helps if the start is roughly known**: 123 right answers instead of 99. With the date
  alone there is hardly a gain, 47 instead of 45. Every right answer that is "located" without the region stays.
- **A region that is wrong costs about one right answer in five.** These become "ambiguous". The place is still named, and
  none became "not located".
- **Wrong places stay rare.** With a wrong start or day the program may be "located" at most 1 time in 50. It was 1 time
  in 79, and at most 1 in 60 for each trust and size. The 48 come from 11 of 210 different questions, because the 18
  regions of a question share its chance hits. Without a region it was 1 of the 210.

**If the state is known as well**, the region only says where in the state the place probably is. It isn't used if it says
nothing about that: if it holds the whole state, or nothing of it, or more of the state's wrong places than its trust. The
same recordings were asked again with the right state and other circles, by a rule of its own:

| Region, beside the right state | Questions | "Located" at the right place | At a wrong one |
| --- | --- | --- | --- |
| none | 105 | 58 | 1 |
| a circle with a radius of 200 km that holds the true place | 105 | 63 | 0 |
| one of 500 km that holds it | 105 | 60 | 1 |
| one of 1,000 km that holds it | 105 | 58 | 1 |
| any of these sizes, missing the place by 1 to 40 km | 315 (174 of them right without it) | 152 | 2 |
| any of these sizes, somewhere else | 315 (174 of them right without it) | 171 | 3 |
| any, with a wrong start or day, trusted 5 in 10, 9 in 10 or 99 in 100 | 3,780 | | 39 |

- **It helps only a little, because the state already says most of it**: 7 more right answers in 315 questions if the region
  holds the place, 5 of them with the smallest circles. In 180 of the 315 the region wasn't used, because it held the whole
  state or more than 9 in 10 of its wrong places. Every right answer that the state alone gives stays.
- **It costs little too.** A region somewhere else seldom cuts the state, so it cost 3 right answers of 174. One that just
  misses the place cost 23. All of these became "ambiguous", with the place still named.
- **The wrong place in the first six rows is always the same one**, which the state alone already gives if the start is known
  to half an hour. With a wrong state none of 630 questions was "located". The 39 in the last row come from 3 of 210 different
  questions; with the state alone it was 2 of the 210.

## Past midnight UTC

The flight archive holds every UTC day by itself, and a UTC day ends at 7 or 8 pm in New York and at 4 or 5 pm in Los
Angeles. Up to version 4.3 only the flights of the day on which a recording began were used. Every plane heard after
midnight UTC then counted as one that fits nowhere. Since version 4.4 the first flights of the next day are used too, if the
recording may run past midnight and its start is known to six hours or better. A flight that is under way at midnight is in
both days, half of it in each, and is [put together again](../flyby/midnight.py).

None of the build recordings runs past midnight. So for the test midnight was moved into the middle of each of them: the
real day was cut in two there, and both parts were prepared like two days of the archive. The answers must be those that
the same flights give without a cut. This rule was written down before anything was measured.

| The 22 recordings it was built on, 44 questions | "Located" at the right place | At a wrong one |
| --- | --- | --- |
| the day without a cut | 26 | 0 |
| cut in two and joined, as version 4.4 does it | 27 | 0 |
| the first part alone, as versions 4.0 to 4.3 did it | 7 | 0 |

All 26 places found without a cut were found again, less than 100 m from there. The 27th question is at the edge: without a
cut the luck of its place is 0.022, just above the limit of 0.02, and 0.016 with other random planes. The rule counts such a
question as "at the edge", not as passed, so 43 of 44 passed. This is a check that the change works, not a success rate.

Beside it a real midnight, that between 6 and 7 April 2024. 674 flights were under way then, and 647 of them are whole
again. The other 27 stay in two parts; all but one have a hole of 26 to 75 seconds in the data just then. In the two
minutes before and after midnight, 99 of 100 positions are within 8 m of those made from both days at once.

## How long should a recording be?

Two or three hours, if you can. Nothing longer was tried. What decides is how many small planes pass near by, and more of
them pass in a longer recording. 20 practice recordings of three hours show how much that matters. They begin at random
hours by day, at places the program was built on, and nobody looked for planes in them first. Version 4.4 was asked about
each of them four times: about its first 40 minutes, its first hour, its first two hours and all of it.

| The 20 recordings, cut to | Planes near by, in all 20 | "Located" with the date alone | Start known to half an hour | Start known to 15 seconds | At a wrong place |
| --- | --- | --- | --- | --- | --- |
| 40 minutes | 32 | 3 | 3 | 5 | 0 |
| 1 hour | 46 | 7 | 7 | 8 | 0 |
| 2 hours | 90 | 11 | 11 | 13 | 0 |
| 3 hours | 131 | 12 | 12 | 13 | 0 |

These are 20 recordings begun at random by day, at places the program was built on, 12 located with the date alone, none
wrong. At a new place expect less: of the 20 ordinary hours in the blind test it located 3. What the table shows is how
much a longer recording helps. A place that was found from a part of a recording was also found from every longer part. All
12 places found from three hours had three or more planes near by, the other 8 had two at most. In 4 of the 20 lies a
shorter clip that the program was built on. Without these 4, the date alone gives 2, 4, 8 and 9 of 16.

More sound gives luck more chances too. So 120 questions without a right answer were asked as well, on three hours of
sound each: with a start that is wrong by an hour and a half or more, or about the flights of another day. The rule
allowed at most 1 in 50 to be "located". 1 was, 109 were "not located" and 10 "ambiguous". After 120 questions the true
share may still lie anywhere from 0.04 to 3.9 % (90 % range).

**Is the program itself made for 40 minutes?** One number in it is. `from_near` in `match.py` says how likely the
clearest fly-over is a plane near by, the second clearest and so on, and it was counted on recordings of 25 to 60 minutes.
So the program expects about four planes near by in every recording, however long it is. Real pieces of 10 minutes have a
third of what it expects, and the three-hour recordings 1.6 times as many. The rules for a repair were written down before
anything was measured, and an auditor counted the results too:

- A curve that grows with the length, and one that also compares up to 64 fly-overs instead of the 16 clearest, on the
  three-hour recordings: the same 12 of 20 places with the date alone, and 12 instead of 13 with the start known to 15
  seconds.
- The growing curve on pieces of 20 minutes and four more lengths, 146 questions: 24 right answers instead of 23, and 2
  wrong ones instead of 1. The bar was 3 more.

So nothing was changed. Where enough planes pass, the right place stands out by far more than this number could take away,
and where they don't, no number helps.

## Several files from one device

Several recordings of one place are hardly better than the best one of them, as long as each has a start of its own that
nobody knows ([tried and left out](#tried-and-left-out)). But the time between files from one phone or recorder is
known, even if its clock is wrong. Then only one start has to be found, and the files are one long recording with holes.
Since version 4.5 `./locate` takes them like that. A plane that passes while nothing was recorded doesn't count as one
that should have been heard. Nothing else in the search was changed, and a single file gets the same answer as from
version 4.4, to the last digit.

For the test three files of 40 minutes were cut from each of the 20 recordings of three hours, as a recorder would write
them: minutes 0 to 40, 70 to 110 and 140 to 180. Then the program was asked with the date alone:

| From each of the 20 recordings | "Located" at the right place | At a wrong one |
| --- | --- | --- |
| one file at a time: at least one of the three is enough | 7 of 20 | 0 |
| the three files together | 10 of 20 | 0 |

The [rule](../test-suite/V4_RULES.md) was written down first. It asked for 3 more than with one file alone, and it was
exactly 3 more, with none lost. Nine of the ten are beyond doubt: luck does as well in less than one recording in a
million. One is closer to the limits, with one in 230. These are the same places as above, so this shows what tying
files together adds, not how often it helps at a new place.

**Small things can turn an answer.** When the same files were cut 5 seconds later, 11 of the 20 places were located
instead of 10, none wrong, but not the same ones: 2 came in and 1 went out, the one that was closer to the limits. One
file at a time was enough at 7 places again. So a place that isn't located may be located from almost the same sound.
Single files are steadier. None of these 60 turned between the two cuts, and when 35 practice recordings of 40 minutes
lost their first 5 seconds, 1 answer turned, from located to not located.

Before that, the test had been run with pieces that were cut within the program, after the sound had been resampled.
Only their first and last second differ from those of real files. With them it was 11 places from three files and 7 from
one alone. That was enough to turn 1 of the 20 answers, so all were asked again with real files, and those are the ones
that count.

With the pieces of that first run more was tried:

| From each of the 20 recordings | "Located" at the right place | At a wrong one |
| --- | --- | --- |
| three files of 40 minutes, the times between them off by 2 to 5 seconds | 10 | 0 |
| twelve files of 10 minutes, one every quarter of an hour | 9 | 1 |
| to compare: the first two hours in one piece | 11 | 0 |

**Many short files are weaker.** Twelve files of 10 minutes hold as much sound as three of 40, but they locate fewer
places, and once a wrong one, where five planes fit by chance. A plane takes one to three minutes to pass, and in short
files more of them are cut.

**If the time between the files is wrong,** it helps less, but it named no wrong place. One file was moved by an hour or
by twelve, all of them were put at random distances, or one was replaced by a file from another place and day. In these
40 questions the right place was located 16 times. With the flights of another day none of 20 questions was located.
None wrong of 60 still allows for a true rate of up to 4.9 % (with 95 % certainty).

**Many recorders begin a new file every few minutes** and lose a moment in between. Files that follow each other within
10 seconds are joined before anything is listened to, because a plane that passes just then may be lost in both. 35
practice recordings were cut every 10 minutes, with 2 seconds lost at each cut. Joined, 17 of them are located, and
uncut 18, none at a wrong place. Of the fly-overs heard in the uncut recordings 91 % are found again in the joined ones,
but 78 % if each piece is listened to by itself.

## Does it sound like that aircraft?

A place and a start say which aircraft drew each line, and how much motion there was in its sound. Take the motion out,
and what is left are the notes of the aircraft itself: its propeller or rotor turns so many times a second, every blade
beats once per turn, every cylinder fires. Since version 4.8 the program compares them with the notes that such an
aircraft makes. It knows them for 136 types. These make up 89 % of all time in the air on eight days drawn by chance from
2025 and 2026, jets and balloons left out, or 95 % of the time of those whose type is known. What a match gains by it is
the logarithm of how much better the notes suit this aircraft than they suit the planes of that day on average, at the
pitches where luck puts them. So here, too, every run measures luck itself. For all other types the kind of engine
decides, as before.

The rules for the test, six marks to be kept, were written down before anything was measured, and an auditor counted the
answers as well. Both versions got the same questions:

| Questions | Version 4.7 | Version 4.8 |
| --- | --- | --- |
| 75 questions about 55 practice recordings, with the date alone: located at the right place | 30 | 30 |
| the same, with the start known to half an hour and to 15 seconds: 150 questions | 66 | 70 |
| 330 questions without a right answer, with a start that is wrong by an hour or more, or another day's flights: "located" | 3 | 2 |
| 350 questions with a wrong day and time, about phone recordings in which helicopters pass: "located" | 0 | 0 |
| 33 recordings from phones and broadcasts, 66 questions: located at the right place | 0 | 2 |
| 30 new recordings in which helicopters pass, 60 questions: located at the right place | 21 | 26 |

20 of the 55 practice recordings are three hours long. They were asked about twice, with their first 40 minutes and with
all of it. Where there was a right answer, no version named a wrong place.

**It helps where helicopters pass.** Few aircraft sound like one, so its notes say a lot. The 30 new recordings were
collected for this test, from 26 places, and each was picked because helicopters can be heard in it. The author of the
change never saw them, only the totals. 5 answers were gained, from 4 recordings, and none was lost. Luck alone does that
with 4 recordings in 1 of 16 cases. The stronger sign is the lead of the right place over the next one: it grew by 6.0
points on average (standard error 1.2), at 17 of 20 recordings. They had been asked once before, with the table as it was
then, and 26 were right that time too.

**Elsewhere it hardly changes anything.** Most small planes have piston engines, and a Cessna 172 and a Piper Cherokee, a
third of the traffic, both have two blades, four cylinders and 2,700 turns a minute at most. On the 225 practice
questions it was 4 more, and single places also get lost: 6 were gained and 2 lost.

**Which type an aircraft is counts once,** however often it passes. A first version took every pass as new proof. On the
practice recordings it did no harm. But in one of those 350 questions a helicopter on tours that came by five times made
a wrong place "certain". That version was thrown away, and the second one passed the same questions.

**The table of the aircraft** was looked up type by type in type certificates, pilots' handbooks and, where these name no
speed that is flown, in what pilots write. The helpers who looked didn't see the program's numbers. Only the last 11
doubtful types and three rows were looked up by the author and the auditor, who knew them. A number was changed because
of its source, never because of an answer. Two practice fly-overs did point to [one mistake in
it](../test-suite/V4_RULES.md#the-rule-for-version-48-it-must-also-sound-like-that-aircraft), which the flight archive
and the maker then settled. All this was done after the second version had passed, so all the questions were asked again
with the checked table. The numbers above are those. At 7 of the 225 practice questions and the 60 on the new recordings
it decided whether the right place is named: 4 more, 3 fewer. On the practice questions the notes help a little less than
before: the lead of the right place grew by 1.2 points, where it had been 1.6.

## Phones among many people

Nearly everything above comes from recorders in quiet places. So the program was also asked about 43 recordings that other
people had made, 75 hours in all, each of them 39 minutes to three hours long. 36 were filmed with phones in crowds that
talk, shout and drum. They come from 24 places. The
[rule](../test-suite/V4_RULES.md#phones-among-many-people-asked-with-version-45) was written down before the program had
listened to any of them, and an auditor asked 10 of the 43 on another computer and counted the others again. Version 4.5
was asked first. Version 4.8, which also compares [what an aircraft sounds like](#does-it-sound-like-that-aircraft), was
asked the same questions later.

| The 43 recordings, asked with | Questions | Located at the right place: 4.5 | 4.8 | At a wrong one: 4.5 | 4.8 |
| --- | --- | --- | --- | --- | --- |
| the date alone | 43 | 0 | 1 | 0 | 0 |
| the start, to half an hour | 43 | 0 | 1 | 0 | 0 |
| the start as well as it is known, to 40 seconds for most | 43 | 0 | 2 | 1 | 0 |
| a start that is wrong by hours, or another day's flights | 258 | there is none | there is none | 1 | 1 |

**Only two of them can be located, because too little is heard.** One is found with the date alone. Five passes of
helicopters are heard in it, and their notes make the difference. The other is found only when its start is known to 15
seconds, and version 4.5 had just missed it. Nobody had written that start down: it was worked out from the planes in the
recording, at the place where it was made, as for three others of the 43. And where version 4.5 named a wrong place
although the start was right, the answer is now "ambiguous".

From what recorders in quiet places hear, 99 of the planes that passed should have been heard. 25 were, a quarter of them,
and 23 of 103 helicopters. Of 19 more aircraft whose kind isn't known none was. (This was counted with version 4.5, and so
was all that follows in this section.) In 14 of the 43 not even two fly-overs were found, and with fewer than two nothing
can be located. The planes that weren't heard count against the right place, too. But that is the smaller part: if they
had cost nothing, the right place would have led clearly in 4 of the 33 recordings that this was worked out for, and in 2
of these it does already.

**So record away from people and music, and don't lean on a "located" from a crowd.** With a wrong start or another day's
flights both versions said it once in 258 questions, at the same wrong place. That is as rare as it should be. But right
answers are rare here too, so it is worth less than from a quiet place.

**14 long recordings from other microphones,** 7 of them iPhones, were asked in the same way. One was located, at the right
place however it was asked, and none at a wrong one in 119 questions, 84 of them without a right answer. Few small planes
passed near them: over twelve of these recordings together the program expected 9, and 9 were heard.

**Phones in quiet places have hardly been tried.** None of the 7 recordings from iPhones was located, but only one of them
had two usable planes near by. In 40 short recordings from another phone, each picked because a certain plane passes in
it, 34 of 38 planes were found at the right moment. About 20 would have been by luck, so that says little.

## What it takes for granted

- **Every microphone hears equally far.** Which planes are heard was measured with recorders in quiet places. On 55
  practice recordings from such places it says that 213 planes were to be heard, and 239 were, about 20 of these by luck.
  Among many people a phone hears [a quarter of them](#phones-among-many-people), and the planes it couldn't hear count
  against the right place. Allowing for every range at once [didn't help](#tried-and-left-out).
- **What falls in pitch is mostly planes.** Many equal sounds, such as the cars that pass on one road, are untested.
- **The date is right, and so is the start if one is given.** Nothing warns of a wrong clock. A wrong state shows only if
  the right place stands out in the whole country.
- **Two passes of one plane are two pieces of evidence.** They aren't quite: a plane that comes round again after a few
  minutes flies much the same path. The one wrong "located" on the unused days got most of its points that way. Only
  [what it sounds like](#does-it-sound-like-that-aircraft) counts once.
- **Several files are untrimmed, from one device in one place, and say truly when they began.** A time in a file's name
  is taken for its beginning. If one name has none, what the devices wrote inside the files counts instead, for all of
  them, because names hold local time and phones write UTC inside. There Android's time is taken for the end, because
  its software writes it when the recording is saved, and all others for the beginning. Trimmed files and old phones may
  say something else. No original phone files were at hand to try this on. The program lists when each file began, and
  `--began` overrules it. With wrong times the right place is found less often, but no wrong one was named in the test
  ([see above](#several-files-from-one-device)).
- **The recording has no gaps.** If a webm or MP4 recording was interrupted, everything after the gap is taken to be
  earlier than it was.
- **With the date alone, all planes fly on one UTC day.** Those after midnight UTC are left out, because the next day is
  another download. If the start is known to six hours or better, they are used
  [as soon as the recording may run past midnight](#past-midnight-utc).

## Mistakes found on the way

Each of these made the program look better than it was, or work worse than it could. They were found on the build clips,
by asking wrong questions, by looking at the report page, by a review of the finished code, and by two auditors who tried
to prove the program wrong. Each now has a test in `flyby/tests`:

- **Planes that jump.** The flight data holds errors: positions 20 km off, speeds of 1000 m/s. They make curves that no
  plane makes, and such a curve can fit anything. One of them led to a wrong "located" when a recording was asked with
  the flights of another day. What no plane can do is now left out, and so are positions without a speed.
- **Luck looked rarer than it is.** It was judged by the 50 best wrong places, whatever they explained. When the start is
  known to 15 seconds, many of those explain a single line, and a single line can only ever be worth so much. They piled
  up just below that limit and hid how far luck gets. Now only places that explain at least two lines count, and one
  plane alone is never enough for "located".
- **Luck hung on the draw.** 20,000 random planes said how often luck fits a line. With another 20,000 the number for luck
  of the same question changed by a factor of 1.5, in one case by 15, and one draw in four called a wrong place "located".
  Now it is 100,000 planes.
- **One plane could be two witnesses.** A plane that passes twice explains two lines. "Located" now needs two different
  planes. The price is paid beside a training airfield, where one plane goes round and round: such a recording can't be
  "located" any more unless another plane passes as well.
- **A narrow question had nothing to compare with.** Asked about a few minutes or a small area, the program found hardly
  any wrong places. Then its number for luck rested on theory alone, and called a wrong place "1 in 1,400". Now the hours
  around are looked at as well, until there is enough to compare with, and for a small area the whole country. An auditor
  counted before and after, always with an area given (up to version 4.1; since then an area counts only
  [its share](#if-the-state-is-known) of the country's luck):

  | Question | Asked | "Located" before | Now |
  | --- | --- | --- | --- |
  | no right answer to find, start said to be known to 15 seconds, 5 or 30 minutes | 800 | 16 wrong | 0 |
  | no right answer to find, start not known | 132 | 4 wrong | 0 |
  | right place in the area, start known to 5 or 30 minutes | 168 | 98 right | 109 right |
  | right place in the area, start known to 15 seconds | 126 | 98 right | 90 right |
  | right place in the area, start not known | 189 | 93 right | 99 right |

  The loss in the fourth row is the price: with an exact start, some right answers had looked surer than they were.
- **The approach of a plane counted too much.** What a plane does while it comes closer is heard in quick motion, so its
  4-second samples arrive every 2 or 3 seconds. Each still counted as 4 seconds, and a fast plane could seem to explain a
  line by its approach alone. The report for Oyster Bay showed a curve that plainly didn't fit and had nearly full marks.
- **Rare fits looked rarer than they are.** Few random planes fit a line well, and how few was guessed from the many that
  fit badly. Now it is counted for as long as there are some ten planes to count.
- **Jets passed for propeller planes** when the archive didn't know their type. What flies faster than 430 knots for a
  minute is now taken for a jet. At first that rule also threw out the fastest turboprops when the wind was behind them,
  and with them one of the two planes that can be heard on one clip. Planes known to be turboprops now stay.
- **Long recordings lost points for their own planes.** Only the 16 clearest fly-overs are compared with the flights, but
  every plane beyond them counted as one that should have been heard.
- **The right place could miss its best fit.** The way from a rough spot to the exact place sometimes ended a little
  beside the best one, and a point or two were lost by chance. The best thousand places are now worked out once more from
  eight sides.
- **Two lists of different depth.** The first version of the [likely areas](#if-an-area-is-only-likely) added up the wrong
  places inside and outside the area from two lists, and one of them went deeper than the other. For a place outside, luck
  then counted more than a thousand times at worst instead of ten, and some right places came out as "not located". The
  rule for that change caught it before it was merged. Now one share from one list serves for both sides.
- **A trust that didn't fit the question.** With a state given besides, the second version of the likely areas still took
  the trust as the chance that the place is in the area. So an area that holds nearly the whole state spoke a little
  against every place in it, and that cost a right answer. The rule caught this too. The first correction, by Bayes' rule
  alone, went too far the other way: for a place outside, luck could count hundreds of times instead of ten. An auditor
  saw that before anything was measured. Now a likely area is never taken to be surer than its trust.

## Tried and left out

These ideas sounded good and didn't help enough. For each of them the bar was set before anything was measured, and it was
measured on practice recordings with known places.

- **Listening along a plane's curve.** A plane that passed a place but fits no line may still be there, too faint to be
  found by itself. Adding up the sound along its exact curve does find some of these. On the build clips that gave 2 more
  right answers to 66 questions. The bar was 3.
- **A margin for each place, "give or take 100 m".** The equations that find the place also give a margin. It was three
  times too small, and it didn't tell the exact places from the others. The right places on the build recordings are 28 to
  329 m off, half of them within 141 m, whatever the margin said.
- **How loud it gets when jets pass.** Jets have no steady note, so the program leaves them out. But the flights say
  when each of them should have been loudest. In 20 recordings of three hours the loudness was compared with what the
  jets should have made of it at the right place and start, and at 30,000 random ones. In 7 of the 20 the right place
  was among the best one in a thousand (the bar was 3), so jets do say something. But 6 of these 7 were located by their
  small planes anyway. Of the 8 that weren't, jets could bring 1 at most, and the flight files would have to hold every
  jet. So it ended there, and no question was asked with jets in the search.
- **Expecting more planes in a longer recording.** There are more, but telling the program so brought hardly any more right
  answers: see [How long should a recording be?](#how-long-should-a-recording-be)
- **Harmonics as the sign of a plane.** A piston engine near by is mostly heard with five to eight harmonics, most other
  lines have one or two. That tells planes near by from the rest much better than how clear a line is. So the program was
  told, for piston engines and turboprops apart, and asked 165 questions about 55 recordings with it and without: 57 and 59
  right, none wrong either way. The bar was 3 more.
- **Several recordings from one place, asked together.** If only their dates are known, this hardly helps. Each further
  recording brings its planes, but also a start of its own that nobody knows, and at some time of the day it fits any place
  a little. At 14 places with two or three recordings of 25 to 60 minutes, one recording alone was enough at 4, and all
  together at 5. The bar was 3 more. If the time between them is known, it's
  [another matter](#several-files-from-one-device).
- **Every range of hearing at once.** Microphones don't all hear equally far, and a phone in a crowd hears little. So
  each place was judged for thirteen ranges of hearing, from much worse than the recorders in quiet places to a little
  better, and it got the mean over all of them. With 75 questions about 55 recordings from quiet places, and the date
  alone, it located 29 with it and 30 without, none at a wrong place either way. The bar was 4 more. It wasn't tried in
  crowds: at most 2 of 33 recordings could have gained by it there, because [too little is
  heard](#phones-among-many-people). And it was one more idea tried on the same recordings.

The last four were counted again by an auditor. They say the same thing: to know better which lines are planes, to be
fairer about the planes that weren't heard, or to add up recordings that hold one plane each, hardly changes an answer.
What decides is how many planes pass near by within one recording. When it can't be placed, a second or third plane is
mostly what it lacks.

## Where every number in the code comes from

A number that was chosen because it makes the test clips come out right is a number that won't work on the next clip. So
here is where each kind comes from.

**Physics and geography.** The speed of sound and how it changes with temperature, the height of the ground, the size of
the Earth, how a pitch shifts with speed. Nothing was adjusted.

**The aircraft.** How fast the propeller or rotor of 136 types turns, and how many blades and cylinders they have
(`AIRCRAFT` in `notes.py`): from type certificates, handbooks and pilots' reports, type by type. For piston engines it is
the highest speed that is allowed, and 70 to 100 % of it is tried. For the others it is what is flown in climb, cruise and
descent, 1.5 % more either way. For three types no source names a speed that is flown, and the limit stands there.

**What planes and sound allow.** Speeds between 30 and 150 m/s, passes up to 8 km away, pitches from 36 to 850 Hz, lines
followed for up to 100 seconds each way, turns of at most 50 degrees of bank. These are wide limits, and moving them a
little changes little. What counts as an error in the flight data belongs here too (`flights.py`): a speed above 300 m/s,
a speed that changes by more than 12 m/s in a second, a position 400 m off. Those limits follow from how the positions of
whole days scatter. Of the 151 planes known to be heard on the build clips, none came near them.

**Measured on the build clips.** These are the numbers that could be too well suited to those clips. There are few of
them, each says something general, and none is about a single clip:

| What was measured | From | Numbers | Where |
| --- | --- | --- | --- |
| How much of a line lies on the curve of the plane that made it | 68 fly-overs whose planes are known; two fits, and the numbers were set by hand between them | 2 for each of 6 tolerances | `match.py`, `RIGHT` |
| Which passing planes are heard, by distance, height above the horizon and speed | 119 planes that passed the microphones | 4 | `match.py`, `ODDS` |
| How often the strongest line, the second strongest and so on is a plane near by | the same clips; a smooth curve drawn through the counts. It fits recordings of 40 minutes; [one that fits other lengths too brought hardly any more right answers](#how-long-should-a-recording-be) | 4 | `match.py`, `from_near` |
| Which engine hums at which pitch | 64 fly-overs whose planes are known, smoothed by hand | a table of 3 by 4 | `engines.py`, `CHANCE` |
| How far a note lies off the one it should be, how many of the notes heard are strangers, and how many aircraft don't turn as the table says | 224 fly-overs whose planes are known, at 29 recorders: from all practice recordings, also the 13 that were set aside and the 20 long ones. Three ways to compare the notes were tried on them, and the one that told the right aircraft best was kept. For [the test](#does-it-sound-like-that-aircraft) every practice recording was asked about with the numbers counted at the other half of the recorders | 3 | `notes.py`, `OFF_KEY`, `STRANGE`, `OTHERWISE` |
| How slowly a piston engine flies, as a part of the highest speed it is allowed: 70 % | the same fly-overs, set by hand: the slowest turned about 1,860 times a minute | 1 | `notes.py`, `SLOWEST` |

**Picked after comparing several on the build clips.** How far luck gets is read off the 50 best wrong places that explain
at least two lines, with a pull towards what theory says that is worth 5 places (`TAIL`, `THEORY` in `verdict.py`).
Several such rules were compared on right and wrong questions about the build clips. This one was kept because its
number matched how often luck really did as well, while the right places still stood out.

**Set by hand on the build clips.** When a line has ended, how clearly a harmonic must stand out (`lines.py`), and what
a stretch of a line counts for where the plane's flight data has a gap (`UNSEEN` in `match.py`). Each was set by looking
at the pictures of the build clips, not by trying which value gives the best score.

**Set by hand for narrow questions.** When the start is known to a minute, spots where a single plane fits are looked at
as well (`FEW` in `run.py`). When a question leaves too few wrong places to judge luck by, the search goes on with 30
minutes more on either side, then four times as many, and so on (`AROUND`). Each end of the allowed starts counts for 10
seconds more, because a place that fits best just outside them is found as well (`EDGE`). With fewer than 10 wrong places
luck isn't judged at all (`FEWEST` in `verdict.py`). The last two were picked after seeing, on questions about the build
clips that have no right answer, with which values luck does what it says.

**Adjusted on made-up recordings.** The settings of the search that finds a falling line in the first place
(`templates.py`): which speeds and distances are tried, what a harmonic has to add, how a curve is cut into five pieces.
During the review that came before version 4, they were adjusted several times on simulated fly-overs in straight lines,
and twice after looking at build clips. They have not been touched since, and nothing else in version 4 was set on
simulated sound. They decide which lines are found, not where a recording is placed.

**Measured anew in every run.** How often a random plane fits a line; how many lines clutter alone draws; how far luck
gets. These decide what "good" means, and they come from the recording and the day at hand, never from another clip.

**Chosen for speed.** One spot every 500 m, the best 200,000 of them worked out exactly, and 100,000 random planes, because
the time allows that many. Working out 140,000 or 280,000 spots instead changed no verdict on the 7 newer recordings that
have so many.

**Chosen as odds.** "Located" needs luck to do as well at most once in 50 recordings, and the best place to be 3 points
ahead of the next one. If the points were exact odds, 3 of them would be 20 to 1. They aren't quite: luck alone came out 3
points ahead in 9 of the 132 runs above that had no right answer,
where exact odds would give 6 or 7, so 10 to 1 is nearer. These two bars say how sure an answer has to be. They are
round numbers that were written down when the first results on the build clips had already been seen, so they weren't set
blind. They have not been moved since, but the estimate of luck that one of them is held against was picked as described
above.
