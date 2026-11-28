# Aircraft Doppler Geolocation

Work out where a recording was made from the Doppler shift of aircraft flying over it, matched
against public ADS-B flight tracks.

| Folder | What it is |
| --- | --- |
| [`audio-flyover-geolocation/`](audio-flyover-geolocation/) | Agent skill (English and Simplified Chinese) with a tested Python pipeline: detection, Doppler fitting, ADS-B search and scoring. MIT licensed; see its README. |
| [`flyover-locate/`](flyover-locate/) | `flyloc`, a standalone command-line aircraft-Doppler geolocator (`python -m flyloc`). |
| [`walkthrough/oyster_bay/`](walkthrough/oyster_bay/) | `afg` run step by step on the real Oyster Bay recording, checked against the true aircraft's ADS-B tracks (`truth_check.py`). |
| [`seismic-enf/`](seismic-enf/) | Rebuilds second-by-second US grid frequency (Eastern and Western; Texas untested) for any past time from public seismometers' mains hum, and dates recordings against it (ENF). Dated the Oyster Bay recording to within 1 s of the fly-over answer. MIT. |
