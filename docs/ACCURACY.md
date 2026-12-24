# How often is it right?

@@SUMMARY@@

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

**What this can't tell.** Thirteen recordings are few: one more or one less would change the picture. They all come from
volunteers of one project, [Eclipse Soundscapes](https://eclipsesoundscapes.org/), who recorded by day in the spring of
2024. And a clip with planes was only kept when its planes can be heard, so a random recording is a little harder.

## The check: 13 recordings that were set aside

@@CHECK@@

## The blind tests

Version 3.3 was tested blind on ten recordings (TS11 to TS20) with nothing but their date: it found the right place for
1 of the 10. It said "located" twice, and one of the two was wrong. Those ten are no blind test for version 4, because
its author knew how version 3.3 had done on them.

Version 4 has not been tested blind yet. The 27 sealed recordings are there for that.

## The recordings it was built on

These numbers show that it works as meant. They are no test, because the program was measured and corrected on these very
recordings.

| Recordings | Known besides the date | Located, right | Located, wrong | Ambiguous (right place first) | Not located (best guess right) | Right place first, all verdicts |
| --- | --- | --- | --- | --- | --- | --- |
| 11 older ones | nothing | 10 | 0 | 0 | 1 (0) | 10 |
|  | the start, to half an hour | 10 | 0 | 1 (1) | 0 | 11 |
|  | the start, to 15 seconds | 10 | 0 | 1 (1) | 0 | 11 |
| 11 newer ones | nothing | 2 | 0 | 2 (0) | 7 (2) | 4 |
|  | the start, to half an hour | 2 | 0 | 2 (2) | 7 (2) | 6 |
|  | the start, to 15 seconds | 5 | 0 | 2 (2) | 4 (0) | 7 |

When it said "located", the place was 40 to 360 m from the microphone, half of the time less than 145 m.

**What decides is how many planes pass near by.** The same results, sorted by how many of the planes that passed the
microphone can be matched with a line in the recording:

| Planes that fit at the true place | Recordings | Located from the date alone | Start known to half an hour | Start known to 15 seconds |
| --- | --- | --- | --- | --- |
| 5 or more | 7 | 7 | 7 | 7 |
| 4 | 5 | 4 | 4 | 4 |
| 3 | 2 | 1 | 1 | 2 |
| 2 | 6 | 0 | 0 | 2 |
| 1 or none | 2 | 0 | 0 | 0 |

The older recordings (Oyster Bay and TS01 to TS10) all have four planes or more, because they were picked for that. Of
the 11 newer ones only one has. That is reason enough for the older ones to do so much better. Whether the program also
suits them better, because it was built on them first, can't be read off this table; the next section looks at that.

## Would other recordings have given other numbers?

Some numbers in the program were measured on the build recordings (last section). Two checks show how much hangs on them.
They are measurements: no number was changed because of them.

**Measured on some, tried on others.** All of these numbers were measured again on a part of the recordings, by a fixed
recipe and nothing by hand, and the search was run again on the others, which come from other microphones.

@@HALVES@@

**Moved up and down.** Every number that was measured or set by hand was made smaller and larger, one at a time, and all
198 questions were judged again.

@@MOVED@@

## Does it stay quiet when every answer is wrong?

The surest way to test the word "located" is to ask questions that have no right answer: give the program a start time
that is wrong by more than an hour, or the flights of another day. Every place it then finds is wrong.

| Question without a right answer | Runs | Located | Ambiguous | Not located |
| --- | --- | --- | --- | --- |
| a start wrong by more than an hour, said to be right to 15 seconds | 88 | 0 | 13 | 75 |
| the same, said to be right to half an hour | 22 | 0 | 1 | 21 |
| the flights of another day, start not known | 22 | 0 | 2 | 20 |

These runs also show whether the number for luck means what it says. If it did exactly, the luck stated would be this
small in so many of the 132 runs:

| Luck stated at most | Expected | Seen |
| --- | --- | --- |
| 0.02 (the bar for "located") | 2.6 | 0 |
| 0.05 | 6.4 | 1 |
| 0.1 | 12.6 | 4 |
| 0.2 (the bar for "ambiguous") | 23.9 | 16 |
| 1 | 83.4 | 75 |

So luck does as well a little less often than the program says. It errs on the careful side.

## Mistakes found on the way

Each of these made the program look better than it was, or work worse than it could. They were found on the build clips,
by asking wrong questions, by looking at the report page, and by a review of the finished code. Each now has a test in
`flyby/tests`:

- **Planes that jump.** The flight data holds errors: positions 20 km off, speeds of 1000 m/s. They make curves that no
  plane makes, and such a curve can fit anything. One of them led to a wrong "located" when a recording was asked with
  the flights of another day. What no plane can do is now left out, and so are positions without a speed.
- **Luck looked rarer than it is.** It was judged by the 50 best wrong places, whatever they explained. When the start is
  known to 15 seconds, many of those explain a single line, and a single line can only ever be worth so much. They piled
  up just below that limit and hid how far luck gets. Now only places that explain at least two lines count, and one
  plane alone is never enough for "located".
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

**Adjusted on made-up recordings.** The settings of the search that finds a falling line in the first place
(`templates.py`): which speeds and distances are tried, what a harmonic has to add, how a curve is cut into five pieces.
During the review that came before version 4, they were adjusted several times on simulated fly-overs in straight lines,
and twice after looking at build clips. They have not been touched since, and nothing else in version 4 was set on
simulated sound. They decide which lines are found, not where a recording is placed.

**Measured anew in every run.** How often a random plane fits a line; how many lines clutter alone draws; how far luck
gets. These decide what "good" means, and they come from the recording and the day at hand, never from another clip.

**Chosen for speed.** One spot every 500 m, the best 200,000 of them worked out exactly, 20,000 random planes. More of
each gives the same answers more slowly.

**Chosen as odds.** "Located" needs luck to do as well at most once in 50 recordings, and the best place to be 3 points
ahead of the next one. If the points were exact odds, 3 of them would be 20 to 1. They aren't quite: luck alone came out 3
points ahead in 9 of the 132 runs above that had no right answer,
where exact odds would give 6 or 7, so 10 to 1 is nearer. These two bars say how sure an answer has to be. They are
round numbers that were written down when the first results on the build clips had already been seen, so they weren't set
blind. They have not been moved since, but the estimate of luck that one of them is held against was picked as described
above.
