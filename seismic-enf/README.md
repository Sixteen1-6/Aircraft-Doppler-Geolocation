# seismic-enf: US grid frequency from public seismometers

The US power grid's frequency is never exactly 60 Hz. It drifts by a few hundredths of a hertz as supply and
demand shift, the same at every outlet on one grid. A recording that picks up mains hum carries that drift,
so matching it against a log of the grid frequency can date the recording to the second
(electrical network frequency, ENF). Britain, the Nordic grid and Continental Europe publish such logs.
The US grids do not: the University of Tennessee's FNET/GridEye archive is by request only.

Many seismometers also pick up 60 Hz hum, by accident, and their data are public and GPS-timed.
This tool rebuilds a second-by-second grid-frequency log for the **Eastern, Western or Texas grid at any
past time** (together, all of the continental US) from those stations, with no account and nothing chosen by hand:

1. **Find** every vertical seismometer channel that was recording on that grid at that time
   (EarthScope's federated catalogue, which also routes to SCEDC, NCEDC and other data centres).
2. **Probe** up to 1,200 of them with 10 minutes of data each and keep the ones whose 60, 120 or 180 Hz line
   is clear and wanders like a grid (a line pinned at exactly 60.000 Hz is local electronics, not the grid).
3. **Download** the best 30 (one channel per station) for the whole span, plus 30 minutes either side.
4. **Agree**: the largest group of stations that track each other (r at least 0.7 over the whole span) becomes the
   core. If there is none, stations that a caller names because they agreed on other days may form it with 0.5: in the
   noise of the day even good ones fall short. Every station is then checked against the core, in 10-minute windows, and
   only counts inside a run of three passing windows. Per second, the weighted median of the agreeing stations is the
   answer.
5. **Write** `GRID_start_end.csv.gz` (`time_utc,f_hz,n_sources,spread_mhz,quality`), a JSON summary, and
   `.tracks.npz`: every station's own 1 s track, so the record can be rebuilt offline with `recheck`
   (see [DATA.md](DATA.md) for what is kept where and the December archive-access change).

This is the approach of [Provenance](https://github.com/jdak907/provenance) (MIT, Jeff Dumps), which built
a Western reference from 16 hand-picked stations and found Texas and Eastern unusable. What is new here:
automatic station discovery for any grid and time, seeding the agreement check from mutually agreeing
stations (so it works when most candidates are look-alikes), any time span instead of whole days, and a
`match` command that dates a recording against the result.

## Accuracy, graded against independent logs

Graded against De Din, Carta and Hartmann's 1 s, GPS-timed grid logs
([Zenodo 10.5281/zenodo.17366693](https://doi.org/10.5281/zenodo.17366693), CC BY 4.0) and, for Texas, Jumar
et al.'s power grid frequency database ([OSF by5hu](https://osf.io/by5hu/), same `Time;f60;QI` format). Neither day was used
to tune anything here or, as far as its docs say, in Provenance.

| Grid | Span (UTC) | Channels on grid | With hum | Agreeing (median) | Coverage | r | RMS error | Timing |
|---|---|---|---|---|---|---|---|---|
| Western | 2024-06-20 18:00–20:00 | 6,760 (1,200 probed) | 103 | 17 | 100 % | **0.995** | **1.6 mHz** | 0 s |
| Eastern | 2023-06-25 18:00–20:00 | 1,192 (1,123 probed) | ~95 | 12 | 100 % | **0.9965** | **1.4 mHz** | 1 s |
| Texas | 2019-05-15 18:00–20:00 | 174 | 30 | 4 | 100 % | **0.9985** | **0.8 mHz** | 0 s |
| Texas (night) | 2019-05-21 06:00–08:00 | 174 | ~14 | 3 | 100 % | **0.9985** | **1.3 mHz** | 1 s |

- Wrong-day control: the Eastern record against the true log for the same hours one and two days away gives
  r = −0.08 and −0.01. Only the right day matches.
- Each run took about 7 minutes on 4 cores, almost all of it downloading.
- **Texas** was graded against the Jumar et al. Texas logs (OSF by5hu, `US_TX01` and `US_TX02`, May 2019),
  which Provenance had not used (its Texas stations did not agree). The 2019 core is thin: 3-4 stations, three
  of them in a temporary Dallas array (`ZW`). For 2026 there is no independent Texas log; on 2026-09-08,
  76 of 269 Texas channels carried hum, 9 agreed (mostly Midland Basin: `TX`, `HZ`, `4O`), and the record
  correlated at only 0.06 and 0.05 with the Eastern and Western records, as separate grids should.
- Two days are a start, not a benchmark. Expect gaps where few stations carry hum (nights and weekends
  have not been checked separately).

## Oyster Bay: dated from its hum alone

colsto's Oyster Bay recording (2026-09-08, Eastern grid) carries a clear mains line at 360 Hz, the sixth
harmonic (96 % of seconds). The Eastern record for 19:00–22:30 UTC that day was rebuilt from 12 agreeing
stations, then `match` searched every start in that span (9,001 candidates) without being told the answer:

| | Best start (UTC) | r | Runner-up r (> 60 s away) |
|---|---|---|---|
| **Right day's record** | **20:17:29** | **0.79** | 0.32 |
| Control: Eastern record, 2023-06-25 | 18:24:03 | 0.40 | 0.35 |
| Control: Western record, 2024-06-20 | 19:00:00 | 0.11 | 0.09 |

The start found earlier from the aircraft fly-overs and ADS-B (`walkthrough/oyster_bay/` on branch `claude/brave-feynman-7p9bbw`) is 20:17:30, so
two independent methods agree to within a second. With the whole day searched (82,801 starts, both
grids) the answer is the same: Eastern, 20:17:29, r 0.79, best
other start 0.35, best Western start 0.42. Caveats: the date was given, not a blind search over days; and the controls show `z_vs_other_starts` alone can look
respectable on a wrong record (3.4), so judge a match by the gap between `r` and `runner_up_r`.

Files: `results/` holds the three rebuilt records with their station tracks, JSON summaries, the two grades and
the match. An earlier trial on a branch that was never merged used this as the pipeline's step 0: on Oyster Bay the
hum's clock cut 3,056 candidate flight pairs to 2, and the pipeline located the true pair 0.12 km off. Today
[`sound-cues/`](../sound-cues/README.md) builds on these logs to date a recording and to guide the search.

## Install and run

Python 3.10+, `pip install -r requirements.txt` (numpy, scipy). `match` also needs ffmpeg.

```bash
cd seismic-enf
```

```bash
python -m seismic_enf rebuild --grid US-EAST --start 2026-09-08T19:00 --end 2026-09-08T22:30
```

```bash
python -m seismic_enf match recording.webm out/US-EAST_20260908T1900_20260908T2230.csv.gz
```

```bash
python -m seismic_enf compare out/US-WEST_20240620T1800_20240620T2000.csv.gz "zenodo/Grid Frequency Data.zip::Grid Frequency Data/US Western Interconnection/US_western_interconnection.csv" --truth-format zenodo
```

`recheck RECORD.tracks.npz RECORD.csv.gz` rebuilds a record from its saved tracks with no network.
`discover --grid US-WEST --at 2024-06-20T18:00` runs only the scan and lists the hum-carrying channels.
What each station gave is cached in `~/.cache/seismic-enf` (or `$SEISMIC_ENF_CACHE`), so a rerun of the same span
takes seconds. A station is asked again if one of its downloads failed; `failed_downloads` in a record's JSON counts
them. Keep `--workers` at 6 or lower: these are shared public services.

## What `match` reports

It decodes the recording to 2 kHz, tracks every harmonic of 60 Hz up to 480 Hz and uses the clearest
(rectifiers and LED drivers often put more hum at 120, 240 or 360 Hz than at 60 Hz). It then slides the
track along the record and reports the best start time, its correlation `r`, the best correlation at any
start more than 60 s away (`runner_up_r`) and how many standard deviations the best start stands above all
others (`z_vs_other_starts`). Treat a match as real only when `r` clearly beats `runner_up_r` (on
Oyster Bay, 0.79 against 0.32; on wrong records the two were within 0.05). A recording without grid hum
still produces a "best" start. A synthetic 20-minute clip with a faint 360 Hz hum that
followed the Western record was placed 1 s from its true start (r 0.85 against a runner-up of 0.30).

## Limits

- **Archive access may change.** EarthScope announced that archive downloads need a free account from
  15 December 2026 [VERIFY]. If requests start failing with HTTP 401/403, create an account and set
  `SEISMIC_ENF_TOKEN`; it is sent as a bearer token [VERIFY the scheme EarthScope adopts].
- **Grid borders are drawn coarsely** (`grids.py`). Stations near a seam are left out; the agreement check
  rejects any that are on the wrong grid anyway.
- **A grid log dates hum, not places.** ENF says which grid and when, never where on the grid.
- Raspberry Shake stations (network AM) are excluded: their licence forbids redistributing the data.

## Data credit

Seismic data come from the public FDSN archives of each network used; each run's JSON lists the networks
(`networks_used`). Cite each network's DOI (see [FDSN network codes](https://www.fdsn.org/networks/)) when
you publish results built from them. The grading logs are CC BY 4.0: credit De Din, Carta and Hartmann.

## Licence

MIT. `mseed.py` is copied from Provenance and the tracker and agreement rules are adapted from it; see `LICENSE`.
