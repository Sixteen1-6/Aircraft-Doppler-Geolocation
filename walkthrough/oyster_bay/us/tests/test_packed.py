"""The packed days (flyloc.packed, flight-data/): they give back every point exactly, the program takes one when there
is one, and it gets the whole archive when there isn't."""
import json
import zipfile

import numpy as np
import pytest

from flyloc import adsb, net, packed

DATE = "2025-07-12"
MIDNIGHT = 1752278400.0
TABLE = {"C172": "L1P", "A320": "L2J", "EC35": "H2T", "SF50": "L1J"}


def points(n, seed):
    """An aircraft's points as the archive gives them: time, lat, lon, two heights, speed, track, climb, flags."""
    rng = np.random.default_rng(seed)
    p = np.empty((n, 9))
    p[:, 0] = MIDNIGHT + np.round(np.cumsum(rng.uniform(.3, 20, n)), 2)
    p[:, 1] = np.round(40 + np.cumsum(rng.normal(0, .002, n)), 6)
    p[:, 2] = np.round(-75 + np.cumsum(rng.normal(0, .002, n)), 6)
    p[:, 3] = 25 * rng.integers(-10, 400, n)
    p[:, 4] = p[:, 3] + 25 * rng.integers(-20, 20, n)
    p[:, 5] = np.round(rng.uniform(0, 300, n), 1)
    p[:, 6] = np.round(rng.uniform(0, 359.9, n), 1)
    p[:, 7] = 64 * rng.integers(-40, 40, n)
    p[:, 8] = rng.integers(0, 16, n)
    p[:, 0] = np.round(p[:, 0], 2)
    return p


def write_cache(path, aircraft, box=packed.BOX):
    who = [np.array(column) for column in list(zip(*aircraft))[:5]]
    length = np.array([len(a[5]) for a in aircraft])
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, box=np.array(box), icao=who[0], reg=who[1], type=who[2], desc=who[3], cat=who[4],
             start=np.cumsum(length) - length, length=length, pts=np.concatenate([a[5] for a in aircraft]))
    return path


@pytest.fixture
def day(tmp_path, monkeypatch):
    """Five aircraft, two of them jets by type, and everything odd that the archive can hold."""
    monkeypatch.setenv("FLYLOC_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(packed, "FOLDER", tmp_path / "checkout" / "flight-data" / "days")
    odd = points(400, 1)
    odd[0, 3:8] = np.nan                                            # a first point with nothing but a place
    odd[5:9, 4] = odd[50:60, 5] = odd[52:58, 6] = odd[399, 7] = np.nan
    odd[7, 6], odd[8, 6], odd[9, 6] = 360.0, 0.0, 359.9             # north, written in two ways
    odd[20, 3], odd[21, 5], odd[22, 1] = 1012.5, 88.88, 40.12345678     # finer than the steps
    odd[23, 0] = MIDNIGHT - 128_000.13                              # from the day before yesterday
    odd[24, 0], odd[24, 1:3] = odd[25, 0] + 7, (24.0, -124.999999)  # out of order, and far away
    odd[26, 3], odd[27, 5], odd[28, 7] = 126_000, 5200.7, -32_640
    return write_cache(tmp_path / "region.npz", [
        ("a00001", "N1", "A320", "AIRBUS A-320", "A3", points(300, 2)), ("a00002", "N2", "C172", "", "A1", odd),
        ("a00003", "", "", "", "A3", points(3, 3)), ("a00004", "N4", "SF50", "", "A1", points(9, 4)),
        ("~a0005", "", "EC35", "", "A7", points(120, 5))])


def test_a_packed_day_gives_back_every_point_but_the_jets(day, tmp_path):
    file = tmp_path / f"{DATE}.zip"
    about = packed.pack(day, file, DATE, TABLE)
    assert about["points"] == 523 and about["aircraft"] == 5 and about["with_points"] == 3
    a, b = adsb.read_cache(day), adsb.read_cache(packed.unpack(file, tmp_path / "back.npz"))
    for k in ("box", "icao", "reg", "type", "desc", "cat"):         # a row for every aircraft, in the same order
        assert np.array_equal(a[k], b[k]) and a[k].dtype == b[k].dtype
    assert b["length"].tolist() == [0, 400, 3, 0, 120] and str(b["without"]) == "jet"
    for k in (1, 2, 4):                                             # A3 without a type stays: only a type is certain
        p, q = (z["pts"][z["start"][k]:z["start"][k] + z["length"][k]] for z in (a, b))
        assert np.array_equal(p, q, equal_nan=True)


def test_the_file_says_what_it_is_and_whose(day, tmp_path):
    file = tmp_path / f"{DATE}.zip"
    packed.pack(day, file, DATE, TABLE)
    with zipfile.ZipFile(file) as f:
        about = json.loads(f.read("about.json"))
        assert "adsb.lol" in about["source"] and "ODbL" in about["licence"] and about["changes"]
        assert json.loads(f.read("odd.json"))[-1][0] == "track"
    assert not list(tmp_path.glob("*.tmp"))


def test_a_file_of_a_later_format_is_refused(day, tmp_path, monkeypatch):
    file = tmp_path / f"{DATE}.zip"
    monkeypatch.setattr(packed, "FORMAT", 2)
    packed.pack(day, file, DATE, TABLE)
    monkeypatch.setattr(packed, "FORMAT", 1)
    with pytest.raises(ValueError, match="format 2"):
        packed.read(file)


def test_only_the_lower_48_are_packed(day, tmp_path):
    small = write_cache(tmp_path / "small.npz", [("a00002", "N2", "C172", "", "A1", points(5, 1))], (40, -75, 41, -74))
    with pytest.raises(ValueError, match="not the lower 48"):
        packed.pack(small, tmp_path / "x.zip", DATE, TABLE)


def test_the_program_takes_the_packed_day(day, tmp_path, monkeypatch, capsys):
    packed.pack(day, tmp_path / "stored.zip", DATE, TABLE)
    asked = []

    def download(url, dst, **kw):
        asked.append(url)
        dst.write_bytes((tmp_path / "stored.zip").read_bytes())
        return dst

    monkeypatch.setattr(net, "download", download)
    assert adsb.fetch(DATE) == packed.FOLDER / f"{DATE}.zip"
    adsb.fetch(DATE)                                                # it is there now
    assert asked == [f"{packed.HOME}/releases/download/flights-2025/{DATE}.zip"]
    cache = adsb.extract(DATE, packed.BOX)
    assert cache == adsb.cache_path(DATE, packed.BOX) and adsb.read_cache(cache)["length"].sum() == 523
    monkeypatch.setattr(adsb, "type_table", lambda: TABLE)
    assert adsb.load(cache) and "has no jets" not in capsys.readouterr().out
    adsb.load(cache, classes=("prop", "jet"))
    assert "has no jets" in capsys.readouterr().out
    with pytest.raises(FileNotFoundError, match="flyloc fetch"):    # another box needs the archive
        adsb.extract(DATE, (40.0, -75.0, 41.0, -74.0))


@pytest.mark.parametrize("problem", [net.NotFound("404"), OSError("no route")])
def test_without_a_packed_day_it_gets_the_archive(problem, tmp_path, monkeypatch):
    monkeypatch.setenv("FLYLOC_DATA", str(tmp_path))
    monkeypatch.setattr(packed, "FOLDER", tmp_path / "days")

    def download(url, dst, **kw):
        if "/adsblol/" not in url:
            raise problem
        dst.write_bytes(b"x")
        return dst

    monkeypatch.setattr(net, "download", download)
    monkeypatch.setattr(adsb, "_assets", lambda repo, tag: [
        {"name": f"{tag}.tar.aa", "browser_download_url": f"https://github.com/adsblol/{repo}/{tag}.tar.aa"}])
    assert adsb.fetch(DATE) == adsb.day_dir(DATE) and adsb.parts(DATE)


def test_the_archive_only_when_asked_for(tmp_path, monkeypatch):
    monkeypatch.setenv("FLYLOC_DATA", str(tmp_path))
    monkeypatch.setattr(packed, "fetch", lambda date: pytest.fail("the packed day has no jets"))
    monkeypatch.setattr(adsb, "_assets", lambda repo, tag: [])
    with pytest.raises(FileNotFoundError, match=r"no release v2025\.07\.12"):
        adsb.fetch(DATE, archive=True)


def test_days_that_are_kept_under_another_name(tmp_path, monkeypatch):
    """31 December is in the next year's repository, early June 2025 under a tag that ends in "tmp"."""
    monkeypatch.setenv("FLYLOC_DATA", str(tmp_path))
    there = {("globe_history_2026", "v2025.12.31-planes-readsb-prod-0"),
             ("globe_history_2025", "v2025.06.01-planes-readsb-prod-0tmp"),
             ("globe_history_2025", "v2025.06.11-planes-readsb-prod-0"),       # only the last five hours of the day
             ("globe_history_2025", "v2025.06.11-planes-readsb-prod-0tmp"),
             ("globe_history_2026", "v2026.04.02-planes-readsb-prod-0"),       # hours without a flight
             ("globe_history_2026", "v2026.04.02-planes-readsb-staging-0")}
    monkeypatch.setattr(adsb, "_assets", lambda repo, tag: [
        {"name": f"{tag}.tar.aa", "browser_download_url": f"{repo}/{tag}"}] if (repo, tag) in there else [])
    monkeypatch.setattr(net, "download", lambda url, dst, **kw: dst.write_bytes(url.encode()))
    for date in ("2025-12-31", "2025-06-01"):
        adsb.fetch(date, archive=True)
        assert len(adsb.parts(date)) == 1
    for date, tag in (("2025-06-11", "v2025.06.11-planes-readsb-prod-0tmp"),
                      ("2026-04-02", "v2026.04.02-planes-readsb-staging-0")):
        adsb.fetch(date, archive=True)
        assert [p.name for p in adsb.parts(date)] == [f"{tag}.tar.aa"]


@pytest.mark.parametrize("gone, edges", [((11, 11.4), ["11:00", "11:20"]), ((0, 18), ["18:00"]), ((0, 0), []),
                                         ((15.5, 24), ["15:30"]), ((0, 24), ["00:00"])])
def test_hours_without_flights_are_seen(monkeypatch, gone, edges):
    """Also if they are most of the day. A quiet night is no hole."""
    monkeypatch.syspath_prepend(str(packed.FOLDER.parent))
    import build
    many = 1000 + 960 * np.cos(np.arange(144) / 144 * 2 * np.pi)
    hour = np.concatenate([k / 6 + np.linspace(0, .16, int(n)) for k, n in enumerate(many)])
    left = hour[(hour < gone[0]) | (hour >= gone[1])]
    assert build.holes(MIDNIGHT + 3600 * left, DATE) == edges
