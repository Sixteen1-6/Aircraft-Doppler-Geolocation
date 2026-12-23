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

## Three groups, never added together

| Clips | What they can show |
| --- | --- |
| 22 build recordings: Oyster Bay, TS01 to TS10, 11 of TS21 to TS44 | that it works as meant. Their answers were used to build and correct it, so they are examples, not a test |
| 13 check clips | whether it also works on recordings it was not built on |
| 27 sealed clips, TS45 to TS71 | the same, run by people without the answers. Not run yet |

## What happened since

- **The rule and the split have not changed.**
- **One look at the key too many.** At 18:52 UTC a list for all of TS21 to TS44 was printed, the 13 check clips included:
  each clip's kind, its number of fly-overs and how well its clock is known. No places and no start times. Nothing was
  tuned on it, but it should not have happened.
- **Version 3.3 on the check clips** is the code of main (commit c1deed3), run by the same person on the same questions.
  One of its 39 runs crashed (`step4_score.py`, when a single pair of flights is left). That output was opened to repair
  the crash, and the run is repeated with the repair, because an answer is a fairer comparison than a crash. The other
  outputs stay ungraded until version 4 has made its run.
