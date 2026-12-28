"""Unit tests without downloads. The hum tests use a real grid log (seismic-enf/results) and noise: a made-up sound is
fine for checking the arithmetic, but says nothing about how often real clips can be dated."""
import csv
import http.client
import io
import json
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import wave
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from soundcues import gridlog, guide, hints, hum, humclock, many  # noqa: E402 - found through the path above, and flyby with it
from soundcues.gridlog import enf  # noqa: E402

from flyby import run  # noqa: E402
from flyby.area import Area  # noqa: E402
from flyby.units import to_degrees, to_map  # noqa: E402

LOG = ROOT.parent / "seismic-enf" / "results" / "US-EAST_20260908T1900_20260908T2230.csv.gz"


def sound(t0, log, start, seconds, level, ppm=0.0, seed=1):
    """Noise with a faint hum at 120 and 360 Hz that follows the log from `start` on."""
    fs = humclock.FS
    f = 60 + np.interp(np.arange(seconds * fs) / fs + start - t0, np.arange(len(log)), np.nan_to_num(log))
    phase = 2 * np.pi * np.cumsum(f * (1 + ppm * 1e-6)) / fs
    x = np.random.default_rng(seed).normal(0, 1, seconds * fs)
    return (x + level * np.sin(2 * phase) + level * np.sin(6 * phase)).astype(np.float32)


@pytest.fixture(scope="module")
def log():
    return humclock.load_log(LOG)


def test_a_faint_hum_is_dated_with_a_recorder_clock_that_is_off(log):
    t0, f = log
    start = t0 + 4321
    centres, L = humclock.loudness_map(sound(t0, f, start, 1200, 0.03, ppm=80))
    m, _, _ = humclock.match(centres, L.sum(axis=0), t0, f)
    assert abs(m.start_unix - start) <= 5
    assert m.lead > hum.MIN_LEAD
    assert abs(m.clock_ppm - 80) < 40


def test_noise_and_a_steady_tone_are_not_dated(log):
    t0, f = log
    n = 1200 * humclock.FS
    tone = 0.3 * np.sin(2 * np.pi * 120.0 * np.arange(n) / humclock.FS)
    for x in (np.zeros(n), tone):
        y = (x + np.random.default_rng(2).normal(0, 1, n)).astype(np.float32)
        centres, L = humclock.loudness_map(y)
        m, _, _ = humclock.match(centres, L.sum(axis=0), t0, f)
        assert m.lead < hum.MIN_LEAD


def test_starts_that_the_log_does_not_cover_are_left_out(log):
    t0, f = log
    g = f.copy()
    g[3000:9000] = np.nan
    centres, L = humclock.loudness_map(sound(t0, f, t0 + 5000, 600, 0.1))
    m, starts, score = humclock.match(centres, L.sum(axis=0), t0, g)
    assert np.isnan(score[(starts > t0 + 3400) & (starts < t0 + 8000)]).all()
    assert m.covered >= 0.5


def test_a_log_full_of_holes_and_a_short_clip_are_not_dated(log, monkeypatch):
    t0, f = log
    x = sound(t0, f, t0 + 900, 600, 0.1)
    centres, L = humclock.loudness_map(x)
    m, _, _ = humclock.match(centres, L.sum(axis=0), t0, np.full_like(f, np.nan))
    assert hum.decide({"US-EAST": m}, t0)["status"] == "not dated"
    monkeypatch.setattr(humclock, "load_audio", lambda path: x[:60 * humclock.FS])
    assert hum.date_clip("a minute.flac", "2026-09-08", logs={"US-EAST": LOG})["why"] == "the recording is too short"


def test_the_decision_needs_a_lead_over_every_grid():
    def m(score, lead):
        return humclock.Match(1_000_100, score, lead, 0.0, 1.0)

    far = hum.decide({"US-EAST": m(9, 4), "US-WEST": m(4.5, 0.2)}, 1_000_000)
    assert far["status"] == "dated"
    assert far["grid"] == "US-EAST"
    assert far["start_s"] == 100
    assert far["lead"] == 4
    assert far["tolerance_s"] == hints.TOLERANCE and far["chance_wrong"] == 0.06       # the blind test's 2 of 35
    near = hum.decide({"US-EAST": m(6.2, 4), "US-WEST": m(4.5, 0.2)}, 1_000_000)
    assert near["status"] == "dated" and near["chance_wrong"] == 0.3       # luck makes about 3 in 10 of these
    close = hum.decide({"US-EAST": m(6, 2), "US-WEST": m(5, 0.2)}, 1_000_000)
    assert close["status"] == "not dated"
    assert "start_s" not in close


HERE = dict(lat=40.0, lon=-90.0, start_utc="2024-04-07 15:00:00")
NEAR_HERE = dict(lat=40.01, lon=-90.0, start_utc="2024-04-07 15:00:02")
ELSEWHERE = dict(lat=35.0, lon=-80.0, start_utc="2024-04-07 19:00:00")


def answer(outcome, guess):
    return run.Answer(dict(outcome=outcome, reason=f"{outcome} for a reason", guess=guess,
                           places=[guess] if guess and outcome != "not located" else []), None)


def combined(plain, hummed, against=False, bare=None):
    counts, changes, other = guide.combine(plain, bare or plain, hummed, against)
    return counts.outcome | changes | dict(other=other)


def test_a_place_that_contradicts_the_hum_is_named_but_never_called_located():
    for hummed in (answer("not located", HERE), answer("located", HERE)):
        out = combined(answer("located", ELSEWHERE), hummed)
        assert (out["outcome"], out["guess"], out["places"]) == ("ambiguous", ELSEWHERE, [ELSEWHERE, HERE])
        assert "the planes and the mains hum contradict" in out["reason"]


def test_a_place_that_only_the_birds_stand_against_is_named_too():
    """The hum's question and the plain one agree on a place where the birds live. Without the birds the planes are sure
    of another."""
    out = combined(answer("ambiguous", HERE), answer("located", HERE), bare=answer("located", ELSEWHERE))
    assert (out["outcome"], out["places"]) == ("ambiguous", [ELSEWHERE, HERE]) and "the birds" in out["reason"]


def test_both_questions_at_one_place_give_the_surer_verdict():
    assert combined(answer("located", NEAR_HERE), answer("ambiguous", HERE))["outcome"] == "located"
    assert combined(answer("ambiguous", NEAR_HERE), answer("located", HERE))["guess"] == HERE


def test_the_same_place_at_another_time_is_another_answer():
    later = HERE | dict(start_utc="2024-04-07 16:00:00")
    assert combined(answer("located", later), answer("ambiguous", HERE))["outcome"] == "ambiguous"
    assert combined(answer("ambiguous", later), answer("not located", HERE))["other"] == later


def test_a_guess_elsewhere_doesnt_change_what_the_hums_question_says():
    out = combined(answer("ambiguous", ELSEWHERE), answer("located", HERE))
    assert (out["outcome"], out["guess"], out["other"]) == ("located", HERE, ELSEWHERE)
    assert combined(answer("not located", ELSEWHERE), answer("not located", None))["guess"] == ELSEWHERE


def test_a_hum_against_what_the_person_said_can_only_object():
    given = answer("located", HERE)
    assert combined(given, answer("ambiguous", ELSEWHERE), against=True)["outcome"] == "located"
    out = combined(given, answer("located", ELSEWHERE), against=True)
    assert (out["outcome"], out["places"]) == ("ambiguous", [ELSEWHERE, HERE])


EAST_HUM = hints.Hint(True, "A cue says so", window=(53_985, 54_015), area=hints.served("US-EAST"))
LIVE = Area("where they live", lambda y, x: (to_degrees(y, x)[0] > 40) & (to_degrees(y, x)[1] > -80), hints.TRUST)
WARBLERS = hints.Hint(True, "Warblers", area=LIVE)


def there(area, lat, lon):
    return bool(area.holds(*to_map(np.array([lat]), np.array([lon])))[0])


def planned(starts=None, area=None, **said):
    return guide.plan("2024-04-07", run.question("2024-04-07", starts, area), said)


def test_without_hints_that_tell_anything_only_the_plain_question_is_asked():
    plan = planned(hum=hints.Hint(False, "No hum"))
    assert plan.plain is plan.bare and (plan.hummed, plan.notes) == (None, ["No hum"])


def test_the_hum_asks_a_second_question_and_the_birds_count_in_both():
    plan = planned([(50_000, 54_000), (60_000, 61_000)], (35, -110, 45, -70), hum=EAST_HUM, birds=WARBLERS)
    assert not plan.against and plan.hummed.windows == [(53_985, 54_000)] and len(plan.plain.windows) == 2
    assert there(plan.plain.area, 41, -109) and not there(plan.hummed.area, 41, -109)
    assert there(plan.hummed.area, 41, -75) and not there(plan.hummed.area, 48, -75)      # not so far north, they said
    assert plan.plain.likely is plan.hummed.likely is LIVE and plan.bare.likely is None


def test_a_hum_from_another_time_or_grid_is_asked_by_itself():
    for plan in (planned([(0, 3600)], hum=EAST_HUM), planned(None, (35, -120, 45, -112), hum=EAST_HUM)):
        assert plan.against and plan.hummed.windows == [EAST_HUM.window] and there(plan.hummed.area, 41, -75)
        assert "contradicts" in plan.notes[0]


def test_birds_that_live_nowhere_near_what_the_person_said_are_left_out():
    plan = planned(None, (28, -100, 35, -90), birds=WARBLERS)
    assert plan.plain.likely is None and "left out" in plan.notes[0]


def test_the_hum_as_a_hint(monkeypatch, tmp_path):
    said = dict(status="dated", grid="US-EAST", start_s=54_000, start_utc="2024-04-07T15:00:00Z",
                area=hum.AREAS["US-EAST"])
    monkeypatch.setattr(hints.gridlog, "logs_for", lambda date, out: {})
    monkeypatch.setattr(hints.hum, "date_clip", lambda audio, date, logs: said)
    hint = hints.from_hum(Path("clip.flac"), "2024-04-07", tmp_path)
    assert hint.told and hint.window == (53_985, 54_015)
    assert there(hint.area, 40, -74) and not there(hint.area, 40, -120)
    said = dict(status="not dated", lead=0.4)
    hint = hints.from_hum(Path("clip.flac"), "2024-04-07", tmp_path)
    assert not hint.told and hint.window is None and "too faint" in hint.text


def test_a_hint_that_fails_is_left_out(monkeypatch, tmp_path):
    def offline(*a, **k):
        raise OSError("no network")

    monkeypatch.setattr(hints.gridlog, "logs_for", offline)
    hint = hints.from_hum(Path("clip.flac"), "2024-04-07", tmp_path)
    assert not hint.told and "no network" in hint.text
    hint = hints.from_birds(tmp_path / "missing.flac", "2024-04-07", tmp_path, tmp_path / "birds")
    assert not hint.told and "missing.flac" in hint.text


def test_a_hint_that_takes_too_long_is_left_out(monkeypatch, tmp_path):
    """The search goes on, and what was still running is stopped. A log that was finished is used, and stays."""
    begun, start, finished = [], subprocess.Popen, set()
    monkeypatch.setattr(gridlog, "fetch", lambda date, out: False)

    def slow(command, **k):
        for grid in set(command) & set(gridlog.GRIDS):
            path = tmp_path / "gridlog" / f"{grid}_20260908T0000_20260909T0000.csv.gz"
            path.write_bytes(LOG.read_bytes() if grid in finished else b"cut o")
        wait = 0 if finished & set(command) else 60
        begun.append(start([sys.executable, "-c", f"import time; time.sleep({wait})"], **k))
        return begun[-1]

    monkeypatch.setattr(gridlog.subprocess, "Popen", slow)
    monkeypatch.setattr(gridlog, "PATIENCE", 2)
    monkeypatch.setattr(hum.humclock, "load_audio", lambda audio: np.random.default_rng(3).normal(0, 1, 2_000_000))
    hint = hints.from_hum(Path("clip.flac"), "2026-09-08", tmp_path)
    assert not hint.told and "could not be used: working out the pitch" in hint.text and len(begun) == 3
    assert "--no-hum" in hint.text and not list((tmp_path / "gridlog").iterdir())
    finished.add("US-EAST")
    hint = hints.from_hum(Path("clip.flac"), "2026-09-08", tmp_path)
    assert "too faint" in hint.text and "the western power grid could not be had in full" in hint.text
    assert [p.name[:7] for p in (tmp_path / "gridlog").iterdir()] == ["US-EAST"]
    monkeypatch.setenv("UV", "uv")
    monkeypatch.setattr(hints, "_one_channel", lambda audio, out: 48_000)
    monkeypatch.setattr(hints, "PATIENCE", 0.5)
    hint = hints.from_birds(Path("clip.flac"), "2026-09-08", tmp_path, tmp_path / "birds")
    assert not hint.told and "took more than" in hint.text and all(p.poll() is not None for p in begun)


@pytest.fixture
def centre(monkeypatch, tmp_path, log):
    """A data centre with four stations that carry the hum of a real log, and a list of the downloads it was asked for.
    A test says which of them fail."""
    wander = np.tile(np.nan_to_num(log[1]), 8)
    asked = []

    def get(url, **k):
        asked.append(url)
        if centre.fails(url):
            raise centre.how
        return b"sound"

    centre.fails, centre.asked, centre.how = lambda url: False, asked, enf.fdsn.DownloadFailed("HTTP 503")
    stations = [dict(sid=f"N{k}.STA..HHZ", lat=31.0, lon=-99.0, fs=100.0, centre="X", dataselect="http://x/1")
                for k in range(4)]
    monkeypatch.setenv("SEISMIC_ENF_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(enf, "channels_for", lambda *a, **k: stations)
    monkeypatch.setattr(enf.fdsn, "_get", get)
    monkeypatch.setattr(enf.fdsn, "closed", {})
    monkeypatch.setattr(enf.fdsn, "_failures", {})
    monkeypatch.setattr(enf.mseed, "read_segments", lambda raw: [raw])
    monkeypatch.setattr(enf, "track_on_grid", lambda segs, t0, n, *a: (60 + wander[t0 % 86400 % 9000:][:n], None))
    monkeypatch.setattr(gridlog, "_answers", lambda service: True)
    monkeypatch.setattr(gridlog, "KNOWN", tmp_path / "stations.json")
    gridlog.KNOWN.write_text("{}")
    return centre


def test_a_failed_download_is_tried_again_the_next_time(centre, tmp_path):
    def built():
        path = gridlog.log_for("US-TEXAS", "2024-04-07", tmp_path, log=lambda text: None)
        return path and json.loads((tmp_path / path.name.replace("csv.gz", "json")).read_text())

    centre.fails = lambda url: True                                # nothing can be had: nothing is remembered
    assert built() is None
    centre.fails = lambda url: "T1" in url.split("start=")[1][:12] and "N3" not in url     # three have holes
    holes = built()
    assert holes["failed_downloads"] > 0 and holes["coverage"] < 0.95
    centre.fails = lambda url: False
    whole = built()
    assert whole["failed_downloads"] == 0 and whole["coverage"] > 0.95 and whole["kept"] == 4
    centre.asked.clear()
    assert built() == whole and not centre.asked                   # and a whole one isn't built again


def test_an_allowance_that_is_used_up_ends_the_day(centre, tmp_path):
    """One request tells it. No other station is looked for, and the next day it works."""
    gridlog.KNOWN.write_text(json.dumps({"US-TEXAS": ["N0.STA..HHZ", "N1.STA..HHZ", "N2.STA..HHZ"]}))
    centre.fails, centre.how = lambda url: True, enf.fdsn.AllowanceUsed("used up")
    said = []
    assert gridlog.log_for("US-TEXAS", "2024-04-07", tmp_path, workers=1, log=said.append) is None
    assert len(centre.asked) == 1 and not any("looking for more" in text for text in said)
    centre.fails = lambda url: False
    enf.fdsn.closed.clear()
    path = gridlog.log_for("US-TEXAS", "2024-04-07", tmp_path, log=said.append)
    assert gridlog.whole(path) and not any("N3" in url for url in centre.asked)


def test_more_stations_are_looked_for_only_if_the_known_ones_give_too_little(centre, tmp_path):
    def asked(known):
        centre.asked.clear()
        gridlog.KNOWN.write_text(json.dumps({"US-TEXAS": [f"N{k}.STA..HHZ" for k in known]}))
        gridlog.log_for("US-TEXAS", f"2024-04-0{len(known)}", tmp_path, log=lambda text: None)
        return {url.split("net=")[1][:2] for url in centre.asked}

    assert asked([0, 1]) == {"N0", "N1"} and asked([0]) == {"N0", "N1", "N2", "N3"}


def test_a_good_log_is_kept_though_a_station_failed(centre, tmp_path):
    centre.fails = lambda url: "net=N1" in url and "T1" in url.split("start=")[1][:12]
    path = gridlog.log_for("US-TEXAS", "2024-04-07", tmp_path, log=lambda text: None)
    centre.asked.clear()
    assert gridlog.log_for("US-TEXAS", "2024-04-07", tmp_path, log=lambda text: None) == path and not centre.asked
    assert not list((tmp_path / "cache").glob("hum_N1*")) and len(list((tmp_path / "cache").glob("hum_*"))) == 3


@pytest.fixture
def pack(monkeypatch, tmp_path):
    """hum-data/pack.py, with a stand-in for GitHub: what is uploaded lands in a folder and is downloaded from there."""
    monkeypatch.setattr(sys, "path", [str(ROOT.parent / "hum-data"), *sys.path])
    import pack

    def gh(*args):
        assert args[:2] == ("release", "upload")
        for file in args[3:args.index("--clobber")]:
            pack.stored_here.append(f"{args[2]}/{Path(file).name}")
            (tmp_path / "github" / args[2]).mkdir(parents=True, exist_ok=True)
            shutil.copy(file, tmp_path / "github" / args[2])

    def urlopen(url, **k):
        file = tmp_path / "github" / "/".join(url.split("/")[-2:])
        if not file.exists():
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        return open(file, "rb")

    pack.stored_here = []
    monkeypatch.setattr(pack, "gh", gh)
    monkeypatch.setattr(pack, "DAYS", tmp_path / "days")
    monkeypatch.setattr(pack, "ProcessPoolExecutor", lambda n: ThreadPoolExecutor(1))
    monkeypatch.setattr(pack, "time", SimpleNamespace(time=time.time, sleep=lambda s: pack.slept.append(round(s))))
    pack.slept = []
    monkeypatch.setattr(gridlog.urllib.request, "urlopen", urlopen)
    return pack


def test_a_packed_day_gives_the_logs_that_were_packed(centre, pack, monkeypatch, tmp_path):
    """Two grids have a record, on the third no station carries a hum. Nothing is asked for a second time."""
    every = enf.channels_for
    monkeypatch.setattr(enf, "channels_for", lambda grid, *a, **k: [] if grid == "US-TEXAS" else every(grid, *a, **k))
    assert pack.make(["2025-12-31", "2026-01-01"], True, 1) == []
    assert pack.stored_here == [f"hum-{d[:4]}/{d}{end}" for d in ("2025-12-31", "2026-01-01")
                                for end in (".tracks.zip", ".zip")]
    assert not list((tmp_path / "days").iterdir())                 # deleted once it is stored
    centre.asked.clear()
    monkeypatch.setattr(gridlog.subprocess, "Popen", lambda *a, **k: pytest.fail("a log was built"))
    out = tmp_path / "data"
    out.mkdir()
    for _ in range(2):
        logs = gridlog.logs_for("2025-12-31", out)
        assert logs["US-TEXAS"] is None and all(gridlog.whole(logs[g]) for g in ("US-EAST", "US-WEST"))
    assert not centre.asked and not list(out.glob("*.zip"))


def test_a_record_without_a_single_second_is_left_out(centre, pack, monkeypatch, tmp_path):
    """On some days no two stations agree in Texas. The other two grids are used, and the answer names the third."""
    build = enf.consensus.build

    def apart(tracks, log, known):
        return build(tracks if len(tracks) > 3 else dict(list(tracks.items())[:1]), log, known)

    monkeypatch.setattr(enf.consensus, "build", apart)
    every = enf.channels_for
    monkeypatch.setattr(enf, "channels_for", lambda grid, *a, **k: every(grid)[:3 if grid == "US-TEXAS" else 4])
    assert pack.make(["2025-12-31"], True, 1) == []
    monkeypatch.setattr(hum.humclock, "load_audio", lambda audio: np.random.default_rng(3).normal(0, 1, 2_000_000))
    hint = hints.from_hum(Path("clip.flac"), "2025-12-31", tmp_path / "data")
    assert "too faint" in hint.text and "The record of the Texas power grid could not be had in full" in hint.text
    assert set(hint.facts["grids"]) == {"US-EAST", "US-WEST"} and hint.facts["incomplete"] == ["US-TEXAS"]


def two_noisy_stations(log, seed=5):
    """Two tracks of the same day that agree well for a quarter of it, and too little over all of it."""
    wander, rng = np.tile(np.nan_to_num(log[1]), 8)[:86400], np.random.default_rng(seed)
    noise = np.where(np.arange(86400) < 21600, 0.1, 1.1) * wander.std()
    return {sid: 60 + wander + noise * np.repeat(rng.normal(0, 1, 14400), 6) for sid in ("N0.STA..HHZ", "N1.STA..HHZ")}


def test_known_stations_may_agree_for_a_part_of_the_day(log):
    tracks, build = two_noisy_stations(log), enf.consensus.build
    for known in ((), ["N0.STA..HHZ"]):
        assert not np.isfinite(build(tracks, known=known)["f"]).any()
    f = build(tracks, known=list(tracks))["f"]
    assert np.isfinite(f[:21600]).all() and np.isfinite(f[21600:]).mean() < 0.1
    tracks["N1.STA..HHZ"] = tracks["N1.STA..HHZ"][::-1].copy()     # another grid's hum
    assert not np.isfinite(build(tracks, known=list(tracks))["f"]).any()


def test_an_empty_record_is_made_again_from_its_tracks(centre, pack, monkeypatch, tmp_path, log):
    """Without loading anything, and only where that brings something."""
    monkeypatch.setattr(gridlog, "GRIDS", ("US-EAST", "US-TEXAS"))
    gridlog.KNOWN.write_text(json.dumps({"US-TEXAS": ["N0.STA..HHZ", "N1.STA..HHZ"], "US-EAST": []}))
    tracks, least = two_noisy_stations(log), enf.consensus.R_SEED_KNOWN
    tracks = {sid: np.pad(tracks.get(sid, tracks["N0.STA..HHZ"]), 1800, mode="edge")
              for sid in ("N0.STA..HHZ", "N1.STA..HHZ", "N2.STA..HHZ", "N3.STA..HHZ")}
    monkeypatch.setattr(enf.consensus, "R_SEED_KNOWN", 0.7)
    every = enf.channels_for
    monkeypatch.setattr(enf, "channels_for", lambda grid, *a, **k: every(grid)[:2 if grid == "US-TEXAS" else 4])
    monkeypatch.setattr(enf, "station_track", lambda c, t0, n: (tracks[c["sid"]], 0))
    assert pack.make(["2025-12-31"], True, 1) == [] and record(tmp_path)["coverage"] == 0
    centre.asked.clear()
    assert pack.again(["2025-12-31"], True) == [] and record(tmp_path)["coverage"] == 0
    monkeypatch.setattr(enf.consensus, "R_SEED_KNOWN", least)
    stored = len(pack.stored_here)
    assert pack.again(["2025-12-31"], True) == [] and len(pack.stored_here) == stored + 2
    assert 0.25 <= record(tmp_path)["coverage"] < 0.35 and not centre.asked
    assert pack.again(["2025-12-31"], True) == [] and len(pack.stored_here) == stored + 2


def test_a_day_that_is_not_packed_is_built(pack, monkeypatch, tmp_path):
    begun, start = [], subprocess.Popen

    def built(command, **k):
        begun.append(command[3])
        return start([sys.executable, "-c", ""], **k)

    monkeypatch.setattr(gridlog.subprocess, "Popen", built)
    (tmp_path / "github" / "hum-2025").mkdir(parents=True)
    with zipfile.ZipFile(tmp_path / "github" / "hum-2025" / "2025-01-02.zip", "w") as z:
        z.writestr("../elsewhere.json", "{}")                      # not a file of ours
    for date in ("2025-01-01", "2025-01-02"):
        gridlog.logs_for(date, tmp_path)
    assert begun == [*gridlog.GRIDS, *gridlog.GRIDS] and not (tmp_path.parent / "elsewhere.json").exists()


def test_a_day_with_a_failure_is_not_stored(centre, pack):
    centre.fails = lambda url: True
    assert pack.make(["2025-12-31"], True, 2) == ["2025-12-31"] and not pack.stored_here
    assert pack.slept == [0, 0, 60, 60]                            # one try, and three more at the end
    centre.asked.clear()
    assert pack.make(["2025-12-31"], True, -1) == ["2025-12-31"] and not centre.asked              # too late to begin


def test_a_failed_download_costs_no_day(centre, pack, monkeypatch):
    """One download fails for three of four stations, which is 3 hours without a record. Only these are asked again."""
    monkeypatch.setattr(gridlog, "GRIDS", ("US-TEXAS",))
    holes = {"N1", "N2", "N3"}

    def fails(url):
        station = url.split("net=")[1][:2]
        hole = "T14" in url.split("start=")[1][:13] and station in holes
        return hole and not holes.remove(station)

    centre.fails = fails
    assert pack.make(["2025-12-31"], True, 1) == [] and len(pack.stored_here) == 2 and pack.slept == [0, 0]
    whole = [url for url in centre.asked if "net=N0" in url]
    assert not holes and len(whole) == len(set(whole)) == 10


@pytest.mark.parametrize("last", ["N3", "N0"])
def test_an_allowance_that_is_used_up_is_waited_for(centre, pack, monkeypatch, tmp_path, last):
    """Though a good log could be made of what is there (N3), and though nothing is there but the samples (N0)."""
    monkeypatch.setattr(gridlog, "GRIDS", ("US-TEXAS",))
    centre.fails = lambda url: not pack.slept[1:] and "T00" not in url and url.split("net=")[1][:2] >= last
    centre.how = enf.fdsn.AllowanceUsed("yours is used up")
    assert pack.make(["2025-12-31"], True, 2) == [] and len(pack.stored_here) == 2
    assert len(pack.slept) == 2 and 60 <= pack.slept[1] <= 3660
    assert record(tmp_path)["failed_downloads"] == 0


def test_a_good_record_with_a_hole_is_stored_only_if_it_cannot_be_mended(centre, pack, monkeypatch, tmp_path):
    monkeypatch.setattr(gridlog, "GRIDS", ("US-TEXAS",))
    centre.fails = lambda url: "net=N1" in url and "T14" in url
    assert pack.make(["2025-12-31"], True, 1) == [] and pack.slept == [0, 0, 60, 60]
    assert record(tmp_path)["failed_downloads"] > 0 and record(tmp_path)["coverage"] > 0.95


@pytest.mark.parametrize("thin, late, stored", [((), 9, 2), (("US-TEXAS",), 9, 2), (("US-TEXAS",), 1e6, 0),
                                                (("US-EAST",), 9, 0)])
def test_a_thin_day_is_not_stored_by_itself(centre, pack, monkeypatch, capsys, thin, late, stored):
    """These grids' stations have sent their first hours only. In Texas that counts once nothing more is waited for."""
    def channels(grid, *a, **k):
        return [dict(c, sid=f"{grid[-2:]}{c['sid']}", dataselect=f"http://x/{grid}") for c in every(grid)]

    every, get = enf.channels_for, enf.fdsn._get
    monkeypatch.setattr(enf, "channels_for", channels)
    monkeypatch.setattr(enf.fdsn, "_get", lambda url, **k: b"" if any(g in url for g in thin) and "T0" not in url
                        else get(url, **k))
    monkeypatch.setattr(pack, "LATE", late)
    left = pack.make(["2025-12-31"], True, 1, wary=True)
    assert len(pack.stored_here) == stored and left == ([] if stored else ["2025-12-31"])
    assert stored or f"isn't stored, at least not yet: {thin[0]} covers " in capsys.readouterr().out


def test_a_day_without_any_station_is_not_stored_by_itself(centre, pack, monkeypatch):
    monkeypatch.setattr(enf, "channels_for", lambda *a, **k: [])
    assert pack.make(["2025-12-31"], True, 1, wary=True) == ["2025-12-31"] and not pack.stored_here


def record(folder):
    with zipfile.ZipFile(folder / "github" / "hum-2025" / "2025-12-31.zip") as day:
        return json.loads(day.read("US-TEXAS_20251231T0000_20260101T0000.json"))


def test_the_index_says_how_good_each_day_is(centre, pack, monkeypatch, tmp_path):
    """A day that is in it already isn't downloaded again."""
    every = enf.channels_for
    monkeypatch.setattr(enf, "channels_for", lambda grid, *a, **k: [] if grid != "US-EAST" else every(grid, *a, **k))
    monkeypatch.setattr(pack, "HERE", tmp_path)
    monkeypatch.setattr(pack, "stored", lambda tag: {} if tag != "hum-2025" else
                        {"2025-12-31.zip": (5, "ab"), "2025-12-31.tracks.zip": (9, "cd")})
    pack.make(["2025-12-31"], True, 1)
    pack.index()
    row, = csv.DictReader(io.StringIO((tmp_path / "index.csv").read_text()))
    assert row["date"] == "2025-12-31" and row["bytes"] == "5" and row["url"] == gridlog.url("2025-12-31")
    assert float(row["US-EAST_covered"]) > 0.95 and row["US-EAST_stations"] == "4" and row["US-WEST_stations"] == "0"
    before = (tmp_path / "index.csv").read_text()
    shutil.rmtree(tmp_path / "github")
    pack.index()
    assert (tmp_path / "index.csv").read_text() == before


def test_the_last_days_are_left_out(pack, monkeypatch):
    monkeypatch.setattr(pack, "stored", lambda tag: {"2025-01-02.zip": (1, "")})
    assert pack.missing("2025-01-01", "2025-01-05", 2) == ["2025-01-01 2025-01-04", "2025-01-03 2025-01-05"]
    today = datetime.now(timezone.utc).date()
    days = " ".join(pack.missing((today - timedelta(days=5)).isoformat(), today.isoformat(), 6)).split()
    assert days == [(today - timedelta(days=k)).isoformat() for k in (5, 4, 3)]


def test_a_lost_connection_is_not_a_missing_day(pack, monkeypatch, tmp_path):
    """It is tried three times. If GitHub says that it has no such day, once is enough."""
    said, asked = [ConnectionResetError(), http.client.IncompleteRead(b""), 404], []

    def urlopen(url, **k):
        asked.append(url)
        answer = said[(len(asked) - 1) % len(said)]
        raise urllib.error.HTTPError(url, answer, "", {}, None) if answer == 404 else answer

    monkeypatch.setattr(gridlog.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(gridlog.time, "sleep", lambda s: None)
    assert not gridlog.fetch("2025-12-31", tmp_path) and len(asked) == 3
    said[:] = [404]
    assert not gridlog.fetch("2025-12-31", tmp_path) and len(asked) == 4


@pytest.mark.parametrize("refused, waits, missing", [(1, 1, 0), (3, 2, 0), (100, 6, 3)])
def test_a_refused_upload_costs_no_day(centre, pack, monkeypatch, refused, waits, missing):
    """The days that are finished are kept and sent again, and the others are built all the same."""
    upload, left, dates = pack.gh, iter(range(refused)), ["2025-12-29", "2025-12-30", "2025-12-31"]

    def gh(*args):
        if next(left, None) is not None:
            raise subprocess.CalledProcessError(1, "gh", stderr="HTTP 403: secondary rate limit")
        upload(*args)

    monkeypatch.setattr(pack, "gh", gh)
    monkeypatch.setattr(pack, "AT_ONCE", 2)
    monkeypatch.setattr(gridlog, "GRIDS", ("US-TEXAS",))
    assert pack.make(dates, True, 1) == dates[3 - missing:][:missing]
    assert len(set(pack.stored_here)) == 2 * (3 - missing) and len([s for s in pack.slept if s]) == waits


@pytest.fixture
def busy(monkeypatch):
    """A data centre that answers every request with an HTTP error, and a list of the requests."""
    asked = []

    def urlopen(request, **k):
        asked.append(request.full_url)
        raise urllib.error.HTTPError(request.full_url, busy.code, "", {"Retry-After": busy.after}, None)

    busy.asked = asked
    monkeypatch.setattr(enf.fdsn, "closed", {})
    monkeypatch.setattr(enf.fdsn, "_failures", {})
    monkeypatch.setattr(enf.fdsn.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(enf.fdsn.time, "sleep", lambda s: None)
    return busy


@pytest.mark.parametrize("code, after, asked, why", [
    (429, "20000", 1, "yours is used up until"), (429, "60", 36, "429"), (503, None, 36, "503")])
def test_a_data_centre_that_gives_nothing_more_is_left_alone(busy, code, after, asked, why):
    busy.code, busy.after = code, after
    for _ in range(20):
        with pytest.raises(enf.fdsn.DownloadFailed):
            enf.fdsn.fetch(dict(sid="KY.BAKY.10.EHZ", dataselect="http://service.example.org/1"), 0, 600)
    assert len(busy.asked) == asked and why in enf.fdsn.closed["http://service.example.org/1"]


def test_the_answer_says_which_record_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(hints.gridlog, "logs_for", lambda date, out: {"US-EAST": LOG, "US-TEXAS": None})
    monkeypatch.setattr(hum.humclock, "load_audio", lambda audio: np.random.default_rng(3).normal(0, 1, 2_000_000))
    hint = hints.from_hum(Path("clip.flac"), "2026-09-08", tmp_path)
    assert not hint.told and hint.text.endswith("The record of the Texas power grid could not be had in full.")
    assert "eastern" not in hint.text


def test_a_log_that_cannot_be_had_gives_one_plain_line(monkeypatch, tmp_path, capfd):
    for name in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")                                    # nobody answers there
    monkeypatch.setenv("no_proxy", "")
    monkeypatch.setenv("NO_PROXY", "")
    monkeypatch.setenv("SEISMIC_ENF_CACHE", str(tmp_path / "cache"))
    hint = hints.from_hum(Path("clip.flac"), "2024-04-07", tmp_path)
    assert not hint.told and "no record of the power grid could be had (" in hint.text and "\n" not in hint.text
    assert "Traceback" not in "".join(capfd.readouterr())


def test_the_birds_error_is_told(tmp_path):
    code, errors = hints._follow([sys.executable, "-c", "import sys; sys.exit('no birds today')"], tmp_path, None)
    assert code == 1 and errors.strip() == "no birds today"


def test_birds_need_a_high_enough_sound(monkeypatch, tmp_path):
    monkeypatch.setattr(hints, "_one_channel", lambda audio, out: 4000)
    monkeypatch.setattr(hints, "_follow", lambda *a, **k: pytest.fail("bird-locate was started"))
    hint = hints.from_birds(Path("clip.flac"), "2024-04-07", tmp_path, tmp_path / "birds")
    assert not hint.told and "16,000" in hint.text and "4,000" not in hint.text


@pytest.mark.parametrize("rate, channels", [(16_000, 1), (22_050, 2), (44_100, 1), (48_000, 2), (96_000, 2)])
def test_every_recording_reaches_the_birds_in_one_form(tmp_path, rate, channels):
    left = (np.random.default_rng(1).normal(0, 3000, rate)).astype("<i2")
    with wave.open(str(tmp_path / "in.wav"), "wb") as w:
        w.setparams((channels, 2, rate, 0, "NONE", ""))
        w.writeframes(np.stack([left] * channels, 1).tobytes())
    assert hints._one_channel(tmp_path / "in.wav", tmp_path / "out.flac") == rate
    raw = subprocess.run([humclock.ffmpeg(), "-i", str(tmp_path / "out.flac"), "-f", "null", "-"], capture_output=True,
                         text=True).stderr
    assert "48000 Hz, mono" in raw


def test_the_birds_region_is_read_from_a_finished_run(tmp_path):
    """All of the chance in one cell on Lake Erie's shore: that cell counts, and so does the water beside it."""
    sys.path.insert(0, str(hints.BIRDS))
    from birdloc import grid
    from birdloc.config import DEFAULT

    g = grid.grid_for(DEFAULT)
    cell = g.locate_cell(41.6, -81.6)[0]
    np.save(tmp_path / "posterior.npy", np.eye(1, g.n_cells, cell)[0] * 0.95 + 0.05 / g.n_cells)
    result = dict(verdict="region", verdict_reason="", n_species_used=1, species=[dict(common_name="Killdeer")],
                  regions={"90": dict(share_of_conus=0.0001)})
    (tmp_path / "result.json").write_text(json.dumps(result))
    hint = hints.read_birds(tmp_path)
    s, w, n, e = g.bounds(cell)
    assert hint.told and hint.facts["species"] == ["Killdeer"]
    assert there(hint.area, (s + n) / 2, (w + e) / 2) and not there(hint.area, 35, -100)


def test_what_the_hints_said_is_in_the_answer(monkeypatch, tmp_path):
    """And both are heard while the search listens: each of the three waits here until the others have begun."""
    begun = threading.Barrier(3, timeout=20)

    class Recording:
        lines = ("a plane",)

        def __init__(self, *a):
            begun.wait()

        def prepare(self, q):
            assert q.windows == run.WHOLE_DAY

        def ask(self, q):
            return answer("located", ELSEWHERE) if q.windows == run.WHOLE_DAY else (
                answer("not located", HERE))

        def write(self, a, folder, notes):
            return a.outcome | dict(notes=notes, seconds={"search": 1.0})

    monkeypatch.setattr(guide.run, "Recording", Recording)
    monkeypatch.setattr(guide.hints, "from_hum", lambda *a: begun.wait() * 0 or EAST_HUM)
    monkeypatch.setattr(guide.hints, "from_birds",
                        lambda *a: begun.wait() * 0 or hints.Hint(False, "No birds", {"status": "failed"}))
    guide.locate(Path("clip.flac"), "2024-04-07", tmp_path, tmp_path, hum=True, birds=Path("high.flac"))
    out = json.loads((tmp_path / "outcome.json").read_text())
    assert (out["outcome"], out["notes"]) == ("ambiguous", ["A cue says so", "No birds"])
    assert out["seconds"].keys() == {"hints", "search"}
    assert out["hints"]["birds"] == dict(told=False, text="No birds", status="failed")


def test_many_questions_get_the_answers_that_each_would_get_alone():
    """And no question is asked twice: those about the same starts are asked together."""
    class Recording:
        groups, asked = [], []

        def together(self, questions):
            self.groups.append(len(questions))

        def ask(self, q):
            self.asked.append(q)
            return answer("located", ELSEWHERE if q.windows == run.WHOLE_DAY else HERE)

    given, quiet = run.question("2024-04-07"), hints.Hint(False, "No hum")
    plans = {name: guide.plan("2024-04-07", given, said) for name, said in dict(
        none={}, quiet=dict(hum=quiet), hum=dict(hum=EAST_HUM), both=dict(hum=EAST_HUM, birds=WARBLERS)).items()}
    recording = Recording()
    out = many.answers(recording, plans)
    assert sorted(recording.groups) == [2, 2] and len(recording.asked) == 4
    alone = {name: guide.settle(recording.ask, plan) for name, plan in plans.items()}
    assert {k: (a.outcome, notes) for k, (a, notes) in out.items()} == {
        k: (a.outcome, notes) for k, (a, notes) in alone.items()}
    assert [out[k][0].outcome["outcome"] for k in plans] == ["located", "located", "ambiguous", "ambiguous"]
