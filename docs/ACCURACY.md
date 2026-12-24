# How often is it right?

**In short.** Version 4 was run once on 13 recordings that had been set aside while it was built. It said "located" for 3
of them, always at the right place, whatever was known about the start. With the start known to 15 seconds, the first
place it offered was right for 8 of the 13 (one of the 8 lies exactly on the limit of 2 km); version 3.3 had 1. On the ten
recordings on which version 3.3 was tested blind, version 4 located 6 from the date alone, none wrong; version 3.3 had 1
right and 1 wrong. On the 22 recordings it was built on it said "located" to 39 of 66 questions, all at the right place,
which is no test.

What decides is how many small planes pass near by. From the date alone it found all 3 set-aside recordings where four or
more fly-overs can be matched with a plane, and none of the 10 with two or fewer. A blind test, on 27 sealed recordings
and run by other people, is still to come.

## How it was tested

A program that is tuned on a few recordings learns those recordings. It then does well on them and badly on the next one.
To find out whether that has happened here, the rules were written down before version 4 was measured:

- **Real recordings only.** Every clip is 25 to 60 minutes of outdoor sound with a known place and start time. No number
  on this page comes from a simulated recording.
- **Three groups, never added together.** 22 clips were for building: looked at, taken apart, used to measure how sound
  behaves. 13 others were set aside for one check of the finished program. 27 more are sealed: other people run them,
  without the answers. Only those are a blind test, because the author of version 4 had the answers to the other two
  groups and had seen lists with a few facts about the 13 clips.
- **Three questions for each clip:** the date alone; the start known to half an hour; the start known to 15 seconds. The
  start handed over is wrong by a random amount within that, as a real one would be.
- **Right means within 2 km** of the microphone.
- **A bar to pass.** Version 4 replaces version 3.3 only if, on the 13 clips that were set aside,
  1. it says "located" for a wrong place no more often than version 3.3 does, and at most once in all three questions
     together;
  2. it says "located" for the right place at least as often on each question, and more often in total;
  3. it names the right place first, whatever the verdict, at least as often on each question, and more often in total;
  4. every run stays under 25 minutes and 8 GB on a 4-core computer.

[`test-suite/V4_RULES.md`](../test-suite/V4_RULES.md) has the rules word for word, which clip is in which group, and what
happened since that a reader should know.

**What this can't tell.** Thirteen recordings are few: one more or one less would change the picture. All but Oyster Bay
come from volunteers of one project, [Eclipse Soundscapes](https://eclipsesoundscapes.org/), who recorded with one model
of recorder, by day, in one week of April 2024, mostly in quiet places. Phones, cities, winter and the West are untested.

**Most ordinary recordings are harder.** A clip with planes was only kept when its planes can be heard. By the flight data
of those days, only 5 to 20 of 100 ordinary stretches of 40 minutes by day have as many small planes near by as the richer
clips here. With two or three planes the date alone is rarely enough. So most recordings can't be located from their date
alone, and the answer to expect is "not located".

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
  can't be ruled out. The sealed recordings will show more.

**Did it learn its build recordings by heart?** Then it would do worse on others that are just as hard. How hard a
recording is depends on how many of its fly-overs a plane can explain at the true place:

| Fly-overs that fit at the true place | Build recordings | Located from the date alone | Set aside | Located from the date alone |
| --- | --- | --- | --- | --- |
| 4 or more | 12 | 11 | 3 | 3 |
| 3 | 2 | 1 | 0 | |
| 2 or fewer | 8 | 0 | 10 | 0 |

No difference shows, as far as three recordings with enough planes can tell. But this count comes from the program itself,
and a program that knew its recordings by heart would find more planes on them, too. So here is a count that doesn't
depend on it: how many small planes passed near by, from the flight data.

| Recordings | Small planes that passed near by | Fly-overs the program explains at the true place |
| --- | --- | --- |
| the 11 newer build recordings | 33 | 22 |
| the 13 set aside | 41 | 30 |

It finds the planes just as often on recordings that had no part in building it. All this says nothing about other
recorders, seasons or cities: the 13 come from the same project and the same days as the newer build recordings.

## The blind tests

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

All twenty come from the same day and the same kind of recorder, so this is the closest there is to a like-for-like test
of whether the program suits its own recordings better. It does better on those: 9 against 6. The planes explain that, as
far as ten recordings can show. TS01 to TS10 all have four or more fly-overs that fit a plane at the true place. Of these
ten, 3 have, and it located all 3; of the others it located all 3 with exactly three, and none of the 4 with two or fewer.
Ten are few: by chance alone, 6 of 10 can stand for anything from 26 to 88 in 100.

It was not a blind test, because the design of version 4 started from how version 3.3 had done on these ten, and it is no
part of the rule above. Version 4 has not been tested blind yet. The 27 sealed recordings are there for that.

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
one when lines were followed further into the noise. That question stands just short of the bar as it is, with luck of 1 in
39 where 1 in 50 is asked for. Of 5,852 answers to questions without a right one, 10 came out as "located", 9 of them to
one question that is as close to the bar.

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

## What it takes for granted

- **Every microphone hears equally far.** Which planes are heard was measured with recorders in quiet places. A phone in a
  city hears less, and the planes it couldn't hear count against the right place.
- **What falls in pitch is mostly planes.** Many equal sounds, such as the cars that pass on one road, are untested.
- **The date is right, and so is the start if one is given.** Nothing warns of a wrong clock.
- **Two passes of one plane are two pieces of evidence.** They aren't quite: a plane that comes round again after a few
  minutes flies much the same path. The one wrong "located" on the unused days got most of its points that way.
- **The recording has no gaps.** If a webm or MP4 recording was interrupted, everything after the gap is taken to be
  earlier than it was.
- **All planes fly on one UTC day.** Those after midnight UTC aren't loaded.

One weakness is known and left for a later version. If the town is given and only two or three planes fit, the answer is
often only "ambiguous" even where nothing else in that town comes close, most of all without a start time, because luck is
then judged by the whole country. That is too cautious.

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
  counted before and after, always with an area given:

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

## Tried and left out

A plane that passed a place but fits no line may still be there, too faint to be found by itself. Adding up the sound
along its exact curve does find some of these. On the build clips that gave 2 more right answers to 66 questions. The bar,
set before measuring, was 3, so the program stays the simpler one.

## Where every number in the code comes from

A number that was chosen because it makes the test clips come out right is a number that won't work on the next clip. So
here is where each kind comes from.

**Physics and geography.** The speed of sound and how it changes with temperature, the height of the ground, the size of
the Earth, how a pitch shifts with speed. Nothing was adjusted.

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
| How often the strongest line, the second strongest and so on is a plane near by | the same clips; a smooth curve drawn through the counts | 4 | `match.py`, `from_near` |
| Which engine hums at which pitch | 64 fly-overs whose planes are known, smoothed by hand | a table of 3 by 4 | `engines.py`, `CHANCE` |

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
