"""What a sound editor's filter leaves of the Oyster Bay hour. The tip in the walkthrough's chapter "Keep your own
recordings safe" rests on it. It writes nothing for the page.

    python site/tools/filter.py DATA [HZ [SLOPE]]

Everything below HZ (default 2000) is turned down by SLOPE decibels an octave (default 48, the steepest setting of a
common editor), and the result is saved in DATA/how with 16 bits a sample. Then ./locate looks for the place with the
hum's help, and the hum clock for the start: first in its own twelve multiples, which go up to 960 Hz, then in the even
ones from 1,080 to 1,920 Hz. DATA is the folder of `./locate --data`. It needs what sound-cues/ needs, and takes about
four minutes.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import signal

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "sound-cues"))

from soundcues import gridlog, hum, humclock  # noqa: E402 - found through the path above

AUDIO, DATE = REPO / "audio" / "oyster_bay.webm", "2026-09-08"
RATE = 48_000
HIGHER = tuple(range(18, 33, 2))               # multiples of 60 Hz above those of the hum clock


def filtered(hz, slope, path):
    """Save the hour with everything below hz turned down."""
    poles = signal.butter(slope // 6, hz, "high", fs=RATE, output="sos")       # each turns down by 6 dB an octave
    sound = signal.sosfilt(poles, humclock.load_audio(AUDIO, RATE).astype(float))
    dither = np.random.default_rng(1).triangular(-1, 0, 1, len(sound))
    steps = np.round(sound * 32767 + dither).clip(-32768, 32767).astype("<i2")
    subprocess.run([humclock.ffmpeg(), "-v", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-",
                    str(path)], input=steps.tobytes(), check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data")
    ap.add_argument("hz", type=int, nargs="?", default=2000)
    ap.add_argument("slope", type=int, nargs="?", default=48)
    a = ap.parse_args()
    path = Path(a.data) / "how" / f"filter-{a.hz}-{a.slope}.flac"
    path.parent.mkdir(exist_ok=True)
    filtered(a.hz, a.slope, path)
    subprocess.run([REPO / "locate", path, DATE, "--hum", "--data", a.data], check=True)
    logs = gridlog.logs_for(DATE, gridlog.folder(a.data))
    for name, multiples in (("up to 960 Hz", humclock.HARMONICS), ("1,080 to 1,920 Hz", HIGHER)):
        humclock.HARMONICS = multiples
        said = hum.date_clip(path, DATE, logs)
        print(f"The hum, {name}: {said['status']}, {said.get('start_utc', 'no start')}, lead {said['lead']}")


if __name__ == "__main__":
    main()
