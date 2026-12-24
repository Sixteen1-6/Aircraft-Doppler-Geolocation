# Test cases

Two files, kept apart so that a run cannot see the answer:

- `cases.json`: what a run may know about each recording (source, checksum, date, credit, licence).
- `truth.json`: the true place of each recording. Only the grader (`birdloc/grade.py`) opens it.

`python -m birdloc run-cases` starts one `locate` process per case and gives it the 48 kHz mono WAV and the date,
nothing else. The WAV is made by `fetch-case` with all metadata stripped, under a name that is only the case id.

How the cases were chosen, the caveats of each one and the terms of each source are in the sections "Selection",
"Caveats" and "Sources and terms" below.

The manifest's URLs, credits and species lists, and this README, do name places and birds. None of that reaches
`locate`: the blinding is in what the process is given, not in what the manifest hides.

## `cases.json` (`"schema": "birdloc.cases/1"`)

`cases` is a list, in the order the cases are run and graded. Each entry:

| Field | Meaning |
|---|---|
| `id` | Opaque id, letters and digits only (`BL01`, `BL02`, ...). No species, place or recordist in it: it becomes a file name. |
| `source_name`, `source_id` | The archive and the recording's id there. |
| `source` | Either `{"kind": "url", "url": "https://..."}` for a direct file, or `{"kind": "zip_member", "zip_url": "https://...", "member": "path/in/the/zip", "member_crc32": "1a2b3c4d", "member_bytes": 123456}` for one file inside a large remote archive (read with HTTP range requests; the archive is never downloaded whole). Use version-pinned file URLs. |
| `fetch` | How the file is fetched, in words. |
| `page_url` | The human-readable page of the recording (or the record's DOI link). |
| `bytes` | Size of the source file in bytes. |
| `sha256` | SHA-256 of the source file (for a zip member: of the extracted bytes), computed from the file as downloaded when the manifest was made. |
| `ext` | Extension of the source file with the dot, lower case (`.mp3`, `.wav`, `.flac`, `.m4a`). |
| `format` | Codec, sample rate and channels of the source file (ffprobe). |
| `date` | Recording date, `YYYY-MM-DD`. The only thing besides the audio that `locate` is given. |
| `local_time` | Local time of day as the source gives it, when known. Not given to `locate`. |
| `duration_s` | Length in seconds of the audio that is used. |
| `clip_s` | Optional. Only this many seconds from the start of the source file are used (the WAV is cut to it); `source_duration_s` is then the length of the whole file. |
| `credit` | Recordist or rights holder, as the source asks to be credited. |
| `licence`, `licence_url` | Licence name and link. |
| `obtained`, `fetched` | Whether the file was obtained when the manifest was made, and on which day. A case that cannot be fetched stays in the list with `obtained: false` and the exact error text in `not_obtained_error`; it is never replaced silently. |
| `species_listed`, `species_listed_note` | The species the source lists, in the source's own names. For information only: compared with the accepted species after grading, never given to `locate`. |
| `notes` | Free text: caveats of the recording. Kept free of place names. |

The loader refuses an entry that has a `truth`, `lat` or `lon` field.

## `truth.json` (`"schema": "birdloc.truth/1"`)

`truth` maps a case id to `{"lat": 40.0, "lon": -75.0, "uncertainty_km": 1.0, "precision": "how fine the source's
point is", "provenance": "where this came from", "use": "for grading only"}`. `uncertainty_km` is a judgement of
how far the microphone may have been from the point. The grader does not use it (a grid cell is about 25 km
across); it is there for the reader. A run folder with no entry here makes `grade-cases` stop with an error; a
case is never skipped silently.

## Commands

```
python -m birdloc fetch-case all          # download, check size and SHA-256, make <id>_48k_mono.wav
python -m birdloc run-cases               # date-known mode, every case
python -m birdloc run-cases --no-date     # date-unknown mode: the date is not passed on
python -m birdloc grade-cases RUNS_DIR --out OUT_DIR [--paired DATE_KNOWN_RUNS_DIR] [--maps]
```

A download whose size or SHA-256 does not match is kept as `<file>.rejected`, the case is reported as
"not obtained", and the manifest is never changed by the code.

## Selection

The 14 cases come from a list of 57 candidate recordings that were found and checked on 2026-11-28, before any
of them was run. Each candidate has a public page, a coordinate, a date, a stated licence and a file that can be
fetched without an account. The list was made by one search and re-checked by a second, independent one (page
fields, coordinates against the US Census geocoder, file sizes, licences). Nothing was listened to and no
classifier was run on any candidate before the test set was fixed, so no case was chosen for how well the tool
does on it.

Twelve cases are the set the search recommended for balance: each of eight regions, all four seasons with winter
over-represented on purpose (winter is the hard season for a bird cue), two cases in one state, three kinds of
source, four file formats, and one deliberately weak case (BL08, a phone clip of one widespread species). Two
more were added as harder cases with no species list at the source: BL13 (birds with military jets overhead)
and BL14 (plain ambience from the Great Plains).

| id | source id | region, state | date | season | length | format | licence |
|---|---|---|---|---|---|---|---|
| BL01 | xeno-canto XC1067093 | Southeast, Tennessee | 2024-10-26 | autumn | 457.6 s | WAV | CC BY-NC-SA 4.0 |
| BL02 | xeno-canto XC70215 | Southeast, Tennessee | 2011-01-16 | winter | 115.4 s | MP3 | CC BY-NC-SA 3.0 |
| BL03 | Zenodo 7079380, `SSW_010_20170225_140017Z.flac` | Northeast, New York | 2017-02-25 | winter | first 600 s of 3600 s | FLAC | CC BY 4.0 |
| BL04 | Zenodo 4656848, `Recording_2_Segment_05.mp3` | Northeast, Pennsylvania | 2018-05-08 | spring | 300.0 s | MP3 | CC0 1.0 |
| BL05 | xeno-canto XC397765 | Southeast, Georgia | 2018-01-04 | winter | 392.9 s | MP3 | CC BY-NC-SA 4.0 |
| BL06 | xeno-canto XC493655 | Midwest, Michigan | 2019-07-11 | summer | 362.9 s | MP3 | CC BY-NC-SA 4.0 |
| BL07 | xeno-canto XC777673 | Great Plains, Kansas | 2022-06-19 | summer | 115.9 s | MP3 | CC BY-NC-SA 4.0 |
| BL08 | iNaturalist observation 260001759 | Great Plains, Kansas | 2025-01-29 | winter | 79.8 s | M4A (AAC) | CC BY 4.0 |
| BL09 | xeno-canto XC1070496 | Southwest, Arizona | 2026-01-03 | winter | 105.0 s | WAV | CC BY-NC-SA 4.0 |
| BL10 | xeno-canto XC313529 | Rockies, Colorado | 2016-04-21 | spring | 349.0 s | MP3 | CC BY-NC-SA 4.0 |
| BL11 | xeno-canto XC592713 | California | 2020-10-03 | autumn | 183.0 s | MP3 | CC BY-NC-SA 4.0 |
| BL12 | xeno-canto XC1073376 | Pacific Northwest, Washington | 2026-01-17 | winter | 132.9 s | MP3 | CC BY-NC-SA 4.0 |
| BL13 | Internet Archive `aporee_27256_31407` | Pacific Northwest, Washington | 2015-02-19 | winter | 146.2 s | MP3 | CC BY-NC-ND 3.0 |
| BL14 | Internet Archive `aporee_38588_44101` | Great Plains, Oklahoma | 2013-05-11 | spring | 420.8 s | MP3 | Public Domain Mark 1.0 |

Coverage:

- Season: winter (December to February) 7, spring 3, summer 2, autumn 2.
- Region: Southeast 3, Great Plains 3, Northeast 2, Pacific Northwest 2, Midwest 1, Southwest 1, Rockies 1,
  California 1.
- Sites: two pairs of cases are less than 200 km apart (BL01 and BL02; BL12 and BL13), so the grader counts 12
  site clusters, not 14 independent places.
- Not covered: the Gulf coast, Florida, Texas, the northern Plains and New England; night recordings;
  recordings with no birds at all; anything outside CONUS (outside the search area by design). Fourteen cases
  is a small sample. It can show that the cue works or fails on these recordings, not how often it would on
  others.

Credits (also in `cases.json`): BL01 Larry Joseph; BL02 Mike Nelson; BL05 Russ Wigh; BL06, BL07 and BL10 Sue
Riffe; BL09 Scott Crabtree; BL11 Denise Wight; BL12 Greg Irving (all xeno-canto, with the XC number above);
BL03 Kahl, Charif & Klinck (2022), doi:10.5281/zenodo.7079380; BL04 Chronister, Rhinehart, Place & Kitzes
(2021), Ecology, doi:10.1002/ecy.3329, data doi:10.5061/dryad.d2547d81z; BL08 (c) Robert Hoard, some rights
reserved (CC BY), iNaturalist; BL13 Steven Rowell and BL14 Felix Blume, radio aporee ::: maps on the Internet
Archive.

## Caveats

For all cases:

- Whether birds are audible was not checked before the run: the files were probed for size, container and
  length only. "Species listed" is what the source says.
- xeno-canto species lists are whatever the recordist chose to enter as "background" species, so a species the
  tool hears and the list lacks is not necessarily a mistake. The names follow the IOC list (for example
  "Northern Raven", "Common Pheasant"), not the eBird/Clements names of the BirdNET labels. The comparison with
  the accepted species goes by exact scientific name (xeno-canto, iNaturalist) or exact English name (the two
  Zenodo sets). Every name listed for these 14 cases matches one label of the identifier exactly, so no synonym
  table was needed. The comparison is for information only.
- The acoustic model was trained largely on xeno-canto and similar archives. Its species identification on the
  nine xeno-canto cases is probably better than on recordings it has never seen. That does not leak the place.
- Coordinates are far finer than the tool can resolve (0.25 degree cells, about 25 km), except where noted.
- Dates are the source's. The date is the only thing besides the audio that the tool is given, so a wrong date
  at the source would hurt the date-known mode. None of the 14 has a known date error.

Per case:

- **BL01**: a triggered AudioMoth recording (frequency trigger at 5.0 kHz, 1 s minimum trigger duration; the
  file name ends in `T`). The 457.6 s are probably triggered pieces joined together, not continuous time. Fine
  for species; not for anything that depends on timing. The recorder's own remark confirms the clock: 08:20:00
  on 26/10/2024, UTC-5.
- **BL02**: aimed at one species (wintering Sandhill Cranes, about 7,000 counted that day) with three others in
  the background. It is from xeno-canto's bird set, not its soundscape set. The page names the focal species
  *Antigone canadensis*; the GBIF backbone, and the first notes on this case, call it *Grus canadensis*. The
  page writes the time as "9:15am".
- **BL03**: the source is a one-hour FLAC; the case is its first 600 s, cut by `clip_s` when the WAV is made
  (`bytes` and `sha256` are those of the whole 91.6 MB member). Recorded on 25 February with early migrants
  among the annotated species (Red-winged Blackbird, Common Grackle, Canada Goose), so "winter" is a calendar
  label and the species mix leans to early spring. The annotations also hold an unknown label (`????`). The
  coordinate is one point for the whole dataset; about 30 recorders stood within roughly 1 km of it.
- **BL04**: **the coordinate is not from the dataset.** The dataset says "Powdermill Nature Reserve, Rector,
  PA" and gives no coordinates anywhere (README, Dryad metadata, Zenodo `locations`). 40.160, -79.272 is the
  reserve's position as a web search summary reports it from the Carnegie Museum of Natural History page; the
  checker did not open that page. Wikipedia gives about 40.158, -79.269. The reserve covers about 9 km2 and the
  recorder's place inside it is unknown, so this case carries a tolerance of 5 km instead of 1 km. With 25 km
  grid cells this does not change the grading. The MP3 is 44.1 kHz although the README says the recordings were
  sampled at 32 kHz. The local time (05:52 EDT) follows from the README: the recording began at 05:32 and this
  is the fifth consecutive five-minute segment.
- **BL05**: recorded at a group of feeders with running water in the left channel, on a rare snow day.
- **BL06**: the page's locality text says Kent County; the point falls in Ionia County, inside the same state
  game area. Tolerance 2 km.
- **BL07**: short (116 s). The page writes the time as "6:33".
- **BL08**: a deliberately weak case: an 80 s phone clip (AAC) of one widespread species (Mourning Dove), heard
  at about 20 s and 76 s according to the observer. The tool is expected to say it has no usable cue. In the
  iNaturalist response the observation's own `geoprivacy` field is null; it is `obscured: false` with
  `taxon_geoprivacy: open` and a positional accuracy of 8 m.
- **BL09**: the page gives 09:00, the file name 08:48:05; the date agrees. "Trimmed and normalized" by the
  recordist. 24-bit stereo WAV.
- **BL10**: recorded right under a seed feeder. The recordist removed two short sections of vehicle noise, so
  it is not continuous time.
- **BL11**: the page gives 07:00, the file name "0645hrs"; the date agrees. High-pass filtered by the
  recordist; recorded from a parking lot on a smoky morning.
- **BL12**: mid-afternoon in January, four species listed, 133 s.
- **BL13**: owls with military jets overhead, at dusk; the only case that mixes the repository's aircraft cue
  with the bird cue. No species list at the source. Date, time and map pin are typed or placed by the uploader;
  in this collection such dates are sometimes wrong (seen on other items, not on this one).
- **BL14**: plain ambience, no species list at the source. The uploader's description says only "recorded in
  may 2013"; the item's date field says 2013-05-11 07:00, a round time.

## Sources and terms

Every file is fetched at test time from its source, one request at a time with at least 1 s between requests
to one host and backoff on HTTP 429 or 503, by a client that names itself `birdloc/0.1 (audio research
script)`. No account, no API key. No audio is committed to this repository or redistributed; the manifest holds
the URL, the size, the SHA-256, the credit and the licence.

- **xeno-canto** (9 cases). Each recording has its own Creative Commons licence, shown on its page; all nine
  are NonCommercial ShareAlike (eight 4.0, one 3.0). Credit is "recordist, XC number, www.xeno-canto.org/number",
  as the page's "Citation" line asks. The files are fetched from the `sounds/uploaded/...` URL that the page
  itself links to. The site's API (v3) needs a member's key and is not used. **xeno-canto's terms of use on
  automated file downloads were not read, so whether a script may fetch files this way is not verified.** The
  test run fetched nine files, once each.
- **Internet Archive, radio aporee ::: maps** (2 cases). The uploader chooses the licence: CC BY-NC-ND 3.0 for
  BL13 (NoDerivatives: the audio must not be shared in altered form; a 48 kHz mono copy is made on the local
  machine for the identifier and goes nowhere), Public Domain Mark 1.0 for BL14. Both files are the uploader's
  original MP3, not a derivative made by the Archive, so their checksums should stay stable. The Archive's own
  SHA-1 of each file matched the download.
- **iNaturalist** (1 case). Sound licence CC BY (`license_code: cc-by`), attribution as the API gives it. The
  API's own notice asks for at most 60 requests per minute and says the API is "intended to support application
  development, not data scraping". The test run made one request, for one file, to `static.inaturalist.org`.
- **Zenodo** (2 cases). BL03: record 7079380, CC BY 4.0, cite Kahl, Charif & Klinck (2022). BL04: record
  4656848 (a mirror of the Dryad dataset), CC0 1.0; the authors ask that the paper be cited (Chronister et al.
  2021). Each case is one member of a large zip, read with HTTP range requests; the archive is never downloaded
  whole. Zenodo announces a rate limit of 133 requests per window in its response headers; the fetch stays
  under it at one request per second.

The licences allow download and research use. The NonCommercial and NoDerivatives terms are one more reason the
audio stays out of the repository.
