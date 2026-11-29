# Test cases

Two files, kept apart so that a run cannot see the answer:

- `cases.json`: what a run may know about each recording (source, checksum, date, credit, licence).
- `truth.json`: the true place of each recording. Only the grader (`birdloc/grade.py`) opens it.

`python -m birdloc run-cases` starts one `locate` process per case and gives it the 48 kHz mono WAV and the date,
nothing else. The WAV is made by `fetch-case` with all metadata stripped, under a name that is only the case id.

How the cases were chosen, the caveats of each one and the terms of each source are written by the stage that
fills these files (sections "Selection", "Caveats", "Sources and terms" below).

## `cases.json` (`"schema": "birdloc.cases/1"`)

`cases` is a list, in the order the cases are run and graded. Each entry:

| Field | Meaning |
|---|---|
| `id` | Opaque id, letters and digits only (`BL01`, `BL02`, ...). No species, place or recordist in it: it becomes a file name. |
| `source` | Either `{"kind": "url", "url": "https://..."}` for a direct file, or `{"kind": "zip_member", "zip_url": "https://...", "member": "path/in/the/zip", "member_crc32": "1a2b3c4d", "member_bytes": 123456}` for one file inside a large remote archive (read with HTTP range requests; the archive is never downloaded whole). Use version-pinned file URLs. |
| `page_url` | The human-readable page of the recording (or the record's DOI link). |
| `bytes` | Size of the source file in bytes. |
| `sha256` | SHA-256 of the source file (for a zip member: of the extracted bytes). |
| `ext` | Extension of the source file with the dot, lower case (`.mp3`, `.wav`, `.flac`). |
| `date` | Recording date, `YYYY-MM-DD`. The only thing besides the audio that `locate` is given. |
| `duration_s` | Length in seconds. |
| `credit` | Recordist or rights holder, as the source asks to be credited. |
| `licence`, `licence_url` | Licence name and link. |
| `notes` | Free text. Must not give away the place. |

The loader refuses an entry that has a `truth`, `lat` or `lon` field.

## `truth.json` (`"schema": "birdloc.truth/1"`)

`truth` maps a case id to `{"lat": 40.0, "lon": -75.0, "uncertainty_km": 1.0, "provenance": "where this came from"}`.
A run folder with no entry here makes `grade-cases` stop with an error; a case is never skipped silently.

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

(to be written with the cases)

## Caveats

(to be written with the cases)

## Sources and terms

(to be written with the cases)
