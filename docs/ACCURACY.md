# How often is it right?

@@SUMMARY@@

## How it was tested

A program that is tuned on a few recordings learns those recordings. It then does well on them and badly on the next one.
These rules were written down before anything was measured, to find out whether that has happened here:

- **Real recordings only.** Every clip is 25 to 60 minutes of outdoor sound with a known place and start time. Nothing was
  simulated.
- **Two halves.** 22 clips were for building: looked at, taken apart, used to measure how sound behaves. 13 others were
  for checking: the finished program ran on them once. Which clip went where followed from its place in a list, no
  recorder is in both halves, and nothing was changed after the check.
- **Three questions for each clip:** the date alone; the start known to half an hour; the start known to 15 seconds. The
  start handed over was wrong by a random amount within that, as a real one would be.
- **Right means within 2 km** of the microphone.
- **A bar to pass.** Version 4 would replace version 3.3 only if, on the 13 check clips, it was not wrong more often when
  it said "located", was right at least as often on each question and more often in total, named the right place first
  more often, and took less than 25 minutes and 8 GB on a 4-core computer. Otherwise version 3.3 would have stayed, and
  this page would say so.

Two things to know about these clips. They come from volunteers of one project,
[Eclipse Soundscapes](https://eclipsesoundscapes.org/), and one public recording from Oyster Bay, New York, all made in
daytime. And a clip with planes was only kept when its planes can be heard, so a random recording near a flight path is
a little harder.

## The check: 13 recordings it had never seen

@@CHECK@@

## The recordings it was built on

These numbers show that it works as meant. They are no test, because the program was measured and corrected on these very
recordings.

@@BUILD@@

## Does it stay quiet when every answer is wrong?

The surest way to test the word "located" is to ask questions that have no right answer: give the program a start time
that is wrong by more than an hour, or the flights of another day. Every place it then finds is wrong.

@@WRONG@@

## Mistakes found on the way

Each of these made the program look better than it was, or work worse than it could. All were found on the build clips,
by asking wrong questions and by looking at the report page, and each now has a test in `flyby/tests`:

- **Luck looked rarer than it is.** It was judged by the 50 best wrong places, whatever they explained. When the start is
  known to 15 seconds, many of those explain a single line, and a single line can only ever be worth so much. They piled
  up just below that limit and hid how far luck gets. Now only places that explain at least two lines count.
- **The approach of a plane counted too much.** What a plane does while it comes closer is heard in quick motion, so its
  4-second samples arrive every 2 or 3 seconds. Each still counted as 4 seconds, and a fast plane could seem to explain a
  line by its approach alone. The report for Oyster Bay showed a curve that plainly didn't fit and had nearly full marks.
- **Rare fits looked rarer than they are.** Few random planes fit a line well, and how few was guessed from the many that
  fit badly. Now it is counted for as long as there are some ten planes to count.
- **Jets passed for propeller planes** when the archive didn't know their type. What flies faster than 430 knots for a
  minute is now taken for a jet.

## Where every number in the code comes from

A number that was chosen because it makes the test clips come out right is a number that won't work on the next clip. So
here is where each kind comes from.

**Physics and geography.** The speed of sound and how it changes with temperature, the height of the ground, the size of
the Earth, how a pitch shifts with speed. Nothing was adjusted.

**What planes and sound allow.** Speeds between 30 and 150 m/s, passes up to 8 km away, pitches from 36 to 850 Hz, lines
followed for up to 100 seconds each way. These are wide limits, and moving them a little changes little.

**Measured on the build clips.** These are the numbers that could be too well suited to those clips. There are few of
them, each says something general, and none is about a single clip:

| What was measured | From | Numbers | Where |
| --- | --- | --- | --- |
| How much of a line lies on the curve of the plane that made it | 72 fly-overs whose planes are known | 2 for each of 6 tolerances | `match.py`, `RIGHT` |
| Which passing planes are heard, by distance, height above the horizon and speed | 119 planes that passed the microphones | 4 | `match.py`, `ODDS` |
| How often the strongest line, the second strongest and so on is a plane near by | the same clips | 4 | `match.py`, `from_near` |
| Which engine hums at which pitch | 64 fly-overs whose planes are known | a table of 3 by 4 | `engines.py`, `CHANCE` |

**Measured anew in every run.** How often a random plane fits a line; how many lines clutter alone draws; how far luck
gets. These decide what "good" means, and they come from the recording and the day at hand, never from another clip.

**Chosen for speed.** One spot every 500 m, the best 200,000 of them worked out exactly, 20,000 random planes. More of
each gives the same answers more slowly.

**Chosen as odds.** "Located" needs luck to do as well at most once in 50 recordings, and the next place to be 20 times
less likely. That is how sure we want to be, not something that was tuned.
