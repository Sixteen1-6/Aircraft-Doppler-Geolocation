# TS02, v3.1 with no clock, plus the shared-clock rerank: graded summary (redacted)

Graded on 2026-11-29, after the verdicts were committed in `37e5d91`
(`TS02_pipeline-v3.1-shared-rerank/RUN.md`). Following `main`'s rule for dev-data summaries, this file has no
aircraft identifiers, site coordinates or absolute times. The grading used only TS02's entry from the historical
key and the suite's `grade.py`.

## Result

| Rule | Verdict | Error of its answer | Outcome |
|---|---|---:|---|
| v3.1 alone | ambiguous (3-way tie) | 2,838 km (first tied finalist) | no answer claimed: **correct abstention** |
| v3.1 + shared-clock rerank | located, finalist #24 | 2,740 km | **confident wrong answer** |

None of the 25 finalists was the right answer. The closest was 109 km from the site, and no finalist's anchor
pair used any of the clip's real aircraft.

## Where the right answer was lost

- **Flyover picks were correct.** E1 and E2 match two clearly heard real passes, at about 1961 s and 2257 s. H1
  falls where two real planes passed 15 s apart (about 965 s and 980 s).
- **Pairing and the quiet check passed it.** The true E1 + E2 pair is among the 26,676 pairs and the 20,673 after
  the quiet check, with no quiet violations.
- **The first scoring pass cut it.** The true pair's best spot was 78 m from the site, with an audio score of
  18.13 dB. That put it **594th of 20,673**. Only the top 100 pairs go to the fine pass, where the best score was
  21.67, the 40th 19.79 and the 200th 18.99. The true pair never reached the 168 refined hypotheses, so neither
  final ranking could choose it.
- **Fitted speeds were close.** The straight-pass fits overestimate E1 at 79 m/s against 74 m/s true, and E2 at
  55 m/s against 49 m/s true.

## What this shows about the rerank

- **The luck screen can pass a pool that holds no right answer.** It asks whether other answers would reach
  the top score by luck, not whether the top answer itself is right. Here 5 of 480 wrong-time samples from other
  groups reached the top score, giving E[others] 0.299, under the 0.5 limit. So it said "located".
- **A possible extra check, fitted after seeing TS02:** the top answer's own wrong-time samples reached its real
  score at a rate of 2/21. On TS01 the rate was 1/20, the lowest possible. A rule that also required the
  lowest possible own-luck rate would have abstained here and still located TS01. It was fitted to these two
  clips, so it can only be tested on new clips.
- **Scorecard so far: two clips, one each way.** TS01 was correct but is development data that the scorer was
  designed on. TS02 was wrong and is the first clip the scorer was not designed on. The worst outcome, a
  confident wrong answer, happened on the first clip that counts.
- **Main problem: early loss.** TS02, like Blind1, loses the right pair at the coarse audio-score cut. A late
  reranker cannot fix that.
