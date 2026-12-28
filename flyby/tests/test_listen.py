"""From sound to lines: a tone that falls as a passing plane's does is found where it is, and a rising one is not."""
import subprocess
from pathlib import Path

import numpy as np
import pytest

from flyby import lines, listen, templates
from flyby.units import BIN

SECONDS, PASS = 420, 200.0     # of sound, and when the plane passes


def tones(rising=False, harmonics=(1, 2, 3, 4), note=80.0, v=60.0, d=900.0):
    """Noise with a few harmonics whose pitch follows a straight pass at speed v (m/s) and distance d (m)."""
    rng = np.random.default_rng(3)
    t = np.arange(SECONDS * listen.RATE) / listen.RATE
    pitch = note * templates.curve(PASS - t if rising else t - PASS, v, d)
    phase = 2 * np.pi * np.cumsum(pitch) / listen.RATE
    loud = 0.12 / (1 + (v * (t - PASS) / d) ** 2) ** 0.5
    return (rng.normal(0, 1, len(t)) + sum(loud * np.sin(n * phase) for n in harmonics)).astype(np.float32)


@pytest.fixture(scope="module")
def picture():
    return listen.picture(tones())


def test_picture(picture):
    assert picture.shape == (SECONDS / listen.HOP, listen.PITCHES)
    assert abs(picture.mean()) < 0.05 and picture.std() == pytest.approx(1, abs=0.05)
    column = round(PASS / listen.HOP)
    second = round(np.log(160 * templates.curve(0.0, 60, 900) / listen.LOW) / BIN)     # harmonic, at its closest
    near = picture[column - 1:column + 1, second - 20:second + 21].mean(0)
    assert abs(int(near.argmax()) - 20) <= 3


def test_the_pass_is_found(picture):
    found = lines.find(picture)
    assert len(found) >= 1
    first = found[0]
    assert first.t == pytest.approx(PASS, abs=6) and first.fall == pytest.approx(60 ** 2 / 900, rel=0.35)
    assert first.false_finds < 0.01
    assert first.spacing == pytest.approx(80, rel=0.2)
    multiple = listen.LOW * np.exp(first.notes[:3, 0] * BIN) / 80                    # its three clearest notes
    assert np.abs(np.log(multiple / np.round(multiple))).max() < 4 * BIN and np.round(multiple).min() >= 1
    heard = np.flatnonzero(first.strength)
    assert heard[0] < lines.SIDE < heard[-1] and np.all(np.diff(first.level[lines.SIDE - 15:lines.SIDE + 15]) < 1.5)


def test_a_rising_tone_is_no_plane():
    for x in lines.find(listen.picture(tones(rising=True))):
        assert abs(x.t - PASS) > 15 or x.false_finds > 0.05


def test_noise_holds_nothing():
    rng = np.random.default_rng(4)
    found = lines.find(listen.picture(rng.normal(0, 1, SECONDS * listen.RATE).astype(np.float32)))
    assert all(x.false_finds > 0.02 for x in found)


def test_only_what_lies_near_a_change_is_searched_again(picture):
    search = templates.Search(picture.copy())
    for scale, (columns, *_) in enumerate(templates.SCALES):
        for rising in (False, True):
            score, which = search.run(scale, rising)
            best = int(score.argmax())
            find = search.find(scale, which[best], best, rising, score[best])
            half = max(10 * find["d"] / find["v"], 30.0)
            search.blank(find)
            search.merge()
            near, _ = search.run(scale, rising, [(find["t"] - half, find["t"] + half)])
            everywhere, _ = search.run(scale, rising)
            assert np.array_equal(near, everywhere) and near[best] < score[best]
            assert len(near) == len(picture) // columns


def test_reading_a_file(tmp_path, monkeypatch):
    from scipy.io import wavfile
    x = (np.sin(2 * np.pi * 100 * np.arange(40 * 8000) / 8000) * 20_000).astype(np.int16)
    wavfile.write(tmp_path / "a.wav", 8000, np.stack([x, x], 1))
    asked, real = [], subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: asked.append(k) or real(*a, **k))
    y = listen.read(tmp_path / "a.wav")
    assert len(y) == pytest.approx(40 * listen.RATE, abs=5) and np.abs(np.fft.rfft(y[:4000])).argmax() == 200
    assert asked[0]["stdin"] == subprocess.DEVNULL                 # or ffmpeg eats the list in `while read f; do ...`
    with pytest.raises(ValueError, match="cannot read"):
        listen.read(Path(__file__))
    (tmp_path / "b.wav").write_text("version https://git-lfs.github.com/spec/v1\noid sha256:0\nsize 45780657\n")
    with pytest.raises(ValueError, match="git lfs pull"):          # cloned without Git LFS
        listen.read(tmp_path / "b.wav")
