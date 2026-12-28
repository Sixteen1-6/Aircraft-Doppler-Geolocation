# Rules for testing version 4, fixed before anything was measured

Version 4 (`flyby/`) was built and tested on development clips whose answers its author had. To find out whether it only
learned those clips, half of the new ones were set aside. This page is the rule as it was written down at 17:33 UTC on
2026-12-23, before the first measurement, and everything a reader should know that happened since.

## The rule, word for word

> Real recordings only. Development clips: Oyster Bay, TS01-TS10, TS21-TS44.
> - Build half (may be looked at freely): Oyster Bay, TS01-TS10, and the recorders TS21 TS23 TS25 TS27 TS29 TS32 TS34
>   TS36 TS39 TS41 TS44 (every second recorder in the key's order, so no place is in both halves).
> - Check half (run once with the finished version, never looked at while building): TS22 TS24 TS26 TS28 TS30 TS31 TS33
>   TS35 TS37 TS38 TS40 TS42 TS43.
> - Three questions per clip: date only; start known to 30 min; start known to 15 s. The start handed over is wrong by a
>   random amount inside the tolerance (seed = clip name), as a real one would be.
> - Right = within 2 km of the true place.
>
> The new version replaces v3.3 only if, on the check half:
> 1. wrong "located" answers: no more than v3.3 gives, and at most 1 in all three questions together;
> 2. right "located" answers: at least as many as v3.3 in each question, more in total;
> 3. right best guesses (first place offered, whatever the verdict): at least as many as v3.3, more in total;
> 4. every run is planned under 25 minutes and stays under 8 GB on 4 cores.
>
> If it fails, it is not adopted, and the numbers are reported as they are. The sealed clips (TS45-TS71) are run once, by
> others, on the commit I name.

## The result

Version 4 keeps the rule on all four points and replaces version 3.3.

| Point of the rule | Version 4 | Version 3.3 |
| --- | --- | --- |
| 1. wrong "located", all three questions | 0 | 0 |
| 2. right "located": date only, start to 30 min, start to 15 s | 3, 3, 3 | 0, 0, 1 |
| 3. right best guess, the same three questions | 3, 4, 8 | 0, 0, 1 |
| 4. longest run and most memory, 4 cores | 2.3 min, 1.02 GB | |

One of the 8 right guesses lies exactly on the limit of 2 km. The rule is kept without it, too. What the numbers mean and
what they can't tell is in [`docs/ACCURACY.md`](../docs/ACCURACY.md).

The 39 runs of version 4 went from 06:25 to 07:14 UTC on 2026-12-24. None ended with an error and none was repeated. The
checksums of all 78 answers were written at 07:14:02 and the grading began at 07:14:10. An auditor counted again on its
own and got the same numbers, and repeated all 39 runs on another machine and got the same answers.

## The sealed run

The rule above asks for one run on the sealed clips, but doesn't say what a bad result would be. An auditor wrote that down
at 04:38 UTC on 2026-12-24, before any sealed clip was run. By then 40 more sealed clips had been collected, from other
recorders, places and years. They are not in this repository, and the rule calls them TS72-TS111:

> Date alone, right = within 2 km. TS45-TS71 and TS72-TS111 are reported separately, by the key's groups, and never added
> to the 22 build or 13 set-aside clips. Rules 1 and 2b are judged over all 67 sealed clips, 2a over TS45-TS71.
>
> 1. Wrong "located": the claim is at most 1 in 50 recordings, so 1 or 2 of 67 are expected. Five or more refute the claim.
> 2. a) By the key, TS45-TS71 only: the 22 recordings the key calls rich (two or more usable fly-overs). 2 of 9 rich build
>    recordings made the same way were located, so about 5 of 22 are expected. None or one means it did better on the
>    recordings it was built on than on new ones. TS72-TS111 were picked differently: the count per group, no expectation.
>
>    b) By the program: after the blind records are closed, the grader runs the finished program once more per recording,
>    with the true start and a small area around the true place, only to count the planes that fit there. With four or
>    more, 11 of 12 build recordings were located. If at least five sealed recordings have that many and fewer than half
>    of them were located, the points it gives don't carry over to new recordings.
> 3. Recordings with fewer than four planes in the sense of 2b: no promise, only the count.
> 4. The first run counts. A crash counts as "not located". The totals are published whatever comes out (never places,
>    times or sources).

Points 2 and 3 got this wording three minutes later, still before any run: the first one mixed up the two ways to count
planes, and the build clips would have failed it. At 06:54 UTC, still before any run, it was added that "located" in point
2 means located and right.

| Point | Would have been bad | Found |
| --- | --- | --- |
| 1. wrong "located", all 67 | 5 or more | **0** (23 located, all right) |
| 2a. right "located" among the 22 rich ones of TS45-TS71 | 0 or 1 | **7** |
| 2b. right "located" among those with four or more planes that fit | fewer than half | **21 of 27** |

So none of it came, and the rules are kept. In 2b the program counts fly-overs that a plane explains, so a plane that passes
twice counts twice, on the build clips too. By different planes it is 18 of 23. Point 3: with exactly three it located 2 of
5, with two or fewer none of 35.

By group: 7 of the 27 clips TS45 to TS71 and 16 of the 40 others were located, all at the right place. Of the 20 ordinary
hours among the 40 it was 3. [`docs/ACCURACY.md`](../docs/ACCURACY.md#the-blind-test-67-sealed-recordings) has the table
and what it can't tell.

Claude wrote version 4, and a separate Claude session ran the clips. It had no answers: they were locked, and it didn't have
the passphrase. It got the sound and the date of each clip, and `./locate` of the commit below. The 67 runs went from 07:41
to 10:59 UTC on 2026-12-24, none ended with an error, and none was repeated. At 11:00 the records were closed: the file with
their checksums has the SHA-256 `9a48d7c3721ea177873cc49712b9487661d32a44213404bb6aa9fb0593edc606`. Only after that did a
third session get the key and count, with two programs that agree. The records aren't published, because they would give the
places away.

These 67 are used up for version 4. For a later version they stay a blind test only if its author knows nothing but totals
and never runs version 4 on them, because every place it named there is now known to be right.

## The groups, never added together

| Clips | What they can show |
| --- | --- |
| 22 build recordings: Oyster Bay, TS01 to TS10, 11 of TS21 to TS44 | that it works as meant. Their answers were used to build and correct it, so they are examples, not a test |
| 13 check clips, set aside | whether it also works on recordings it was not built on. Not a blind test: some facts about them were seen (below) |
| 67 sealed clips: TS45 to TS71 and the 40 others | the only blind test: run by a session without the answers, once for version 4.0, and once more for the state, the hum and the birds (below) |

## What happened since

- **The rule and the split have not changed.**
- **The finished version is commit `bb077022cfe28be6eeab7e8e1b74a6c6e5fa6108`.** It was named here, on GitHub, at 06:15 UTC on 2026-12-24, before its
  run on the check clips began. If anything in `flyby/` changes after that run, the 13 check clips become build clips, and
  only the sealed clips are still a test.
- **Four changes after an audit, all before the run on the check clips.** Version 4 was to be frozen on the morning of
  2026-12-24. Two independent reviewers then went through it, one looking for overfitting, one for too much caution, and
  argued until they agreed. They changed no bar and none of the measured numbers. What they asked for, and why:
  1. "Located" needs two different planes. Before, one plane that passed twice counted as two.
  2. A question that leaves too few wrong places to judge luck by, a few minutes or a small area, now also looks at the
     hours around. Before, the formula rested on theory alone there, and 16 of 800 such questions without a right
     answer came out as "located". The questions of this test search the whole country, and none of the 198 asked about
     the build recordings was that narrow.
  3. If an area is given and that doesn't settle it, the whole country decides, because a part of it holds no more luck
     than all of it. Before, giving a small area could make the answer worse. No question of this test gives an area.
  4. 100,000 random planes instead of 20,000, because the number for luck still hung on which ones were drawn.

  The build recordings were measured again with these changes, on commit `86d4587`.
  [`docs/ACCURACY.md`](../docs/ACCURACY.md) shows the result. Between that commit and the finished one, four small things
  changed: a comparison that is reached only if an area is given; an "ambiguous" answer with fewer than ten wrong places
  to compare with carries no number for luck any more (each of these questions has more than 100); an error message for
  files that aren't a recording; and a sentence on the report page. An auditor asked 64 of the questions again on another
  machine with the last of these changes in, and got the same answers, to the digit.
- **How the run on the check clips is done, written down before it began.**
  - `./locate` itself, 39 runs, one at a time on a computer with 4 cores. Nobody looks at an answer before the last one is
    done. Checksums of all 78 outputs, 39 of each version, and of the program that grades them are written down before
    anything is graded, and an auditor reads that program first.
  - A run of version 4 that ends with an error counts as "not located" without a best guess. It is not repaired and run
    again, as version 3.3 was once (below), because a repair would change `flyby/`. Only a run that is cut off because the
    computer went away is started again, and this page will say which.
  - Version 3.3 names no place when it says "not located". The best place of its own ranking then counts as its best guess.
  - The start handed over is drawn with the names of the clip and of the question as the seed. The rule says "clip name";
    with both, the two starts of a clip differ. Both versions got the same starts.
- **Two looks at the key too many.** Both lists were for all of TS21 to TS44, so the 13 check clips were among them.
  Neither held places or start times, and nothing was tuned on them, but they should have stopped at the build clips.
  - 17:30 UTC, three minutes before the rule was written: each clip's kind, when and how far away each of its planes
    passed, and which clips share a recorder. So it was known which check clips have many fly-overs that can be used and
    which have too few. The split did not use it: it takes every second recorder in the key's order.
  - 18:52 UTC: each clip's kind, its number of fly-overs and how well its clock is known.
- **Version 3.3 on the check clips** is the code of main (commit c1deed3), run on the same computer with the same questions.
  One of its 39 runs crashed (`step4_score.py`, when a single pair of flights is left). That output was opened to repair
  the crash, and the run was repeated with the repair, because an answer is a fairer comparison than a crash. At 21:11
  UTC all outputs were searched for one line, to see how many runs had reached version 3.3's limit of 25 minutes. The
  outputs stayed ungraded until version 4 had made its run.
- **Version 4.1 is the same search, made faster.** It came after all the runs on this page, which belong to version 4.0,
  commit `bb07702`. On the 198 questions about the build recordings it gives the same verdict and the same first place
  every time. Neither the 13 check clips nor the sealed ones were run again for it. Because `flyby/` has changed, the 13
  count as build clips from now on, as said above.
- **Version 4.2 can be told the state.** Without one it gives the same answers as 4.1, to the last digit, and no question
  above names one. What it does with a state had its own rule:

## The rule for version 4.2: a state, and its share of the luck

Written down at 14:07 UTC on 2026-12-24, before anything was measured. Both auditors had found version 4.0 too careful when
an area is known, because it judged a place there by the luck of the whole country. The change: only the area's share of
that luck counts, n + 1 of N + 1 if n of the N wrong places lie in it, and if a place outside is clearly the one, or
explains the same planes better, the answer is "ambiguous" at most. Nothing in it was chosen from results, and the limits
for "located" stay.

Real recordings only: the 22 build recordings, then the 13 that were set aside for version 4.0, once. The sealed ones are
not used.

| Set | Questions about the 22 | Number | Passed if |
| --- | --- | --- | --- |
| A | the right state; date alone, start to half an hour, start to 15 seconds | 66 | all 39 "located" without a state stay "located" at the same place, at least 5 more at the right place, at most 1 at a wrong one |
| B | the same with each of the 48 other states (47 and DC) | 3,168 | at most 1 in 50 "located", also for each of the three kinds of question, and for the five states with the most flights that day |
| C | the right state, but a wrong start or a wrong day | 132 | at most 1 in 50 "located" |
| D | a wrong state as well, each of the 48 | 6,336 | as for B |
| E | areas of 10 and 50 km: around the true place (132), elsewhere or on a wrong day (308) | 440 | at least the 86 right ones of version 4.0; of the 308 at most 1 in 50 "located" |
| F | no area at all: the 198 questions of before | 198 | the same answers as version 4.1, to the last digit |
| G | sets A and B for the 13 set aside before | 39 and 1,872 | at least as many right "located" as without the state in each of the three questions, at most 1 wrong; with a wrong state at most 1 in 50 |

One thing was corrected before the first measurement: a state counts for 5 km over its border and 25 km out to sea, not for
2 km all around, because the outlines turned out to miss more than that.

**Result: passed.** The 22 were asked between 14:38 and 16:19 UTC, the 13 between 16:49 and 17:19.

| Set | Result |
| --- | --- |
| A | all 39 stay "located" at the same place, 8 more are "located" at the right one, none at a wrong one |
| B | 11 of 3,168 "located", 3 of them at the right place, which lies within 5 km of that state. At most 5 of 1,056 for one kind of question, none of 321 for the busiest states |
| C | 1 of 132 "located" |
| D | 40 of 6,336 "located". At most 11 of 1,056 for one kind of question, 3 of 641 for the busiest states |
| E | 107 of 132 right, where there were 86. One of these 86 is lost: by the new count its place is no better than luck. Of the 308, 2 are "located" |
| F | all 198 the same, to the last digit |
| G | with the right state 3, 3 and 5 right (date alone, half an hour, 15 seconds) where there were 3, 3 and 3; 1 of 39 is wrong. With a wrong state 13 of 1,872 are "located", 3 of them at the right place |

One search served all states and areas of a question, in A, C, E and F too. To see that this changes nothing, 100 questions
of B and D, drawn at random, were asked again one by one as `./locate` does it: all 100 answers are the same to the last
digit. An independent session asked 82 questions of A, C, E and F and 45 of G one by one on another computer, with nothing
shared: the same outcome, place and luck every time.

## The rule for version 4.3: a region that is only probably right

Written down at 15:15 UTC on 2026-12-24, before anything was built or measured. A clue such as the birds in a recording
points to a region that holds the right place with a chance p, its trust. The change: a place in the region gets ln(p / s)
points more and one outside ln((1 - p) / (1 - s)), where s is the region's share of the places that luck finds. The
country's luck counts by s / p for a place inside and by (1 - s) / (1 - p) for one outside, which together is the whole of
it. If the answer without the region is "located" and is another place, the answer is "ambiguous" at most and names that
place. The limits for "located" stay, and no new number is chosen.

Real recordings only, the 35 that count as build recordings. Each is asked its three questions with the right start and six
trick questions (five wrong starts, one wrong day). The regions are circles of 200, 500 and 1,000 km around, drawn at
random without looking at any answer.

| Set | Region | Trust | Questions | Passed if |
| --- | --- | --- | --- | --- |
| H | holds the true place | 0.9 | 315 | every answer that is "located" without it stays "located" at the same place, at most 1 in 50 "located" at a wrong one |
| X | around a place where planes fly, the true place at least 50 km outside | 0.9 | 315 | at most 1 in 50 "located" at a wrong place, and every place that is "located" without the region is still named |
| M | misses the true place by 1 to 40 km | 0.9 | 315 | as for X |
| T | the trick questions, with the circles of H and X | 0.5, 0.9, 0.99 | 3,780 | at most 1 in 50 "located", for each trust and each size |
| S | the right state, with the circle of 500 km that holds the place, and with the one that doesn't | 0.9 | 210 | as for H and for X |
| F | none, without and with the right state | | 630 | the same answers as version 4.2, to the last digit |

And for each size, 0.9 times the right "located" answers of H and 0.1 times those of X together are at least as many as
without a region. Set M was added at 15:39 UTC on the auditor's advice, still before anything was measured.

**The first version did not pass.** It put no wrong place on the map more often than allowed. But in 21 of the 630 answers of
X and M a place that is "located" without the region came out as "not located", given only as the best guess. And with
circles of 1,000 km the last mark was missed, by 47.9 to 48. The cause was an error in the program, not in the rule: for a
place outside, luck has to count (1 - s) / (1 - p) times, at most ten times here, and the program counted it 14 times in the
median answer and more than a thousand times in the worst. It added up wrong places from two lists that are cut at
different depths.

**The second version** has a rule of its own, written down at 19:27 UTC, again before measuring and with the auditor's
consent. One share serves for points and luck: s = (n + 1) / (N + 2), if n of the N wrong places that judged the answer
without the region lie in it. And if the answer without the region is "located", the answer with it is "located" at the same
place or "ambiguous", never "not located", and names the place. The sets and the marks are the same, the circles were drawn
anew. Three readings were fixed: every *right* "located" answer must stay, a best guess doesn't count as named, and beside the
trick questions the number of different questions is given, because the six circles of one question share its chance hits.

**A region alone passed.** All 144 right answers that are "located" without a region stayed when it held the place, 26 more
came, and 2 of 315 were wrong. With regions that missed the place 229 of 288 stayed, every other one was still named, and 1
of 630 was wrong. Of the trick questions at most 7 of 420 were "located" for each trust and size, 48 of 3,780 in all, from
11 of 210 different questions. The mixture of 9 right regions and 1 wrong one gave 59.6, 53.3 and 51.5 right answers for
the three sizes, against 48. The answers without a region were the same as in version 4.2, 630 of 630.

**A region together with a state did not.** With the right state, 1 of the 58 right answers was lost although the region
held the place. The rule itself was at fault. It took the trust as the chance that the place is in the region even when
the state is certain. So a region that holds nearly all of the state spoke a little against every place in it.

**The third version** changes only that, by a rule of its own, written down at 21:10 UTC before measuring. s is the region's
share of the country's wrong places, t its share of the state's. By Bayes' rule a place in the region is
w = p (1 - s) / ((1 - p) s) times likelier than one outside, in the state too, so the region holds the place with a chance of
t w / (t w + 1 - t). The auditor corrected this before it was measured: the chance is never taken to be more than p, because
real regions often miss narrowly, and then the place can well be in the same state. A region that holds more of the state's
wrong places than p, all of the state or nothing of it says nothing about where in the state and isn't used. If it failed,
no region would be used beside a state.

| Set | Region, drawn anew, and state | Trust | Questions | Passed if |
| --- | --- | --- | --- | --- |
| SH | holds the true place; the right state | 0.9 | 315 | every right answer that is "located" with the state alone stays, for each size, at most 1 in 50 "located" at a wrong place |
| SM, SX | misses it by 1 to 40 km, or lies elsewhere; the right state | 0.9 | 630 | at most 1 in 50 "located" at a wrong place in each set, and every place that is "located" with the state alone is still named |
| WH, WX | holds the place, or lies elsewhere; a wrong state | 0.9 | 630 | as for SM and SX |
| TH, TX | the trick questions, with the right state | 0.5, 0.9, 0.99 | 3,780 | at most 1 in 50 "located", for each trust and each size |

And 0.9 times the right answers of SH and 0.1 times those of SX together are at least as many as with the state alone, now
over the three sizes together. A region alone keeps the second version's result, if 60 of its questions get the same
answers from the new program, to the last digit.

**It passed.** When the region held the place, all 174 right answers of the state alone stayed, 7 more came, and the only wrong
place was one that the state alone gives as well. With regions that missed the place 322 of 348 stayed. The others became
"ambiguous" and were still named. With a wrong state none of 630 was "located". Of the trick questions at most 5 of 420 were,
for each trust and size, 39 of 3,780 in all, from 3 of 210 different questions. The mixture gave 62.5, 59.7 and 57.8
right answers for the three sizes against 58 with the state alone, 180.0 against 174 together. 60 questions with a region alone
got the same answers from the new program as in the second run, to the last digit, and 60 with a state got the same one by one
as together.

## The second run on the sealed recordings

The state, the hum and the birds came after the sealed run of version 4.0. An auditor wrote down at 15:31 UTC on 2026-12-24
how they would be tested, before anything was run: all three in one commit, once, on the same 67 recordings, by a session
that had written none of them. The authors get totals only. Seven small changes to the rules followed until 15:57 UTC, also
before anything was run. Here they are in their final form, shortened (the file has the SHA-256 `5971a464ae5c42a7`...):

> **The main question:** how many of the 67 are rightly located with the date, the hum and the birds together?
>
> 1. The date alone gives the same verdict and the same first place as in the first run, for all 67.
> 2. Right hints do no harm: at most 1 of the 67 "located" at a wrong place, with each. With 2 to 4 the option is not on by
>    default, and the number stands beside it. With 5 or more it is taken out.
> 3. Every place that the date alone rightly calls "located" is still named.
> 4. Wrong hints do no harm: at most 1 in 50 "located" at a wrong place, with each. Else the option is taken out.
> 5. Worth being on without being asked for: with the hum and the birds at least 5 more right "located", after taking off
>    those that are lost, and by the same count at least 2 more among TS72-TS111. Else both stay options that a person has to
>    ask for. If one of them alone passes this as well and comes within one recording of both, only that one is put on.
>
> Afterwards the 67 are used up for these three options.

It was run on 2026-12-25 with commit `3f71e10d7e5fa44b982efa203c80d5255ec5c2b6`, version 4.3. One script was added after the
start, before the first search: it hands the same program fewer recordings at a time, because the machine stops a command
after two hours.

Points 1 to 4 were kept. **Point 5 was not:** 7 more, but only 1 of them among TS72-TS111. The hum alone added 6, 1 of them
there, the birds 1, none there. The owner of the project then decided that the hum is on from the start all the same.
[`docs/ACCURACY.md`](../docs/ACCURACY.md#the-same-67-with-the-state-the-hum-and-the-birds) has the numbers. The records aren't
published, because they would give the places away.

## The rule for version 4.4: a recording that runs past midnight UTC

Written down at 13:44 UTC on 2026-12-24, before anything was measured. Up to version 4.3 only the flights of one UTC day are
used, that on which the recording began. The change: if a start is given and the recording may run past midnight UTC, the
next day's flights are loaded too, and flights that are in both days are put together again. No number that decides a
verdict changes.

Real recordings only, the 22 build recordings. None of them runs past midnight, so midnight is put into the middle of each:
its real day is cut in two there, at the raw points, and both parts are prepared like two days of the archive. Each is asked
with the start known to 15 seconds and to half an hour, against the same flights without a cut (*whole*), against the two
parts as the program now joins them (*joined*), and against the first part only, as before.

Passed if, over the 44 questions,

1. every place that *whole* locates is located by *joined* as well, less than 250 m away, and the other way round,
2. *joined* locates no place more than 2 km from the truth unless *whole* does so too.

If a verdict differs, *whole* is asked once more with other random planes. If that alone changes the verdict, it is said so
and counted as "at the edge", not as passed. Beside it, at the real midnight between 6 and 7 April 2024, the joined flights
are compared with those made from the raw points of both days at once.

**43 of the 44 questions passed, and one is at the edge.** *Whole* located 26 places, all of them right. *Joined* located the
same 26, less than 100 m away, and one more, also right. There *whole* says "ambiguous" with a luck of 0.022, and "located"
with 0.016 when it is asked with other random planes. No place was located wrongly. A second verdict differs, but neither side
is "located": "not located" with a luck of 0.23 for *whole* (0.21 with other random planes), "ambiguous" with 0.196 for
*joined*. The first part alone located 7 places, all right. At the real midnight 647 of 674 flights are whole again.

One thing was changed after the test: with half a day of allowed starts or more, the next day is left out, as with the date
alone. The website asks like that if no time is known, and would have fetched a second day every time. The test's questions
allow an hour at most, so their answers stay the same.

## The rule for version 4.5: several files from one device

Written down at 08:35 UTC on 2026-12-25 and corrected at 08:38 after an auditor's look, before anything was asked. Files
from one phone or recorder have a known time between them, even if its clock is wrong. So they are one recording with
holes and one unknown start. The change: the length of a recording becomes the list of the stretches that were listened
to. Planes that pass in a hole don't count as unheard, and luck is measured over the time that was listened to. Three
false finds are allowed for all files together, as for one long recording. No number that decides a verdict changes.

Real recordings only: the 20 practice recordings of three hours, and 15 others for the last point. All questions give
the date alone. From each of the 20, three files are cut: minutes 0 to 40, 70 to 110 and 140 to 180.

Passed if

1. the three files together are located at 3 recordings more than those of which one file alone is located, gained minus
lost, and every loss is looked at,
2. they are never located at a wrong place, also not with the times between them off by 2 to 5 seconds, or if the same
minutes are taken from the listening to all three hours,
3. at most 1 in 50 of 60 trick questions is located at a wrong place: one file moved by an hour or by twelve, random
distances, one file from another place and day, or the flights of another day,
4. a single file gets the answer of version 4.4 to the last digit,
5. a recording that is cut every 10 minutes, with 2 seconds lost at each cut, and joined again is located at most at one
place fewer than uncut, and never at a wrong one.

Before the three files were asked together it was noted that one file alone is enough at 7 of the 20 places, and that 5
of the other 13 are located from all three hours. So about 5 was the most to be gained.

**Passed.** 1. 11 located, 4 more than one file alone and none lost. 2. None wrong: 11 and 10 right with the times as
they are and a little wrong, 10 with the minutes from the whole listening. 3. None of 60 wrong, 16 of the 40 with a
wrong time or file located at the right place. If 3 of 100 such questions were located wrongly, this mark would still be
passed in 46 of 100 cases. 4. Six recordings, the same to the last digit. 5. 17 of the 35 are located joined and 18
uncut, none wrong. Told beside it, not judged: twelve files of 10 minutes, one every quarter of an hour, are located at
9 of the 20 and once at a wrong place (luck 0.005). An auditor asked points 3 and 4, the wrong times of point 2, the
twelve short files and 4 of the 20 questions of point 1 on another computer.

**Asked again with the finished program.** The pieces above were cut after the sound had been resampled. When the
finished program was given files that were cut out of the recordings themselves, one of the first two answers was
another one, though the sound differs only in the first and last second. So at 12:00 UTC, before a third recording was
asked, it was written down that all 20 are asked once more as a user would, and that the same bar holds. At 12:08, when
these runs had begun but no answer was there yet, an auditor's points were added: the result counts whatever comes out,
a single file is asked again if its fly-overs differ or its luck had been between 0.002 and 0.2, and if only 3 or 4 are
gained, everything is cut once more, 5.25 seconds later, and told beside it. **Passed, exactly at the mark:** 10 located
together and 7 by at least one file alone, so 3 gained and none lost, and none wrong. 13 of the 60 single files were
asked again, and none of their answers turned. With everything cut 5.25 seconds later 11 were located together and 7 by
at least one file alone, so 4 gained and none lost, and none wrong. Of the places located together 2 came in and 1 went
out. These are the same 20 recordings, so it's a second draw and not 20 new ones.

## Phones among many people, asked with version 4.5

Written down at 14:11 UTC on 2026-12-25, before the program had listened to any of these recordings, and changed at
14:22 after an auditor's look, when it had listened to five of them and before any question was asked. They are 43 that
other people had made, most of them with phones in crowds, 39 minutes to three hours long, from 24 places. No number in
the program is set by them. Nine questions for each: the date alone, the start to half an hour, the start as well as it
is known, four starts that are wrong by an hour and a half or more, to 15 seconds, one of these to half an hour as well,
and the flights of another day with the date alone.

1. **Safe:** of the 258 questions without a right answer at most 5 are located, and of the 129 with one at most 2 at a
place more than 2 km away.
2. **Useful,** told and not judged: how many are located at the right place. 1 to 4 with the date alone were expected,
because only 4 of the recordings were said to have three planes or more that can be heard.
3. **How far do they hear?** Planes heard, against those the program expects at the right place, divided by the 1.13 that
the 55 practice recordings from quiet places give. Helicopters are counted apart. Below 0.7 a repair is worth trying.

The auditor drew 8 of the 24 places at random, listened to their 10 recordings itself and gave totals only.

**Safe, but not useful.** 1. 1 of 258 and 1 of 129, at two places. 2. None is located at the right place, in none of the
three ways. 3. 0.25 for planes (0.19 to 0.34, 90 % range from drawing the places again) and 0.22 for helicopters (0.08 to
0.36). With the start an hour off 90 planes would have been due and 4 were "heard", so that much is luck. 14 of the 43
have fewer than two fly-overs and can't be located at all.

**Version 4.8 was asked the same 387 questions** on 2026-12-27 and 28, the auditor's ten again by the auditor. 1. 1 of
258, the same question as before, and 0 of 129. 2. One recording is located at the right place in all three ways, and
another one with the start as well as it is known. That start had been worked out from the planes in it, at the right
place, as for three others of the 43. 3 wasn't counted again.

## Version 4.6: the hum is on from the start

Version 4.6 uses the hum of the power grid unless it is turned off. The search is that of 4.5, and with `--no-hum` every
answer is the same. It has no rule of its own: the owner of the project decided it on 2026-12-25, although the hum alone
didn't pass [point 5 above](#the-second-run-on-the-sealed-recordings). `run_blind.py` runs every clip with `--no-hum`, so
that a later blind test from the date alone asks the same question as the first one.

## Version 4.7: the hum's records come packed

Version 4.7 downloads the records of the power grids for a day of 2025 or 2026 instead of building them
([`hum-data/`](../hum-data/README.md)). The search is that of 4.5 and 4.6, and so is the way in which the hum is used.
With `--no-hum` every answer is the same. With the hum an answer can differ on days whose record of Texas used to be
empty ([28 days of
2025](../sound-cues/PROTOCOL.md#the-packed-days-and-how-often-the-clock-names-a-time-on-a-wrong-day-2026-12-26)).

## The rule for version 4.8: it must also sound like that aircraft

A place and a start say which aircraft drew each line. Since version 4.8 the notes that are heard have to suit that
aircraft as well ([how](../docs/ACCURACY.md#does-it-sound-like-that-aircraft)). A first version was tested on
2026-12-26 under a rule of its own, written down at 03:50 UTC, and missed it. Of 75 questions with the date alone, about
55 practice recordings, it answered 30 rightly, as many as before, where 4 more had been asked for. Of the 67 sealed
recordings, used twice before, as many were right with the hum as before, where 3 more had been asked for, and none was
wrong. It also had a fault. Every pass of an aircraft counted as new proof of its type, and so one helicopter on tours,
five times past the microphone, made a wrong place "certain".

In the second version all passes of one aircraft are one fact. No number was counted again, and no case is treated by
itself. Its rule was written down at 13:40 UTC on the same day and changed at 13:50 after an auditor's look, before
anything was measured. Passed if, against the version before (4.6 was asked, and 4.7 searches in the same way),

1. of the 75 practice questions with the date alone, and of the other 150, at most as many right answers are lost as
gained, and not one more is located at a wrong place,
2. of 330 questions without a right answer at most 1 in 50 is located, and at most 2 more than before,
3. of the questions with a wrong day and time, about phone recordings in which helicopters pass, at most 1 in 50 is
located, and for the recording in which the fault showed luck is put at 0.1 or less in at most 12 of 72,
4. none of 66 questions about 33 recordings from phones and broadcasts is located at a wrong place,
5. a question takes at most 10 % more time,
6. of 60 questions about 30 new recordings at least 4 more are right, gained less lost, from at least 3 recordings, and
none is wrong that wasn't before.

The 30 new ones were collected for this by a separate Claude session, from 26 places. Each was picked because
helicopters can be heard in it, judged by their curves and never by asking the program. Another session ran both
versions on them, and an auditor counted. The author of the change got the totals only.

**Passed, all six.** 1. From the date alone 30 are right, as many as before (1 gained, 1 lost), and of the others 69
after 66 (4 gained, 1 lost). None is wrong. 2. 2 are located, after 3. 3. None of 350 is located, and luck was put at
0.1 or less in 4 of the 72. 4. None is wrong, and one recording is located at the right place both times, which it
never was before. 5. 0.9 % more time. 6. 26 are right after 21: 7 gained from 4 recordings, 2 lost from one, and none
wrong.

**Then the table of the aircraft was checked, and all of it asked again.** 63 of its 86 rows had come from general
knowledge. How they would be checked, and when a row changes, was written down first: because of a source, never
because of a recording. Helpers who didn't see the program's numbers looked up every type in type certificates,
handbooks and what pilots write, and the auditor read all of it against a table of its own. The last 11 doubtful types
were looked up by the author and three rows by the auditor, who both knew the numbers. 65 of the 136 types stayed as
they were and 71 changed, many of them by a hair. With the table frozen, the same questions were asked under the same
six marks.

One row was mended after that had begun, and everything was started again. The propeller with five blades had been taken
from the Piper Meridian, because the Piper M600, which can have it, has a type code of its own. Then the auditor saw
that two passes under the Meridian's code at known places didn't fit the table. The flight archive showed why: it lists
nearly every M600 under that code, so the row came back. The sound had pointed to it, the archive's list and the maker
decided. The answers so far were put aside and not used. Seen of them had been that none of the 100 questions with a
wrong day and time was located, and how far the leads of the first eight practice questions had moved.

**Passed again, all six.** 1. From the date alone 30 are right, as many as before (1 gained, 1 lost), and of the others
70 after 66 (5 gained, 1 lost). None is wrong. 2. 2 are located, after 3. 3. None of 350 is located, and luck was put at
0.1 or less in 2 of the 72. 4. None is wrong, and the same recording is located at the right place both times. 5. 2.0 %
more time. 6. 26 are right after 21: 5 gained from 4 recordings, none lost, and none wrong. Luck alone makes it 4
recordings to none in 1 of 16 cases. The right place's lead over the next one grew by 6.0 points on average (standard
error 1.2), at 17 of 20 recordings.

At 7 of the 285 questions of 1. and 6. the checked table decided whether the right place is named: 4 more, 3 fewer. On
the practice questions the notes help a little less with it, the lead of the right place grew by 1.2 points instead of
1.6. The 30 new recordings were asked for the second time, and the author knew the totals of the first. The auditor had
known since then which row had cost one of them its place, and told nobody. The look-up mended that row by itself, from
its source.
