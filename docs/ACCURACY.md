# How often is it right?

@@SUMMARY@@

## How it was tested

A program that is tuned on a few recordings learns those recordings. It then does well on them and badly on the next one.
To find out whether that has happened here, the rules were written down before version 4 was measured:

- **Real recordings only.** Every clip is 25 to 60 minutes of outdoor sound with a known place and start time. Nothing was
  simulated.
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

@@BUILD@@

## Does it stay quiet when every answer is wrong?

The surest way to test the word "located" is to ask questions that have no right answer: give the program a start time
that is wrong by more than an hour, or the flights of another day. Every place it then finds is wrong.

@@WRONG@@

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
| How much of a line lies on the curve of the plane that made it | 72 fly-overs whose planes are known | 2 for each of 6 tolerances | `match.py`, `RIGHT` |
| Which passing planes are heard, by distance, height above the horizon and speed | 119 planes that passed the microphones | 4 | `match.py`, `ODDS` |
| How often the strongest line, the second strongest and so on is a plane near by | the same clips | 4 | `match.py`, `from_near` |
| Which engine hums at which pitch | 64 fly-overs whose planes are known | a table of 3 by 4 | `engines.py`, `CHANCE` |

**Picked after comparing several on the build clips.** How far luck gets is read off the 50 best wrong places that explain
at least two lines, with a pull towards what theory says that is worth 5 places (`TAIL`, `THEORY` in `verdict.py`).
Several such rules were compared on right and wrong questions about the build clips. This one was kept because its
number matched how often luck really did as well, while the right places still stood out.

**Set by hand on the build clips.** When a line has ended, how clearly a harmonic must stand out (`lines.py`), and what
a stretch of a line counts for where the plane's flight data has a gap (`UNSEEN` in `match.py`). Each was set by looking
at the pictures of the build clips, not by trying which value gives the best score.

**Measured anew in every run.** How often a random plane fits a line; how many lines clutter alone draws; how far luck
gets. These decide what "good" means, and they come from the recording and the day at hand, never from another clip.

**Chosen for speed.** One spot every 500 m, the best 200,000 of them worked out exactly, 20,000 random planes. More of
each gives the same answers more slowly.

**Chosen as odds.** "Located" needs luck to do as well at most once in 50 recordings, and the next place to be 20 times
less likely. These two say how sure an answer has to be. They were set once and not moved to make a clip come out right,
but the estimate of luck that they are held against was picked as described above.
