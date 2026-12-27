"""Tests of the visitors' side: python -m pytest visitors/tests (needs node for the page's half of the locks)."""
import array
import base64
import http.client
import http.server
import json
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import wave
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import example  # noqa: E402
import gate  # noqa: E402
import job  # noqa: E402
import new_key  # noqa: E402
import places  # noqa: E402
import postman  # noqa: E402
import publish  # noqa: E402
import serve  # noqa: E402

REPLY = base64.urlsafe_b64encode(bytes(range(32))).decode().rstrip("=")
REQUEST = dict(date="2026-09-08", start="2026-09-08T19:17:30Z", tol=15, reply=REPLY)
LONG = 2000 * job.SHORTEST // job.BLOCK * job.BLOCK      # samples: about the shortest recording there is


@pytest.fixture(scope="module")
def pem():
    return new_key.make()


def node(what, **q):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    r = subprocess.run(["node", HERE / "lock.mjs", what], input=json.dumps(q), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def locked(pem, samples=LONG, piece=None, **change):
    made = node("lock", request={**REQUEST, **change}, samples=samples, key=new_key.public_half(pem),
                birds=piece and base64.b64encode(piece).decode())
    return base64.b64decode(made["locked"])


# ---------------------------------------------------------------- the locks

def test_what_the_page_locks_the_job_unlocks(pem, tmp_path):
    made = node("lock", request=REQUEST, samples=LONG, key=new_key.public_half(pem))
    request, sound, birds = job.unlock(base64.b64decode(made["locked"]), pem)
    assert request == REQUEST and len(sound) == 2 * LONG and birds == b""
    assert job.open_blob(base64.b64decode(made["locked"]), tmp_path / "r", pem) == made["name"] == job.name_of(REPLY)
    with wave.open(str(tmp_path / "r" / "recording.wav")) as w:
        assert (w.getframerate(), w.getnchannels(), w.getnframes()) == (2000, 1, LONG)
        got = array.array("h", w.readframes(1000))
    assert max(abs(x - ((i * 7919) % 65536 - 32768)) for i, x in enumerate(got)) <= 16


def test_quiet_sound_comes_through_unchanged(pem):
    made = node("lock", request=REQUEST, samples=LONG + 100, wide=4000, key=new_key.public_half(pem))
    sound = array.array("h", job.unlock(base64.b64decode(made["locked"]), pem)[1])
    assert len(sound) == LONG + job.BLOCK and not any(sound[LONG + 100:])           # a whole number of blocks
    assert list(sound[:LONG + 100]) == [(i * 7919) % 4000 - 2000 for i in range(LONG + 100)]


def test_the_longest_recording_fits_the_mailbox():
    assert job.LONGEST * job.RATE / job.BLOCK * (1 + job.BLOCK * 1.5) + 2000 < job.BIGGEST
    box = (job.HERE / "mailbox" / "mailbox.js").read_text()
    assert "PIECE = 1 << 20, BIGGEST = 25_000_000" in box and job.BIGGEST == 25_000_000
    for block in (b"\5" + bytes(384), bytes(384)):
        with pytest.raises(job.Refused):
            job.unsqueeze(block)


def test_the_piece_for_the_birds_comes_through(pem, tmp_path):
    piece = b"OggS" + bytes(range(256)) * 9
    job.open_blob(locked(pem, piece=piece, hum=True), tmp_path / "r", pem)
    assert (tmp_path / "r" / "birds.ogg").read_bytes() == piece
    assert json.loads((tmp_path / "r" / "request.json").read_text()) == {**REQUEST, "hum": True, "birds": True}
    with wave.open(str(tmp_path / "r" / "recording.wav")) as w:
        assert w.getnframes() == LONG
    for bad in (dict(piece=b"#EXTM3U\nfile:///etc/passwd"), dict(birds=-1), dict(birds=True), dict(birds="9"),
                dict(birds=10**9), dict(piece=b"OggS" + bytes(job.BIRDS))):
        with pytest.raises(job.Refused):
            job.unlock(locked(pem, **bad), pem)


def test_what_the_job_locks_the_page_opens():
    answer = dict(outcome="located", reason="caf\u00e9 \u2212 1", place=dict(lat=1.5, lon=-2.5), report="<p>" * 1000)
    box = job.lock_answer(answer, REPLY)
    assert node("open", answer=base64.b64encode(box).decode(), reply=REPLY) == answer
    assert b"caf" not in box and b"lat" not in box


@pytest.mark.parametrize("change", [
    dict(date="2026-9-8"), dict(date=None), dict(date="2026-02-30"), dict(start="2026-09-10T00:00:00Z"),
    dict(start="now"), dict(start="2026-09-08T19:17:30Z --engine v3.3"), dict(tol=0), dict(tol="15"),
    dict(tol=90000), dict(tol=True), dict(reply="short"), dict(reply="../" * 14 + "a"), dict(reply=None),
    dict(state="Alaska"), dict(state=["Ohio"]), dict(state="--engine"), dict(state=""),
    dict(hum=1), dict(hum="yes"), dict(hum=False)])
def test_a_request_that_the_page_would_not_make_is_refused(pem, change):
    with pytest.raises(job.Refused):
        job._checked({**REQUEST, **change}, LONG)


def test_files_that_cannot_be_opened_are_refused(pem):
    good = locked(pem)
    other = new_key.make()
    damaged = bytearray(good)
    damaged[len(good) // 2] ^= 1
    for blob, key in ((b"", pem), (b"hello" * 200, pem), (b"PK\x03\x04junk", pem), (good, other), (good[:-500], pem),
                      (bytes(damaged), pem)):
        with pytest.raises(job.Refused):
            job.unlock(blob, key)
    with pytest.raises(job.Refused, match="15 minutes to 2 hours"):
        job.unlock(locked(pem, samples=2000 * 60), pem)


def test_the_page_names_the_same_lengths():
    page = job.REPO / "site" / "locate"
    least, most = map(int, re.search(r"SHORTEST = (\d+), LONGEST = (\d+)", (page / "when.js").read_text()).groups())
    assert (least * 60, most * 60) == (job.SHORTEST, job.LONGEST)
    words = f"<b>Best with {most // 60} hours</b> {least} minutes is the least"
    assert words in (page / "index.html").read_text()


# ---------------------------------------------------------------- the search

STAND_IN = '''import json, sys
from pathlib import Path
a = sys.argv
print("locate: secret place 39.5, -84.2")
if "{fail}":
    sys.exit("locate: {fail}")
known = json.loads(Path(a[1]).read_text())
folder = Path(a[a.index("--data") + 1]) / "results" / known["name"]
(folder / "report").mkdir(parents=True)
D = dict(outcome="located", asked=known, picture="</script>")
text = json.dumps(D).replace("<", "\\\\u003c")
(folder / "report" / "index.html").write_text("<script>\\nconst D = " + text + ";\\n</script>")
(folder / "outcome.json").write_text(json.dumps(dict(outcome="located", reason="5 fly-overs fit", luck=0.01, lead=5.0,
    guess=dict(lat=39.5, lon=-84.2, start_utc="2026-09-08 19:17:31"), seconds=dict(a=1.4, b=2),
    places=["A", "B"], notes=["The hum fits 19:17:31 UTC.", "No birds."] if known["hum"] else [])))
'''


def box(west, south, east, north):
    return [(west, south), (west, north), (east, north), (east, south), (west, south)]


def write_shapes(path, kind, columns, rows):
    """A zip in the Census Bureau's format. rows: (a text for each column, the lines of the shape)."""
    shp, shx, records = bytearray(100), bytearray(100), b""
    for n, (texts, lines) in enumerate(rows):
        points = [p for line in lines for p in line]
        body = struct.pack("<i4d2i", kind, min(x for x, _ in points), min(y for _, y in points),
                           max(x for x, _ in points), max(y for _, y in points), len(lines), len(points))
        body += struct.pack(f"<{len(lines)}i", *(sum(map(len, lines[:i])) for i in range(len(lines))))
        body += b"".join(struct.pack("<2d", *p) for p in points)
        shx += struct.pack(">2i", len(shp) // 2, len(body) // 2)
        shp += struct.pack(">2i", n + 1, len(body) // 2) + body
        records += b" " + b"".join(t.encode().ljust(20) for t in texts)
    named = b"".join(c.encode().ljust(11, b"\0") + b"C" + bytes(4) + bytes([20]) + bytes(15) for c in columns)
    dbf = struct.pack("<4BIHH20x", 3, 0, 0, 0, len(rows), 32 + len(named) + 1, 1 + 20 * len(columns)) + named
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for end, blob in (("shp", shp), ("shx", shx), ("dbf", dbf + b"\r" + records)):
            z.writestr(f"{path.stem}.{end}", bytes(blob))


def write_outlines(folder):
    """Two towns, one with a hole in it, a county, and two of its streets."""
    write_shapes(folder / "us_place.zip", places.AREA, ["NAME"], [
        (["Lake \u00c9lan"], [box(-84.3, 39.4, -84.1, 39.6)]),
        (["Ring"], [box(-84.0, 39.4, -83.6, 39.6), box(-83.9, 39.45, -83.7, 39.55)[::-1]])])
    write_shapes(folder / "us_county.zip", places.AREA, ["NAMELSAD", "STATE_NAME", "STUSPS", "GEOID"], [
        (["Test County", "Ohio", "OH", "39999"], [box(-85, 39, -83.8, 40)])])
    write_shapes(folder / "streets_39999.zip", places.LINE, ["FULLNAME", "ZIPL", "ZIPR"], [
        (["Main St", "45001", "45002"], [[(-84.2, 39.4), (-84.201, 39.5), (-84.2, 39.6)]]),       # it goes north
        (["Far Rd", "", "45003"], [[(-84.9, 39.1), (-84.8, 39.1)]])])


def test_the_address_of_a_place(tmp_path):
    write_outlines(tmp_path / "p")

    def near(lat, lon):
        return places.near(lat, lon, tmp_path / "p")
    county = dict(county="Test County", state="Ohio", code="OH")
    assert near(39.5, -84.2) == dict(county, town="Lake \u00c9lan", km=0.0, street="Main St", zip="45002")
    assert near(39.5, -84.202)["zip"] == "45001"                                  # the other side of the street
    in_the_hole = near(39.5, -83.88)
    assert in_the_hole["town"] == "Ring" and in_the_hole["km"] == pytest.approx(.02 * 111.32 * .7716, abs=.06)
    assert near(39.5, -84.06)["town"] == "Lake \u00c9lan"                          # 3.4 km away; Ring is 5.2
    on_the_field = near(39.12, -84.85)                                             # 2.2 km from a street, one side of
    assert (on_the_field["street"], on_the_field["zip"]) == (None, "45003")        # which has no addresses
    assert near(39.9, -84.6)["zip"] is None
    assert not any(near(30.0, -84.2).values())


def test_an_address_without_the_streets(tmp_path, monkeypatch):
    write_outlines(tmp_path / "p")

    def offline(county, folder):
        raise subprocess.CalledProcessError(6, "curl")
    monkeypatch.setattr(places, "streets", offline)
    found = places.near(39.5, -84.2, tmp_path / "p")
    assert found["county"] == "Test County" and found["street"] is found["zip"] is None


def test_an_answer_without_a_town_is_still_an_answer(tmp_path, monkeypatch):
    def offline(kind, folder):
        raise OSError("no network")
    monkeypatch.setattr(places, "outlines", offline)
    assert job.named(dict(lat=39.5, lon=-84.2), tmp_path) is None


@pytest.fixture
def program(tmp_path, monkeypatch):
    """A copy of the program whose ./locate answers at once."""
    if not shutil.which("uv"):
        pytest.skip("uv is not installed")
    repo = tmp_path / "program"
    (repo / "flyby").mkdir(parents=True)
    (repo / "flyby" / "verdict.py").write_text("SURE = 0.02\nA, B = 1, 2\n\n\ndef decide(x):\n    return x\n")
    (repo / "flyby" / "match.py").write_text("PLANES = 100_000\nHELD = 0.5\n")
    (repo / "locate").write_text(STAND_IN.replace("{fail}", ""))
    monkeypatch.setattr(job, "REPO", repo)
    write_outlines(tmp_path / "data" / "places")
    return repo


def test_a_run_from_request_to_answer(pem, program, tmp_path, capfd):
    job.open_blob(locked(pem), tmp_path / "r", pem)
    path = job.run(tmp_path / "r", tmp_path / "data")
    assert path.name == job.name_of(REPLY) + ".bin"
    a = node("open", answer=base64.b64encode(path.read_bytes()).decode(), reply=REPLY)
    assert a["outcome"] == "located" and a["place"]["lat"] == 39.5 and a["seconds"] == 3
    assert a["run"]["asked"] == dict(audio="recording.wav", date="2026-09-08", start_utc="2026-09-08T19:17:30Z",
                                     tol_s=15, name=job.name_of(REPLY), hum=False) and a["notes"] == []
    assert a["rules"] == {"SURE": 0.02, "PLANES": 100_000} and a["lead"] == 5.0
    assert a["near"] == dict(town="Lake \u00c9lan", km=0, county="Test County", state="Ohio", code="OH",
                             street="Main St", zip="45002")
    assert a["code"]["verdict"]["text"] == "def decide(x):\n    return x" and "picture" not in a["code"]
    assert a["report"].count(job.GAP) == 1 and "located" not in a["report"]      # the page fills the gap
    said = capfd.readouterr()
    assert said.out == said.err == ""          # the public log must not hold a word about it


def test_what_else_is_known_is_passed_on(pem, program, tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is not installed")
    chirp = tmp_path / "chirp.ogg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=4000:duration=3", "-c:a", "libopus", chirp],
                   check=True)
    job.open_blob(locked(pem, state="New York", tol=60, hum=True, piece=chirp.read_bytes()), tmp_path / "r", pem)
    a = job.search(tmp_path / "r", tmp_path / "data")
    with wave.open(str(tmp_path / "r" / "birds.wav")) as w:
        assert (w.getframerate(), w.getnchannels()) == (16000, 1) and w.getnframes() == pytest.approx(48000, abs=400)
    more = dict(state="New York", hum=True, birds=True)
    assert a["run"]["asked"].items() >= {**more, "birds_audio": "birds.wav"}.items() and a.items() >= more.items()
    assert a["notes"] == ["The hum fits 19:17:31 UTC.", "No birds."] and a["both"] is None and "reply" not in a


def test_a_damaged_piece_for_the_birds_leaves_the_planes(pem, program, tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is not installed")
    job.open_blob(locked(pem, tol=60, hum=True, piece=b"OggS and nothing else"), tmp_path / "r", pem)
    a = job.search(tmp_path / "r", tmp_path / "data")
    asked = a["run"]["asked"]
    assert a["outcome"] == "located" and asked["hum"] and not {"birds", "birds_audio"} & set(asked)
    assert a["notes"][0] == "The birds could not be used: the pieces of sound for them can't be read."


RUN = '''class Steps:
    def __init__(self): self.done = []
    def begin(self, name, does): self.done.append([name, does, "", 0.0])
    def end(self, result): self.done[-1][2:] = result, 1.5
def locate():
    s = Steps()
    s.begin("lines", "Looking"); print("a secret"); s.end("9 fly-overs heard")
    s.begin("report", "Writing"); s.end("/home/someone/report")
'''


HINTS = '''from types import SimpleNamespace
def from_hum(audio, date, data): return SimpleNamespace(text=f"{data} says noon.")
def from_birds(audio, date, data, folder): raise ValueError("nobody asked")
'''


def test_the_search_that_runs_is_the_same_but_for_two_things(program, tmp_path):
    """The script that is run instead of ./locate: the same packages, the same program, one number set, steps told."""
    (program / "flyby" / "report.py").write_text("LISTED = 12\n")
    (program / "flyby" / "run.py").write_text(RUN)
    (program / "locate").write_text("""#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
import sys
from flyby import report, run
print(report.LISTED, sys.argv[1:], __name__)
if "hum" in open(sys.argv[1]).read():
    from soundcues import hints
    print(hints.from_hum("a", "b", data="c").text, "is a secret")
run.locate()
""")
    (program / "sound-cues" / "soundcues").mkdir(parents=True)
    (program / "sound-cues" / "soundcues" / "hints.py").write_text(HINTS)

    def says(known):
        (tmp_path / "a b.json").write_text(json.dumps(known))
        said = subprocess.run(["uv", "run", "--script", job.program(tmp_path / "d"), tmp_path / "a b.json", "--c"],
                              capture_output=True, text=True, check=True).stdout
        assert said.startswith(f"{job.LISTED} ['{tmp_path / 'a b.json'}', '--c'] __main__\n")
        return said
    said, own = says({}), [["lines", "9 fly-overs heard", 1.5], ["report", "", 1.5]]
    assert job.steps(said) == dict(done=own, open={})
    assert job.steps(says(dict(hum=True))) == dict(done=[["hum", "c says noon.", 0.0], *own], open={})
    half = said[:said.index("a secret") + 3]                                       # as the log is while it runs
    half = job.steps(half)
    assert half["done"] == [] and list(half["open"]) == ["lines"] and 0 <= time.time() - half["open"]["lines"] < 60


def test_who_knows_the_start_needs_no_hum(pem, program, tmp_path):
    assert f"\nTOL = {job.HUM}.0 " in (Path(__file__).parents[2] / "locate").read_text()
    for tol, asked, notes in ((15, False, "The mains hum was not asked"), (16, True, "The hum fits 19:17:31 UTC.")):
        shutil.rmtree(tmp_path / "data" / "results", ignore_errors=True)
        job.open_blob(locked(pem, tol=tol, hum=True), tmp_path / "r", pem)
        a = job.search(tmp_path / "r", tmp_path / "data")
        assert a["run"]["asked"]["hum"] is asked and a["notes"][0].startswith(notes)


def test_a_visitor_reads_nothing_about_options():
    text = "The mains hum could not be used: it took more than 12.5 minutes."
    assert job.for_visitors(text + " The next run goes on, and --no-hum does without it.") == text
    assert job.for_visitors(text) == text and job.for_visitors("It fits -- twice.") == "It fits -- twice."
    assert job.for_visitors("9 flights; if it began after 11 PM, say so with --start, and more are used") == "9 flights"
    assert job.for_visitors("9 fly-overs heard") == "9 fly-overs heard" and job.for_visitors("") == ""
    said = f'\n{job.STEP}["hum", "No. Use --birds.", 3]\n'
    assert job.steps(said)["done"] == [["hum", "No.", 3]]


def test_steps_can_go_on_beside_each_other():
    lines = [["hum", 100.0], ["listen", 100.5], ["listen", "an hour", 4], ["search 2", 105.0], ["hum", "noon", 6]]
    said = "\n\n".join(["Listening ...", *(job.STEP + json.dumps(x) for x in lines), ""])
    now = [job.steps(said[:m.end() + 1])["open"] for m in re.finditer(r"step: .*", said)]
    assert now == [{"hum": 100}, {"hum": 100, "listen": 100.5}, {"hum": 100}, {"hum": 100, "search 2": 105},
                   {"search 2": 105}]
    assert job.steps(said)["done"] == [["listen", "an hour", 4], ["hum", "noon", 6]]


def test_a_grid_without_a_record_is_done_too(tmp_path):
    for name in ("US-EAST_20260908T0000_20260909T0000.csv.gz", "US-EAST_20260908T0000_20260909T0000.json",
                 "US-TEXAS_20260908T0000_20260909T0000.none", "US-WEST_20260908T0000_20260909T0000.json",
                 "US-WEST_20260907T0000_20260908T0000.csv.gz"):
        (tmp_path / name).touch()
    assert job.grids(tmp_path, "2026-09-08") == 2 and job.grids(tmp_path / "none", "2026-09-08") == 0


def test_the_visitor_hears_of_each_step(pem, program, tmp_path):
    (program / "flyby" / "report.py").write_text("LISTED = 12\n")
    (program / "flyby" / "run.py").write_text(RUN)
    head = "# /// script\n# requires-python = '>=3.11'\n# ///\nfrom flyby import run\nrun.locate()\n"
    (program / "locate").write_text(head + STAND_IN.replace("{fail}", ""))
    name, heard = job.open_blob(locked(pem), tmp_path / "r", pem), []
    box = job.run(tmp_path / "r", tmp_path / "data", lambda *x: heard.append(x)).read_bytes()
    assert node("open", answer=base64.b64encode(box).decode(), reply=REPLY)["outcome"] == "located"
    assert heard and all(n == name and b"heard" not in b for n, b in heard)
    last = node("open", answer=base64.b64encode(heard[-1][1]).decode(), reply=REPLY)
    assert last["done"][0] == ["lines", "9 fly-overs heard", 1.5] and last["open"] == []
    assert last["clues"] == []                 # neither was ticked, so the page shows no step for them


def test_an_example_names_no_plane():
    def plane(icao, name, kind):
        return dict(icao=icao, name=name, type=kind)
    twice = [dict(plane=plane("a1", "N1 C172", "C172")) for _ in range(2)]
    run = dict(fly_overs=[*twice, dict(plane=None)], tracks=[plane("a2", "N2", "")])
    answer = dict(outcome="located", run=run, report="the page")
    box = job.lock_answer(answer, REPLY)
    shown = example.nameless(example.unlock(box, f"https://x.org/#answer={REPLY}"))
    assert [f["plane"] for f in shown["run"]["fly_overs"]] == [plane("plane 1", "C172", "C172")] * 2 + [None]
    assert shown["run"]["tracks"] == [plane("plane 2", "plane 2", "")] and shown["report"] == "the page"


def test_a_search_that_fails_is_answered_too(pem, program, tmp_path):
    job.open_blob(locked(pem), tmp_path / "r", pem)
    for script, why in ((STAND_IN.replace("{fail}", "no flights for 2026-09-08"), "no flights for 2026-09-08"),
                        ("raise ValueError('x')", "the program stopped with an error"),
                        ("import time; time.sleep(60)", "longer")):
        (program / "locate").write_text(script)
        a = job.search(tmp_path / "r", tmp_path / "data", patience=60 if "sleep" not in script else 0.5)
        assert a["outcome"] == "failed" and why in a["reason"]
    if shutil.which("ps"):                     # the last one was stopped, and with it the search that uv had started
        assert str(program) not in subprocess.run(["ps", "axww", "-o", "args"], capture_output=True, text=True).stdout
    shutil.rmtree(program)
    box = job.run(tmp_path / "r", tmp_path / "data").read_bytes()
    assert node("open", answer=base64.b64encode(box).decode(), reply=REPLY)["outcome"] == "failed"


# ---------------------------------------------------------------- the limit per day, and the mailbox

def started(n, attempt=1):
    return dict(run_number=n, run_attempt=attempt)


@pytest.mark.parametrize("runs, goes", [
    ([], True), ([started(n) for n in range(1, gate.PER_DAY)], True),
    ([started(n) for n in range(1, gate.PER_DAY + 1)], False),
    ([started(n) for n in range(1, gate.PER_DAY)] + [started(n) for n in (101, 102)], True),  # they wait for this
    ([started(1, attempt=gate.PER_DAY)], False)])                                      # started again counts again
def test_the_limit_of_a_day(monkeypatch, tmp_path, runs, goes):
    said, name = [], "0" * 20
    monkeypatch.setattr(gate, "runs_today", lambda: runs)
    monkeypatch.setattr(postman, "tell", lambda *x: said.append(x))
    for k, v in dict(NAME=name, GITHUB_RUN_NUMBER="100", GITHUB_OUTPUT=str(tmp_path / "out")).items():
        monkeypatch.setenv(k, v)
    gate.main()
    assert (tmp_path / "out").read_text() == f"go={'yes' if goes else 'no'}\n"
    assert said == ([] if goes else [(name, "later")])


def test_a_batch_that_starts_together_is_cut():
    runs = [started(n) for n in range(1, 2 * gate.PER_DAY)]
    assert sum(gate.before(runs, r["run_number"]) < gate.PER_DAY for r in runs) == gate.PER_DAY


def test_the_page_names_the_limit():
    assert f"up to {gate.PER_DAY} a day" in (job.REPO / "site" / "locate" / "index.html").read_text()


class Box(http.server.BaseHTTPRequestHandler):
    """Stands in for GitHub, which gives out the token, and for the mailbox, which fails once and then works."""
    pieces, heard, broken = {}, [], 1

    def do_GET(self):
        if self.path.startswith("/token"):
            return self.say(200, json.dumps(dict(value="signed")).encode())
        if self.headers["Authorization"] != "Bearer signed":
            return self.say(403)
        if type(self).broken:
            type(self).broken = 0
            return self.say(500)
        piece = self.pieces.get(self.path)
        return self.say(200, piece) if piece is not None else self.say(404)

    def do_POST(self):
        self.heard.append((self.path, self.rfile.read(int(self.headers["Content-Length"]))))
        self.say(200)

    do_PUT = do_POST

    def say(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def test_the_postman(monkeypatch, tmp_path):
    s = http.server.ThreadingHTTPServer(("localhost", 0), Box)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    here, name, whole = f"http://localhost:{s.server_port}", "ab" * 10, bytes(1 << 20) + b"the rest"
    Box.pieces.update({f"/{name}/0": whole[:1 << 20], f"/{name}/1": whole[1 << 20:]})
    for wrong in ("https://elsewhere.org", here + "/x", "https://doppler-mailbox.a.workers.dev.elsewhere.org"):
        monkeypatch.setenv("MAILBOX", wrong)
        with pytest.raises(ValueError):
            postman.address()
    monkeypatch.setenv("MAILBOX", here)
    monkeypatch.setattr(postman.time, "sleep", lambda _: None)
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", here + "/token?x=1")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "t")
    try:
        assert postman.fetch(name) == whole and postman.fetch("cd" * 10) == b""
        Box.pieces[f"/{name}/0"] = b""                                             # a full last piece ends there too
        postman.progress(name, b"locked")
        postman.tell(name, "done")
        assert Box.heard == [(f"/{name}/progress", b"locked"), (f"/{name}/done", b"")]
    finally:
        s.shutdown()
        s.server_close()
    postman.progress(name, b"nobody is there")                                      # the search goes on all the same


# ---------------------------------------------------------------- the branch with the answers

def git(folder, *words):
    return subprocess.run(["git", "-C", str(folder), *words], check=True, capture_output=True, text=True).stdout.strip()


def test_answers_are_published_and_old_ones_go(tmp_path):
    hub, repo = tmp_path / "hub.git", tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "--bare", str(hub)], check=True)
    subprocess.run(["git", "clone", "-q", str(hub), str(repo)], check=True, capture_output=True)
    (repo / "mine.txt").write_text("the checkout stays as it is")
    a, b, c = "a" * 20, "b" * 20, "c" * 20
    publish.publish(repo, a, b"first")
    publish.publish(repo, b, b"second \x00\xff")
    names = set(git(hub, "ls-tree", "--name-only", "answers").split())
    assert names == {f"{a}.bin", f"{b}.bin", "dates.json", "README.md"}
    assert git(hub, "rev-list", "--count", "answers") == "1"
    kept = subprocess.run(["git", "-C", str(hub), "show", f"answers:{b}.bin"], capture_output=True).stdout
    assert kept == b"second \x00\xff"
    assert [p.name for p in repo.iterdir() if p.name != ".git"] == ["mine.txt"]
    folder = tmp_path / "tidy"
    folder.mkdir()
    for n in (a, b, c):
        (folder / f"{n}.bin").write_bytes(b"x")
    today = date(2026, 12, 24)
    dates = {a: str(today - timedelta(31)), b: str(today - timedelta(30)), "gone": "2026-12-01"}
    (folder / "dates.json").write_text(json.dumps(dates))
    publish.tidy(folder, today)
    assert json.loads((folder / "dates.json").read_text()) == {b: "2026-11-24", c: "2026-12-24"}
    assert not (folder / f"{a}.bin").exists() and (folder / f"{b}.bin").exists()


# ---------------------------------------------------------------- one computer without GitHub

def test_serve(program, tmp_path):
    s = serve.server("localhost", 0, tmp_path / "data", per_day=1)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def ask(method, path, body=None):
        c = http.client.HTTPConnection("localhost", s.server_port, timeout=60)
        c.request(method, "/locate/" + path, body)
        r = c.getresponse()
        return r.status, r.read()

    def state(name):
        return json.loads(ask("GET", f"api/{name}")[1]).get("state")

    try:
        code, text = ask("GET", "setup.json")
        setup = json.loads(text)
        assert code == 200 and (setup["mailbox"], setup["here"]) == ("api", True)
        assert ask("GET", "")[0] == 200 and json.loads(ask("GET", "api/")[1]) == dict(perDay=1, left=1)
        name, other = job.name_of(REPLY), "0" * 20
        assert ask("GET", f"api/answers/{other}.bin")[0] == ask("GET", f"api/{other}")[0] == 404
        assert ask("PUT", f"api/{other}/0", b"nonsense")[0] == 200 and ask("POST", f"api/{other}")[0] == 400
        assert ask("PUT", f"api/{other}/99", b"x")[0] == 413 and ask("PUT", "api/x/0", b"x")[0] == 413
        blob = base64.b64decode(node("lock", request=REQUEST, samples=LONG, key=setup["key"])["locked"])
        for to, order in ((other, (0, 1, 2)), (name, (2, 0, 1, 0))):   # in any order, and twice
            for n in order:
                assert ask("PUT", f"api/{to}/{n}", blob[n << 20:n + 1 << 20])[0] == 200
        assert ask("POST", f"api/{other}")[0] == 400                   # that isn't its name
        assert state(name) == "sending" and ask("POST", f"api/{name}")[0] == 200
        assert json.loads(ask("PUT", f"api/{name}/0", b"x")[1])["why"] == "sent"
        assert json.loads(ask("PUT", f"api/{other}/0", b"x")[1])["why"] == "full"       # only the good one counted
        for _ in range(200):
            if state(name) == "done":
                break
            time.sleep(0.1)
        code, box = ask("GET", f"api/answers/{name}.bin")
        assert node("open", answer=base64.b64encode(box).decode(), reply=REPLY)["outcome"] == "located"
        assert not list((tmp_path / "data" / "visitors").glob("work-*"))       # the recording itself is gone
        assert not list((tmp_path / "data" / "results").iterdir())
    finally:
        s.shutdown()
        s.server_close()


# ---------------------------------------------------------------- what this side expects of the search

@pytest.mark.skipif(not (job.REPO / "flyby" / "report.html").exists(), reason="this copy has no flyby/ yet")
def test_the_search_is_as_expected():
    template = (job.REPO / "flyby" / "report.html").read_text(encoding="utf-8")
    data, page = job.taken_apart(template.replace(job.GAP, '{"outcome":"located"}'))
    assert data == {"outcome": "located"} and page == template
    assert set(job.code_shown()) == set(job.SHOWN)
    assert {"SURE", "LEAD", "TAIL", "THEORY", "PLANES"} <= set(job.rules())


@pytest.mark.skipif(not (job.REPO / "flyby" / "report.html").exists(), reason="this copy has no flyby/ yet")
def test_the_report_lists_the_points_that_the_page_promises(tmp_path):
    """program() sets a number that the search's report has, and listens to steps that it has."""
    report = (job.REPO / "flyby" / "report.py").read_text(encoding="utf-8")
    assert re.search(r"^LISTED = \d+", report, re.M) and "min(LISTED, " in report
    script = job.program(tmp_path).read_text(encoding="utf-8")
    run = (job.REPO / "flyby" / "run.py").read_text(encoding="utf-8")
    assert "class Steps:\n" in run and "steps = numba.config.NUMBA_NUM_THREADS, Steps()" in run
    told = re.search(r"const PART_OF = \{(.*?)\}", (job.REPO / "site" / "locate" / "way.js").read_text())[1]
    assert ["hum", "birds", *re.findall(r"steps\.begin\(\"(\w+)", run)] == re.findall(r"(\w+):", told)    # all of them
    hints = (job.REPO / "sound-cues" / "soundcues" / "hints.py").read_text(encoding="utf-8")
    guide = (job.REPO / "sound-cues" / "soundcues" / "guide.py").read_text(encoding="utf-8")
    assert all(f"\ndef from_{x}(" in hints and re.search(rf"\bhints\.from_{x}\b", guide) for x in ("hum", "birds"))
    logs = (job.REPO / "sound-cues" / "soundcues" / "gridlog.py").read_text(encoding="utf-8")
    assert '"{grid}_{day:%Y%m%dT%H%M}_' in logs and '".csv.gz"' in logs and 'd = Path(root) / "gridlog"' in logs
    assert f"report.LISTED = {job.LISTED}\n" in script and script.startswith("# /// script\n")
