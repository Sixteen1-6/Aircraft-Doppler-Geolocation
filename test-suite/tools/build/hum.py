"""Mains-hum label for a clip, with seismic-enf's own tracker: best harmonic of 60 Hz and its hum score."""
import json, sys
sys.path.insert(0, "enf/seismic-enf")
from seismic_enf.match import audio_track
import numpy as np
out = {}
for wav in sys.argv[1:]:
    f, h, s = audio_track(wav, log=lambda *_: None)
    out[wav.split('/')[-1].split('.')[0]] = dict(harmonic_hz=60 * h, hum_score=round(s, 3), seconds_with_line=int(np.isfinite(f).sum()))
    print(wav, out[wav.split('/')[-1].split('.')[0]], flush=True)
json.dump(out, open("hum.json", "w"), indent=1)
