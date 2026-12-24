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

## Three groups, never added together

| Clips | What they can show |
| --- | --- |
| 22 build recordings: Oyster Bay, TS01 to TS10, 11 of TS21 to TS44 | that it works as meant. Their answers were used to build and correct it, so they are examples, not a test |
| 13 check clips, set aside | whether it also works on recordings it was not built on. Not a blind test: some facts about them were seen (below) |
| 27 sealed clips, TS45 to TS71 | the only blind test: run by others, who don't have the answers. Not run yet |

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
