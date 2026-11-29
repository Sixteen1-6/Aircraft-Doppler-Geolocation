# How the 2026 aircraft-Doppler geolocation tools, papers and community treat jet aircraft

Research date: 2026-11-28. Method notes for the report writer:

- Code and docs of dopplertrack, dopplerprint, DOPPLERGEIST, echolocate, flyover-scrub, hermes-doppler and
  aircraftwitness were read from the local clones in `$FLYOVER_DATA/repos/` at the commits pinned in
  `third_party.json` (short hashes are in the URLs below). audio-flyover-geolocation (afg) and flyover-locate (flyloc)
  were read from the copies inside this project. doppler-locate, Espaye/aircraft-doppler, Unheard, AeroDoppler and
  cbonitz/doppler-experiments were read live from GitHub (default branch, 2026-11-28) with the `gh` CLI.
- The two arXiv papers were read in full from the PDFs (text extracted locally).
- Verbatim quotation is limited to the AircraftWitness paper, which is CC0. Everything else is close paraphrase with
  a file and line pointer, plus exact code identifiers, flags and numbers. Check the pointer before quoting a tool's
  wording in the final report.
- "Demonstrated" below means the source shows a measured result on real audio. "Asserted" means a statement with no
  data behind it. All results are self-reported by the tool authors unless stated.

## 1. Per tool: does it exclude jets, where, why, and what jet-specific features exist?

### Takeaway
Jet exclusion is a default, not a universal rule: of 14 tools and write-ups examined, 6 drop or sideline known jets
by default (dopplertrack, doppler-locate, DOPPLERGEIST, afg, flyloc, hermes tonal path), and all of those except
DOPPLERGEIST's automatic path expose a switch to put jets back; 6 keep jets in the candidate pool (echolocate,
Unheard, flyover-scrub, AeroDoppler with a small score penalty, dopplerprint which flags and down-ranks, and the
AircraftWitness reference locator); and 3 ship jet-specific detectors (hermes Lloyd's-mirror broadband, Espaye
broadband envelope, Unheard kHz fan-tone search). The reasons given are
acoustic and statistical (mostly broadband sound, kHz tones absorbed within a few km, high and fast flight, 3x more
candidate pairs), and no tool claims jets are physically impossible to use.

### Cited Findings

**dopplertrack (mjshiggins)**
- Excludes known jets by default at the data-fetch stage. README says `fetch` streams a day of adsb.lol history and drops known jets before writing the day index (README.md line 84). — [Source](https://github.com/mjshiggins/dopplertrack/blob/2d899bb/README.md)
- The pipeline strips known jets using ICAO Doc 8643 engine class from the OpenSky mirror (`doc8643AircraftTypes.csv`: Piston / Turboprop / Jet); unknown types are kept (pipeline.py lines 35 and 53; adsb.py lines 32 and 51). — [Source](https://github.com/mjshiggins/dopplertrack/blob/2d899bb/src/dopplertrack/pipeline.py)
- There is an opt-out: `fetch` has a `--keep-jets` flag (cli.py line 66). — [Source](https://github.com/mjshiggins/dopplertrack/blob/2d899bb/src/dopplertrack/cli.py)
- Stated reason: none explicit. The README defines the method as propeller-only (tones are the propeller blade-pass fundamental and its harmonics, README lines 5 to 8), so jets are out of scope by framing, not by a stated physical argument. — [Source](https://github.com/mjshiggins/dopplertrack/blob/2d899bb/README.md)
- No jet-specific feature, no jet test, and no issue or PR about jets (5 issues, 3 PRs listed on 2026-11-28; none mention jets). — [Source](https://github.com/mjshiggins/dopplertrack/issues)
- Local run in this project: 48,464 CONUS traces on 2026-09-08 became 35,427 after dropping known jets, so known jets were about 27 % of traces. — Source: local file `evaluations/dopplertrack.md` line 98 (this repository).

**doppler-locate (digitalis-p)**
- Excludes jets by default through a config key, `[search] exclude_engines = ["J", "R"]`, and says this follows the video; helicopters are kept; unknown types are kept (README lines 58 to 61 and 75 to 76). — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- Stated reason (README "Other engine types"): the physics works for any aircraft that emits a steady tone and is in ADS-B data; propeller aircraft are just the best case. Jets are left out because their sound is mostly broadband, their tones are high-pitched and absorbed over kilometres, and they usually fly high and fast. — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- It ran the jet ablation on the Oyster Bay recording (`cases/oyster_jets.toml`): with jets kept the truth still ranked 1st (67 m; score 3.662 against 3.504 for the runner-up) and the best pair involving a jet ranked 8th. Cost: 2.9x the flight pairs (3,078, of which 68 % include a jet), 12.5x the candidates, search 4x as long (305 s), 2.8x the memory (34 GB), scoring about 6x as long (480 s). — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- No issues or PRs exist on the repository. — [Source](https://github.com/digitalis-p/doppler-locate)

**DOPPLERGEIST (1337isnot1337, "Davis et al.")**
- Current policy (commit a033f83, 2026-11-22) is the strictest of any tool: search only confirmed non-jet aircraft, excluding both known jets and aircraft of unknown or conflicting type (AGENTS.md lines 139 to 141; docs/DATA_AND_SCALE.md line 14; docs/how-it-works.md line 77). — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/DATA_AND_SCALE.md)
- Where: new daily indexes keep only traces whose type codes are all piston or turbine (ingest script returns a "jet" or "unknown" status and drops the trace); classification uses ICAO type metadata from tar1090-db. — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/scripts/ingest_adsblol_day.py)
- The docs admit this is a narrower scope and that incomplete or wrong type metadata can hide relevant non-jet flights (DATA_AND_SCALE.md line 14). I found no physical reason for the exclusion stated in the current docs. — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/DATA_AND_SCALE.md)
- Its own handoff notes list as a known pitfall that the faint third event on the reference (Oyster Bay) recording best matches a CRJ9 jet, that removing every jet prevents that case from succeeding, and that the current policy also excludes unknown types (docs/HANDOFF.md lines 186 to 187). — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/HANDOFF.md)
- The policy changed over time. Early ingestion followed the video (drop known jets, keep unknown); a middle period kept all aircraft, including jets, with type as a label only; the historical Livermore run searched all aircraft types including jets, built with `--keep-jets` (docs/examples.md line 11; docs/LIVERMORE_RANKED_RUN.md lines 6 and 77; docs/MULTI_EVENT_FIXTURES.md lines 3 and 19). — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/examples.md)
- An opt-out remains for restored indexes: `scripts/index_flights.py --all-aircraft`, only for sources that retained jets and unknown types (DATA_AND_SCALE.md line 127). — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/DATA_AND_SCALE.md)
- Jet-related feature: an experimental audio classifier (background / propeller / turbofan) kept strictly outside search. On its public held-out test, jet-like precision was 66/77 = 85.7 % and recall 66/73 = 90.4 %, propeller-like precision was only 26.8 %, and one rotorcraft was labelled jet-like. The docs say it is never a reason to change the non-jet search policy. — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/experimental-aircraft-category.md)
- Issues and PRs: none is about using jets. PR #446 measures non-jet track differences across archives. — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/pulls?q=is%3Apr+jet)

**dopplerprint (Hexay)**
- Does not exclude jets. README: jets are kept but flagged because their tones are rarely visible. CONTRIBUTING.md line 33 makes it a project rule that jets are flagged and never dropped. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/README.md)
- Two soft restrictions exist in code. Tracks above 9,000 m are dropped, with a code comment that cruising jets never matter acoustically and lower jets are kept and flagged (`MAX_ALT_M = 9_000.0`, crates/dp-core/src/app/run.rs lines 35 to 36). — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/crates/dp-core/src/app/run.rs)
- Detected events with jet-like fitted speed or range are down-ranked, not dropped: a fixed penalty (weight -3.0) grows when fitted speed exceeds 150 m/s or fitted CPA distance exceeds 8,000 m. The comment says the training set has too few jet negatives to learn this. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/crates/dp-core/src/events/passlike.rs)
- The report struct carries a `jet` flag with the comment that a jet can be the source (crates/dp-core/src/app/report.rs line 140), and output text prints "jet (flagged)". — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/crates/dp-core/src/app/report.rs)
- The `tracks` subcommand has an explicit `--exclude jet,helicopter` option (crates/dp-cli/src/cmd/tracks.rs line 21), so exclusion is opt-in. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/crates/dp-cli/src/cmd/tracks.rs)
- Why keep them: its review of DOPPLERGEIST records that the faint third event matched a CRJ9, concludes jets must be kept with type as a label, and notes that this contradicts the video's jet removal (docs/research/dopplergeist_analysis.md lines 369 and 399 to 400). Its ADS-B design note says to mark jets instead of dropping them so the silence model sees the full population and a jet ablation stays possible (docs/research/adsb_data.md lines 301 to 302). — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/dopplergeist_analysis.md)
- The repository has no issues and no PRs. — [Source](https://github.com/Hexay/dopplerprint)

**hermes-aircraft-doppler-geolocation (mojomast; package `dopplergeo`)**
- Tonal path drops known jets by default (tar1090-db type table). `--include-jets` (tool parameter `include_jets`) scores known jet types against tonal events. README's reason for the default: jets rarely give tonal lines and add false matches (README lines 62 to 70). — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/README.md)
- Jet-specific feature: an opt-in broadband detector (`--broadband`, `broadband: true`, added in 0.3.0) that finds jet passes from the ground-reflection (Lloyd's mirror) multipath delay. It computes a band-limited cepstrogram (150 to 2000 Hz, quefrency 1.5 to 60 ms), Viterbi-tracks the delay, and fits tau(t) = tau_max / sqrt(1 + ((t - t_c)/T)^2) with T = CPA slant range / speed. ADS-B jets are scored for broadband events only. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/docs/broadband.md)
- Its motivation, from the docs: most close jet passes in its field and livestream recordings had no usable tonal line and were rejected by the tonal detector, but their spectrograms showed a strong ground-reflection interference pattern. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/docs/broadband.md)
- Limits it states: a broadband event gives t_c, T and tau_max but not speed and range separately (one microphone of unknown height); it needs hard flat ground, a close pass and CPA inside the recording; turning flights fail the straight-pass fit; most clips still give no broadband events (README lines 311 to 313; docs/broadband.md results section). — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/README.md)
- The method is taken from the acoustics literature it cites: Lo and Ferguson, IEEE TAES 39(1) 2003, on flight parameters from acoustic multipath delays; Lo, Perry and Ferguson, IEEE TAES 38(1) 2002, on the acoustical Lloyd's mirror effect; and Ferguson, JASA 106(1) 1999, on time-delay estimation for jet aircraft transits. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/docs/broadband.md)
- PR #4 (opened 2026-11-03, merged) is the jet thread: it introduces broadband events for jet passes without tonal lines and carries the real-recording results quoted in section 2. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/pull/4)
- Local run in this project on Oyster Bay: 33,389 aircraft kept, 13,113 jets skipped, and the broadband detector found no broadband events, so jets were never scored. — Source: local file `evaluations/hermes-doppler.md` lines 68 to 71 (this repository).

**Espaye/aircraft-doppler (`adoppler`)** (a tool not on the original list; referenced in `walkthrough/oyster_bay/README.md`)
- The main matcher is propeller-tone based. README says the matcher needs engine tones, which jets at cruise height rarely have. — [Source](https://github.com/Espaye/aircraft-doppler/blob/HEAD/README.md)
- Jet-specific feature: an experimental `adoppler jets` command (PR #1, 2026-11-16) for high-altitude jets. It matches the slow broadband rise and fall of level against high, fast ADS-B tracks, using a level model (spherical spreading, ISO 9613-1 absorption at 354 Hz, noise floor, bounded directivity), one shared clock offset searched in 1 s steps, one-to-one assignment of sounds to flights, and time-shift null, leave-one-out and bootstrap controls. — [Source](https://github.com/Espaye/aircraft-doppler/pull/1)
- A companion `adoppler classify` sorts each sustained sound into jet, prop, handling or not-aircraft by physical rules; the rules were tuned on a single recording. — [Source](https://github.com/Espaye/aircraft-doppler/blob/HEAD/README.md)
- Stated status: `jets` gives rough candidate areas and never a location estimate, has not been validated on real recordings, and never changes the main result. PR #1 says the synthetic tests show internal consistency only. — [Source](https://github.com/Espaye/aircraft-doppler/blob/HEAD/docs/method.md)
- PR #3 (2026-11-24) adds a gap-aware clock for the jets command. No issues exist. — [Source](https://github.com/Espaye/aircraft-doppler/pull/3)

**Unheard (gwendall)**
- No aircraft-type filter. The matcher sweeps every aircraft's curve over an unknown tone from 40 Hz to 2 kHz; a code comment in the matcher notes jet fan tones around 1 to 2 kHz (lib/core/match.ts line 9). — [Source](https://github.com/gwendall/unheard/blob/HEAD/lib/core/match.ts)
- Instead of a type filter it uses a range cap of about 10 km on confident answers. The status doc reasons that a jet cruising at 33,000 ft is over 10 km away even straight overhead, so it can no longer be named with full confidence whatever its score. The cap was added after a synthetic jet at 31,000 ft (14.4 km away) reached a strong but wrong score on 3 of 50 cuts. — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)
- Issue #14 (open, 2026-11-03) proposes a table of plausible tone ranges per type family, explicitly including turbofan, to narrow the search. Issue #8 describes a silent jet (JET881) borrowing part of a loud Cessna's line and scoring 8.6 against the Cessna's 12.7. — [Source](https://github.com/gwendall/unheard/issues/14)
- Jet results on real audio are in section 2. — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)

**AeroDoppler (leo-aa88)**
- Describes itself as matching weak propeller-aircraft Doppler ridges, but does not exclude jets. The scoring adds a small class prior (jets -0.4; unknown type -0.1, described as never excluded) and weights the silence penalty by aircraft class (docs/theory.md line 108). — [Source](https://github.com/leo-aa88/aerodoppler/blob/HEAD/docs/theory.md)
- No documented option to include or exclude jets, and none of its 3 open issues concerns aircraft type. — [Source](https://github.com/leo-aa88/aerodoppler)

**audio-flyover-geolocation (afg, AlanBacker)**
- Jets are not used as events by default. Default event classes for search are `prop,rotor,unknown`; jets only take part in the silence (quiet) check (references/adsb-data.md line 92; SKILL.md line 282). — [Source](https://github.com/AlanBacker/audio-flyover-geolocation/blob/HEAD/skills/en/audio-flyover-geolocation/references/adsb-data.md)
- Quiet-check thresholds by class: prop 3000 m, rotor 2500 m, unknown 3000 m, jet 2500 m slant distance (`--d-quiet`; scripts/afg/search.py line 140). — [Source](https://github.com/AlanBacker/audio-flyover-geolocation/blob/HEAD/skills/en/audio-flyover-geolocation/scripts/afg/search.py)
- Stated reason (references/physics.md line 112): jets are mostly broadband, with occasional fan tones in the kHz range that attenuate strongly with distance. — [Source](https://github.com/AlanBacker/audio-flyover-geolocation/blob/HEAD/skills/en/audio-flyover-geolocation/references/physics.md)
- Jets can be switched in: the troubleshooting list for an empty candidate funnel has, as step 3, `--event-classes prop,rotor,unknown,jet` (references/search-and-scoring.md line 173). — [Source](https://github.com/AlanBacker/audio-flyover-geolocation/blob/HEAD/skills/en/audio-flyover-geolocation/references/search-and-scoring.md)
- Its self-test includes jets only as distractors: about 70 simulated flights (45 propeller, 25 jet) plus jet noise in the recording. `countermeasures.md` does not discuss jets. — [Source](https://github.com/AlanBacker/audio-flyover-geolocation/blob/HEAD/README.md)
- No issues or PRs. — [Source](https://github.com/AlanBacker/audio-flyover-geolocation)

**flyover-locate (flyloc)**
- Default search classes are `prop,unknown` (`--classes` default, cli.py line 220); a second subcommand defaults to `prop,unknown,jet,rotor` (cli.py line 251). So jets and rotorcraft are excluded from the search by default but available by flag. — Source: local file `flyover-locate/flyloc/cli.py` (this repository; I found no separate upstream repository for flyloc).
- Classification: tar1090-db description with third character J means jet; if the type is unknown, ADS-B emitter categories A3 to A6 are treated as jet (adsb.py lines 244 to 253). — Source: local file `flyover-locate/flyloc/adsb.py` (this repository).

**echolocate (codyps; Rust, `echo-cli`)**
- No aircraft-type or jet filter in ingestion. — Source: local file `evaluations/echolocate.md` lines 19 and 129, confirmed by a grep of the clone at 6f73d98 that found no type filter.
- Its corpus deliberately includes jet stress cases: USAF Thunderbirds over the National Mall, Frecce Tricolori over Washington, and Air Force One over a stadium, plus a C-130J turboprop clip. — [Source](https://github.com/codyps/echolocate/blob/6f73d98/corpus/README.md)
- README says the news clips include jet formations and that a failed tonal detection on them can be appropriate. — [Source](https://github.com/codyps/echolocate/blob/6f73d98/README.md)

**flyover-scrub (lizTheDeveloper; countermeasure plus audit)**
- No type filter in the audit. README says each aircraft is audited separately and that jets and helicopters are tested too, though the scorer was tuned on propeller tones (README lines 75 to 76). — [Source](https://github.com/lizTheDeveloper/flyover-scrub/blob/ebeda9f/README.md)
- A code comment records that a flat null distribution once produced an absurd signal strength (about 9e8 times chance) on a jet in a real clip, which led to a guard in the scorer (audit.py line 115). — [Source](https://github.com/lizTheDeveloper/flyover-scrub/blob/ebeda9f/src/flyover_scrub/audit.py)
- No issues or PRs. — [Source](https://github.com/lizTheDeveloper/flyover-scrub)

**cbonitz/doppler-experiments (first-principles verification write-up)**
- Frames the method as propeller Doppler (blade-passage tone about 50 to 150 Hz) and sizes the data as non-jet tracks only (about 0.3 to 3 GB per CONUS day). Its synthetic world has 242 propeller flights. It does not test or discuss jets as sources. — [Source](https://github.com/cbonitz/doppler-experiments/blob/HEAD/README.md)

**AircraftWitness reference locator (nyu-kr)**
- Does not drop jets as a class. The paper's Appendix A says: "Airborne aircraft with at least four positions are kept, including unknown types. Date-only seed passes below 250 Hz never match jets." — [Source](https://arxiv.org/abs/2611.08791)
- The code maps the Doc 8643 third character to piston / turboprop / jet / electric (locator/core.py line 23). — [Source](https://github.com/nyu-kr/aircraftwitness/blob/9dacbaa/locator/core.py)

**dopplerprint's internal acoustics research note** (the most detailed written rationale found in any tool)
- It answers "are there trackable tones on turbofans?" with yes, but different: fan blade-pass frequency typically 1.5 to 3.5 kHz; TU Delft recovered N1 from more than 400 A330 flyovers by finding the Doppler-corrected fan tone and harmonics; at low fan speed the tone may be cut off, so a missing tone proves nothing. Items are tagged [S] sourced or [E] estimated by its author. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/aircraft_acoustics.md)
- Buzz-saw (multiple pure tone) noise appears at supersonic fan-tip speed in take-off and climb, radiates forward, and forms a dense comb at shaft orders (estimated 50 to 90 Hz spacing) that looks propeller-like. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/aircraft_acoustics.md)
- A320-family fuel over-pressure cavity whistle on approach is listed as an airframe tone whose frequency depends on Mach number; the note marks the often-quoted 500 to 600 Hz as unverified. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/aircraft_acoustics.md)
- Its four reasons that exclusion still holds: kHz fan tones lose 10 to 25 dB per km to absorption and so survive only near airports; N1 changes continuously so the tone is not stable; jets are usually high and fast; buzz-saw combs could be mistaken for propellers. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/aircraft_acoustics.md)
- Its estimated audibility table (tagged as estimate): piston single 6 to 12 km rural, 3 to 6 km suburban, 1 to 3 km urban; turboprop twin 10 to 20 / 5 to 10 / 2 to 5 km; helicopter 10 to 18 / 5 to 10 / 2 to 5 km; jet by fan tone only 2 to 4 / 1 to 2 / under 1 km. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/aircraft_acoustics.md)
- It notes a design consequence: a jet fan tone at 1.8 kHz, 75 m/s and 400 m sweeps about 74 Hz/s and needs a roughly 0.12 s analysis window, against about 0.75 s for propeller tones, and a 1 to 4 kHz band would be needed only if near-airport jet matching were wanted. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/aircraft_acoustics.md)
- It explains why tools exclude known jets instead of keeping known propellers: in the US registry range 81 % of registrations have a type code (engine class P 236,728 / T 26,450 / J 35,826), and 19 % are untyped. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/adsb_data.md)

### Inferences
- The jet filter serves two different purposes that the tools rarely separate: (1) acoustic prior, jets seldom leave a trackable low-frequency tone at typical range, and (2) search economy, removing roughly a quarter to a third of aircraft and two thirds of candidate flight pairs (doppler-locate's 68 % figure). Purpose 2 alone would justify the default even if jets were sometimes usable.
- Tools that started from colsto's narration (dopplertrack, doppler-locate, early DOPPLERGEIST, afg, flyloc) copied the jet filter; tools whose authors hit a jet in real data (dopplerprint, mid-period DOPPLERGEIST, Unheard, hermes) loosened or replaced it. DOPPLERGEIST then went back to a stricter policy without a documented physical reason, which looks like a precision choice.
- The filter is only as good as the type table: unknown types (19 % of US registrations by dopplerprint's count) are kept by most tools and dropped by DOPPLERGEIST. flyloc's fallback of calling emitter categories A3 to A6 "jet" will mislabel large turboprops (for example Dash 8, ATR, C-130) as jets.
- dopplerprint's 9,000 m altitude cut and Unheard's 10 km range cap are a different, purely geometric way to remove cruise traffic while keeping low jets near airports. That split (cruise jets out, low jets in) matches the acoustics note's own audibility estimate of 2 to 4 km for fan tones.

### Gaps
- "Unheard" and "AeroDoppler" code was sampled by keyword, not read end to end; a type condition elsewhere in their code is possible but none was found.
- The DOPPLERGEIST commit or issue that reversed the "keep jets" policy to "confirmed non-jet only", and its rationale, was not located (the repo has over 470 issues and PRs; only titles were scanned).
- I could not confirm upstream provenance for flyover-locate (flyloc); it appears to be part of this project's own repository.
- A tool called "geodoppler" (mentioned on a MaxIntel page) and the Sitrec implementation by Mick West (Metabunk) were not examined.

## 2. Does any tool or paper claim or demonstrate a location from a jet pass?

### Takeaway
Yes, but thinly: hermes-doppler demonstrates jet-driven fixes of 0.19 km and 0.33 km on two Manchester-approach field recordings it tuned on (and 2 of 18 held-out clips under 3 km), Unheard reports 2 of 4 real jet clips located within 70 m using fan tones above 2 kHz, and DOPPLERGEIST reports a CRJ9-matched faint event at 357 m with a non-independent clock. Every other jet data point is a failure, a low-confidence match or a cost measurement, and all of these are self-reported, small-sample and close-range (airport-approach) cases.

### Cited Findings

**Successes or partial successes (self-reported)**
- hermes-doppler, broadband (Lloyd's mirror) events, tune clips: Manchester approach field recording `man_hg0903` (75 min) went from 10.5 km error (tonal only) to 0.19 km with 27 events, 26 consistent; `man_hg0909` went from no events to 0.33 km with 4 events. Search was 15 km with a start-time tolerance of 30 s. These two clips were in the tuning set. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/pull/4)
- hermes-doppler, other tune clips with broadband on: vny_0513 15.4 to 2.95 km; ord_2H7D 15.2 to 5.9 km; jfk_rgow 10.8 to 4.6 km; ams_pb_M1Qg none to 4.6 km (1 event); crq slightly worse (1.16 to 1.55 km); three clips still gave no events. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/docs/evaluation.md)
- hermes-doppler, held-out (one frozen run, 18 clips): 11 solved, 2 under 3 km (dfw_iNsj 1.96 km from no events; lgb_0807 2.38 km), median error of solved runs 13.2 km, truth inside the padded 95 % area for 8 of 11. Tonal only had been 8 solved of 14, 1 under 3 km, median 12.1 km. Two clips regressed (7.9 to 17.2 km; 11.0 to 18.6 km), and two results flagged `ok` were about 13 km off. The authors' own reading is that on unseen clips the method still mostly fails. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/docs/evaluation.md)
- hermes-doppler synthetic check: a simulated pass at 500 m altitude, 150 m to the side, 75 m/s gave one broadband event with tau_max within 12 % and T within 20 % for microphone heights of 1.5 m and 5 m; 600 s of noise-only control audio gave 0 broadband events. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/docs/broadband.md)
- Unheard, "locate me" core (no UI): on real clips, 6 of 10 were within 1 km (median 840 m), and 2 of the 4 jets were within 70 m once fan tones above 2 kHz were searched. — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)
- Unheard, naming aircraft on real audio: two Boeing 737s were matched on tones at 0.9 to 1.9 kHz with scores 6.9 and 6.6 (below its "strong" threshold of 9); it missed a Dash 8, a 737 and an E190 (scores 4.5 to 5.5). For comparison a Bell 412 scored 12.5 and 9.9, a Cessna 172 7.9, a King Air 9.0. — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)
- DOPPLERGEIST, Oyster Bay reference recording: the faint third event's best matching track was a CRJ9 jet (hex a38237), giving 357 m from the approximate reference. Its clock was inherited from the two-propeller-event fit, so it is not an independent location. The two main events (PC-12 and King Air 350) gave 43.86 m with manual windows and a video-informed regional box. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/dopplergeist_analysis.md)
- doppler-locate detector on the same Oyster Bay recording (60 min, evaluated at the solved camera position and clock): of 8 high or medium confidence detections, two were jets, an A350 at 5.5 km and an A321neo at 3.2 km. 4 of the 8 detections matched an ADS-B pass in time, speed and distance (0.6 expected by chance). It also says it missed almost all jets. The confidence rule was tuned on this recording. This is detection of jet curves, not a jet-based location. — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- doppler-locate on a Lorain, Ohio lighthouse webcam (2.6 h): a CRJ-900 at 2.5 km matched at low confidence; the one confident match was a TBM 900 turboprop at 8.2 km (ADS-B 7.8 km). — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- Unheard on colsto's recording (no ground truth for aircraft identity): three jets (F900, E170, CRJ9) at 12.3 to 13.4 km range scored strongly enough that the range cap was set to hold them back; the doc says their pitch moved 23 to 62 %, as much as a correct aircraft's, so nothing shows they are wrong either. — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)

**Failures and null results**
- AircraftWitness blind test (360 packets, 3 locators): "No entry hits on any of the 120 packets whose closest aircraft is a jet." See section 3. — [Source](https://arxiv.org/abs/2611.08791)
- doppler-locate jet ablation on Oyster Bay: including jets did not change the answer (truth 1st at 67 m) and the best jet-involving pair ranked 8th, at 12.5x the candidates. So on that recording jets added cost and no information. — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- hermes-doppler: most livestream clips fail. 12 of 16 new tune clips and 6 of 9 new held-out clips produced no usable events; the README attributes this to commentary, gated ATC audio, high-pass filtering and compression, with jet passes appearing as broadband noise without tonal lines, even though ADS-B showed plenty of close passes. A 23 s jet clip gave 0 tonal events. — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/README.md)
- hermes-doppler 0.1.0 produced a false fit on a broadband jet roar clip with no tone; 0.1.1 added a gate that rejects it (ridge SNR z of 1.7). — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/CHANGELOG.md)
- echolocate: its jet stress clips gave nothing usable. The Frecce Tricolori and Air Force One clips (and the C-130J turboprop clip) yielded 0 event proposals; the Thunderbirds row was not read. All were ineligible for coordinate scoring because capture time and microphone position are unknown. — [Source](https://github.com/codyps/echolocate/blob/6f73d98/docs/VALIDATION.md)
- echolocate also ran a six-microphone DLR dataset in which all six channels share one jet flyover: one protocol returned no usable events and the other returned inaccurate or ambiguous positions. Its validation report concludes the current locator fails the available real-data validation. — [Source](https://github.com/codyps/echolocate/blob/6f73d98/docs/LOCAL_LOCATION_VALIDATION.md)
- Unheard on the Pathak Livermore set (40 phone recordings): 35 named for sure, 0 wrong; the misses include R21 (a jet and a Cessna 172 heard at once) and R50 (an EMB-145 about 5 km up). — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)
- Unheard synthetic false positive: with the heard aircraft removed from the data, a jet at 31,000 ft reached a strong score (9.2 to 9.5 on 3 of 50 cuts) with no tonal line found. — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)
- Espaye `adoppler jets`: no real-recording validation at all; outputs are candidate areas only. — [Source](https://github.com/Espaye/aircraft-doppler/pull/1)
- doppler-locate could not reproduce the video's single-event mode: the faint curve at about 1279 s (about 0.7 km, about 72 m/s) had no matching aircraft in adsb.lol, where the only non-jet within 8 km in that window was an R-44 at 4 km. — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)

### Inferences
- The only jet evidence with sub-kilometre error comes from recordings made close to an airport approach path (Manchester, and whatever Unheard's four jet clips were), where jets are low (hundreds of metres to about 1 km), slow and in landing configuration. No source shows a location from a cruise-altitude airliner.
- Two independent tools (DOPPLERGEIST and Unheard) associate a CRJ9 with colsto's Oyster Bay recording, and doppler-locate detects an A350 and an A321neo in it at 3 to 5.5 km. So this project's own reference recording probably contains detectable jet curves, which is direct evidence against "an airliner makes no tone", at least within about 5 km.
- There is a possible conflict about that recording's faint event: DOPPLERGEIST matches a faint third event to a CRJ9, while doppler-locate finds no matching non-jet for the video's faint single-event curve (it checked non-jets only). These may be the same curve or different ones; if the same, the video's single-aircraft example may have been a jet that a jet filter hides.
- hermes's result shows that jets can be used without any tone at all, through ground-reflection fringes. That makes "jets have no propeller tone" an argument about one detector, not about jets.
- The successes are fragile: hermes's two best cases were tuned on, Unheard's are 2 clips, and DOPPLERGEIST's has a borrowed clock. None passed a blind test.

### Gaps
- Unheard does not say which aircraft, airports or distances its "4 jets" clips involve; the status doc gives only the 2 of 4 within 70 m figure.
- I did not run or inspect doppler-locate's `cases/oyster_jets.toml` outputs; numbers are from its README.
- No source reports a controlled comparison of the same recording with and without jets at a site where a jet is the nearest aircraft.

## 3. What do the two November 2026 papers say about jets?

### Takeaway
AircraftWitness (Atallah, arXiv:2611.08791) never excluded jets in its reference locator yet recorded zero hits by any of three locators on the 120 of 360 blind-test packets whose closest aircraft was a jet; this is a post hoc, uncorrected observation on packets pre-selected by a tonal-ridge detector, not a jet-only test. Pathak, Rakestraw and Singh (arXiv:2611.12033) recorded business jets and a regional airliner among 40 passes near a general-aviation airport, but the paper does not say which types are among the eight steady passes it fits best.

### Cited Findings

**AircraftWitness (Kris Atallah, NYU; v1 dated 5 Nov 2026; CC0)**
- Framing is propeller and rotor only. Abstract: "Propellers and rotors leave Doppler curves in audio". — [Source](https://arxiv.org/abs/2611.08791)
- Headline claim about class (section 5): "At every reference hit the closest archived aircraft is a propeller aircraft or helicopter within 10 km". — [Source](https://arxiv.org/abs/2611.08791)
- The detail (Appendix G, "What makes a hit"): each test-set packet is described by the ADS-B aircraft closest to the true place. No entry (reference, dopplerprint or Unheard) hits on any of the 120 packets whose closest aircraft is a jet, or on the 197 whose closest aircraft stays beyond 10 km. The reference hits 19 of 187 packets whose closest aircraft is a propeller aircraft and 2 of 22 whose closest is a helicopter; 23 packets have no ADS-B sample. — [Source](https://arxiv.org/pdf/2611.08791)
- The paper labels these checks as post hoc and exploratory, with no correction for multiple tests. — [Source](https://arxiv.org/pdf/2611.08791)
- Class filters of the locators: the reference locator keeps airborne aircraft with at least four positions, including unknown types, and only forbids jets as matches for date-only seed passes below 250 Hz (Appendix A). dopplerprint (pinned at v0.1.0 / commit 447dbed) flags jets. Unheard (commit 55936de) has no type filter. So jets were in the candidate pool of all three entries. — [Source](https://arxiv.org/pdf/2611.08791)
- No jet-only test was run. Test packets are five-minute daytime clips in which a tonal ridge detector finds a clear falling pass, so the sample is selected for tonal sources. — [Source](https://arxiv.org/pdf/2611.08791)
- Detection falls with distance: dopplerprint's detector finds 25 of 48 proximity labels within 2 km and 122 of 631 at 5 to 10 km; a band-energy rule flags 81 % of passes within 2 km, 88 % at 2 to 5 km and 49 % at 5 to 10 km. These are not broken down by engine class in the text. — [Source](https://arxiv.org/pdf/2611.08791)
- The benchmark holds 4,020 ADS-B proximity labels within 10 km in 2,137 recordings; Figure 5 shows the aircraft mix (propeller / helicopter / jet / other) within 10 km per source as a bar chart. A label means an aircraft passed within range, not that it was heard. — [Source](https://arxiv.org/pdf/2611.08791)
- Related-work statement on the field: the open demonstrations use cases their authors chose or whose answers they knew; none measures how often the approach works with held-out truth. It lists dopplerprint, DOPPLERGEIST, Unheard and AeroDoppler (18 of 29 Livermore recordings answered, median error 391 m, self-reported). — [Source](https://arxiv.org/pdf/2611.08791)
- Overall rates, for context: best locator places clear-pass clips within 1 km at 4 of 24 new places (chance 0.57); 6 % and 8 % of 360 test packets within 1 km; on 1,600 random public recordings the locators answer at most 20 times and place at most 2. The reference found no matching flight for 241 of 360 test packets. — [Source](https://arxiv.org/abs/2611.08791)

**Pathak, Rakestraw and Singh, "Aircraft speed and height from Doppler-shifted sound and flight-track data" (arXiv:2611.12033, physics.ed-ph, 9 Nov 2026)**
- Data: a smartphone left outdoors within about 5 km of a general-aviation airport, about 40 hours over six days; 40 analysed passages at slant distances of 0.3 to 5.7 km; the harmonics used lie between about 100 and 1200 Hz. — [Source](https://arxiv.org/abs/2611.12033)
- Aircraft types (paraphrase of section 3): most were small propeller aircraft, but turboprops, business jets, a regional airliner and a helicopter were also recorded. The paper notes that periodic motion of the engine, propeller or fan can produce the harmonic series. — [Source](https://arxiv.org/pdf/2611.12033)
- Result: for the eight passages with nearly steady speed and height, the full-curve fit agrees with ADS-B typically within 3 % in speed and 12 % in height; the endpoint method reads about 19 % low in speed and 40 % low in height. Passages with changing speed or height show larger differences. — [Source](https://arxiv.org/abs/2611.12033)
- The six illustrated cases are identified by registration only (N373DF, N394FX, N413AK, N60RS, N9658K; N784MB in the method figure); the main text does not give their types, and does not report results by engine class. Recordings where wind, noise or poor spectral resolution made the ridge too hard to follow were excluded. — [Source](https://arxiv.org/pdf/2611.12033)
- The full per-passage data (audio, UTC start times, tracks) are on Zenodo (doi 10.5281/zenodo.24075029; an earlier deposit 10.5281/zenodo.23424278 is the one AircraftWitness cites). — [Source](https://arxiv.org/pdf/2611.12033)
- Third-party use of this dataset: dopplerprint's README describes it as 40 recordings with one light-aircraft flyover each; Unheard names 35 of 40 for sure and lists a jet plus Cessna overlap (R21) and an EMB-145 about 5 km up (R50) among its misses; DOPPLERGEIST's automatic discovery produced candidate groups in 36 of 40 files without claiming verified detections. — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)

### Inferences
- From the Appendix G counts, jets were the closest ADS-B aircraft in 120 of 360 blind-test packets (33 %), propeller aircraft in 187 (52 %) and helicopters in 22 (6 %). The 197 "beyond 10 km" count cuts across classes, since the class counts plus 23 no-sample packets already sum to 352. So at these Australian fixed recorders, about a third of clear tonal-pass clips had a jet as nearest aircraft and none were located.
- That zero does not show jets are unusable. The packets were chosen by a tonal detector that fired on something; when the nearest aircraft was a jet, the tone most likely came from a farther or untracked propeller aircraft, or the jet was the nearest but still beyond 10 km. The paper does not report how many jet-closest packets had the jet within, say, 5 km.
- Pathak's dataset is the best available public material for a jet test: it contains business jets and a regional airliner at 0.3 to 5.7 km with ADS-B truth and timestamps. The existing tools' results on it (Unheard's R50 miss, an EMB-145 at 5 km) are weak evidence that regional jets at 5 km slant are at or past the limit for phone audio.

### Gaps
- Figure 5 of AircraftWitness is a chart; the per-source jet share within 10 km could not be read from the extracted text. The released dataset in `nyu-kr/aircraftwitness` would give exact numbers.
- AircraftWitness gives no distance breakdown for the 120 jet-closest packets and no hit rate by class for dopplerprint or Unheard separately beyond "no entry hits".
- Pathak et al. do not state which of the 40 passes are jets or how the jet passes fitted; the Zenodo table would have to be read to answer that. I did not download it.

## 4. What did colsto's original video say about jets?

### Takeaway
By every secondary account, colsto removed known jet types from the day's ADS-B data with an ICAO type-code lookup, kept unknown types, and worked only with propeller aircraft (a PC-12 and a King Air 350); I did not find colsto stating a physical reason beyond the tone being a propeller signature, and colsto released no code or follow-up repository.

### Cited Findings
- DOPPLERGEIST's timestamped breakdown of the video: at 02:42 to 04:13 the narrator obtains a full day of ADS-B flights and removes known jet aircraft using ICAO aircraft type designators, retaining unknown types; at about 12:12 the quiet check rejects candidates with additional intervening propeller flyovers closer than the event slant ranges, described as a hearing heuristic and not a guaranteed audibility law. — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/METHODOLOGY.md)
- The same breakdown gives the video's two events: event 1 at 130 to 154 m/s and 4,300 to 7,800 m slant; event 2 at 88 to 110 m/s and 1,390 to 4,690 m slant; separation about 920 s. — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/METHODOLOGY.md)
- Replications identify the two aircraft as a Pilatus PC-12 (about 6.2 km, 137 m/s) and a King Air 350 (about 3.5 km), both turboprops. — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- doppler-locate and dopplerprint both describe "exclude known jets, keep unknown" as what the video did. — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- A Metabunk post quoting the video's description lists ICAO type-code classification for propeller versus jet types as a method step. — [Source](https://www.metabunk.org/threads/geolocation-by-aeroplane-sound-doppler-shift.15163/)
- A secondary explainer (MaxIntel, Ned Walsch, updated 2026-11-24) gives the reason as: the tone is a propeller signature, so jet types were filtered out with a type lookup table; and lists under failure modes that jets at cruise altitude leave weaker, flatter curves than low propeller traffic. Both are assertions with no data. — [Source](https://maxintel.org/aircraft-doppler-audio-geolocation-2026.html)
- Gizmodo's write-up mentions only propeller aircraft (low-frequency sounds that travel far and register when too faint to notice) and says nothing about jets. — [Source](https://gizmodo.com/a-youtuber-figured-out-how-to-find-almost-anyone-using-airplane-sounds-2000835861)
- Simon Willison's 3 Nov 2026 link post and Bruce Schneier's 6 Nov 2026 post describe "planes" generally and do not mention jets, airliners or propellers. — [Source](https://simonwillison.net/2026/Nov/3/a-sound-that-leaks-your-exact-location/)
- The video is at youtube.com/watch?v=UytYrhYLOKI (published 2 Nov 2026 per secondary coverage); the raw audio upload is a separate video (4CxVxuMVkMc). — [Source](https://github.com/1337isnot1337/DOPPLERGEIST/blob/a033f83/docs/HANDOFF.md)
- cbonitz's verification write-up notes the code was withheld and that the narration alone was enough to re-implement the method. — [Source](https://github.com/cbonitz/doppler-experiments/blob/HEAD/README.md)

### Inferences
- The jet filter in the 2026 tools descends from one design decision in one video, made for a recording whose two usable events happened to be turboprops. It was not derived from a test showing jets fail.
- colsto's kept "unknown" class means the original method already admitted some jets (untyped or anonymised aircraft), so even the original was not a strict no-jet rule.

### Gaps
- I did not watch the video or read a transcript; everything here is from replicators' notes and press. Whether colsto says anything explicit about airliners, fan tones or why jets were removed is unconfirmed.
- No colsto repository, written post or follow-up about jets was found. A 22 Nov 2026 video titled "Testing five audio countermeasures against airplane Doppler geolocation" (youtube 9A8WlXG7SK4, 4 points on HN) exists; its author and content were not checked.

## 5. What does the community discussion say about jets?

### Takeaway
Public discussion barely touches jets: across two Hacker News threads, Lobsters, 20-plus Schneier comments and a two-page Metabunk thread I found one substantive jet remark (an HN commenter saying jets fly higher with less distinct tones, making the two-propeller example contrived) and no comment from a self-identified acoustician or aviation professional on fan tones, the A320 whistle, buzz-saw noise, cruise-altitude audibility or military jets. The expert-level material on those topics exists only inside tool repositories (section 1).

### Cited Findings
- Hacker News, "I discovered a sound that leaks your exact location" (item 50344762, 34 points, 2 Nov 2026): user KeplerBoy, while calling the work impressive, doubts aircraft noise is common in casual video, calls the two-propeller-plane example contrived, and says jets are higher up with less distinct tones and that two planes in audible range is rare in most places. User mikewarot replies that a spectrogram of an old video near a small airport seemed to show Doppler curves and a propeller plane. User putlake links dopplertrack. — [Source](https://news.ycombinator.com/item?id=50344762)
- Hacker News, "Geolocation leak using plane doppler curves" (item 50340279, 102 points, 10 comments): no comment mentions jets, propellers, helicopters or altitude; discussion is about privacy, ADS-B being receivable with a cheap SDR, and electrical network frequency analysis. — [Source](https://news.ycombinator.com/item?id=50340279)
- Hacker News, TechRadar story (item 50372645, 20 points, 4 comments): discussion is only about grid-hum (ENF) analysis as an alternative. — [Source](https://news.ycombinator.com/item?id=50372645)
- Lobsters thread linked by Simon Willison: one commenter summarises the method as Doppler shifts from airplane propellers; no discussion of jets. — [Source](https://lobste.rs/s/s1btqo/this_background_sound_leaks_your_exact)
- Schneier on Security comments (6 to 11 Nov 2026): no comment mentions jets, airliners, turbofans, propellers or fan tones. Relevant limits raised: "lurker" says it only works near an air route with low enough background noise; "Privacy" notes weather and temperature change how far sound carries; Clive Robinson notes ADS-B is not carried by all aircraft (gliders, older aircraft, aircraft in war or exclusion zones). — [Source](https://www.schneier.com/blog/archives/2026/11/pinpointing-location-of-videos-from-background-airplane-sounds.html)
- Metabunk thread (2 to 5 Nov 2026): user "polites" asks whether it is a coincidence that the test used a relatively slow, low-altitude flight; "NorCal Dave" asks whether a single aircraft or a helicopter would work; Mick West reports his own 40-minute dawn recording failed to locate him, a first attempt placing him about 400 miles away, and a bug where his search capped speeds at 135 and 120 m/s while the two matching passes were about 166 and 170 m/s. — [Source](https://www.metabunk.org/threads/geolocation-by-aeroplane-sound-doppler-shift.15163/)
- Metabunk, user jjwiseman (John Wiseman, known for ADS-B work) reports his own pipeline: Ashland, Virginia webcam 43 m error (146 m fully automatic); Cornell feeder cam 215 m (267 m automatic) with matched aircraft 10 to 13 km away; wind and temperature data improved results for far-off planes. Aircraft types are not stated. — [Source](https://www.metabunk.org/threads/geolocation-by-aeroplane-sound-doppler-shift.15163/page-2)
- A small HN submission of an X/Twitter thread by @0x45o (item 50378266, 5 points, 2 comments) and a Show-style submission of dopplertrack (item 50362464, 4 points, 0 comments) drew no jet discussion. — [Source](https://news.ycombinator.com/item?id=50362464)
- Web search found no Reddit thread (r/OSINT, r/ADSB, r/aviation, r/DSP), Mastodon or Bluesky discussion of jets in this context, and no Bellingcat, GeoConfirmed, Ars Technica, The Register, 404 Media or Wired piece; coverage found was Gizmodo, TechRadar, IBTimes UK, Cybernews, Technobezz, Gadget Review, Digg and several explainer blogs, which repeat the propeller framing. — [Source](https://cybernews.com/privacy/aircraft-doppler-audio-geolocation-privacy/)

### Inferences
- The community treats "propeller aircraft only" as given because the video said so; nobody in the public threads challenged it with acoustics, and nobody defended it with acoustics either. The claim that an airliner makes no usable tone is folk consensus, not a tested community finding.
- Mick West's speed-cap bug (true passes at 166 to 170 m/s, about 320 to 330 kt) suggests his matching aircraft were fast turboprops or jets, which a propeller-speed prior or jet filter would have excluded. That is an inference from speed alone; he does not name the types.
- The KeplerBoy remark and the "lurker" and "polites" remarks all point at the same practical objection: outside general-aviation corridors, the nearest aircraft is usually a jet. AircraftWitness's 33 % jet-closest share (section 3) is the only number attached to that objection.

### Gaps
- Reddit, X/Twitter, Mastodon and Bluesky are poorly indexed by the search tool used; absence of results is weak evidence that no discussion exists. The @0x45o X thread was not readable.
- YouTube comments on colsto's video (likely the largest discussion venue, and the likeliest place for pilots and acousticians to weigh in) were not accessible.
- The Hackaday article suggested by search snippets (around 9 Nov 2026) could not be located on the date archive page, so its comment section was not read.
- No comment from anyone with stated acoustics or aviation credentials about A320 whistle, buzz-saw noise, cruise-altitude audibility or military jets was found anywhere. The only military-jet material is echolocate's untested stress clips (Thunderbirds, Frecce Tricolori) and Schneier commenters' point that military aircraft are often absent from ADS-B.

## 6. Hard physical limit or convenient default?

### Takeaway
The sources support "convenient default with a real acoustic basis at long range", not "hard physical limit": jets do emit trackable tones (fan tones around 1 to 3.5 kHz, buzz-saw combs, airframe whistles) and broadband ground-reflection fringes, several tools have matched jets within about 5 km, and the stated reasons for exclusion are range, tone stability and candidate count. What the evidence does support is that cruise-altitude jets (over about 9 to 10 km slant) are unusable with current detectors.

### Cited Findings
- doppler-locate states the principle directly: the physics works for any aircraft emitting a steady tone that is in ADS-B data, and propeller aircraft are the best case, not the only case. — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- dopplerprint's acoustics note says turbofans do have trackable tones and gives four practical reasons for excluding them anyway (absorption of 10 to 25 dB/km at kHz, drifting N1, high and fast flight, buzz-saw confusion with propellers), with an estimated fan-tone audibility of 2 to 4 km in quiet rural settings and under 1 km in urban ones. — [Source](https://github.com/Hexay/dopplerprint/blob/c271b82/docs/research/aircraft_acoustics.md)
- Three tools draw the line by geometry and not by engine class: dopplerprint drops tracks above 9,000 m; Unheard caps confident answers near 10 km range, noting a jet at 33,000 ft is beyond that even overhead. — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)
- Espaye's method notes say air absorption (under 1 dB/km at 125 Hz, more at 1 kHz) leaves a jet at cruise height strongly low-passed, which is why its jet screen uses the slow broadband level envelope and not tones. — [Source](https://github.com/Espaye/aircraft-doppler/blob/HEAD/docs/method.md)
- Measured jet matches exist at short range: 737s on 0.9 to 1.9 kHz tones and 2 of 4 jet clips located within 70 m (Unheard); A350 at 5.5 km and A321neo at 3.2 km detected, CRJ-900 at 2.5 km at low confidence (doppler-locate); CRJ9 at 357 m error with borrowed clock (DOPPLERGEIST); Manchester approach at 0.19 and 0.33 km using no tone at all (hermes). — [Source](https://github.com/gwendall/unheard/blob/HEAD/docs/STATUS.md)
- The cost of including jets is quantified once: 2.9x flight pairs, 12.5x candidates, 4x search time, 2.8x memory on one CONUS day (doppler-locate). — [Source](https://github.com/digitalis-p/doppler-locate/blob/HEAD/README.md)
- In this project's own runs on 2026-09-08, known jets were 13,037 of 48,464 CONUS traces (27 %) for dopplertrack and 13,113 of 46,502 aircraft (28 %) for hermes. — Source: local files `evaluations/dopplertrack.md` line 98 and `evaluations/hermes-doppler.md` line 71 (this repository).
- The one blind measurement found zero hits where a jet was the closest aircraft (0 of 120), with jets in the candidate pool. — [Source](https://arxiv.org/pdf/2611.08791)
- Classical acoustics precedent cited by the tools is jet-specific and predates 2026: Ferguson (JASA 1999) on time-delay estimation for jet aircraft transits and Lo and Ferguson (IEEE TAES 2003) on flight parameters from multipath delays. The propeller precedent every tool cites is Ferguson (JASA 92(3), 1992). — [Source](https://github.com/mojomast/hermes-aircraft-doppler-geolocation/blob/14b4b0c/docs/broadband.md)

### Inferences
- A defensible statement for the report: "Excluding jets is the default in about half the tools, inherited from the original video. It is justified at cruise altitude and by search cost, but it is not a physical limit; at least four independent tools have matched jets within roughly 5 km, and one locates from jets without any tone."
- For an evaluation, the informative variable is slant range and band, not engine class. A fair jet test would use recordings within about 5 km of an approach or departure path, search 1 to 4 kHz with a short window (about 0.1 s) for fan tones, and try a Lloyd's-mirror detector for toneless passes.
- Tools that drop jets before the search cannot use them even for the quiet (silence) check; afg and dopplerprint keep jets for that purpose, which is the more defensible design because a close, loud jet that was not heard is evidence against a candidate location.
- Because unknown types are usually kept, a "no-jet" search already contains untyped jets; a result that matched an unknown-type aircraft should be checked for being a jet before concluding anything about the filter.

### Gaps
- No 2026 tool or paper was found that explicitly targets airliners with a fan-tone tracker and reports blind accuracy; Unheard's above-2 kHz search is the closest and reports 4 clips.
- The acoustic figures in dopplerprint's note (absorption per km, audibility ranges, fan-tone frequencies) are its author's compilation with many items marked as estimates; they were not checked against the primary NASA, TU Delft or ISO sources here. Another researcher covering the acoustics literature should verify them.
- The Espaye absorption figures come from a line of its method notes that was read only in part (the 1 kHz value was cut off); confirm in `docs/method.md` section 8 before using a number.
- Whether Espaye's main tonal matcher filters jets by ADS-B type was not checked; only its `--classified` audio-based selection was seen.
- Nothing was found on military fast jets as sources (afterburner or high-speed passes), beyond their frequent absence from ADS-B.
